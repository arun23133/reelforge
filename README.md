<div align="center">

# 🎬 ReelForge

**Turn a Hindi/Indic story script into a ready-to-post vertical reel —
and prove it's yours on-chain.**

Script parsing · per-character synced subtitles (SRT/ASS/WebVTT) · shot
lists · viral structure scoring · captions + hashtags · REST API + web
demo · TTS adapters · FFmpeg render · on-chain provenance & royalties

[![CI](https://github.com/arun23133/reelforge/actions/workflows/ci.yml/badge.svg)](https://github.com/arun23133/reelforge/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#quickstart)
[![Contracts: unaudited](https://img.shields.io/badge/contracts-unaudited%20%C2%B7%20testnet%20only-orange.svg)](docs/BLOCKCHAIN.md)

</div>

---

## Why ReelForge?

Millions of independent creators in India make Hindi and regional-language
horror, documentary and story reels. Almost every tool in their workflow is
**English-first and paid**: subtitle editors that break Devanagari text,
voice tools with no multi-character storytelling support, templates built
for US-style content. And when a reel travels, it gets re-uploaded by
bigger pages — the original creator has no cheap way to prove authorship,
and collaborator royalty splits (writer, voice artists, editor) run on
memory and screenshots.

ReelForge is a free, open-source toolkit built for this gap. You write a
story script once — characters, scenes, emotions, pauses — and ReelForge
produces the production assets around it, scores its structure, and can
fingerprint it into a provenance manifest whose hash is registered
on-chain, with royalty splits handled by a splitter contract.

> ReelForge is a **new project**. It has no download/user numbers to brag
> about yet, the contracts are **unaudited and testnet-ready only**, and
> the viral scorer is a transparent heuristic — not a prediction model.
> Everything below is what actually works today, with tests.

## Feature matrix

| Feature | CLI | REST API | Web demo | Notes |
|---|:---:|:---:|:---:|---|
| Script parse & validation | ✅ `parse` | ✅ `POST /parse` | ✅ | Speakers, scenes, runtime estimate, problem report |
| Subtitles SRT + ASS + WebVTT | ✅ `subtitles` | ✅ `POST /subtitles` | ✅ | Stable colour per character, per-language storytelling pace (Hindi ~2.2 words/s) |
| Shot list | ✅ `shots` | ✅ `POST /shots` | ✅ | Scene grouping + emotion-driven camera suggestions |
| Beat-sheet templates | ✅ `template [--list]` | ✅ `GET /templates[/<name>]` | — | Horror, documentary, mystery; 60–95s structures |
| Caption + hashtags | ✅ `captions` | ✅ `POST /captions` | ✅ | Hook line, comment question, genre/language hashtag set |
| Viral hook/script scorer | ✅ `score` | ✅ `POST /viral-score` | ✅ | Hook, curiosity gap, twist, CTA, pacing — with reasons & tips |
| TTS provider adapters | ✅ `tts` (timing WAV) | ✅ `GET /tts/providers` | — | `reelforge/tts.py` interface + silent stub + registry; plug in your engine |
| FFmpeg render command | ✅ `render` | ✅ `POST /render-command` | — | 720×1280 crop, subtitle burn-in, background ducking, faststart; filter-path escaping |
| Provenance manifests | ✅ `provenance create/verify` | — | — | SHA-256 fingerprints, optional HMAC, verification |
| On-chain registry | — | — | — | `CreatorRegistry.sol` — first registration wins |
| Royalty splits | — | — | — | `RoyaltySplitter.sol` — basis points, pull payments |
| Docker deployment | — | ✅ | ✅ | `docker compose up` → API + demo on :8000 |

No Python dependencies. Python 3.10+ standard library only. (Hardhat is a
dev-only dependency for compiling the Solidity contracts.)

## Quickstart

```bash
git clone https://github.com/arun23133/reelforge.git
cd reelforge

# 1. Validate the example Hindi horror script
python -m reelforge.cli parse examples/maa-ki-awaaz.json

# 2. Score its viral structure (hook / curiosity / twist / CTA / pacing)
python -m reelforge.cli score examples/maa-ki-awaaz.json
python -m reelforge.cli score --hook "Aarav... darwaza mat kholna."

# 3. Generate per-character coloured subtitles
python -m reelforge.cli subtitles examples/maa-ki-awaaz.json --format ass -o out.ass
python -m reelforge.cli subtitles examples/maa-ki-awaaz.json --format srt -o out.srt

# 4. Generate the shot list / print a beat sheet
python -m reelforge.cli shots examples/maa-ki-awaaz.json
python -m reelforge.cli template horror

# 5. Caption + hashtags, and a silent TTS timing track for editing
python -m reelforge.cli captions examples/maa-ki-awaaz.json --genre horror
python -m reelforge.cli tts examples/maa-ki-awaaz.json -o voice.wav

# 6. Fingerprint the script (+ your rendered reel) for on-chain provenance
#    --wallet takes a real 0x address; --file is repeatable (e.g. reel.mp4)
python -m reelforge.cli provenance create examples/maa-ki-awaaz.json \
    --creator "Your Name" -o manifest.json
python -m reelforge.cli provenance verify manifest.json \
    --script examples/maa-ki-awaaz.json
# Relative manifest paths resolve inside --base-dir (default: cwd) and
# may not escape it; use --base-dir if you verify from elsewhere.

# 7. Get the FFmpeg render command for your scenes + voice-over
python -m reelforge.cli render --video scenes.mp4 --voice voice.mp3 \
    --subtitles out.ass --background drone.mp3 -o reel.mp4
```

Or install it as a command: `pip install .` then `reelforge parse …`
(`python -m reelforge …` works too). The wheel ships the Python package;
the web demo, examples and contracts live in the repo / Docker image.
Every command above was run against the bundled example; errors are
one-line `error: …` messages (add `--verbose` for tracebacks).

### Example output

```text
$ reelforge parse examples/maa-ki-awaaz.json
Title:    Maa Ki Awaaz — Part 1
Language: hi
Speakers: Maa, Aarav, Darwaze Wali Awaaz
Scenes:   Hook — 3:03 AM call, Setup — alone at home, First scare — doorbell, Proof — the warning, Twist — knock inside
Lines:    9
Runtime:  56.2s (estimated)
Script is valid.

$ reelforge score examples/mystery.json
Viral score: 79/100 (B)  runtime ~52.5s
  hook           #############------- 68
  curiosity_gap  #################### 100
  twist          #########----------- 45
  cta            #################### 100
  pacing         ###################- 95
```

Worked examples live in [`examples/`](examples/): horror
(`maa-ki-awaaz.*` with generated `.ass`/`.srt`/shot list), documentary
(`documentary.json`) and mystery (`mystery.json`).

## Script format

A script is one small JSON file. Timings are optional — ReelForge
estimates them from the text at a storytelling pace (~2.2 words/second,
with dramatic pauses), or you can pin exact `start`/`end` per line after
recording your voice-over.

```json
{
  "title": "Maa Ki Awaaz — Part 1",
  "language": "hi",
  "characters": {
    "Aarav": { "role": "narrator", "voice": "young male, scared, first person" },
    "Maa":   { "role": "mother on phone", "voice": "warm, urgent whisper" }
  },
  "lines": [
    {
      "speaker": "Maa",
      "scene": "Hook — 3:03 AM call",
      "emotion": "whisper",
      "text": "Aarav... darwaza mat kholna. Chahe koi bhi awaaz de.",
      "pause_after": 0.8
    }
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `speaker` | ✅ | Character name; gets its own subtitle colour |
| `text` | ✅ | The spoken line (Devanagari or Roman Hindi both work) |
| `scene` | — | Groups lines into shots |
| `emotion` | — | Drives camera suggestion (`whisper`, `scared`, `angry`, …) |
| `start` / `end` | — | Exact timing in seconds, if already recorded |
| `pause_after` | — | Dramatic pause after the line (default 0.6s) |

## REST API + web demo

```bash
reelforge serve --port 8000        # or: python -m reelforge.api
# → web demo at http://localhost:8000/ , health at /health
```

| Endpoint | Body | Returns |
|---|---|---|
| `GET /health` / `GET /version` | — | status, version, feature list |
| `GET /templates` / `GET /templates/<name>` | — | beat sheets (JSON + Markdown) |
| `GET /tts/providers` | — | registered TTS providers + voices |
| `POST /parse` | `{"script": {…}}` (or the script itself) | speakers, scenes, runtime, validity, warnings |
| `POST /subtitles` | `{"script": {…}, "format": "ass"\|"srt"\|"vtt"}` | subtitle file content |
| `POST /shots` | `{"script": {…}}` | shot list JSON + Markdown |
| `POST /viral-score` | `{"script": {…}}` or `{"hook": "…"}` | dimension scores, grade, tips |
| `POST /captions` | `{"script": {…}, "genre": "horror"}` | caption, hashtags, question |
| `POST /render-command` | `{"video": …, "voice": …, "subtitles": …}` | FFmpeg argv + shell string |

Errors are JSON `{"error": …, "code": …}`: malformed/empty JSON body
`400`, unknown route `404`, wrong method `405` (with an `Allow`
header), body over the cap `413`, non-JSON `Content-Type` `415`,
invalid script content `422` with a `problems` list. `POST /parse`
itself returns `200` with `valid`/`problems` so you can inspect them.

### Configuration

Environment variables (flags beat env beat defaults): `REELFORGE_HOST`,
`REELFORGE_PORT`, `REELFORGE_LOG_LEVEL`, `REELFORGE_MAX_BODY_BYTES`
(default 1 MiB), `REELFORGE_WEB_DIR`. Invalid values fail fast with a
clear message. CLI/API log through Python `logging` (`--verbose` /
`--log-level` on the CLI).
The static demo in [`web/`](web/) (dark UI, score meters) calls these
endpoints and shows a clear offline message if the API isn't running.
This is a local/dev server — no auth or rate limiting; don't expose it
to the internet as-is.

## Docker

```bash
docker compose up --build
# → http://localhost:8000/ (demo) and http://localhost:8000/health
# Compose binds 127.0.0.1 only — the API has no auth (see SECURITY.md).
```

## On-chain provenance & royalties

Content theft, no proof of authorship, and informal royalty splits are
the three problems this layer targets — see
[docs/BLOCKCHAIN.md](docs/BLOCKCHAIN.md) for the full design and honesty
notes (including why the manifest HMAC is *not* a public-key signature).

```text
script.json + reel.mp4 ─► provenance manifest (SHA-256)
                              │ content_hash
                              ▼
                     CreatorRegistry.sol ──► proof of authorship
                     RoyaltySplitter.sol ──► writer/voice/editor splits (bps)
```

- **`contracts/CreatorRegistry.sol`** — register a content hash +
  metadata URI; first registration wins; only the creator updates
  metadata; ownership verification + events.
- **`contracts/RoyaltySplitter.sol`** — basis-point splits among
  collaborators with pull-payment withdrawals.
- No external Solidity dependencies. `npm install && npx hardhat compile`,
  deploy to a **testnet** with `scripts/deploy.js`.
  **Unaudited — do not use on mainnet or hold real value.**

## Architecture

```text
script.json ─► parse/validate ─┬─► subtitles (.ass/.srt) ─► FFmpeg render ─► reel.mp4
                               ├─► shot list (.md)
                               ├─► viral scorer (hook/curiosity/twist/CTA/pacing)
                               ├─► TTS adapters (stub + your provider)
                               └─► provenance manifest ─► CreatorRegistry
                                                              └► RoyaltySplitter
Surfaces: CLI · REST API (stdlib http.server) · web demo · Docker
```

Full diagrams and module map: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Roadmap

- [ ] Devanagari-aware subtitle line-breaking (no broken conjuncts)
- [ ] Speaking-rate profiles for Marathi, Bengali, Tamil, Telugu and more
- [ ] Voice-over alignment: fit timings to a recorded audio file
- [ ] Real TTS provider adapters (local + cloud) behind `reelforge/tts.py`
- [ ] One-command render (run FFmpeg directly, progress bar)
- [ ] IPFS pinning for provenance manifests; public testnet deployment
- [ ] Wallet integration in the web demo (register hash, withdraw royalties)
- [ ] ERC-20 royalty support; independent contract audit before mainnet
- [ ] Template library: true crime, history, folklore, comedy

## Contributing

Contributions are welcome — templates, language profiles, example
stories, scorer signals and code. Hindi/Hinglish issues and PRs are
welcome too. See [CONTRIBUTING.md](CONTRIBUTING.md),
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and [CHANGELOG.md](CHANGELOG.md).

```bash
python -m pytest tests/ -q   # 61 tests, no dependencies beyond pytest
ruff check reelforge tests    # lint (config in pyproject.toml)
```

## License

[MIT](LICENSE) — free for creators to use, modify and build on.

---

<div align="center">

Made for independent Hindi/Indic storytellers. 🎬
*Kahani aapki, tools sabke.*

</div>
