"""Local-only Turntable Setup helper. No pip, network, shell, or Codex login."""

import asyncio
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
import tomllib
from contextlib import ExitStack
from pathlib import Path

RESOURCES = Path(__file__).resolve().parent
PYTHON = "bin/python3.12"
BEGIN = "# Turntable Setup - begin"
END = "# Turntable Setup - end"


class Conflict(RuntimeError):
    """Stop without touching an unrelated installation."""


def fingerprint(folder):
    if folder.is_symlink():
        raise Conflict(f"Please move the symbolic link at {folder} before continuing.")
    if not folder.exists():
        return None
    if not folder.is_dir():
        raise Conflict(f"Expected a directory at {folder}.")
    digest = hashlib.sha256()
    for file in sorted(folder.rglob("*")):
        if file.is_symlink():
            raise Conflict(f"Found a symbolic link at {file}. No files were replaced.")
        if file.is_dir():
            continue
        if not file.is_file():
            raise Conflict(f"Unexpected item at {file}.")
        digest.update(file.relative_to(folder).as_posix().encode() + b"\0")
        with file.open("rb") as src:
            digest.update(hashlib.file_digest(src, "sha256").digest())
    return digest.hexdigest()


def read(path):
    if path.is_symlink():
        raise Conflict(f"Please move the symbolic link at {path} before continuing.")
    return path.read_bytes() if path.exists() else None


def write(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def parse(text):
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise Conflict(f"Please check your Codex config.toml. {exc}") from None


def patch(original, entry, receipt, remove):
    """Edit only the exact managed bytes. Validate both the syntax and the resulting tables."""
    text = (original or b"").decode("utf-8")
    expected = parse(text)
    servers = expected.setdefault("mcp_servers", {})
    if not isinstance(servers, dict):
        raise Conflict("Please check the mcp_servers table in your Codex config.toml.")
    if "turntable" in servers:
        if not receipt:
            raise Conflict(
                "Codex already has a turntable server. Keep it, or remove that entry in Codex settings first."
            )
        block = receipt["block"]
        if text.count(block) != 1 or servers["turntable"] != receipt["entry"]:
            raise Conflict(
                "Your Turntable server settings changed. Please review the turntable entry in Codex settings before running Setup again."
            )
        text = text.replace(block, "", 1)
        if receipt["added_separator"] and text.endswith("\n") and original.endswith(block.encode()):
            text = text[:-1]
        del servers["turntable"]
    if BEGIN in text or END in text:
        raise Conflict(
            "The Turntable section in config.toml is incomplete. Please review it before running Setup again."
        )
    separator = bool(text and not text.endswith("\n"))
    block = ""
    if not remove:
        lines = [BEGIN, "[mcp_servers.turntable]"]
        lines.extend(
            f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in entry.items()
        )
        block = "\n".join([*lines, END, ""])
        text += ("\n" if separator else "") + block
        servers["turntable"] = entry
    actual = parse(text)
    if not servers and "mcp_servers" not in actual:
        del expected["mcp_servers"]
    if actual != expected:
        raise Conflict("Codex settings would change outside Turntable. Please review config.toml.")
    result = text.encode()
    if remove and not result and receipt and receipt["new_config"]:
        result = None
    return result, block, separator


async def verify(entry, version):
    # Ask the installed child about its own linked runtime over the real stdio transport.
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=entry["command"], args=entry["args"])
    async with asyncio.timeout(40), stdio_client(params) as io, ClientSession(*io) as client:
        await client.initialize()
        names = {tool.name for tool in (await client.list_tools()).tools}
        if not {"describe_kit", "create_world", "build_rom", "press_buttons", "test_rom"} <= names:
            raise RuntimeError("The Turntable connector is missing required tools.")
        response = await client.call_tool("describe_kit", {})
        if response.isError:
            raise RuntimeError("The Turntable connector could not start.")
        info = response.structuredContent or json.loads(response.content[0].text)
        if not info["ready"] or info["version"] != version or not info["bundled_runtime"]:
            raise RuntimeError("The installed cartridge runtime did not pass its startup check.")
        return len(names)


