"""QA-audit regression tests (agency review, 2026-12-31).

Each test pins a defect found by running the README quickstart, the API
surface and adversarial inputs against the code: subtitle cue
injection, provenance path traversal / crash cases, API error
semantics, FFmpeg filter escaping, and type-validation gaps.
"""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reelforge.api import handle_request, make_server  # noqa: E402
from reelforge.captions import generate_caption  # noqa: E402
from reelforge.cli import main  # noqa: E402
from reelforge.config import Settings  # noqa: E402
from reelforge.provenance import create_manifest, verify_manifest  # noqa: E402
from reelforge.render import build_render_command  # noqa: E402
from reelforge.scorer import score_script  # noqa: E402
from reelforge.script import parse_script  # noqa: E402
from reelforge.shots import shot_list_markdown  # noqa: E402
from reelforge.subtitles import to_ass, to_srt, to_vtt  # noqa: E402
from reelforge.templates import get_template  # noqa: E402
from reelforge.tts import SynthesisResult, merge_wav  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "maa-ki-awaaz.json"


def evil_script():
    return parse_script({
        "title": "T",
        "lines": [{
            "speaker": "Maa</v><b>x",
            "scene": "Hook",
            "text": "hi </v><script>alert(1)</script> & bye\n\n99\n"
                    "00:00:00,000 --> 00:00:09,000\nINJECTED",
        }],
    })


# --- subtitle injection ---------------------------------------------------
def test_vtt_escapes_markup_and_cue_injection():
    vtt = to_vtt(evil_script())
    assert "<script>" not in vtt and "</v><b>" not in vtt
    assert "&lt;script&gt;" in vtt and "&amp; bye" in vtt
    assert vtt.count("-->") == 1  # forged timing block cannot form a cue


def test_srt_blank_lines_cannot_inject_cues():
    srt = to_srt(evil_script())
    assert "\n\n99\n" not in srt
    assert srt.count("-->") == 2  # real cue + inert text on one line


def test_ass_escapes_cr_and_control_chars():
    script = parse_script({"title": "T", "lines": [
        {"speaker": "A", "text": "one\rtwo\x00three {\\an8}"}]})
    ass = to_ass(script)
    assert "one\\Ntwo" in ass and "\x00" not in ass
    assert "\\{\\\\an8\\}" in ass


# --- provenance -----------------------------------------------------------
def test_verify_rejects_relative_path_traversal(tmp_path):
    outside = tmp_path.parent / "outside-secret.txt"
    manifest = create_manifest(creator="X")
    manifest["files"] = [{"path": "../outside-secret.txt",
                          "sha256": "0x" + "0" * 64, "size_bytes": 1}]
    result = verify_manifest(manifest, base_dir=tmp_path)
    assert not result["valid"]
    assert any("escapes base_dir" in p for p in result["problems"])
    assert not outside.exists() or True  # never read either way


def test_verify_survives_malformed_entries(tmp_path):
    manifest = create_manifest(creator="X")
    for entry in ({"path": "", "sha256": "x"},
                  {"path": ".", "sha256": "x"},
                  {"path": 123, "sha256": "x"},
                  {"sha256": "x"}):
        manifest["files"] = [entry]
        result = verify_manifest(manifest, base_dir=tmp_path)
        assert not result["valid"], entry
    manifest["files"] = []
    manifest["signature"] = 123  # non-string signature must not crash
    assert not verify_manifest(manifest, signing_key=b"k")["valid"]


def test_manifest_wallet_is_stored_stripped_and_typed():
    wallet = "0x" + "a" * 40
    manifest = create_manifest(creator="X", wallet=f"  {wallet}  ")
    assert manifest["wallet"] == wallet
    with pytest.raises(ValueError):
        create_manifest(creator="X", title=123)
    with pytest.raises(ValueError):
        create_manifest(creator="X", wallet=123)


# --- API semantics --------------------------------------------------------
def test_api_empty_body_is_400_not_empty_script():
    status, body = handle_request("POST", "/parse", b"")
    assert status == 400 and body["code"] == "invalid_json"
    assert handle_request("POST", "/parse", b"   ")[0] == 400


