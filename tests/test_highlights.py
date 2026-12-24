from itertools import pairwise

import pytest

from turntable.movie import HIGHLIGHT, adventure_ranges, capture_ranges


def covers(spans, *frames):
    return all(any(a <= t <= b for a, b in spans) for t in frames)


def test_event_highlights():
    marks = [
        ("Plate", 1144),
        ("Lift", 1252),
        ("Incoming", 1814),
        ("Air strike", 3501),
        ("Strafe", 3535),
        ("Ending", 4915),
    ]
    result = {"events": [{"frame": frame, "label": label} for label, frame in marks]}
    spans = adventure_ranges(result, [], 4915)
    assert covers(spans, 121, *(frame for _, frame in marks))
    assert sum(b - a + 1 for a, b in spans) == HIGHLIGHT
    assert all(a[1] < b[0] for a, b in pairwise(spans))


def test_chapter_only_highlights():
    result = {
        "chapters": [
            {"frame": 869},
            {"frame": 1576, "lift_waits": 1},
            {"frame": 2541, "hits": 4},
            {"frame": 3320},
            {"frame": 4915, "airbattle": True},
        ]
    }
    actions = [
        {"buttons": key, "frames": frames}
        for key, frames in [
            ("", 1144),
            ("a", 4),
            ("", 631),
            ("a", 3),
            ("", 1669),
            ("b a", 4),
            ("", 1460),
        ]
    ]
    spans = adventure_ranges(result, actions, 4915)
    assert covers(spans, 121, 1144, 1786, 3501, 3736, 4915)
    assert sum(b - a + 1 for a, b in spans) == HIGHLIGHT


def test_manual_cuts_take_priority(tmp_path):
    args = tmp_path, {"areas": 5}, [], 4915, True, None
    cuts = [(1012, 1221), (3451, 3793)]
    assert capture_ranges(*args, cuts) == cuts
    assert capture_ranges(*args, None, True) == [(121, 4915)]
    with pytest.raises(ValueError):
        capture_ranges(*args, [(120, 145)])
    with pytest.raises(ValueError):
        capture_ranges(*args, [(121, 1017)])
