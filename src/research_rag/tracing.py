"""Tracing: a diary entry for every question, appended to data/traces/traces.jsonl."""

import json
import time
import uuid
from datetime import datetime

from research_rag.paths import DATA_DIR

TRACES_FILE = DATA_DIR / "traces" / "traces.jsonl"


class Trace:
    """Collects what happened in each step of one request, then saves it."""

    def __init__(self, question: str):
        self.trace_id = uuid.uuid4().hex[:8]  # a short random ID, e.g. "a3f9c2e1"
        self.started_at = datetime.now().isoformat(timespec="seconds")
        self.question = question
        self.steps = []
        self._start = time.perf_counter()
        self._last = self._start

    def step(self, name: str, **details) -> None:
        """Record one step: its name, how long it took since the last step, and any details."""
        now = time.perf_counter()
        record = {"step": name, "ms": int((now - self._last) * 1000)}
        record.update(details)
        self.steps.append(record)
        self._last = now

    def save(self) -> None:
        """Append this trace to the traces file (one JSON object per line)."""
        TRACES_FILE.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "trace_id": self.trace_id,
            "started_at": self.started_at,
            "question": self.question,
            "total_ms": int((time.perf_counter() - self._start) * 1000),
            "steps": self.steps,
        }
        with open(TRACES_FILE, "a") as file:  # "a" = append, never overwrite
            file.write(json.dumps(entry) + "\n")
