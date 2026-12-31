"""Story-structure templates for Hindi/Indic short-form storytelling.

Each template is a beat sheet tuned for 60–95 second vertical reels:
a hook in the first five seconds, rising dread or curiosity, one twist,
and a cliffhanger that earns the follow for Part 2.
"""

from __future__ import annotations

TEMPLATES: dict[str, dict] = {
    "horror": {
        "name": "Hindi Horror — Part 1",
        "runtime_seconds": "80–95",
        "beats": [
            ("0–5s", "Hook", "Impossible line first: a dead person speaks, a warning arrives, a rule is stated. No intro, no channel name."),
            ("5–20s", "Setup", "First-person narrator, one location, one relatable situation (alone at home, night shift, last train)."),
            ("20–40s", "First scare", "The rule is tested. A familiar voice or face is slightly wrong."),
            ("40–60s", "Proof", "A secret signal or detail only the real person would know confirms the danger is real."),
            ("60–80s", "Twist", "The threat is closer than the narrator thought — inside the house, inside the group, or the narrator is accused."),
            ("80–95s", "Cliffhanger", "Cut on the worst line. On-screen text: Part 2 ke liye follow karo."),
        ],
        "voice_cast": [
            "Narrator — young, scared, first person, natural pace",
            "Whisper — deep, slow, light echo, short lines",
            "Antagonist — resonant, urgent, interrupts",
        ],
        "caption_question": "Tum hote toh kya karte? Comment karo.",
    },
    "documentary": {
        "name": "True Incident Documentary — Short",
        "runtime_seconds": "60–90",
        "beats": [
            ("0–5s", "Hook", "The most shocking verified fact first, with a number."),
            ("5–25s", "Context", "Who, where, when — one map or location visual."),
            ("25–55s", "Escalation", "What went wrong, step by step, one fact per line."),
            ("55–80s", "Turning point", "The decision or discovery that changed everything."),
            ("80–90s", "Payoff", "Outcome plus one question for the comments."),
        ],
        "voice_cast": ["Narrator — deep, authoritative, measured pace"],
        "caption_question": "Is kahani ka sabse shocking hissa kaunsa tha?",
    },
    "mystery": {
        "name": "Unsolved Mystery — Part 1",
        "runtime_seconds": "75–90",
        "beats": [
            ("0–5s", "Hook", "State the impossibility: locked room, vanished person, message from the future."),
            ("5–30s", "Evidence", "Three facts that do not fit together."),
            ("30–60s", "Suspects", "Introduce 2–3 suspects, one motive each."),
            ("60–85s", "New clue", "A clue that clears one suspect and implicates the narrator."),
            ("85–90s", "Cliffhanger", "Ask viewers to vote in comments before Part 2."),
        ],
        "voice_cast": [
            "Narrator — curious, first person",
            "Witness — hesitant, short answers",
        ],
        "caption_question": "Kis par shak hai? Comment mein vote karo.",
    },
}


def get_template(name: str) -> dict:
    """Return a template by name, raising KeyError with choices."""
    if not isinstance(name, str):
        raise KeyError(f"unknown template {name!r}; choose from: "
                       + ", ".join(sorted(TEMPLATES)))
    try:
        return TEMPLATES[name.strip().lower()]
    except KeyError:
        choices = ", ".join(sorted(TEMPLATES))
        raise KeyError(f"unknown template {name!r}; choose from: {choices}") from None


def template_markdown(name: str) -> str:
    """Render a template as a Markdown beat sheet."""
    tpl = get_template(name)
    lines = [
        f"# {tpl['name']}",
        "",
        f"Target runtime: {tpl['runtime_seconds']} seconds (vertical 9:16)",
        "",
        "| Time | Beat | What happens |",
        "|---|---|---|",
    ]
    lines.extend(
        f"| {time} | {beat} | {what} |" for time, beat, what in tpl["beats"]
    )
    lines += ["", "## Voice cast", ""]
    lines.extend(f"- {voice}" for voice in tpl["voice_cast"])
    lines += ["", "## Caption question", "", tpl["caption_question"], ""]
    return "\n".join(lines)
