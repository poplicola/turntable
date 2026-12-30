"""Use one selected GB-Link v3 as a Sunspire navigator. No device opens by default."""

import argparse
import json
import os
import select
import sys
import time
from pathlib import Path

import serial
from gblink import DATA, ProtocolError, adapters, exchange, parse_pilot, reply, verify

HERE = Path(__file__).resolve().parent
CALLS = [g["call"] for g in json.loads((HERE / "gates.json").read_text())]
DEPTH = 4
CAPABILITY = 0x64


class Navigator:
    """Put one whole reply back for every complete received packet.

    A passive adapter starts with the capability byte already in the shifter.
    Only the first packet is short. Never scan ahead for a guessed boundary.
    """

    def __init__(self, auto=False, depth=DEPTH):
        if not 2 <= depth <= 10:
            raise ValueError("buffer depth")
        self.initial = b"".join(reply(i + 1, 0, CAPABILITY) for i in range(depth))[1:]
        self.depth = depth
        self.auto = auto
        self.buffer = bytearray(b"\xf0")
        self.count = self.score = self.age = 0
        self.gate = -1
        self.landing = self.active = 0
        self.done = False
        self.sent = set()
        self.marked = set()
        self.cues = set()
        self.events = []

    def note(self, text):
        self.events.append([self.count, text])

    def update(self, packet, button):
        p = parse_pilot(packet)
        self.count += 1
        if self.count <= 2:
            if packet != bytes.fromhex("f0 c0 20 00 6c 2f"):
                raise ProtocolError("unexpected title reply")
        elif self.gate == 12 and not p["active"]:
            # At landing the pilot starts the link again. Require the two
            # neutral setup exchanges and the rejoined result screen.
            self.landing += 1
            expected = (0xC0, None) if self.landing < 3 else (0xC3, 12)
            if (
                (p["flags"], p["gate"]) != expected
                or p["score"] != self.score
                or p["cue"]
            ):
                raise ProtocolError("invalid result screen")
            if self.active != 1079:
                raise ProtocolError("missing flight samples")
            if self.landing == 3:
                self.done = True
                self.note(
                    f"Flight complete. {self.score}/12. {len(self.marked)} marks confirmed."
                )
                return None
            return reply((self.count + self.depth) & 255, 0, CAPABILITY)
        elif not (p["joined"] and p["armed"]) or p["gate"] is None:
            raise ProtocolError("navigator lost the pilot")
        elif self.count == 3:
            if p["gate"] != 13 or p["active"]:
                raise ProtocolError("expected the Sunspire title")
            self.note("Linked. Pilot presses A to fly.")
        pressed = False if self.auto else button()
        g = p["gate"]
        send = False
        if p["active"]:
            self.active += 1
            if self.landing or self.active > 1079:
                raise ProtocolError("unexpected flight length")
            if not self.gate <= g <= self.gate + 1 or g > 12:
                raise ProtocolError("pilot skipped a crossing")
            if not self.score <= p["score"] <= self.score + 1 or p["score"] > g:
                raise ProtocolError("invalid score progression")
            self.score = p["score"]
            if g != self.gate:
                self.gate = g
                self.age = 0
                if g == 12:
                    self.note("Final crossing. Waiting for the result screen.")
                    return reply((self.count + self.depth) & 255, 0, CAPABILITY)
                name = CALLS[g]
                upcoming = CALLS[g + 1] if g < 11 else "HOME"
                self.note(f"{g + 1:02}  {name}      Next  {upcoming}")
            if p["cue"] == 2:
                if g not in self.cues:
                    self.cues.add(g)
                    self.note("TAP")
                self.age += 1
                if g not in self.sent and (self.age >= 5 if self.auto else pressed):
                    self.sent.add(g)
                    send = True
            elif p["cue"] == 3 and g not in self.marked:
                if g not in self.sent:
                    raise ProtocolError("pilot marked without an input from this host")
                self.marked.add(g)
                self.note("MARK SET")
        elif self.gate >= 0:
            raise ProtocolError("pilot left flight before the final crossing")
        elif self.count > 2 and (g != 13 or p["score"]):
            raise ProtocolError("leave the pilot at the Sunspire title until linked")
        return reply((self.count + self.depth) & 255, 16 if send else 0, CAPABILITY)

    def feed(self, data, button=lambda: False):
        self.buffer.extend(data)
        while not self.done and len(self.buffer) >= 6:
            out = self.update(bytes(self.buffer[:6]), button)
            del self.buffer[:6]
            if out is not None:
                yield out

    def result(self):
        return dict(
            complete=self.done,
            packets=self.count,
            active=self.active,
            score=self.score,
            cues=len(self.cues),
            taps=len(self.sent),
            confirmed=len(self.marked),
            all_confirmed=self.done and self.marked == set(range(12)),
            events=self.events,
        )


def monitor(
    stream, on_ready, seconds, button, auto=False, show=lambda msg: None, timeout=2
):
    guide = Navigator(auto)

    def play(session):
        session.prepare(guide.initial, CAPABILITY)
        on_ready()
        deadline = time.monotonic() + seconds
        printed = 0
        while not guide.done:
            ch, data = session.receive(deadline)
            if ch != DATA:
                raise ProtocolError("unexpected status in flight")
            for response in guide.feed(data, button):
                session.send(DATA, response)
            for _, line in guide.events[printed:]:
                show(line)
            printed = len(guide.events)
        return guide.result()

    result = exchange(stream, play, timeout)
    if not result["ok"]:
        result.update(guide.result())
    if auto and not result["all_confirmed"]:
        result["ok"] = False
        result.setdefault("error", "missing navigator acknowledgments")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="exact device returned by discovery")
    parser.add_argument(
        "--pilot-off",
        action="store_true",
        help="confirm the pilot is off and the adapter is free",
    )
    parser.add_argument(
        "--auto-mark",
        action="store_true",
        help="send one automatic A press on each TAP for a bench run",
    )
    parser.add_argument(
        "--seconds", type=int, choices=range(55, 181), default=100, metavar="55..180"
    )
    args = parser.parse_args()
    if not args.port:
        print(json.dumps(dict(compatible=adapters(), opened=False)))
        return 0

    def show(message):
        print(message, file=sys.stderr, flush=True)

    def ready():
        show("Ready. Power on the pilot. Wait until Linked before flying.")
        show(
            "Automatic test taps enabled."
            if args.auto_mark
            else "Press Return once at each TAP."
        )

    def key():
        if not select.select([sys.stdin], [], [], 0)[0]:
            return False
        line = os.read(sys.stdin.fileno(), 512)
        if not line:
            raise ProtocolError("terminal input closed")
        return line == b"\n"

    try:
        port = verify(args.port, args.pilot_off)
        if not args.auto_mark and not sys.stdin.isatty():
            raise ProtocolError("manual marks need an interactive terminal")
        with serial.Serial(
            port, 115200, timeout=0.004, write_timeout=0.25, exclusive=True
        ) as stream:
            result = monitor(stream, ready, args.seconds, key, args.auto_mark, show)
    except (OSError, serial.SerialException, ProtocolError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        return 2
    result.pop("trace", None)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