def swap(target, source, old_hash, new_hash, temps, rollback):
    """Stage a verified directory on the same filesystem. Keep the old one until success."""
    if old_hash == new_hash:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(temps.enter_context(tempfile.TemporaryDirectory(dir=target.parent)))
    new = temp / "new"
    old = temp / "old"
    if new_hash:
        shutil.copytree(source, new, symlinks=True)
        if fingerprint(new) != new_hash:
            raise Conflict("The setup files are incomplete. Open a fresh copy of Turntable Setup.")
    if fingerprint(target) != old_hash:
        raise Conflict(f"{target} changed during setup. Please try again.")
    if old_hash:
        target.rename(old)
        rollback.callback(old.rename, target)
    if new_hash:
        new.rename(target)
        rollback.callback(target.rename, new)


def perform(action, support, home, config):
    manifest = json.loads((RESOURCES / "manifest.json").read_text())
    runtime = support / "runtime"
    skill = home / ".agents/skills/turntable"
    workspace = home / "Turntable Games"
    record = support / "receipt.json"
    prior = read(record)
    receipt = json.loads(prior) if prior else None
    if receipt and receipt["profile"] != str(config):
        raise Conflict(
            "Turntable was installed in another Codex profile. Reopen Setup with that profile."
        )
    remove = action == "remove"
    if remove and not receipt:
        return {"action": "absent"}
    if not remove and (workspace.is_symlink() or (workspace.exists() and not workspace.is_dir())):
        raise Conflict(f"Please move the file or link at {workspace} before setting up Turntable.")
    original = read(config)
    entry = {
        "command": str(runtime / PYTHON),
        "args": ["-I", "-B", "-m", "turntable", "serve", "--workspace", str(workspace)],
        "startup_timeout_sec": 45,
    }
    candidate, block, separator = patch(original, entry, receipt, remove)
    old = {}
    for key, folder in (("skill", skill), ("runtime", runtime)):
        checksum = fingerprint(folder)
        if checksum and checksum != (receipt or {}).get(key):
            raise Conflict(
                f"Turntable found files it doesn't own or that you edited. Move {folder} to a safe place, then run Setup again."
            )
        old[key] = checksum
    payload = {
        **manifest,
        "profile": str(config),
        "entry": entry,
        "block": block,
        "added_separator": separator,
        "new_config": receipt["new_config"] if receipt else original is None,
    }
    updated = None if remove else json.dumps(payload, indent=2).encode()
    result = {"action": action, "version": manifest["version"], "workspace": str(workspace)}
    # Roll back both folders before deleting their temporary copies if a later step fails.
    with ExitStack() as temps, ExitStack() as rollback:
        for key, folder in (("runtime", runtime), ("skill", skill)):
            swap(
                folder, RESOURCES / key, old[key], None if remove else manifest[key], temps, rollback
            )
        if not remove:
            result["tools"] = asyncio.run(verify(entry, manifest["version"]))
        if read(config) != original or read(record) != prior:
            raise Conflict("Settings changed while Setup was running. Please try again.")
        if original != candidate:
            config.parent.mkdir(parents=True, exist_ok=True)
            if original is not None:
                backups = config.parent / "turntable-backups"
                backups.mkdir(exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    dir=backups, prefix="config-", suffix=".toml", delete=False
                ) as f:
                    f.write(original)
                    result["backup"] = f.name
            if read(config) != original:
                raise Conflict("Your Codex settings just changed. Please try again.")
            write(config, candidate)
            rollback.callback(write, config, original)
        if updated != prior:
            write(record, updated)
            rollback.callback(write, record, prior)
        if read(config) != candidate or read(record) != updated:
            raise RuntimeError("Turntable couldn't confirm your settings.")
        rollback.pop_all()
    return result


def main():
    (action,) = sys.argv[1:]
    if action not in ("install", "remove"):
        raise ValueError("Choose install or remove.")
    home = Path.home()
    profile = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    if not home.is_absolute() or not profile.is_absolute():
        raise Conflict("HOME and CODEX_HOME must use absolute paths.")
    support = home / "Library/Application Support/Turntable/Codex"
    support.mkdir(parents=True, exist_ok=True)
    if support.is_symlink():
        raise Conflict(f"Setup won't replace a symbolic link at {support}.")
    with (support / ".setup.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Conflict("Another copy of Turntable Setup is already running.") from None
        print(json.dumps(perform(action, support, home, profile / "config.toml")))


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, RuntimeError, ExceptionGroup) as exc:
        print(f"Turntable Setup failed. {exc}", file=sys.stderr)
        sys.exit(1)
