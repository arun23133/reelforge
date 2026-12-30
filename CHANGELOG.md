# Changelog

All notable changes to ReelForge are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-31

### Added
- **Caption + hashtag generator** (`reelforge/captions.py`): `captions`
  CLI command, `POST /captions`, web-demo button.
- **WebVTT subtitles** (`to_vtt`, `--format vtt`, API `format: "vtt"`)
  and per-language speaking-rate profiles (hi/mr/bn/ta/te/kn/ml/pa/gu/en).
- **Config + logging** (`reelforge/config.py`): `REELFORGE_HOST/PORT/
  LOG_LEVEL/MAX_BODY_BYTES/WEB_DIR` env vars, `--verbose/--log-level`.
- **API endpoints**: `GET /version`, `GET /templates[/<name>]`,
  `GET /tts/providers`, `POST /captions`, `POST /render-command`;
  machine-readable error `code`s; 404/405/413 handling; body-size cap.
- **CLI**: `parse --json`, `template --list`, `tts` timing-track WAV
  (merged per-line synthesis), `python -m reelforge`, clean one-line
  errors instead of tracebacks.
- **Packaging/CI**: `MANIFEST.in`, `.dockerignore`, `.editorconfig`,
  `SECURITY.md`, Dependabot, ruff lint, Hardhat compile+test CI job.

### Fixed / hardened
- Strict script parsing (null/wrong-typed fields named in the error),
  validation of negative/partial/overlapping timings and pause bounds,
  BOM-tolerant script loading, size/line-count guards.
- ASS override-tag escaping, unique style names on speaker-name
  collisions, Markdown pipe escaping in shot lists, FFmpeg filter-path
  escaping and even-dimension validation.
- Provenance: streaming file hashing (large reels), wallet-format
  validation, defensive manifest verification.
- Web demo: subtitle-format selector; score meters rendered without
  `innerHTML` on API values.
- Test suite expanded 24 → 43 (empty/invalid/Devanagari/large inputs,
  API error surface, config, captions, VTT, CLI errors).

## [0.2.0] - 2026-12-31

### Added
- **Viral hook scorer** (`reelforge/scorer.py`): transparent heuristic
  scoring of hook strength, curiosity gap, twist, CTA and pacing with
  reasons/tips; `reelforge score` CLI command (script or `--hook`).
- **REST API** (`reelforge/api.py`, stdlib `http.server` only):
  `GET /health`, `POST /parse`, `/subtitles`, `/shots`, `/viral-score`;
  `reelforge serve` command.
- **Web demo UI** (`web/`): static dark-UI page calling the API, with a
  graceful offline message; served by the API at `/`.
- **TTS provider adapters** (`reelforge/tts.py`): abstract provider
  interface, silent local stub provider, registry, per-speaker synthesis.
- **On-chain provenance** (`reelforge/provenance.py`): SHA-256 content
  fingerprinting, signed (HMAC) provenance manifests, verification;
  `reelforge provenance create|verify` CLI commands.
- **Solidity contracts** (`contracts/`): `CreatorRegistry.sol` and
  `RoyaltySplitter.sol` (no external dependencies), Hardhat config and
  deploy script. **Unaudited, testnet-ready only.**
- **Docker**: `Dockerfile` + `docker-compose.yml` running the API server.
- **Examples**: `examples/documentary.json`, `examples/mystery.json`.
- **Docs**: `docs/ARCHITECTURE.md`, `docs/BLOCKCHAIN.md`, GitHub issue/PR
  templates, expanded README with feature matrix and API docs.

## [0.1.0] - 2026-12-31

### Added
- Initial release: Hindi/Indic story-script parsing and validation,
  per-character colour-coded SRT/ASS subtitles with timing estimation,
  scene shot lists, horror/documentary/mystery beat-sheet templates,
  FFmpeg render-command builder, CLI, tests, CI, MIT license.
