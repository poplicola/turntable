"""Play the cartridge through both axes of the D-pad. No RAM or state writes."""

from hashlib import sha256
from io import BytesIO
import json

from PIL import Image

from .display import Display
from .routes import THEMES
from .profile import FlightProfile


def signed(n):
    return n - 256 if n >= 128 else n


def steer(state, route):
    """Throttle on straight runs, brake early enough to reach a sharp turn."""
    x, altitude, phase, i, speed = signed(state[1]), state[2], state[3], state[4], state[6]
    gate = route["gates"][i]
    dx = gate["x"] - x
    dy = gate["height"] - altitude
    keys = []
    # Left/right top speed is 1.5 units per frame. Up/down tops out at 1.125.
    # Budget a little time for banking into the next turn and bleeding speed.
    remaining = 256 - phase
    travel = max(abs(dx) * 2 // 3, abs(dy))
    if (travel + 6) * speed > remaining and travel > 4 or i % 6 == 2 and 90 < phase < 171:
        keys.append("b")
    elif i % 4 == 1 and phase < 193 and (travel + 3) * 6 < remaining:
        keys.append("a")
    if abs(dx) > 2:
        keys.append("right" if dx > 0 else "left")
    if abs(dy) > 1:
        keys.append("up" if dy > 0 else "down")
    return " ".join(keys)


def play(rom, spec, folder=None):
    from pyboy import PyBoy
    from soundcheck import Monitor, waveform
    from soundtrack import describe

    rescue = rom[0x4028:0x4030] == b"RESCUE01"
    game = PyBoy(BytesIO(rom), window="null", sound_emulated=True, sound_sample_rate=48000)
    game.set_emulation_speed(0)
    ear = Monitor(game) if folder else None
    lcd = Display(rom)
    memory = game.memory
    inputs, results, marks = [], [], []
    held = set()
    frame = 0
    images = Image.new("RGB", (640, 144 * len(spec["routes"])))
    cover = hero = end = None

    def pad(n, buttons=""):
        nonlocal frame
        new = set(buttons.split())
        for key in held - new:
            game.button_release(key)
        for key in new - held:
            game.button_press(key)
        held.clear()
        held.update(new)
        if inputs and inputs[-1]["buttons"] == buttons:
            inputs[-1]["frames"] += n
        else:
            inputs.append(dict(buttons=buttons, frames=n))
        for _ in range(n):
            if frame >= 100:
                expected = lcd.predict(memory)
            if ear:
                ear.tick(1)
            else:
                game.tick(1, True, True)
            if frame >= 100:
                lcd.check(expected, game.screen.ndarray, frame + 1)
            frame += 1

    def shot():
        return game.screen.image.convert("RGB")

    def mark(label):
        marks.append(dict(frame=frame, label=label, state=list(memory[0xC500:0xC516])))

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"Frame {frame} · {message}")

    try:
        pad(100)
        for i, route in enumerate(spec["routes"]):
            name = route["name"]
            if ear:
                setting = route.get("music", "auto")
                ear.start(name, setting, describe(setting, THEMES[route["light"]]), race=True)
            if i == 0:
                pad(105)
                require(memory[0xC500] == 0, "No title screen")
                cover = shot()
                mark("title")
            start = frame
            pad(4, "start")
            pad(4)
            require(memory[0xC500] == 1 and memory[0xC507] == i, f"Could not launch {name}")
            mark("launch")
            peak = count = target = previous = 0
            total = len(route["gates"])
            near = bank = dive = None
            fast = brake = False
            min_h, max_h = 48, 8
            last_elapsed = 0
            profile = FlightProfile()
            while frame - start < 4096 + total * route.get("hover", 0):
                state = bytearray(memory[0xC500:0xC520])
                # One video sample can land inside check_gate(). Distance
                # wraps before the ring is credited and the index advances.
                # Use that wrap to steer immediately, but wait for both
                # counters to agree before recording a successful crossing.
                phase = state[3]
                crossed = phase < previous
                previous = phase
                if crossed:
                    target += 1
                if target == total:
                    break
                require(state[0] == 1, f"Stopped early on {name}")
                now = state[18] | state[19] << 8
                require(not last_elapsed or now == last_elapsed + 1, f"Frame skipped over {name}")
                last_elapsed = now
                if crossed and state[4] == target - 1:
                    require(state[5] in (target - 1, target), f"Unexpected ring count on {name}")
                    state[4] = target  # Local copy only. The game receives D-pad input.
                else:
                    require(state[4] == target, f"Unexpected gate on {name}")
                    require(state[5] == target, f"Missed a gate on {name}")
                    if count != target:
                        count = target
                        mark(("on board" if target & 1 else "safe") if rescue else "ring")
                if target == 0 and phase >= 228 and near is None:
                    near = shot()
                    if i == 0:
                        hero = near
                if bank is None and abs(signed(state[15])) > 9:
                    bank = shot()
                if state[2] < min_h:
                    min_h = state[2]
                    dive = shot()
                max_h = max(max_h, state[2])
                peak = max(peak, lcd.load)
                profile.observe(state, lcd.load)
                fast |= state[6] == 6
                brake |= state[6] == 2
                controls = steer(state, route)
                if rescue:
                    # Brake until close, then hold the winch or release
                    # button. Use the same D-pad steering as a speed trial.
                    motion = [k for k in controls.split() if k not in ("a", "b")]
                    motion.append("a" if target & 1 and phase >= 210 else "b")
                    controls = " ".join(motion)
                pad(1, controls)
            # The last award also changes the screen and route mask. Spend
            # the first frame of the result hold letting those writes finish.
            require(target == total, f"Could not reach the finish on {name}")
            pad(1)
            require(memory[0xC500] == 3, f"Could not finish {name}")
            require(memory[0xC504] == memory[0xC505] == total, f"Could not clear every ring on {name}")
            points = memory[0xC510] | memory[0xC511] << 8
            require(points > 0 and memory[0xC522] == (2 << i) - 1, f"Missing result on {name}")
            duration = memory[0xC512] | memory[0xC513] << 8
            pad(159 if i + 1 == len(spec["routes"]) else 99)
            end = shot()
            mark("clear")
            for j, pic in enumerate((near or end, bank or near or end, dive or near or end, end)):
                images.paste(pic, (160 * j, 144 * i))
            results.append(
                dict(
                    name=name,
                    start=start,
                    frames=frame - start,
                    flight_frames=duration,
                    points=points,
                    peak_objects_per_line=peak,
                    lowest=min_h,
                    highest=max_h,
                    boost=fast,
                    brake=brake,
                    profile=profile.report(),
                )
            )
            if rescue:
                results[-1]["pilots"] = memory[0xC505] // 2
            else:
                results[-1]["rings"] = memory[0xC505]
        if folder:
            ear.save(folder)
            waveform(b"".join(ear.clips), folder / "audio.wav")
            images.save(folder / "play.png")
            cover.save(folder / "title.png")
            hero.save(folder / "flight.png")
            end.save(folder / "finish.png")
            (folder / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
            report = dict(
                sha256=sha256(rom).hexdigest(),
                frames=frame,
                pixel_frames=lcd.checked,
                terrain_maps=len(lcd.floor),
                peak_objects_per_line=lcd.peak,
                routes=results,
                marks=marks,
            )
            (folder / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    finally:
        game.stop(False)
    return results
