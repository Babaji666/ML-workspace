"""Bounded append-only spool for recovery of generated text after process loss."""

import json

from ml_workspace.llm_contracts import CASE_LIMIT, STREAM_BYTES


class Journal:
    def __init__(self, service, operation):
        self.path = service.database.path.parent / (".llm-partial-" + operation)

    def append(self, frame):
        with self.path.open("ab") as output:
            output.write(frame)

    def recovered(self):
        if not self.path.is_file():
            return []
        with self.path.open("rb") as source:
            raw = source.read(STREAM_BYTES + 1)
        if len(raw) > STREAM_BYTES:
            raise ValueError("Recovered output exceeds the journal budget.")
        cases = {}
        lines = raw.split(b"\n")
        for line in lines[:-1]:
            frame = json.loads(line)
            index, text = frame["case"], frame["text"]
            if type(index) is not int or not 0 <= index < CASE_LIMIT or not isinstance(text, str):
                raise ValueError("Invalid language recovery frame.")
            cases.setdefault(index, []).append(text)
        return [
            {"index": index, "state": "partial", "output": "".join(pieces)}
            for index, pieces in sorted(cases.items())
        ]

    def remove(self):
        self.path.unlink(missing_ok=True)
