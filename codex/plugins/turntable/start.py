"""Local plugin entrypoint. Store games outside the removable plugin cache."""

from pathlib import Path

from turntable.server import serve

if __name__ == "__main__":
    serve(Path.home() / "Turntable Games", gbdk=None)
