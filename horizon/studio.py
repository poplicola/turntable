"""Try a score before building a game. Reads projects without editing them."""

from argparse import ArgumentParser
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def add_arguments(group):
    parser = group.add_parser("sound", help="Try instruments and cues without building a game")
    parser.add_argument(
        "project", type=Path, nargs="?", default=HERE / "islands",
        help="Project folder or JSON for islands, courses, arcade stages, flights or dungeon nights",
    )
    parser.add_argument("-o", "--out", type=Path, help="An unused folder for the sound editor")
    parser.add_argument(
        "--record", action="store_true", help="Include recordings of the original scores from PyBoy"
    )


def collect(source):
    """Keep the source document and a path to each editable music field."""
    from channel.editor import audio_kit
    from soundtrack import BOOK, CONTOURS, LIGHT, compile_track, island_setting, island_theme, island_variant

    tracks = []
    files = []
    companions = []

    def read(path, label):
        doc = json.loads(path.read_text(encoding="utf-8"))
        files.append(dict(name=path.name, label=label, data=doc))
        return doc

    def add(title, location, setting, fallback, variant=0, mode="island", take=0):
        table = compile_track(setting, fallback, variant)
        tracks.append(dict(
            title=title, file=len(files) - 1, path=location, mode=mode, setting=setting,
            fallback=fallback, variant=variant, preset=list(compile_track("auto", fallback, variant)),
            original=list(table), take=take,
        ))

    def chapters(doc, field, label, limit, themes, mode):
        # Only inspect the fields needed to audition a score. Landscape
        # settings and unfinished geometry stay intact until the next build.
        items = doc.get(field)
        if not isinstance(items, list) or not 1 <= len(items) <= limit:
            raise ValueError(f"Choose a project with 1 to {limit} {field}")
        for i, item in enumerate(items):
            if not (isinstance(item, dict) and isinstance(item.get("name"), str)
                    and isinstance(item.get("light"), str) and item["light"] in themes):
                raise ValueError(f"{label} {i + 1} needs a name and valid lighting")
            add(f"{label} {i + 1} · {item['name']}", [field, i],
                item.get("music", "auto"), themes[item["light"]], mode=mode, take=i)

    def islands(folder, wanted=None):
        boards = sorted(folder.glob("*.json"))
        if not 1 <= len(boards) <= 5:
            raise ValueError("Choose a folder with one to five numbered island maps")
        # Only the full folder export gets the story. Leave sibling files
        # and private source material outside the embedded project.
        story = folder / "quest" / "story.json"
        if not wanted and story.is_file() and story.resolve().is_relative_to(folder.resolve()):
            companions.append(dict(label="quest/story.json", text=story.read_bytes().decode("utf-8")))
        for mode, part in enumerate(("", "night", "sky")):
            for i, day in enumerate(boards):
                path = folder / part / day.name
                if not path.is_file() or (wanted and wanted != path):
                    continue
                spec = read(path, path.relative_to(folder).as_posix())
                world = json.loads(day.read_text(encoding="utf-8")) if mode == 2 else spec
                if not isinstance(world, dict) or not isinstance(world.get("title"), str):
                    raise ValueError(f"Missing island title in {day.name}")
                if not isinstance(spec, dict):
                    raise ValueError(f"Expected a map in {path.name}")
                label = ("Day", "Night", "Sky")[mode]
                add(f"{label} {i + 1} · {world['title']}", [], island_setting(world, mode, spec),
                    island_theme(world, i, mode), island_variant(world), take=i + 5 * mode)
        if not tracks:
            raise ValueError("Choose a day map or its matching night or sky map")

    if source.is_dir():
        if (source / "maps").is_dir():
            source = source / "maps"
        else:
            for name in ("courses.json", "project.json", "flightway.json", "rescue.json", "depths.json"):
                if (source / name).is_file():
                    source = source / name
                    break
    if source.is_dir():
        islands(source)
    else:
        spec = read(source, source.name)
        rows = spec if isinstance(spec, list) else [spec]
        if not rows or not all(isinstance(r, dict) for r in rows):
            raise ValueError("Choose a Turntable project or its editable JSON")
        if isinstance(spec, list) and all("map" in item and "stages" not in item for item in rows):
            import coastline
            import scorecopy

            docs = {f"maps/{i}.json": w for i, w in enumerate(coastline.read_project(source), 1)}
            result = scorecopy.collect(docs)
            result["islandSave"] = True
            return result
        if isinstance(spec, dict) and ("routes" in spec or source.name == "flightway.json"):
            from firmament.routes import THEMES

            chapters(spec, "routes", "Route", 6, THEMES, "flightway")
        elif isinstance(spec, dict) and ("nights" in spec or source.name == "depths.json"):
            from depths.layout import LIGHTS

            chapters(spec, "nights", "Night", 5, LIGHTS, "depths")
        elif "stages" in rows[0]:
            from cabinet.stages import MODES, THEMES
            for i, game in enumerate(rows):
                mode = game.get("mode")
                items = game.get("stages")
                if mode not in MODES or not isinstance(items, list) or not 1 <= len(items) <= 15:
                    raise ValueError("Expected an arcade mode with one to fifteen stages")
                path = [i] if isinstance(spec, list) else []
                for j, stage in enumerate(items):
                    if not isinstance(stage, dict):
                        raise ValueError("Expected an arcade stage")
                    title = f"{game.get('title', mode)} · {stage.get('name', j + 1)}"
                    setting = stage.get("music", game.get("music", "auto"))
                    variation = stage.get("variation", j)
                    if type(variation) is not int or not 0 <= variation < 15:
                        raise ValueError("Stage variation must be 0 to 14")
                    add(title, [*path, "stages", j], setting, THEMES[MODES.index(mode)],
                        variation, mode, take=variation)
            if len(tracks) > 15:
                raise ValueError("Choose up to 15 arcade stages")
        elif isinstance(spec, list) and all("light" in item for item in rows):
            if len(rows) != 3 or any(str(item["light"]) not in LIGHT for item in rows):
                raise ValueError("Choose a set of three courses with lighting")
            for i, course in enumerate(rows):
                add(f"Course {i + 1} · {course.get('name', '')}", [i], course.get("music", "auto"),
                    LIGHT[course["light"]], mode="race", take=i)
        else:
            files.clear()
            folder = source.parent
            islands(folder.parent if folder.name in ("night", "sky") else folder, source)
    return dict(files=files, tracks=tracks, companions=companions,
                book=BOOK, contours=CONTOURS, **audio_kit())