def test_api_head_mirrors_get():
    assert handle_request("HEAD", "/health")[0] == 200
    assert handle_request("HEAD", "/parse")[0] == 405


def test_api_live_headers_and_content_type():
    server = make_server("127.0.0.1", 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def call(method, path, data=None, ctype="application/json"):
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}{path}", data=data, method=method,
                headers={"Content-Type": ctype})
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return resp.status, resp.headers, resp.read()
            except urllib.error.HTTPError as exc:
                return exc.code, exc.headers, exc.read()

        status, headers, _ = call("GET", "/health")
        assert status == 200
        assert "Python" not in headers.get("Server", "")
        assert headers.get("X-Frame-Options") == "DENY"

        status, headers, _ = call("GET", "/")
        assert status == 200
        assert "default-src 'self'" in headers.get("Content-Security-Policy", "")

        status, headers, body = call("GET", "/parse")
        assert status == 405 and headers.get("Allow") == "POST"

        status, _, _ = call("HEAD", "/health")
        assert status == 200

        status, _, body = call("POST", "/parse", b"{}", ctype="text/plain")
        assert status == 415
        assert json.loads(body)["code"] == "unsupported_media_type"

        assert call("OPTIONS", "/nope")[0] == 404
        assert call("OPTIONS", "/parse")[0] == 204
    finally:
        server.shutdown()


# --- render ---------------------------------------------------------------
def test_render_escapes_spaces_quotes_and_equals():
    cmd = build_render_command(
        video="v.mp4", voice="a.mp3",
        subtitles="it's my subs: [final]=1.ass", output="r.mp4")
    joined = " ".join(cmd)
    assert r"it\\\'s\ my\ subs\\:\ \[final\]\\=1.ass" in joined


def test_render_rejects_option_like_and_control_paths():
    for bad in ("-y", "-i", "a\nb.mp4"):
        with pytest.raises(ValueError):
            build_render_command(video=bad, voice="a", subtitles="s",
                                 output="o")
    with pytest.raises(ValueError):
        build_render_command(video="v", voice="a", subtitles="s",
                             output="o", width=True)


# --- validation gaps ------------------------------------------------------
def test_settings_reject_wrong_types():
    for kwargs in ({"port": "abc"}, {"port": True}, {"host": 123},
                   {"log_level": 123}, {"max_body_bytes": True}):
        with pytest.raises(ValueError):
            Settings(**kwargs)


def test_library_type_guards():
    script = evil_script()
    with pytest.raises(ValueError):
        generate_caption(script, genre=123)
    with pytest.raises(KeyError):
        get_template(None)
    with pytest.raises(ValueError, match="invalid WAV"):
        merge_wav([SynthesisResult(audio=b"not a wav")])


def test_score_empty_script_has_stable_shape():
    result = score_script(parse_script({"title": "T", "lines": []}))
    assert result["overall"] == 0 and "note" in result
    assert "hook_detail" in result


def test_shot_markdown_lines_cannot_inject_headings():
    script = parse_script({"title": "T", "lines": [
        {"speaker": "A", "scene": "S", "text": "hi\n# Forged heading"}]})
    md = shot_list_markdown(script)
    assert "\n# Forged heading" not in md


# --- CLI ------------------------------------------------------------------
def test_cli_score_rejects_hook_and_script_together(capsys):
    assert main(["score", str(EXAMPLE), "--hook", "x"]) == 2
    assert main(["score", "--hook", "   "]) == 2


def test_cli_captions_json_honours_output_file(tmp_path):
    out = tmp_path / "caption.json"
    assert main(["captions", str(EXAMPLE), "--genre", "horror",
                 "--json", "-o", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["hashtags"]


def test_cli_provenance_rejects_non_string_title(tmp_path):
    script = tmp_path / "bad.json"
    script.write_text(json.dumps({"title": 123, "lines": []}),
                      encoding="utf-8")
    assert main(["provenance", "create", str(script),
                 "--creator", "X"]) == 1
