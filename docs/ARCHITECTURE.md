# ReelForge architecture

ReelForge is a zero-dependency Python toolkit (stdlib only, Python 3.10+)
with three surfaces over one core library — CLI, REST API + web demo, and
Docker — plus an optional blockchain layer (provenance manifests in
Python, registry/royalty contracts in Solidity).

```mermaid
flowchart LR
    S[script.json] --> P[script.py<br/>parse + validate]
    P --> T[subtitles.py<br/>timing estimation]
    T --> SRT[SRT / ASS<br/>per-character colours]
    P --> SH[shots.py<br/>shot list]
    P --> SC[scorer.py<br/>viral structure score]
    P --> TTS[tts.py<br/>provider adapters]
    SRT --> R[render.py<br/>FFmpeg command]
    R --> V[reel.mp4 720x1280]
    S --> PR[provenance.py<br/>SHA-256 manifest]
    V --> PR
    PR -->|content_hash| REG[CreatorRegistry.sol]
    REG --> RS[RoyaltySplitter.sol<br/>collaborator splits]
    CLI[cli.py] --> P
    API[api.py<br/>stdlib http.server] --> P
    WEB[web/ static demo] --> API
```

## ASCII view

```text
                         ┌─────────────┐
   script.json ─────────►│  script.py  │ parse / validate
                         └──────┬──────┘
        ┌───────────────┬───────┼────────────┬──────────────┐
        ▼               ▼       ▼            ▼              ▼
  subtitles.py     shots.py  scorer.py    tts.py     templates.py
  SRT/ASS/VTT+timing   shot list hook/twist/  provider   beat sheets
                              CTA/pacing   adapters
        │                                              (stub incl.)
        ▼
  render.py ──► FFmpeg command ──► reel.mp4 (720×1280, burned subs)

  script.json + reel.mp4 ──► provenance.py ──► manifest.json
                                  │ content_hash (SHA-256)
                                  ▼
                        CreatorRegistry.sol ──► RoyaltySplitter.sol
                        (proof of authorship)   (bps splits, pull pay)

  Surfaces:  cli.py  ·  api.py (REST + serves web/)  ·  Docker image
```

## Modules

| Module | Responsibility | Key entry points |
|---|---|---|
| `reelforge/script.py` | Script model, JSON parsing, validation | `parse_script`, `load_script`, `Script.validate` |
| `reelforge/subtitles.py` | Per-language timing profiles, SRT/ASS/WebVTT with stable per-character colours | `estimate_timings`, `to_srt`, `to_ass`, `to_vtt` |
| `reelforge/captions.py` | Caption + hashtag generation per genre/language | `generate_caption` |
| `reelforge/config.py` | Env-driven settings (host/port/log level/body cap) + logging setup | `load_settings`, `setup_logging` |
| `reelforge/shots.py` | Scene grouping, emotion-driven camera suggestions | `build_shot_list`, `shot_list_markdown` |
| `reelforge/templates.py` | Horror / documentary / mystery beat sheets | `TEMPLATES`, `get_template` |
| `reelforge/scorer.py` | Transparent heuristic viral-structure scoring (hook, curiosity gap, twist, CTA, pacing) with reasons/tips | `score_hook`, `score_script` |
| `reelforge/tts.py` | TTS provider adapter interface + silent stub + registry | `TTSProvider`, `StubTTSProvider`, `default_registry` |
| `reelforge/render.py` | FFmpeg command builder (crop, subtitle burn-in, audio ducking, faststart) | `build_render_command` |
| `reelforge/provenance.py` | SHA-256 fingerprinting, provenance manifests, HMAC tamper-evidence, verification | `create_manifest`, `verify_manifest` |
| `reelforge/api.py` | Stdlib REST API + static web-demo hosting | `handle_request`, `serve` (404/405/413/422 JSON errors) |
| `reelforge/cli.py` | `reelforge` command (parse/subtitles/shots/template/render/score/serve/provenance) | `main` (parse/subtitles/shots/template/render/score/captions/tts/serve/provenance) |
| `contracts/CreatorRegistry.sol` | First-registration-wins content-hash registry | `register`, `verifyOwnership` |
| `contracts/RoyaltySplitter.sol` | Basis-point royalty splits, pull-payment withdrawals | `release`, `releasable` |
| `web/` | Static dark-UI demo calling the REST API | `index.html`, `app.js`, `style.css` |

## Design choices

- **Zero Python dependencies.** A creator on a basic laptop (or a phone
  hotspot) can clone and run it. The API uses `http.server`, the scorer is
  plain heuristics, TTS backends plug in behind an interface instead of
  being bundled.
- **Honest heuristics.** The viral scorer checks structure against the
  beat-sheet templates and explains every point; it is not a performance
  prediction model. The stub TTS provider produces silence, labelled as
  such. Manifest HMAC is a shared-secret MAC, not a public-key signature —
  see [BLOCKCHAIN.md](BLOCKCHAIN.md).
- **Pure router for the API.** `handle_request(method, path, body)` is
  socket-free and unit-tested directly; a live ephemeral-port test covers
  the HTTP layer.
- **Contracts have no external dependencies** (no OpenZeppelin imports) so
  they are small and auditable line by line. They are **unaudited and
  testnet-ready only**.

## Request flow (API)

```text
browser (web/app.js) ──POST /viral-score {"script": {...}}──► api.py
api.py ──► parse_script ──► validate ──► scorer.score_script ──► JSON
                              └─ invalid ──► 422 {error, problems}
```