def editor(kit):
    from channel.editor import render_editor

    template = (HERE / "channel/studio.html").read_text(encoding="utf-8")
    suite = (HERE / "channel/suite.js").read_text(encoding="utf-8")
    voices = (HERE / "channel/voices.js").read_text(encoding="utf-8")
    template = template.replace("/*VOICES*/", voices)
    return render_editor(template.replace("/*SUITE*/", suite), kit)


def write(source, out=None, record=False):

    kit = collect(source)
    if HERE.name == "Horizon" and (HERE.parent / "Start Here.html").is_file():
        kit["fromKit"] = True
    if out is None:
        base = Path("sound")
        for i in range(1, 100000):
            out = base / f"run-{i:03}"
            try:
                out.mkdir(parents=True)
                break
            except FileExistsError:
                continue
        else:
            raise ValueError("Choose a fresh sound folder")
    else:
        out.mkdir(parents=True)

    if record:
        from channel.rehearsal import record as capture
        for i, track in enumerate(kit["tracks"], 1):
            print("Recording", track["title"], flush=True)
            folder = out / f"track-{i:02}"
            # Flightway uses the racing title and short SCORE_RACE finale.
            sprint = track["mode"] in ("race", "flightway")
            activity = {} if track["mode"] in ("flightway", "depths") else None
            clips = capture(bytes(track["original"]), sprint, folder, mode=track["mode"], activity=activity)
            if activity:
                track["apu"] = activity
            track["clips"] = {key: f"{folder.name}/{file}" for key, file in clips.items()}

    with (out / "Sound.html").open("x", encoding="utf-8") as page:
        page.write(editor(kit))
    print(f"Open {(out / 'Sound.html').resolve()}")
    count = len(kit["tracks"])
    print(f"{count} {'track' if count == 1 else 'tracks'}. Your original files haven't changed.")
    return out / "Sound.html"


def run(args):
    return write(args.project, args.out, args.record)


if __name__ == "__main__":
    parser = ArgumentParser()
    add_arguments(parser.add_subparsers(dest="cmd", required=True))
    run(parser.parse_args())
