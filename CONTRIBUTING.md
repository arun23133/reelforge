# Contributing to ReelForge

Thanks for helping independent Hindi/Indic creators. ReelForge is small,
dependency-free Python — contributions of any size are welcome.

## Ways to contribute

- **Story templates** — beat sheets for new genres (true crime, history,
  comedy, devotional, regional folklore) in `reelforge/templates.py`.
- **Language support** — speaking-rate tuning and example scripts for
  Marathi, Bengali, Tamil, Telugu, Kannada, Malayalam, Punjabi, Gujarati,
  Odia and Assamese narration.
- **Subtitle quality** — line-breaking for Devanagari and other Indic
  scripts, safe-area margins for Instagram/YouTube UI.
- **Render pipeline** — FFmpeg filter improvements, loudness normalisation,
  background-audio ducking.
- **Examples** — original sample scripts (please only submit stories you
  wrote or that are public domain).

## Development setup

```bash
git clone https://github.com/arun23133/reelforge.git
cd reelforge
python -m pytest tests/ -q   # 43 tests
ruff check reelforge tests
python -m reelforge.cli parse examples/maa-ki-awaaz.json
```

No third-party dependencies are needed for the core package. Please keep
it that way unless a dependency clearly earns its place.

## Pull requests

1. Keep changes focused; one feature or fix per PR.
2. Add or update tests in `tests/` for behaviour changes.
3. Run the full test suite and the CLI smoke commands above.
4. Describe *why* the change helps creators, not just what it does.

## Reporting issues

Include your script JSON (or a minimal version), the command you ran,
what you expected and what happened. Hindi/Hinglish issue reports are
welcome — write in whichever language is comfortable.
