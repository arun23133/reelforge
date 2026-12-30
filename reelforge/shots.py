"""Shot-list generation from a script.

Groups consecutive lines by scene and emits a production shot list a
creator (or an AI video tool) can follow scene by scene.
"""

from __future__ import annotations

from .script import Script
from .subtitles import estimate_timings

SHOT_SUGGESTIONS = {
    "whisper": "extreme close-up, slow push-in, low light",
    "scared": "close-up, handheld shake, eyes wide",
    "angry": "medium shot, low angle, hard light",
    "urgent": "medium close-up, quick push-in",
    "sad": "close-up, soft light, slow zoom out",
    "": "medium shot, slow push-in",
}


def build_shot_list(script: Script) -> list[dict]:
    """Return one shot dict per scene (consecutive same-scene lines)."""
    estimate_timings(script)
    shots: list[dict] = []
    for line in script.lines:
        scene = line.scene or "Scene"
        if shots and shots[-1]["scene"] == scene:
            shot = shots[-1]
            shot["end"] = line.end
            shot["lines"].append(f"{line.speaker}: {line.text}")
            if line.speaker not in shot["speakers"]:
                shot["speakers"].append(line.speaker)
        else:
            shots.append(
                {
                    "scene": scene,
                    "start": line.start,
                    "end": line.end,
                    "speakers": [line.speaker],
                    "camera": SHOT_SUGGESTIONS.get(
                        str(line.emotion or "").strip().lower(),
                        SHOT_SUGGESTIONS[""]
                    ),
                    "lines": [f"{line.speaker}: {line.text}"],
                }
            )
    for i, shot in enumerate(shots, 1):
        shot["shot"] = i
        shot["duration"] = round((shot["end"] or 0) - (shot["start"] or 0), 2)
    return shots


def _md_cell(text: object) -> str:
    """Escape a value for a Markdown table cell / heading."""
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def shot_list_markdown(script: Script) -> str:
    """Render the shot list as Markdown."""
    shots = build_shot_list(script)
    rows = [
        f"# Shot list — {_md_cell(script.title)}",
        "",
        "| Shot | Scene | Time | Duration | Speakers | Camera |",
        "|---|---|---|---|---|---|",
    ]
    for shot in shots:
        rows.append(
            f"| {shot['shot']} | {_md_cell(shot['scene'])} | "
            f"{shot['start']:.1f}s–{shot['end']:.1f}s | {shot['duration']}s | "
            f"{_md_cell(', '.join(shot['speakers']))} | {shot['camera']} |"
        )
    rows.append("")
    rows.append("## Lines per shot")
    for shot in shots:
        rows.append(f"\n### Shot {shot['shot']} — {_md_cell(shot['scene'])}")
        rows.extend(f"- {text}" for text in shot["lines"])
    return "\n".join(rows) + "\n"
