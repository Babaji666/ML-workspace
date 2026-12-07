"""Structural checks shared by bounded JSON readers."""

import re

_STRUCTURE = re.compile(r'"(?:[^"\\]|\\.)*"|[\[\]{}]', re.DOTALL)


def unique_fields(fields: list[tuple[str, object]]) -> dict:
    result = dict(fields)
    if len(fields) != len(result):
        raise ValueError("Duplicate JSON field")
    return result


def check_depth(text: str, limit: int = 8) -> None:
    depth = 0
    for token in _STRUCTURE.finditer(text):
        match = token.group()
        if match in ("[", "{"):
            depth += 1
            if depth > limit:
                raise ValueError("JSON exceeds the nesting limit")
        elif match in ("]", "}"):
            depth -= 1
