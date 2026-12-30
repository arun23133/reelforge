"""ReelForge — Hindi/Indic story reels + on-chain provenance & royalties."""

__version__ = "0.3.0"

from .captions import generate_caption
from .config import Settings, load_settings
from .provenance import create_manifest, fingerprint_bytes, verify_manifest
from .scorer import score_hook, score_script
from .script import Line, Script, load_script, parse_script
from .shots import build_shot_list
from .subtitles import estimate_timings, to_ass, to_srt, to_vtt
from .templates import TEMPLATES, get_template
from .tts import StubTTSProvider, TTSProvider, default_registry

__all__ = [
    "__version__", "Line", "Script", "load_script", "parse_script",
    "estimate_timings", "to_ass", "to_srt", "to_vtt", "build_shot_list",
    "TEMPLATES", "get_template", "score_hook", "score_script",
    "generate_caption", "Settings", "load_settings",
    "TTSProvider", "StubTTSProvider", "default_registry",
    "create_manifest", "verify_manifest", "fingerprint_bytes",
]
