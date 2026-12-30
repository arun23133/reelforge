# Security policy

## Reporting

Please report security issues privately via GitHub Security Advisories
("Report a vulnerability" on the repository's Security tab) rather than
a public issue. Include the affected file/endpoint and a minimal
reproduction. ReelForge is maintained by a solo creator; expect a
best-effort response, not an SLA.

## Known security posture (read before deploying)

- **Contracts are unaudited and testnet-only.** `CreatorRegistry` and
  `RoyaltySplitter` have not had an independent audit. Do not deploy
  them to mainnet or hold real value in them.
- **The REST API has no authentication or rate limiting.** It is a
  local/dev server. Request bodies are size-capped
  (`REELFORGE_MAX_BODY_BYTES`, default 1 MiB), but anyone who can reach
  the port can call every endpoint. Put it behind your own auth/reverse
  proxy before exposing it.
- **Manifest HMAC is not a public-key signature.** It is shared-secret
  tamper evidence; public proof is the on-chain registry entry. Keys
  are read from environment variables only (`--signing-key-env`), never
  from CLI arguments.
- **Never commit keys.** Hardhat reads `PRIVATE_KEY` from the
  environment; use a throwaway testnet key only.
