# Blockchain layer: on-chain provenance & creator royalties

> ⚠️ **Status: unaudited, testnet-ready only.** The contracts in
> `contracts/` have not been audited and have not been deployed to any
> mainnet. Do not hold real value in them. ReelForge is a new project;
> this layer is a working prototype of the flow below, not a production
> royalty system.

## The problem

Independent Hindi/Indic story creators face three linked problems:

1. **Content theft.** A horror reel that travels gets re-uploaded by
   bigger pages, often within hours, with the watermark cropped out.
   Platform reporting is slow and the original creator has to *prove*
   the work is theirs.
2. **No proof of authorship.** A script file on a laptop proves nothing
   about *when* it existed. Screenshots and file timestamps are trivially
   forged.
3. **Royalty splits are informal.** A reel is rarely solo work — writer,
   narrator, whisper/antagonist voice artists, editor, thumbnail artist.
   When money arrives (sponsorship, licensing, tips), splits happen over
   UPI screenshots and memory, if at all.

## The flow

```mermaid
flowchart LR
    A[script.json] --> B[reelforge provenance create]
    C[reel.mp4] --> B
    B --> D[manifest.json<br/>SHA-256 fingerprints<br/>creator + wallet + time]
    D -->|content_hash + metadata URI| E[CreatorRegistry.sol<br/>first registration wins]
    D -.->|pin manifest| F[IPFS metadata<br/>roadmap]
    G[sponsor / licence / tip] --> H[RoyaltySplitter.sol<br/>bps shares fixed at deploy]
    H -->|withdraw / pull payment| I[writer · voice artists · editor]
    E -.->|anyone recomputes hash<br/>and checks owner + date| J[dispute proof]
```

```text
script.json ─┐
             ├─► SHA-256 fingerprint ─► manifest.json ─► content_hash
reel.mp4 ────┘        (provenance.py)                        │
                                                             ▼
                              CreatorRegistry.register(content_hash, ipfs://…)
                                                             │
        payment ─► RoyaltySplitter (5000/3000/2000 bps) ─► each collaborator
                                                             withdraws own share
```

1. **Fingerprint.** `reelforge provenance create script.json --creator
   "…" --wallet 0x… --file reel.mp4 -o manifest.json` hashes the script
   (canonical JSON, so key order/whitespace don't matter) and streams
   every media file through SHA-256 in 1 MiB chunks (large reels are
   never loaded whole), validates the wallet address format, and binds them to the creator identity and a UTC
   timestamp. Optionally the manifest carries an HMAC-SHA256 tag (key via
   environment variable, never a CLI argument).
2. **Register.** The manifest's `content_hash` (a `bytes32`) is registered
   in `CreatorRegistry` from the creator's wallet, with a metadata URI
   pointing at the manifest. First registration wins and can never be
   taken over; only the creator can update the metadata URI.
3. **Verify.** Anyone — a platform trust team, a sponsor, another
   creator — recomputes the file hashes, runs `reelforge provenance
   verify manifest.json`, and checks `verifyOwnership(contentHash,
   creator)` plus the registration timestamp on-chain.
4. **Split royalties.** A `RoyaltySplitter` is deployed per channel or
   per production with collaborator shares in basis points (must sum to
   10,000). Payments sent to it accumulate; each payee withdraws their
   own share (pull-payment pattern, so one blocked payee can't freeze
   the rest).

## Honesty notes

- **HMAC ≠ public-key signature.** The optional manifest signature is a
  shared-secret MAC: tamper-evidence inside the creator's own pipeline.
  The public, third-party-verifiable proof is the on-chain registry entry
  made from the creator's wallet. The manifest itself says this in its
  `signature_note` field.
- **A hash proves existence, not originality.** Registering a stolen
  script's hash first would still be theft; the registry makes the
  *timeline* public and checkable, it does not judge authorship.
- **Gas and UX are real barriers** for the target creators. That is why
  this is testnet-first and why wallet integration (below) matters more
  than contract cleverness.

## Contracts

| Contract | Purpose | Key functions |
|---|---|---|
| `contracts/CreatorRegistry.sol` | Content-hash → creator + metadata URI + timestamp; events; access checks | `register`, `updateMetadataURI`, `verifyOwnership`, `getContent`, `contentsOf` |
| `contracts/RoyaltySplitter.sol` | Basis-point splits among collaborators; pull-payment withdrawals | `receive`, `releasable`, `release`, `payees` |

No external Solidity dependencies. Tooling: `hardhat.config.js`,
`scripts/deploy.js`, `package.json` (Hardhat is a dev-only dependency of
the contracts; the Python toolkit stays dependency-free).

```bash
npm install
npx hardhat compile
PRIVATE_KEY=<throwaway-testnet-key> npx hardhat run scripts/deploy.js --network sepolia
PAYEES=0xWriter,0xVoice,0xEditor SHARES_BPS=5000,3000,2000 \
  npx hardhat run scripts/deploy.js --network polygonAmoy
```

Never commit a private key; never use a mainnet key with this config.

## Roadmap

- [ ] IPFS pinning helper for manifests/metadata (metadata URI today is
      whatever URI the creator supplies)
- [ ] Public testnet deployment (Sepolia / Polygon Amoy) with published
      addresses and a worked end-to-end example
- [ ] Wallet integration in the web demo (connect wallet → register
      content hash → view royalty balance/withdraw)
- [ ] ERC-20 royalty support in the splitter (stablecoin sponsorships)
- [ ] Gasless/relayed registration for creators without crypto
- [ ] Independent security audit before any mainnet deployment
