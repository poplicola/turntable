"""Ask an isolated Codex app-server to build and fly a ROM via Turntable Setup.

Use python tests/codex_camera.py <mac-setup.zip> <new-folder>, or pass
--plugin with a local marketplace zip. Creates one
ephemeral thread for tool selection, with no user turn or model request.
"""

import argparse
import base64
import hashlib
import itertools
import json
import shutil
import signal
import subprocess
from pathlib import Path
from zipfile import ZipFile

from install_mac import extract, run


def check(archive, out, plugin=False):
    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("Codex CLI is required")
    home = out.resolve() / "Fresh Mac"
    out.mkdir(parents=True, exist_ok=False)
    profile = home / ".codex"
    profile.mkdir(parents=True)
    workspace = home / "Turntable Games"
    env = {
        "HOME": str(home),
        "CODEX_HOME": str(profile),
        "PATH": str(Path(codex).parent) + ":/usr/bin:/bin",
    }
    if plugin:
        uv = shutil.which("uv")
        if not uv:
            raise RuntimeError("Plugin requires uv")
        env["PATH"] = str(Path(uv).parent) + ":" + env["PATH"]
        with ZipFile(archive) as bundle:
            bundle.extractall(home)
        (folder,) = home.glob("Turntable-Codex-*")
        run(codex, "plugin", "marketplace", "add", ".", env=env, cwd=folder)
        run(codex, "plugin", "add", "turntable@turntable-kit", env=env, cwd=folder)
        installed = json.loads(run(codex, "plugin", "list", "--json", env=env, cwd=home))
        assert any(item["name"] == "turntable" for item in installed["installed"])
        project = home / "Unrelated project"
        project.mkdir()
        play(codex, env, project, workspace, profile, out, True)
        run(codex, "plugin", "remove", "turntable@turntable-kit", env=env, cwd=project)
        run(codex, "plugin", "marketplace", "remove", "turntable-kit", env=env, cwd=project)
        assert not json.loads(run(codex, "plugin", "list", "--json", env=env, cwd=home))["installed"]
        assert Path(json.loads((out / "codex-result.json").read_text())["rom"]).is_file()
        print("Plugin removed and user game preserved.")
        return
    app = extract(archive.resolve(), out / "Mac setup")
    info = run(
        app / "runtime/bin/python3.12", "-I", "-B", app / "configure.py", "install", env=env, cwd=home
    )
    assert json.loads(info)["action"] == "install"
    play(codex, env, workspace, workspace, profile, out, False)


def play(codex, env, project, workspace, profile, out, plugin):
    serial = itertools.count(1)
    with (
        (out / "server.log").open("x") as log,
        subprocess.Popen(
            [codex, "app-server", "--listen", "stdio://"],
            env=env,
            cwd=project,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
        ) as proc,
    ):

        def call(name, **kwargs):
            n = next(serial)
            proc.stdin.write(json.dumps({"id": n, "method": name, "params": kwargs}) + "\n")
            proc.stdin.flush()
            for line in proc.stdout:
                obj = json.loads(line)
                if obj.get("id") == n:
                    if "error" in obj:
                        raise RuntimeError(f"{name}: {obj['error']}")
                    return obj["result"]
            raise RuntimeError(f"Lost app-server during {name}")

        def tool(name, **kwargs):
            result = call(
                "mcpServer/tool/call",
                threadId=thread,
                server="turntable",
                tool=name,
                arguments=kwargs,
            )
            content = result["content"]
            if result.get("isError"):
                raise RuntimeError(content[0]["text"])
            for image in content[1:]:
                assert base64.b64decode(image["data"]).startswith(b"\x89PNG")
            print("Codex", name, len(content) - 1, "images", flush=True)
            return result.get("structuredContent") or json.loads(content[0]["text"])

        def timeout(*_):
            raise TimeoutError("No response from Codex")

        previous = signal.signal(signal.SIGALRM, timeout)
        signal.alarm(120)
        try:
            init = call("initialize", clientInfo={"name": "turntable_camera_test", "version": "1"})
            assert Path(init["codexHome"]).resolve() == profile
            proc.stdin.write('{"method":"initialized","params":{}}\n')
            thread = call("thread/start", cwd=str(project), ephemeral=True)["thread"]["id"]
            skills = call("skills/list", cwds=[str(project)], forceReload=True)
            name = "turntable:turntable" if plugin else "turntable"
            assert any(s["name"] == name and s["enabled"] for s in skills["data"][0]["skills"])
            status = call("mcpServerStatus/list", limit=100, detail="toolsAndAuthOnly")
            assert any(s["name"] == "turntable" and len(s["tools"]) == 16 for s in status["data"])
            print("Skill and 16 tools available in fresh session", flush=True)
            assert "lighthouse" in tool("describe_kit")["examples"]
            game = tool("create_world", template="lighthouse")
            check = tool("check_world", world=game)
            assert check["projections"] == 216
            result = tool("build_rom", world=game)
            rom = Path(result["rom"])
            assert rom.resolve().is_relative_to(workspace)
            assert hashlib.sha256(rom.read_bytes()).hexdigest() == result["test"]["sha256"]
            assert result["test"]["won"] and result["test"]["restarted"]
            assert Path(result["camera_proof"]).is_file()
            demo = tool(
                "press_buttons",
                build_id=result["id"],
                checkpoint="flight",
                actions=["b up", "b right"],
            )
            assert demo["flying"] and demo["angle"] == 90 and demo["lens"] == 2
            down = tool("press_buttons", build_id=result["id"], from_id=demo["id"], actions=["a"])
            assert not down["flying"] and down["lens"] == 0
            (out / "codex-result.json").write_text(json.dumps(result, indent=2))
            campaign = json.loads(
                (Path(__file__).resolve().parents[1] / "turntable/castle.json").read_text()
            )
            castle = tool("build_adventure", **campaign)
            assert Path(castle["rom"]).resolve().is_relative_to(workspace)
            assert castle["gameplay"]["won"] and len(castle["gameplay"]["chapters"]) == 5
            assert hashlib.sha256(Path(castle["rom"]).read_bytes()).hexdigest() == castle["sha256"]
            tool("deploy_check", build_id=castle["id"])
            print("PASS", rom, result["test"]["sha256"])
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--plugin", action="store_true")
    args = parser.parse_args()
    check(args.archive, args.output, args.plugin)
