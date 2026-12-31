"""ReelForge command-line interface.

Examples:
    reelforge parse examples/maa-ki-awaaz.json
    reelforge subtitles examples/maa-ki-awaaz.json --format ass -o out.ass
    reelforge shots examples/maa-ki-awaaz.json
    reelforge template horror
    reelforge render --video scenes.mp4 --voice voice.mp3 --subtitles out.ass
    reelforge score examples/maa-ki-awaaz.json
    reelforge captions examples/maa-ki-awaaz.json --genre horror
    reelforge tts examples/maa-ki-awaaz.json -o voice.wav   # silent stub timing track
    reelforge serve --port 8000
    reelforge provenance create examples/maa-ki-awaaz.json --creator "Arun Patil" -o manifest.json
    reelforge provenance verify manifest.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from . import __version__
from .captions import generate_caption
from .config import load_settings, setup_logging
from .provenance import create_manifest, verify_manifest
from .render import render_command_string
from .scorer import score_hook, score_script
from .script import load_script
from .shots import shot_list_markdown
from .subtitles import estimate_timings, to_ass, to_srt, to_vtt, total_duration
from .templates import TEMPLATES, template_markdown

logger = logging.getLogger("reelforge.cli")


def _write(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"wrote {output}")
    else:
        sys.stdout.write(text)


def _require_valid(script) -> int | None:
    """Print validation problems; return exit code 1 if invalid."""
    problems = script.validate()
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    return None


def cmd_parse(args: argparse.Namespace) -> int:
    script = load_script(args.script)
    problems = script.validate()
    estimate_timings(script)
    if args.json:
        print(json.dumps({
            "title": script.title, "language": script.language,
            "speakers": script.speakers, "scenes": script.scenes,
            "lines": len(script.lines),
            "runtime_seconds": round(total_duration(script), 1),
            "valid": not problems, "problems": problems,
            "warnings": script.warnings(),
        }, ensure_ascii=False, indent=2))
        return 1 if problems else 0
    print(f"Title:    {script.title}")
    print(f"Language: {script.language}")
    print(f"Speakers: {', '.join(script.speakers)}")
    print(f"Scenes:   {', '.join(script.scenes)}")
    print(f"Lines:    {len(script.lines)}")
    print(f"Runtime:  {total_duration(script):.1f}s (estimated)")
    if problems:
        print("\nProblems:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    for warning in script.warnings():
        print(f"warning: {warning}", file=sys.stderr)
    print("Script is valid.")
    return 0


def cmd_subtitles(args: argparse.Namespace) -> int:
    script = load_script(args.script)
    problems = script.validate()
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    text = {"ass": to_ass, "srt": to_srt, "vtt": to_vtt}[args.format](script)
    _write(text, args.output)
    return 0


def cmd_shots(args: argparse.Namespace) -> int:
    script = load_script(args.script)
    if (code := _require_valid(script)) is not None:
        return code
    _write(shot_list_markdown(script), args.output)
    return 0


def cmd_template(args: argparse.Namespace) -> int:
    if args.list or not args.name:
        for name in sorted(TEMPLATES):
            print(f"{name}\t{TEMPLATES[name]['name']} "
                  f"({TEMPLATES[name]['runtime_seconds']}s)")
        return 0
    try:
        _write(template_markdown(args.name), args.output)
    except KeyError as exc:
        print(f"error: {exc.args[0]}", file=sys.stderr)
        return 1
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    print(
        render_command_string(
            video=args.video,
            voice=args.voice,
            subtitles=args.subtitles,
            output=args.output,
            background=args.background,
        )
    )
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    if args.hook is not None and args.script:
        print("error: give either a script path or --hook, not both",
              file=sys.stderr)
        return 2
    if args.hook is not None:
        if not args.hook.strip():
            print("error: --hook must not be empty", file=sys.stderr)
            return 2
        result = {"hook": score_hook(args.hook)}
    elif args.script:
        script = load_script(args.script)
        if (code := _require_valid(script)) is not None:
            return code
        result = score_script(script)
    else:
        print("error: give a script path or --hook \"...\"", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if "hook" in result and "dimensions" not in result:
        hook = result["hook"]
        print(f"Hook score: {hook['score']}/100 ({hook['grade']})")
        for reason in hook["reasons"]:
            print(f"  - {reason}")
        return 0
    print(f"Viral score: {result['overall']}/100 ({result['grade']})  "
          f"runtime ~{result['runtime_seconds']}s")
    for name, value in result["dimensions"].items():
        bar = "#" * (value // 5) + "-" * (20 - value // 5)
        print(f"  {name:<14} {bar} {value}")
    print("\nTips:")
    for tip in result["tips"]:
        print(f"  - {tip}")
    print(f"\n{result['note']}")
    return 0


def cmd_captions(args: argparse.Namespace) -> int:
    script = load_script(args.script)
    if (code := _require_valid(script)) is not None:
        return code
    result = generate_caption(script, args.genre or "")
    if args.json:
        _write(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
               args.output)
    else:
        _write(result["caption"] + "\n", args.output)
    return 0


def cmd_tts(args: argparse.Namespace) -> int:
    """Synthesise a timing voice track (stub provider = labelled silence)."""
    from .tts import default_registry, merge_wav, synthesize_script

    script = load_script(args.script)
    if (code := _require_valid(script)) is not None:
        return code
    registry = default_registry()
    try:
        provider = registry.get(args.provider)
    except KeyError as exc:
        print(f"error: {exc.args[0]}", file=sys.stderr)
        return 1
    results = synthesize_script(script, provider)
    audio = merge_wav(results)
    Path(args.output).write_bytes(audio)
    total = round(sum(r.duration_seconds for r in results), 1)
    print(f"wrote {args.output} ({len(audio)} bytes, ~{total}s, "
          f"provider={provider.name}"
          + (", SILENT timing track — not speech" if provider.name == "stub"
             else "") + ")")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .api import serve

    serve(host=args.host, port=args.port)
    return 0


def _signing_key(args: argparse.Namespace) -> bytes | None:
    env_name = getattr(args, "signing_key_env", None)
    if not env_name:
        return None
    value = os.environ.get(env_name)
    if not value:
        raise SystemExit(f"error: environment variable {env_name} is not set")
    return value.encode("utf-8")


def cmd_provenance_create(args: argparse.Namespace) -> int:
    try:
        script_data = json.loads(
            Path(args.script).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise FileNotFoundError(
            f"script file not found: {args.script}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"{args.script} is not valid JSON: {exc.msg} "
                         f"(line {exc.lineno})") from None
    if not isinstance(script_data, dict):
        raise ValueError("script JSON must be an object")
    title = script_data.get("title", "")
    if not isinstance(title, str):
        raise ValueError("script title must be a string")
    files = [args.script, *(args.file or [])]
    manifest = create_manifest(
        creator=args.creator, title=title,
        wallet=args.wallet or "", script_data=script_data, files=files,
        metadata_uri=args.metadata_uri or "", signing_key=_signing_key(args))
    _write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", args.output)
    print(f"content_hash (register this on-chain): {manifest['content_hash']}",
          file=sys.stderr)
    return 0


def cmd_provenance_verify(args: argparse.Namespace) -> int:
    try:
        manifest = json.loads(
            Path(args.manifest).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise FileNotFoundError(
            f"manifest file not found: {args.manifest}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"{args.manifest} is not valid JSON: {exc.msg} "
                         f"(line {exc.lineno})") from None
    script_data = None
    if args.script:
        try:
            script_data = json.loads(
                Path(args.script).read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            raise FileNotFoundError(
                f"script file not found: {args.script}") from None
        except json.JSONDecodeError as exc:
            raise ValueError(f"{args.script} is not valid JSON: {exc.msg} "
                             f"(line {exc.lineno})") from None
        if not isinstance(script_data, dict):
            raise ValueError("script JSON must be an object")
    result = verify_manifest(manifest, signing_key=_signing_key(args),
                             base_dir=args.base_dir, script_data=script_data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("Manifest is VALID." if result["valid"] else "Manifest is INVALID.",
          file=sys.stderr)
    return 0 if result["valid"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reelforge",
        description="Turn Hindi/Indic story scripts into vertical reels.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--verbose", action="store_true",
                        help="debug logging + tracebacks on error")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING",
                                                "ERROR"],
                        help="default: REELFORGE_LOG_LEVEL or INFO")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("parse", help="validate a script and summarise it")
    p.add_argument("script")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_parse)

    p = sub.add_parser("subtitles", help="generate SRT/ASS subtitles")
    p.add_argument("script")
    p.add_argument("--format", choices=["srt", "ass", "vtt"], default="ass")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_subtitles)

    p = sub.add_parser("shots", help="generate a Markdown shot list")
    p.add_argument("script")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_shots)

    p = sub.add_parser(
        "template", help=f"print a beat sheet ({', '.join(sorted(TEMPLATES))})"
    )
    p.add_argument("name", nargs="?")
    p.add_argument("--list", action="store_true", help="list templates")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_template)

    p = sub.add_parser("render", help="print the FFmpeg render command")
    p.add_argument("--video", required=True)
    p.add_argument("--voice", required=True)
    p.add_argument("--subtitles", required=True)
    p.add_argument("--background")
    p.add_argument("-o", "--output", default="reel.mp4")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("score", help="viral hook/script structure score")
    p.add_argument("script", nargs="?")
    p.add_argument("--hook", help="score a single hook line instead")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("captions", help="caption + hashtags for posting")
    p.add_argument("script")
    p.add_argument("--genre", choices=sorted(TEMPLATES),
                   help="genre hashtag/question set")
    p.add_argument("--json", action="store_true")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_captions)

    p = sub.add_parser("tts", help="synthesise a voice timing track (WAV)")
    p.add_argument("script")
    p.add_argument("--provider", default="stub",
                   help="registered TTS provider (default: stub = silence)")
    p.add_argument("-o", "--output", default="voice.wav")
    p.set_defaults(func=cmd_tts)

    p = sub.add_parser("serve", help="run the REST API + web demo server")
    p.add_argument("--host", default=None,
                   help="default: REELFORGE_HOST or 127.0.0.1")
    p.add_argument("--port", type=int, default=None,
                   help="default: REELFORGE_PORT or 8000")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("provenance", help="content fingerprint manifests")
    prov = p.add_subparsers(dest="provenance_command", required=True)
    pc = prov.add_parser("create", help="create a provenance manifest")
    pc.add_argument("script")
    pc.add_argument("--creator", required=True)
    pc.add_argument("--wallet", help="creator wallet address (0x...)")
    pc.add_argument("--file", action="append",
                    help="extra file to fingerprint (repeatable), e.g. reel.mp4")
    pc.add_argument("--metadata-uri", help="metadata URI to register on-chain")
    pc.add_argument("--signing-key-env",
                    help="env var holding an HMAC key (never pass keys as args)")
    pc.add_argument("-o", "--output")
    pc.set_defaults(func=cmd_provenance_create)
    pv = prov.add_parser("verify", help="verify a provenance manifest")
    pv.add_argument("manifest")
    pv.add_argument("--script", help="also check the script fingerprint")
    pv.add_argument("--base-dir", default=".",
                    help="directory relative manifest paths resolve in "
                         "(default: current directory)")
    pv.add_argument("--signing-key-env")
    pv.set_defaults(func=cmd_provenance_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings(
            log_level="DEBUG" if args.verbose else args.log_level)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    setup_logging(settings.log_level)
    try:
        return args.func(args)
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except (FileNotFoundError, ValueError, OSError) as exc:
        if args.verbose:
            logger.exception("command failed")
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
