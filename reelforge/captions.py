"""Caption + hashtag generator for story reels.

Deterministic and offline: builds a post caption from the script itself
(title, hook line, cliffhanger/CTA line, language) plus a small,
genre-aware hashtag set. No trends are scraped and no reach is promised
— this is a starting draft the creator edits, in Hindi/Hinglish voice.
"""

from __future__ import annotations

import re

from .script import Script
from .templates import TEMPLATES

GENRE_HASHTAGS: dict[str, list[str]] = {
    "horror": ["#horrorstory", "#hindihorror", "#darawnikahani",
               "#scaryreels", "#bhootkikahani"],
    "documentary": ["#documentary", "#trueincident", "#sachikahani",
                    "#hindidocumentary", "#basedonrealincidents"],
    "mystery": ["#mystery", "#unsolvedmystery", "#raaz",
                "#hindimystery", "#suspense"],
}
LANGUAGE_HASHTAGS: dict[str, list[str]] = {
    "hi": ["#hindikahani", "#hindistories"],
    "mr": ["#marathikahani", "#marathistories"],
    "bn": ["#banglagolpo"],
    "ta": ["#tamilstories"],
    "te": ["#telugustories"],
    "en": ["#storyreels"],
}
BASE_HASHTAGS = ["#reels", "#storytelling", "#kahani"]
MAX_HASHTAGS = 12


def _slug_hashtag(text: str) -> str | None:
    """'#MaaKiAwaaz' style tag from a title, or None if not usable."""
    words = re.findall(r"[A-Za-z0-9]+", text)
    if not words:
        return None
    tag = "#" + "".join(w.capitalize() for w in words[:4])
    return tag if len(tag) > 3 else None


def generate_caption(script: Script, genre: str = "") -> dict:
    """Return ``{caption, hashtags, question}`` for a validated script."""
    if not script.lines:
        raise ValueError("script has no lines")
    if genre is None:
        genre = ""
    if not isinstance(genre, str):
        raise ValueError("genre must be a string")
    genre = genre.strip().lower()
    if genre and genre not in TEMPLATES:
        choices = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"unknown genre {genre!r}; choose from: {choices}")

    hook = script.lines[0].text.strip()
    question = (TEMPLATES[genre]["caption_question"] if genre
                else "Tum hote toh kya karte? Comment karo.")
    hashtags: list[str] = []
    title_tag = _slug_hashtag(script.title)
    for tag in ([title_tag] if title_tag else []) \
            + GENRE_HASHTAGS.get(genre, []) \
            + LANGUAGE_HASHTAGS.get((script.language or "").lower(), []) \
            + BASE_HASHTAGS:
        if tag not in hashtags:
            hashtags.append(tag)
    hashtags = hashtags[:MAX_HASHTAGS]

    parts = [script.title.strip(), "", hook, "", question, "",
             " ".join(hashtags)]
    return {"caption": "\n".join(parts), "hashtags": hashtags,
            "question": question, "genre": genre or None}
