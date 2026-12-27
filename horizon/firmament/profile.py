"""Per-route native timing distributions sampled at emulator frame boundaries.

These are the cartridge's telemetry registers, not host execution times or
cycle counts. Draw ends during the visible frame; presentation ends in VBlank.
The stock renderer exposes these registers without adding profiling ROM code.
"""

from collections import Counter


def distribution(values):
    """Nearest-rank percentiles and the full histogram, without rounding bins."""
    count = sum(values.values())
    if not count:
        return dict(samples=0, min=None, p50=None, p95=None, p99=None, max=None, histogram={})
    ordered = sorted(values)

    def percentile(percent):
        rank = (count * percent + 99) // 100
        total = 0
        for value in ordered:
            total += values[value]
            if total >= rank:
                return value

    return dict(samples=count, min=ordered[0], p50=percentile(50), p95=percentile(95),
                p99=percentile(99), max=ordered[-1],
                histogram={str(k): values[k] for k in ordered})


class FlightProfile:
    """Collect one telemetry sample per controller tick during active flight."""

    def __init__(self):
        self.draw = Counter()
        self.present = Counter()
        self.loop = Counter()
        self.objects = Counter()
        self.missed = 0
        self.last_late = None

    def observe(self, state, objects):
        self.draw[state[22]] += 1
        self.present[state[23]] += 1
        self.loop[state[24]] += 1
        self.objects[objects] += 1
        if self.last_late is not None:
            self.missed += (state[25] - self.last_late) & 255
        self.last_late = state[25]

    def report(self):
        return dict(format="turntable-flight-profile/1", source="native telemetry at emulator frame boundaries",
                    scope="controller-steered flight interval; excludes launch and result transitions",
                    draw_finish_ly=distribution(self.draw), present_finish_ly=distribution(self.present),
                    loop_frames=distribution(self.loop), objects_per_line=distribution(self.objects),
                    late_loops=self.missed)
