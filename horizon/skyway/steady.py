"""Pick complete CGB backgrounds using two neighboring frames at a time."""

import hashlib

import numpy as np
from inspect_pages import GRAPHICS, indices

PIXELS = 160 * 144
RECORD = PIXELS + 2 * GRAPHICS


def sequence(error, wrong, transitions):
    """Minimize color error plus changes in still pixels. Ties favor classic pages."""
    n = len(error)
    valid = (error[:, 1] <= error[:, 0]) & (wrong[:, 1] <= wrong[:, 0])
    back = np.zeros((n, 2), dtype=np.uint8)
    cost = error[0].copy()
    if not valid[0]:
        cost[1] = 10**14
    for i in range(1, n):
        choices = cost[:, None] + transitions[i - 1]
        back[i] = choices.argmin(axis=0)
        cost = choices.min(axis=0) + error[i]
        if not valid[i]:
            cost[1] = 10**14
    which = np.zeros(n, dtype=np.uint8)
    which[-1] = cost.argmin()
    for i in range(n - 1, 0, -1):
        which[i - 1] = back[i, which[i]]
    return which


def select_pages(raw, count):
    """Read target pixels and two alternative encodings per frame from steady.cpp."""
    if count < 1 or len(raw) != 64 + count * RECORD:
        raise ValueError("Unexpected comparison stream length")
    colors = (np.frombuffer(raw[:64], "<u2")[:, None] >> [0, 5, 10]) & 31
    delta = colors[:, None, :] - colors[None, :, :]
    table = ((delta * delta) @ [2, 3, 1]).astype("int32")
    frames = np.frombuffer(raw, "u1", offset=64).reshape(count, RECORD)
    offered = frames[:, PIXELS:].reshape(count, 2, GRAPHICS)
    error = np.empty((count, 2), dtype="i8")
    wrong = np.empty_like(error)
    edge_error = np.empty_like(error)
    transitions = np.zeros((count - 1, 2, 2), dtype="i8")
    flashes = np.zeros_like(transitions)
    last_target = last_pixels = None
    for i, f in enumerate(frames):
        target = f[:PIXELS].reshape(144, 160)
        if target.max() > 31:
            raise ValueError("Color outside the Skyway palette")
        flags = offered[i, :, 3392:].reshape(2, 18, 32)[:, :, :20]
        if np.any((flags & 8) != (i & 1) * 8):
            raise ValueError(f"Incorrect VRAM bank in view {i}")
        decoded = [indices(p) for p in offered[i]]
        land = (target >= 12) & (target < 24)
        sea = (target >= 8) & (target < 12)
        edge = np.zeros_like(land)
        for a, b in [(np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1, :], np.s_[1:, :])]:
            boundary = (land[a] & sea[b]) | (land[b] & sea[a])
            edge[a] |= boundary
            edge[b] |= boundary
        if i:
            still = table[last_target, target] == 0
        for j, pixels in enumerate(decoded):
            diff = table[target, pixels]
            error[i, j] = diff.sum()
            wrong[i, j] = np.count_nonzero(diff)
            edge_error[i, j] = diff[edge].sum()
            if i:
                for k, before in enumerate(last_pixels):
                    move = table[before, pixels]
                    changes = np.count_nonzero(still & (move != 0))
                    severe = np.count_nonzero(still & (move >= 100))
                    transitions[i - 1, k, j] = 32 * changes + 64 * severe
                    flashes[i - 1, k, j] = changes
        last_target, last_pixels = target, decoded
    choice = sequence(error, wrong, transitions)
    rows = np.arange(count)
    selected = offered[rows, choice]
    pages = np.zeros((count, 4096), dtype="u1")
    pages[:, :GRAPHICS] = selected

    def report(picks):
        return {
            "color_error": int(error[rows, picks].sum()),
            "wrong_pixels": int(wrong[rows, picks].sum()),
            "shore_error": int(edge_error[rows, picks].sum()),
            "still_changes": int(flashes[rows[:-1], picks[:-1], picks[1:]].sum()),
        }

    return pages, {
        "format": "Skyway steady 1",
        "views": count,
        "replaced": int(choice.sum()),
        "classic": report(np.zeros_like(choice)),
        "steady": report(choice),
        "graphics_sha256": hashlib.sha256(selected.tobytes()).hexdigest(),
    }
