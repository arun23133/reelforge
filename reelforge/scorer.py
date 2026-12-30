"""Viral hook / script scorer.

Heuristic, transparent scoring for short-form story reels. This is not a
prediction model and makes no claim about real platform performance: it
checks a script against the structural patterns in ReelForge's beat-sheet
templates (impossible hook in the first line, curiosity gap, late twist,
comment-bait CTA, 45-95s pacing) and explains every point it awards or
withholds, in Hindi/Hinglish and English alike.
"""

from __future__ import annotations

import re

from .script import Script
from .subtitles import total_duration

# Word banks cover Roman Hindi, Devanagari and English creator vocabulary.
HOOK_SIGNALS = [
    "mat kholna", "mat kholo", "kabhi mat", "ruk jao", "suno", "dhyan se",
    "galti", "khatra", "maut", "mar gaya", "mar gayi", "gayab", "aakhri",
    "pehli baar", "koi nahi janta", "sach", "raaz", "darwaza", "awaaz",
    "मत खोलना", "रुक जाओ", "राज़", "मौत", "गायब", "आखिरी", "सच",
    "never", "don't open", "do not open", "warning", "dead", "died",
    "vanished", "secret", "nobody knows", "last call", "impossible",
]
CURIOSITY_SIGNALS = [
    "lekin", "magar", "phir kya", "kyun", "kaise", "kaun", "kya hua",
    "tabhi", "achanak", "uske baad", "लेकिन", "क्यों", "कौन", "अचानक",
    "but then", "why", "who was", "suddenly", "what happened", "?",
]
TWIST_SIGNALS = [
    "andar hoon", "andar tha", "kab se", "main hi", "woh main nahi",
    "asli", "jhooth", "dhokha", "peeche", "mere hi", "अंदर हूँ",
    "कब से", "झूठ", "धोखा", "inside", "all along", "it was me",
    "not who", "behind you", "twist",
]
CTA_SIGNALS = [
    "comment", "follow", "part 2", "part two", "agle part", "batao",
    "tum hote", "vote", "share karo", "subscribe", "कमेंट", "फॉलो",
    "बताओ", "what would you", "tell me",
]
WEAK_OPENERS = [
    "hello dosto", "hello doston", "welcome", "aaj hum", "aaj main aapko",
    "namaskar", "hi guys", "in this video", "is video mein",
]


def _hits(text: str, signals: list[str]) -> list[str]:
    low = text.lower()
    return [s for s in signals if s in low]


def _clamp(value: float) -> int:
    return max(0, min(100, round(value)))


def score_hook(text: str) -> dict:
    """Score a single hook line (0-100) with reasons."""
    if text is None:
        text = ""
    if not isinstance(text, str):
        raise TypeError("hook text must be a string")
    text = text.strip()
    words = text.split()
    reasons: list[str] = []
    score = 20.0
    if not text:
        return {"score": 0, "grade": "F", "reasons": ["hook is empty"]}
    if 4 <= len(words) <= 16:
        score += 20
        reasons.append("hook length is in the 4-16 word sweet spot")
    elif len(words) > 24:
        score -= 10
        reasons.append("hook is long; viewers decide in the first seconds")
    else:
        reasons.append("hook is very short; add a concrete stakes detail")
    hits = _hits(text, HOOK_SIGNALS)
    if hits:
        score += min(30, 12 * len(hits))
        reasons.append(f"danger/secret signals: {', '.join(hits[:3])}")
    else:
        reasons.append("no danger, secret or warning signal in the hook")
    if re.search(r"\d", text):
        score += 10
        reasons.append("contains a concrete number/time")
    if "..." in text or "…" in text:
        score += 8
        reasons.append("trailing pause builds suspense")
    if "?" in text:
        score += 8
        reasons.append("question opens a curiosity gap")
    weak = _hits(text, WEAK_OPENERS)
    if weak:
        score -= 25
        reasons.append(f"weak channel-intro opener: {weak[0]!r} — start with the story")
    final = _clamp(score)
    return {"score": final, "grade": _grade(final), "reasons": reasons}


def _grade(score: int) -> str:
    for cutoff, grade in ((80, "A"), (65, "B"), (50, "C"), (35, "D")):
        if score >= cutoff:
            return grade
    return "F"


def score_script(script: Script) -> dict:
    """Score a full script across five dimensions (each 0-100)."""
    if not script.lines:
        empty = {"hook": 0, "curiosity_gap": 0, "twist": 0, "cta": 0, "pacing": 0}
        return {"overall": 0, "grade": "F", "dimensions": empty,
                "tips": ["script has no lines"], "runtime_seconds": 0.0}
    full = " ".join(line.text for line in script.lines)
    hook = score_hook(script.lines[0].text)
    tips: list[str] = list(hook["reasons"])

    curiosity_hits = _hits(full, CURIOSITY_SIGNALS)
    curiosity = _clamp(25 + 12 * len(curiosity_hits)
                       + (15 if any("?" in line.text for line in script.lines) else 0))
    if curiosity < 60:
        tips.append("add open loops: 'lekin...', 'tabhi...', an unanswered question")

    latter = " ".join(line.text for line in script.lines[len(script.lines) // 2:])
    twist_hits = _hits(latter, TWIST_SIGNALS)
    scene_twist = any("twist" in s.lower() or "cliffhanger" in s.lower()
                      for s in script.scenes)
    twist = _clamp(20 + 18 * len(twist_hits) + (25 if scene_twist else 0))
    if twist < 60:
        tips.append("land a twist/cliffhanger in the second half, not the middle")

    tail = " ".join(line.text for line in script.lines[-2:]) + " " + script.title
    cta_hits = _hits(tail, CTA_SIGNALS)
    cta = _clamp(15 + 30 * len(cta_hits))
    if cta < 60:
        tips.append("end with a CTA: comment question, vote, or Part 2 follow hook")

    runtime = total_duration(script)
    if 45 <= runtime <= 95:
        pacing = 90
    elif 30 <= runtime < 45 or 95 < runtime <= 120:
        pacing = 65
        tips.append(f"runtime {runtime:.0f}s is outside the 45-95s reel sweet spot")
    else:
        pacing = 35
        tips.append(f"runtime {runtime:.0f}s is far from the 45-95s reel sweet spot")
    avg_words = sum(line.word_count for line in script.lines) / len(script.lines)
    if avg_words > 22:
        pacing -= 15
        tips.append("average line is long; split lines for subtitle readability")
    emotions = {line.emotion for line in script.lines if line.emotion}
    if len(emotions) >= 2:
        pacing += 5
    pacing = _clamp(pacing)

    dimensions = {"hook": hook["score"], "curiosity_gap": curiosity,
                  "twist": twist, "cta": cta, "pacing": pacing}
    weights = {"hook": 0.30, "curiosity_gap": 0.20, "twist": 0.20,
               "cta": 0.15, "pacing": 0.15}
    overall = _clamp(sum(dimensions[k] * weights[k] for k in weights))
    return {"overall": overall, "grade": _grade(overall),
            "dimensions": dimensions, "runtime_seconds": round(runtime, 1),
            "hook_detail": hook, "tips": tips,
            "note": "Heuristic structure check, not a performance prediction."}
