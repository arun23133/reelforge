"""Script model and parsing for ReelForge.

A ReelForge script is a small JSON document describing a short vertical
video: title, language, characters and an ordered list of spoken lines.
Each line may carry explicit ``start``/``end`` timings (seconds); when it
does not, timings are estimated from the text (see subtitles.py).

Parsing is strict about *types* (a ``null`` title or a string timing is a
clear ``ValueError`` naming the field, never a silent ``"None"`` or a
downstream ``TypeError``), while :meth:`Script.validate` reports
*content* problems (empty text, negative/overlapping timings, ...) as a
list a creator can fix in one pass.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_LINES = 5000            # a reel script, not a novel — guards the API
MAX_LINE_CHARS = 10_000
MAX_SCRIPT_BYTES = 5 * 1024 * 1024
MAX_PAUSE_SECONDS = 60.0


@dataclass
class Line:
    """One spoken line in a reel script."""

    speaker: str
    text: str
    scene: str = ""
    emotion: str = ""
    start: float | None = None
    end: float | None = None
    pause_after: float = 0.6

    @property
    def word_count(self) -> int:
        return len(self.text.split())


@dataclass
class Script:
    """A complete reel script."""

    title: str
    language: str = "hi"
    characters: dict[str, dict[str, Any]] = field(default_factory=dict)
    lines: list[Line] = field(default_factory=list)

    @property
    def speakers(self) -> list[str]:
        seen: list[str] = []
        for line in self.lines:
            if line.speaker not in seen:
                seen.append(line.speaker)
        return seen

    @property
    def scenes(self) -> list[str]:
        seen: list[str] = []
        for line in self.lines:
            if line.scene and line.scene not in seen:
                seen.append(line.scene)
        return seen

    def validate(self) -> list[str]:
        """Return human-readable problems (empty list = valid)."""
        problems: list[str] = []
        if not isinstance(self.title, str) or not self.title.strip():
            problems.append("title is empty")
        if not self.lines:
            problems.append("script has no lines")
        if len(self.lines) > MAX_LINES:
            problems.append(f"script has {len(self.lines)} lines; "
                            f"maximum is {MAX_LINES}")
        prev_end: float | None = None
        for i, line in enumerate(self.lines, 1):
            if not line.speaker.strip():
                problems.append(f"line {i}: speaker is empty")
            if not line.text.strip():
                problems.append(f"line {i}: text is empty")
            if len(line.text) > MAX_LINE_CHARS:
                problems.append(f"line {i}: text is longer than "
                                f"{MAX_LINE_CHARS} characters")
            if (line.start is None) != (line.end is None):
                problems.append(f"line {i}: start and end must be "
                                "given together (or neither)")
            for name, value in (("start", line.start), ("end", line.end)):
                if value is not None and (not _is_number(value)
                                          or value < 0):
                    problems.append(f"line {i}: {name} must be a "
                                    "non-negative number of seconds")
            if (line.start is not None and line.end is not None
                    and _is_number(line.start) and _is_number(line.end)):
                if line.end <= line.start:
                    problems.append(f"line {i}: end must be after start")
                if prev_end is not None and line.start < prev_end:
                    problems.append(f"line {i}: timing overlaps the "
                                    "previous line")
                prev_end = max(prev_end or 0.0, float(line.end))
            if not _is_number(line.pause_after) or line.pause_after < 0:
                problems.append(f"line {i}: pause_after cannot be negative")
            elif line.pause_after > MAX_PAUSE_SECONDS:
                problems.append(f"line {i}: pause_after is over "
                                f"{MAX_PAUSE_SECONDS:.0f}s — likely a typo")
        return problems

    def warnings(self) -> list[str]:
        """Non-blocking issues worth telling the creator about."""
        notes: list[str] = []
        if self.characters:
            unknown = [s for s in self.speakers if s not in self.characters]
            if unknown:
                notes.append("speakers not in characters: "
                             + ", ".join(unknown))
        if self.lines and not any(line.scene for line in self.lines):
            notes.append("no scenes set — shot list will be one scene")
        return notes


def _is_number(value: Any) -> bool:
    return (isinstance(value, (int, float))
            and not isinstance(value, bool) and math.isfinite(value))


def _str_field(raw: dict, name: str, where: str, default: str = "") -> str:
    value = raw.get(name, default)
    if not isinstance(value, str):
        raise ValueError(f"{where}: {name} must be a string")
    return value


def _num_field(raw: dict, name: str, where: str,
               default: float | None) -> float | None:
    value = raw.get(name, default)
    if value is None:
        return None
    if not _is_number(value):
        raise ValueError(f"{where}: {name} must be a number, "
                         f"got {value!r}")
    return float(value)


def parse_script(data: dict[str, Any]) -> Script:
    """Build a Script from a decoded JSON dict (strict about types)."""
    if not isinstance(data, dict):
        raise ValueError("script JSON must be an object")
    characters = data.get("characters", {})
    if not isinstance(characters, dict) or not all(
            isinstance(k, str) and isinstance(v, dict)
            for k, v in characters.items()):
        raise ValueError("characters must be an object of objects, "
                         'e.g. {"Maa": {"role": "mother on phone"}}')
    raw_lines = data.get("lines", [])
    if not isinstance(raw_lines, list):
        raise ValueError("lines must be a list of line objects")
    if len(raw_lines) > MAX_LINES:
        raise ValueError(f"script has {len(raw_lines)} lines; "
                         f"maximum is {MAX_LINES}")
    lines = []
    for i, raw in enumerate(raw_lines, 1):
        if not isinstance(raw, dict):
            raise ValueError(f"line {i} must be an object")
        where = f"line {i}"
        pause = _num_field(raw, "pause_after", where, 0.6)
        lines.append(Line(
            speaker=_str_field(raw, "speaker", where),
            text=_str_field(raw, "text", where),
            scene=_str_field(raw, "scene", where),
            emotion=_str_field(raw, "emotion", where),
            start=_num_field(raw, "start", where, None),
            end=_num_field(raw, "end", where, None),
            pause_after=0.6 if pause is None else pause,
        ))
    return Script(
        title=_str_field(data, "title", "script"),
        language=_str_field(data, "language", "script", "hi") or "hi",
        characters=dict(characters),
        lines=lines,
    )


def load_script(path: str | Path) -> Script:
    """Load and parse a script JSON file with creator-friendly errors."""
    p = Path(path)
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        raise FileNotFoundError(f"script file not found: {p}") from None
    except OSError as exc:
        raise OSError(f"cannot read script file {p}: {exc.strerror or exc}") \
            from None
    if len(raw) > MAX_SCRIPT_BYTES:
        raise ValueError(f"script file {p} is over "
                         f"{MAX_SCRIPT_BYTES // (1024 * 1024)} MiB")
    try:
        # utf-8-sig: tolerate the BOM Windows editors like to add.
        data = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise ValueError(f"script file {p} is not valid UTF-8 text") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"script file {p} is not valid JSON: "
                         f"{exc.msg} (line {exc.lineno}, column {exc.colno})") \
            from None
    return parse_script(data)
