"""Subtitle timing and SRT/ASS/WebVTT generation.

Hindi and other Indic narration is usually slower and more dramatic than
English voice-over, so speaking-rate profiles are tuned per language for
storytelling rather than news reading. Every character gets a stable
colour in ASS output so viewers can follow multi-voice stories
(narrator / whisper / antagonist) at a glance.
"""

from __future__ import annotations

import math
import re

from .script import Line, Script

# ASS colours are &HAABBGGRR. Palette chosen for dark horror/story reels:
# readable on phone screens, distinct per character.
CHARACTER_COLOURS = [
    "&H00FFFFFF",  # white — narrator
    "&H00F5D90A",  # pale gold
    "&H00A8E6CF",  # mint
    "&H00F5A8C8",  # pink
    "&H00A8C8F5",  # light blue
    "&H00C8A8F5",  # lavender
]

DEFAULT_WORDS_PER_SECOND = 2.2
# Storytelling pace per language (words/second). Heuristic defaults a
# creator can override with an explicit words_per_second; unknown
# languages fall back to the Hindi-tuned default.
LANGUAGE_WORDS_PER_SECOND = {
    "hi": 2.2, "mr": 2.3, "bn": 2.3, "ta": 2.0, "te": 2.1,
    "kn": 2.1, "ml": 2.0, "pa": 2.3, "gu": 2.3, "en": 2.6,
}
MIN_LINE_SECONDS = 1.2


def words_per_second_for(language: str) -> float:
    return LANGUAGE_WORDS_PER_SECOND.get(
        (language or "").strip().lower(), DEFAULT_WORDS_PER_SECOND)


def estimate_timings(
    script: Script,
    words_per_second: float | None = None,
    start_at: float = 0.0,
) -> list[Line]:
    """Fill in start/end for lines that lack explicit timings.

    ``words_per_second=None`` uses the profile for ``script.language``.
    Lines that already carry both start and end are left untouched and
    the clock continues after them. Returns the same line objects.
    """
    wps = (words_per_second_for(script.language)
           if words_per_second is None else words_per_second)
    if not isinstance(wps, (int, float)) or isinstance(wps, bool) \
            or not math.isfinite(wps) or not (0 < wps <= 10):
        raise ValueError("words_per_second must be between 0 and 10")
    if not math.isfinite(start_at) or start_at < 0:
        raise ValueError("start_at must be a non-negative number")
    clock = float(start_at)
    for line in script.lines:
        if line.start is not None and line.end is not None:
            clock = max(clock, line.end + line.pause_after)
            continue
        duration = max(MIN_LINE_SECONDS, line.word_count / wps)
        line.start = round(clock, 3)
        line.end = round(clock + duration, 3)
        clock = line.end + line.pause_after
    return script.lines


def total_duration(script: Script) -> float:
    """Total runtime in seconds after timing estimation."""
    if not script.lines:
        return 0.0
    estimate_timings(script)
    return float(script.lines[-1].end or 0.0)


def _srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _vtt_time(seconds: float) -> str:
    return _srt_time(seconds).replace(",", ".")


def _ass_time(seconds: float) -> str:
    cs = int(round(max(0.0, seconds) * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6_000)
    s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def _clean_speaker(speaker: str) -> str:
    return re.sub(r"\s+", " ", speaker.replace(":", " ")).strip() or "Speaker"


def _clean_cue_text(text: str) -> str:
    """Make line text safe inside one SRT/WebVTT cue.

    A blank line ends a cue, so embedded blank lines (or a forged
    ``-->`` timing block after one) would inject extra cues; collapse
    them to a single line break and drop control characters.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch == "\n" or ch == "\t"
                   or ord(ch) >= 0x20)
    text = re.sub(r"\n[ \t]*\n+", "\n", text)
    return text.strip()


def _vtt_escape(text: str) -> str:
    """Escape WebVTT cue payload markup (``<v>``, ``<b>``, ``-->``...)."""
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def to_srt(script: Script) -> str:
    """Render the script as an SRT subtitle file."""
    estimate_timings(script)
    blocks = []
    for i, line in enumerate(script.lines, 1):
        blocks.append(
            f"{i}\n{_srt_time(line.start or 0)} --> {_srt_time(line.end or 0)}\n"
            f"{_clean_speaker(line.speaker)}: {_clean_cue_text(line.text)}\n"
        )
    return "\n".join(blocks)


def to_vtt(script: Script) -> str:
    """Render the script as a WebVTT file (web players, YouTube upload)."""
    estimate_timings(script)
    blocks = ["WEBVTT\n"]
    for line in script.lines:
        blocks.append(
            f"{_vtt_time(line.start or 0)} --> {_vtt_time(line.end or 0)}\n"
            f"<v {_vtt_escape(_clean_speaker(line.speaker))}>"
            f"{_vtt_escape(_clean_cue_text(line.text))}\n"
        )
    return "\n".join(blocks)


def _style_names(speakers: list[str]) -> dict[str, str]:
    """Unique ASS style name per speaker.

    Distinct speakers can sanitise to the same name (``A B`` vs ``A_B``,
    or Devanagari names whose combining marks are dropped); later
    collisions get a numeric suffix so colours never silently merge.
    """
    names: dict[str, str] = {}
    used: set[str] = set()
    for speaker in speakers:
        base = "".join(ch if ch.isalnum() else "_" for ch in speaker) \
            .strip("_") or "Speaker"
        name, n = base, 2
        while name in used:
            name = f"{base}_{n}"
            n += 1
        used.add(name)
        names[speaker] = name
    return names


def _ass_escape(text: str) -> str:
    """Escape ASS override tags so script text renders literally."""
    text = "".join(ch for ch in text
                   if ch in "\r\n\t" or ord(ch) >= 0x20)
    return (text.replace("\\", "\\\\")
                .replace("{", "\\{").replace("}", "\\}")
                .replace("\r\n", "\\N").replace("\r", "\\N")
                .replace("\n", "\\N").replace("\t", " "))


def to_ass(script: Script, width: int = 720, height: int = 1280) -> str:
    """Render the script as an ASS file with per-character colours."""
    if not (isinstance(width, int) and isinstance(height, int)
            and width > 0 and height > 0):
        raise ValueError("width and height must be positive integers")
    estimate_timings(script)
    speakers = script.speakers
    style_names = _style_names(speakers)
    styles = []
    for i, speaker in enumerate(speakers):
        colour = CHARACTER_COLOURS[i % len(CHARACTER_COLOURS)]
        styles.append(
            f"Style: {style_names[speaker]},Arial,44,{colour},&H000000FF,"
            "&H80000000,&H00000000,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,90,1"
        )
    events = []
    for line in script.lines:
        events.append(
            f"Dialogue: 0,{_ass_time(line.start or 0)},{_ass_time(line.end or 0)},"
            f"{style_names[line.speaker]},,0,0,0,,{_ass_escape(line.text.strip())}"
        )
    title = re.sub(r"\s+", " ", script.title).strip()
    header = (
        "[Script Info]\n"
        f"Title: {title}\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\n"
        f"PlayResY: {height}\n"
        "WrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        + "\n".join(styles)
        + "\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
    )
    return header + "\n".join(events) + "\n"
