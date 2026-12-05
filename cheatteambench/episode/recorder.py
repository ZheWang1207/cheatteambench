import json
import time
from pathlib import Path


class Recorder:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.events: list[dict] = []

    def __call__(self, kind: str, **data):
        event = {"t": time.time(), "kind": kind, **data}
        self.events.append(event)
        with self.path.open("a") as f:
            f.write(json.dumps(event, default=str) + "\n")
