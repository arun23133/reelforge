"""FFmpeg render-pipeline helpers.

ReelForge does not bundle FFmpeg; it builds the exact command a creator
runs locally to burn ASS subtitles into a vertical video and mix a
voice-over track over background audio with ducking.
"""

from __future__ import annotations

import shlex


def _escape_filter_path(path: str) -> str:
    """Escape a path for FFmpeg's ass= filter argument.

    Filter arguments treat ``:`` ``'`` ``[`` ``]`` ``,`` ``;`` and
    backslashes specially; an unescaped Windows path (``C:\\subs.ass``)
    or a filename with a colon silently breaks the render.
    """
    out = path.replace("\\", "/")
    for ch in ":'[],;":
        out = out.replace(ch, "\\" + ch)
    return out


def build_render_command(
    video: str,
    voice: str,
    subtitles: str,
    output: str,
    background: str | None = None,
    width: int = 720,
    height: int = 1280,
) -> list[str]:
    """Build an ffmpeg argv list for a subtitled vertical reel."""
    for name, value in (("video", video), ("voice", voice),
                        ("subtitles", subtitles), ("output", output)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} path must be a non-empty string")
    if background is not None and (not isinstance(background, str)
                                   or not background.strip()):
        raise ValueError("background path must be a non-empty string")
    if not (isinstance(width, int) and isinstance(height, int)
            and 16 <= width <= 7680 and 16 <= height <= 7680
            and width % 2 == 0 and height % 2 == 0):
        raise ValueError("width/height must be even integers 16-7680 "
                         "(libx264 + yuv420p requirement)")
    filters = [
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},ass={_escape_filter_path(subtitles)}[v]"
    ]
    cmd = ["ffmpeg", "-y", "-i", video, "-i", voice]
    if background:
        cmd += ["-i", background]
        filters.append(
            "[2:a]volume=0.12[bg];"
            "[1:a][bg]amix=inputs=2:duration=first:dropout_transition=2[a]"
        )
        audio_map = "[a]"
    else:
        audio_map = "1:a"
    cmd += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[v]",
        "-map",
        audio_map,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        output,
    ]
    return cmd


def render_command_string(**kwargs) -> str:
    """Shell-quoted render command for display or scripts."""
    return shlex.join(build_render_command(**kwargs))
