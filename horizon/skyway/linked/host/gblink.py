"""Read-only discovery and a bounded three-reply Wind Atlas link check.

Only a selected GB-Link v3 adapter receives data. The pilot must be off during
setup and stay off until Ready. Nothing flashes a cartridge or firmware.
"""

import argparse
import json
import struct
import sys
import time

import serial
from serial.tools import list_ports

VID, PID = 0x1209, 0xB011
COMMAND, DATA, STATUS = 0, 1, 2
SYNC = b"GB"
MAX_PAYLOAD = 64
EXPECTED = bytes.fromhex("C0 20 00 6C 2F F0 C0 20 00 6C 2F F0 C3 20 00 6C 2C")


class ProtocolError(Exception):
    pass


def frame(channel, payload):
    if channel not in (COMMAND, DATA, STATUS) or not 1 <= len(payload) <= MAX_PAYLOAD:
        raise ValueError("invalid CDC frame")
    return SYNC + struct.pack("<BH", channel, len(payload)) + payload


def reply(sequence, buttons=0, capability=0x63):
    if (
        not 0 <= sequence <= 255
        or buttons not in (0, 16, 32, 48)
        or capability not in (0x63, 0x64)
    ):
        raise ValueError("bad deck input")
    return bytes(
        (capability, 0xA7, sequence, buttons, buttons ^ 255, 0x5D ^ sequence ^ buttons)
    )


# Passive mode already has the first idle byte staged.
NEUTRAL = b"".join(reply(n) for n in (1, 2, 3))[1:]


def queued(payload):
    checksum = sum(n << (8 * (i % 4)) for i, n in enumerate(payload)) & 0xFFFFFFFF
    return b"\x3a" + struct.pack("<II", checksum, len(payload))


def parse_pilot(raw):
    if len(raw) != 6 or raw[0] != 0xF0:
        raise ProtocolError("pilot lost the six-byte boundary")
    _, flags, code, signal, mission, check = raw
    if (
        check != (0xA3 ^ flags ^ code ^ signal ^ mission)
        or flags & 0xF0 != 0xC0
        or flags & 4
        or code not in (32, *range(64, 78))
        or signal >> 4 not in (0, 2, 3)
        or signal & 15 > 12
        or mission != 0x6C
    ):
        raise ProtocolError("invalid Sunspire telemetry")
    return dict(
        flags=flags,
        joined=bool(flags & 1),
        armed=bool(flags & 2),
        active=bool(flags & 8),
        score=signal & 15,
        cue=signal >> 4,
        gate=None if code == 32 else code - 64,
    )


class Frames:
    def __init__(self):
        self.pending = bytearray()

    def feed(self, chunk):
        self.pending.extend(chunk)
        result = []
        while len(self.pending) >= 5:
            magic, ch, n = struct.unpack_from("<2sBH", self.pending)
            if magic != SYNC or ch > STATUS or not 1 <= n <= MAX_PAYLOAD:
                raise ProtocolError("invalid USB header or length")
            if len(self.pending) < 5 + n:
                break
            result.append((ch, bytes(self.pending[5 : 5 + n])))
            del self.pending[: 5 + n]
        return result


