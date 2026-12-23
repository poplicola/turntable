"""Exercise the packaged Mac installer against an isolated profile. No model calls."""

import argparse
import json
import os
import shutil
import signal
import subprocess
import tomllib
from pathlib import Path

START = b'# Existing comment\n[mcp_servers.other]\ncommand = "/usr/bin/false"\nenabled = false'
NOTES = b'\n# Edited after setup\n[projects.example]\ntrust_level = "trusted"\n'


def run(*cmd, env, cwd, failure=False):
    proc = subprocess.run(
        cmd, cwd=cwd, env=env, text=True, capture_output=True, timeout=120, check=False
    )
    if bool(proc.returncode) != failure:
        raise RuntimeError(f"Unexpected exit {proc.returncode} for {cmd[0]}: {proc.stderr[-500:]}")
    return proc.stderr if failure else proc.stdout


def extract(archive, folder):
    folder.mkdir()
    subprocess.run(["ditto", "-x", "-k", archive, folder], check=True)
    app = folder / "Turntable Setup.app"
    subprocess.run(["codesign", "--verify", "--strict", app], check=True)
    assert os.access(app / "Contents/MacOS/Setup", os.X_OK)
    return app / "Contents/Resources"


def inspect_codex(codex, home, env):
    # Run the Codex app server locally over stdio. No thread or model turn is created.
    workspace = home / "Turntable Games"
    proc = subprocess.Popen(
        [codex, "app-server", "--listen", "stdio://"],
        env=env,
        cwd=workspace,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )

    def timeout(_sig, _frame):
        raise TimeoutError("Codex did not report its installed tools within 90 seconds.")

    previous_handler = signal.signal(signal.SIGALRM, timeout)
    signal.alarm(90)

    def call(n, name, params):
        proc.stdin.write(json.dumps({"id": n, "method": name, "params": params}) + "\n")
        proc.stdin.flush()
        for line in proc.stdout:
            message = json.loads(line)
            if message.get("id") == n:
                return message["result"]
        raise RuntimeError(f"No response to {name}")

    try:
        init = call(
            1,
            "initialize",
            {"clientInfo": {"name": "turntable_checks", "title": "Turntable checks", "version": "1"}},
        )
        assert Path(init["codexHome"]).resolve() == Path(env["CODEX_HOME"]).resolve()
        proc.stdin.write('{"method":"initialized","params":{}}\n')
        skills = call(2, "skills/list", {"cwds": [str(workspace)], "forceReload": True})
        item = next(s for s in skills["data"][0]["skills"] if s["name"] == "turntable")
        assert item["enabled"] and Path(item["path"]) == home / ".agents/skills/turntable/SKILL.md"
        status = call(3, "mcpServerStatus/list", {"limit": 100, "detail": "toolsAndAuthOnly"})
        tools = next(s["tools"] for s in status["data"] if s["name"] == "turntable")
        assert {"build_rom", "test_rom", "press_buttons", "describe_kit"} <= set(tools)
        print(f"Codex discovered the skill and {len(tools)} tools.", flush=True)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_handler)
        proc.stdin.close()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=10)


