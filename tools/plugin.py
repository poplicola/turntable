"""Bundle the local Codex marketplace from a matching Turntable wheel."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "codex"
PLUGIN = Path("plugins/turntable")
FILES = (
    ".agents/plugins/marketplace.json",
    "Start Here.txt",
    PLUGIN / ".codex-plugin/plugin.json",
    PLUGIN / ".mcp.json",
    PLUGIN / "assets/record.png",
    PLUGIN / "start.py",
)


def package(wheel, out):
    meta = json.loads((TEMPLATE / PLUGIN / ".codex-plugin/plugin.json").read_text())
    version = meta["version"]
    config = json.loads((TEMPLATE / PLUGIN / ".mcp.json").read_text())
    if (
        wheel.name != f"turntable_gbc-{version}-py3-none-any.whl"
        or "./" + wheel.name + "[mcp]" not in config["mcpServers"]["turntable"]["args"]
    ):
        raise ValueError("Wheel version and plugin must match")
    with ZipFile(wheel) as z:
        for name in ("__init__.py", "kernels.json", "server.py", "inspector.html"):
            if z.read("turntable/" + name) != (ROOT / "turntable" / name).read_bytes():
                raise ValueError(f"Stale wheel component {name}")
    out.mkdir(parents=True, exist_ok=False)
    folder = out / ("Turntable-Codex-v" + version.rsplit(".", 1)[0])
    for file in FILES:
        (folder / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TEMPLATE / file, folder / file)
    for file in (
        "LICENSE",
        "NOTICE.md",
        "skills/turntable/SKILL.md",
        "skills/turntable/agents/openai.yaml",
    ):
        target = folder / PLUGIN / file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / file, target)
    shutil.copyfile(wheel, folder / PLUGIN / wheel.name)
    archive = out / (folder.name + ".zip")
    with ZipFile(archive, "x") as z:
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                data = file.read_bytes()
                if bytes(str(Path.home()) + "/", "utf8") in data:
                    raise ValueError(f"Local path in {file}")
                z.writestr(
                    ZipInfo(file.relative_to(out).as_posix(), (2026, 1, 1, 0, 0, 0)),
                    data,
                    compress_type=ZIP_DEFLATED,
                    compresslevel=9,
                )
    with ZipFile(archive) as z:
        if z.testzip():
            raise ValueError("Bad plugin archive")
    (out / (archive.name + ".sha256")).write_text(
        hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n"
    )
    return archive


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wheel", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    print(package(args.wheel, args.output))