class Session:
    def __init__(self, stream, timeout=2):
        self.stream = stream
        self.timeout = timeout
        self.decoder = Frames()
        self.messages = []
        self.started = False
        self.stopped = False
        self.trace = []

    def send(self, ch, data):
        raw = frame(ch, data)
        if self.stream.write(raw) != len(raw):
            raise ProtocolError("incomplete host write")
        self.trace.append(["out", ch, data.hex(" ")])

    def receive(self, deadline):
        while time.monotonic() < deadline:
            if self.messages:
                ch, data = self.messages.pop(0)
                self.trace.append(["in", ch, data.hex(" ")])
                return ch, data
            data = self.stream.read(min(256, max(1, self.stream.in_waiting)))
            self.messages.extend(self.decoder.feed(data))
        raise ProtocolError("adapter did not reply in time")

    def expect(self, ch, options):
        actual = self.receive(time.monotonic() + self.timeout)
        if actual[0] != ch or actual[1] not in options:
            raise ProtocolError(
                f"unexpected reply on channel {actual[0]} ({actual[1].hex(' ')})"
            )
        return actual[1]

    def prepare(self, initial=NEUTRAL, capability=0x63):
        if capability not in (0x63, 0x64) or not 1 <= len(initial) <= MAX_PAYLOAD:
            raise ProtocolError("invalid initial queue")
        if self.stream.in_waiting:
            raise ProtocolError("adapter is already sending data")
        self.send(COMMAND, b"\x0f")
        self.expect(DATA, [b"\x0f\x03\0\0\0", b"\x0f\x03\0\0\x01"])
        self.started = True
        self.send(COMMAND, b"\x00\x02")
        self.expect(STATUS, [b"\x08\xff"])
        self.expect(STATUS, [b"\x0a\xff"])
        self.send(COMMAND, bytes((0x36, capability)))
        self.send(COMMAND, b"\x34")
        self.send(DATA, initial)
        self.send(COMMAND, b"\x3a")
        self.expect(DATA, [queued(initial)])
        if self.messages or self.decoder.pending or self.stream.in_waiting:
            raise ProtocolError("unexpected pilot data before startup")

    def handshake(self, seconds):
        deadline = time.monotonic() + seconds
        wire = bytearray()
        while len(wire) < len(NEUTRAL):
            ch, chunk = self.receive(deadline)
            if ch != DATA:
                raise ProtocolError("non-data message during handshake")
            wire.extend(chunk)
            if not EXPECTED.startswith(wire):
                raise ProtocolError("unexpected pilot bytes or an early clock")
        raw = b"\xf0" + bytes(wire)
        received = [parse_pilot(raw[i : i + 6]) for i in (0, 6, 12)]
        if not received[-1]["armed"] or not received[-1]["joined"]:
            raise ProtocolError("pilot did not arm")
        return dict(received=wire.hex(" "), packets=received)

    def cancel(self):
        if not self.started:
            return
        self.send(COMMAND, b"\x01")
        deadline = time.monotonic() + self.timeout
        while True:
            ch, data = self.receive(deadline)
            if ch == STATUS and data == b"\x0c\xff":
                break
        self.stopped = True


def exchange(stream, task, timeout=2):
    """Every mode uses the same version check and bounded cancellation."""
    session = Session(stream, timeout)
    result = dict(ok=False, shutdown="not started", trace=session.trace)
    try:
        result.update(task(session))
        result["ok"] = True
    except (OSError, serial.SerialException, ProtocolError, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or "interrupted"
    finally:
        if session.started:
            try:
                session.cancel()
                result["shutdown"] = "confirmed"
            except (
                OSError,
                serial.SerialException,
                ProtocolError,
                KeyboardInterrupt,
            ) as exc:
                result["shutdown"] = "unconfirmed"
                result["shutdown_error"] = str(exc) or "interrupted"
                result["ok"] = False
    return result


def test(stream, seconds, on_ready, timeout=2):
    def handshake(session):
        session.prepare()
        on_ready()
        return session.handshake(seconds)

    return exchange(stream, handshake, timeout)


def adapters():
    return [p.device for p in list_ports.comports() if (p.vid, p.pid) == (VID, PID)]


def verify(port, pilot_off):
    if not pilot_off:
        raise ProtocolError(
            "Keep the pilot off through setup. Supply --pilot-off to confirm."
        )
    if not port or port not in adapters():
        raise ProtocolError("Select one attached GB-Link adapter (USB 1209:B011).")
    return port


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="exact device returned by discovery")
    parser.add_argument(
        "--pilot-off",
        action="store_true",
        help="confirm the pilot is off and the adapter is free for testing",
    )
    parser.add_argument(
        "--seconds", type=int, choices=range(5, 91), metavar="5..90", default=30
    )
    args = parser.parse_args()
    if not args.port:
        print(
            json.dumps(
                dict(
                    compatible=adapters(),
                    requires="GB-Link v3.0.0 / 1209:B011",
                    opened=False,
                )
            )
        )
        return 0
    try:
        port = verify(args.port, args.pilot_off)
        with serial.Serial(
            port, 115200, timeout=0.025, write_timeout=0.5, exclusive=True
        ) as stream:
            result = test(
                stream,
                args.seconds,
                lambda: print(
                    "Ready. Power on the Sunspire pilot now. Leave it on the title.",
                    file=sys.stderr,
                    flush=True,
                ),
            )
    except (OSError, serial.SerialException, ProtocolError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