def main(args):
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    home = dest / "Luna's Mac – setup"
    profile = home / ".codex"
    profile.mkdir(parents=True)
    config = profile / "config.toml"
    root = home / "Library/Application Support/Turntable/Codex"
    skill = home / ".agents/skills/turntable/SKILL.md"
    workspace = home / "Turntable Games"
    env = {"HOME": str(home), "CODEX_HOME": str(profile), "PATH": "/usr/bin:/bin"}
    current = extract(args.archive, dest / "Standalone app")
    assert (current / "Turntable.icns").is_file()
    signature = subprocess.run(
        ["/usr/bin/codesign", "-d", "-vv", current.parent.parent],
        capture_output=True,
        check=True,
        text=True,
    ).stderr
    assert "runtime)" in signature

    previous = extract(args.upgrade_from, dest / "Earlier app") if args.upgrade_from else current

    def setup(action="install", app=current, failure=False):
        text = run(
            app / "runtime/bin/python3.12",
            "-I",
            "-B",
            app / "configure.py",
            action,
            env=env,
            cwd=home,
            failure=failure,
        )
        return text if failure else json.loads(text)

    other = b'\n[mcp_servers.turntable]\ncommand="my-server"\n'
    config.write_bytes(START + other)
    assert "already has" in setup(failure=True)
    assert config.read_bytes() == START + other and not skill.exists()
    config.write_bytes(START)
    first = setup(app=previous)
    assert first["action"] == "install" and Path(first["backup"]).read_bytes() == START
    assert skill.is_file() and workspace.is_dir()
    sentinel = workspace / "my-adventure.json"
    sentinel.write_text("a player's game")
    before = config.read_bytes()
    before_skill = skill.read_bytes()
    before_record = (root / "receipt.json").read_bytes()

    # Force a startup failure after temporarily swapping both the skill and the runtime.
    helper = """import sys
sys.path.insert(0, sys.argv[1])
import configure as c
async def fail(*args):
    raise RuntimeError('injected test failure')
c.verify=fail
sys.argv=['configure.py', 'install']
c.main()
"""
    assert "injected test failure" in run(
        current / "runtime/bin/python3.12",
        "-I",
        "-B",
        "-c",
        helper,
        current,
        env=env,
        cwd=home,
        failure=True,
    )
    assert skill.read_bytes() == before_skill and config.read_bytes() == before
    assert (root / "receipt.json").read_bytes() == before_record
    config.write_bytes(before + NOTES)
    second = setup()
    assert second["version"] == json.loads((current / "manifest.json").read_text())["version"]
    assert skill.read_bytes() == (current / "skill/SKILL.md").read_bytes()
    live = config.read_bytes()
    assert live.count(b"[mcp_servers.turntable]") == 1 and NOTES in live
    assert "backup" not in setup()
    assert config.read_bytes() == live
    print(
        f"Installed {first['version']} then {second['version']}. Rollback and repeat install passed.",
        flush=True,
    )

    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("Codex CLI is required for the discovery test.")
    codex_env = {**env, "PATH": str(Path(codex).parent) + ":" + env["PATH"]}
    inspect_codex(codex, home, codex_env)
    transport = json.loads(run(codex, "mcp", "get", "turntable", "--json", env=codex_env, cwd=home))[
        "transport"
    ]
    assert transport["command"] == str(root / "runtime/bin/python3.12")
    assert transport["args"] == tomllib.loads(live.decode())["mcp_servers"]["turntable"]["args"]
    # The installer can be moved away. Use the runtime Codex found for a verified cartridge.
    current.rename(dest / "Moved setup resources")
    for name in ("lighthouse", "last-orbit"):
        game = dest / f"Verified {name}"
        run(
            transport["command"],
            "-I",
            "-B",
            "-m",
            "turntable",
            "build",
            root / "runtime/lib/python3.12/site-packages/turntable/examples" / f"{name}.json",
            "-o",
            game,
            "--verify",
            env=env,
            cwd=home,
        )
        results = json.loads((game / "test/results.json").read_text())
        assert results["won"] and results["restarted"]
        print(f"Installed runtime completed {name} and restarted.", flush=True)
    (dest / "Moved setup resources").rename(current)
    saved = skill.read_bytes()
    skill.write_bytes(saved + b"\nMy local changes.\n")
    assert "edited" in setup(failure=True)
    assert "edited" in setup("remove", failure=True)
    assert config.read_bytes() == live and b"My local changes" in skill.read_bytes()
    skill.write_bytes(saved)
    changed = live.replace(b"startup_timeout_sec = 45", b"startup_timeout_sec = 47")
    config.write_bytes(changed)
    assert "changed" in setup("remove", failure=True) and config.read_bytes() == changed
    config.write_bytes(live)
    assert setup("remove")["action"] == "remove"
    assert not skill.exists() and not (root / "runtime").exists()
    assert sentinel.read_text() == "a player's game"
    assert config.read_bytes().rstrip() == (START + b"\n" + NOTES).rstrip()
    servers = json.loads(run(codex, "mcp", "list", "--json", env=codex_env, cwd=home))
    assert {s["name"] for s in servers} == {"other"}
    assert setup("remove")["action"] == "absent"
    print("PASS. User changes, unrelated servers and game files survived.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--upgrade-from", type=Path)
    main(parser.parse_args())
