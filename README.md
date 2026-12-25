# Orbit Guard — preflight + budget envelopes for agent payments on Stellar

**The dry-run safety layer an AI agent (or its human) runs before any Stellar
payment is signed.** Orbit Guard proves a payment is affordable, allowed,
non-duplicate and correctly addressed — then pays exactly once and produces a
verifiable receipt. Refusals are first-class: an over-cap payment and a
duplicate payment are blocked *before* signing, and the audit ledger shows why.

Built for **Stellar Hacks: Full Orbit** (Dec 2026). Testnet only in v1.

## Who it is for

Anyone wiring an AI agent to Stellar payments (x402/MPP-style agent commerce,
pay-per-task crews, API metering) who fears the three classic agent-money
accidents: **double-pay on retry, blown budget, wrong/unfunded destination.**
Orbit Guard is the guardrail you install before the agent gets a wallet.

## How to run (one command demo)

Requires Python 3.10+ and internet (Stellar testnet + Friendbot). No secrets
needed — the demo generates fresh testnet keys locally.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m orbit_guard demo
```

The demo: creates treasury + merchant testnet accounts, funds them via
Friendbot, creates a capped envelope (`research-agent`: 50 XLM/day,
20 XLM/payment, merchant allowlist), pays 3 XLM, **refuses** a 25 XLM
over-cap payment, **refuses** a duplicate idempotency key, pays 2 XLM, and
prints the full audit ledger. Real output: `examples/demo-output.txt`.

## CLI

```bash
python -m orbit_guard init                      # fresh testnet treasury + Friendbot funding
python -m orbit_guard envelope create research-agent --daily-cap 50 --per-payment-cap 20 --allow G...MERCHANT --auto-approve-under 5
python -m orbit_guard propose --envelope research-agent --to G... --amount 3 --task research-001 --key pay-0001 --memo "api credits"
python -m orbit_guard preflight 1               # 13 deterministic checks, nothing signed
python -m orbit_guard pay 1 --approve           # sign + submit once, record tx hash
python -m orbit_guard receipts
python -m orbit_guard export --format json      # or csv — full audit ledger
```

## Preflight checks (all must pass before signing)

Network is testnet · envelope exists · amount > 0 · destination is a valid
Stellar public key · destination account exists (funded) · trustline present
for issued assets · per-payment cap · daily cap (paid-today + amount) ·
merchant allowlist · source balance covers amount + fee + 1 XLM reserve ·
task ID format · idempotency key unused (a paid key can never pay again) ·
memo ≤ 28 bytes. Money math is `Decimal`, never float.

## Verified testnet evidence (25 Dec 2026)

| Step | Transaction |
|---|---|
| Treasury funded (Friendbot) | [`769e8e72…c0a9`](https://stellar.expert/explorer/testnet/tx/769e8e724cce3c6d547ce8c72c917d684d16db4bb1913edeaea1567bde61c0a9) |
| Merchant funded (Friendbot) | [`cd87fed6…7f51`](https://stellar.expert/explorer/testnet/tx/cd87fed6157a5a6193ea168a7cfca490779e0d06d93e912b7c5946c2d3c27f51) |
| Payment 1 — 3 XLM, task research-001 | [`fe14a4dc…867d`](https://stellar.expert/explorer/testnet/tx/fe14a4dc9d67c30e0172c5934d77120bb88d292602b4ce123a518f88d55d867d) |
| Payment 2 — 2 XLM, task research-003 | [`65a813a0…6b5`](https://stellar.expert/explorer/testnet/tx/65a813a00920d5465c006568af3059d3cff7412d5f08b90e7ad70164aadf46b5) |

Treasury `GACKOFLNCOAMA43YUU7XJYLM2VHWU3VSZXX6CXFXRGZPJAUQ4FNNX33W` ·
Merchant `GCL4RWONC65E5ZXTH3PX57HA6WD6BFMXU3R2NQWKEFTOURTTMOAWXDUF`.
All four verified `successful=true` on Horizon testnet. Machine-readable:
`examples/evidence.json`, audit export: `examples/audit-export.json`.

## Architecture

```
orbit_guard/
  models.py          Envelope / Intent / Check / Report dataclasses
  preflight.py       pure deterministic checks (unit-tested, no network)
  ledger.py          SQLite: envelopes, intents, idempotency keys, receipts, export
  stellar_client.py  Horizon testnet reads, Friendbot, sign+submit (secret in memory only)
  cli.py             init / envelope / propose / preflight / pay / receipts / export / demo
  demo.py            one-command end-to-end story
tests/               18 unit tests (every preflight rule, pass + fail; ledger; export)
```

State lives in `.orbit-guard/` (gitignored): `ledger.db`, `keys.json`
(testnet secrets, mode 0600, never printed, never committed), `evidence.json`.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v   # 18 tests, offline
```

## Honest limits (what is NOT done)

- **Testnet only.** Mainnet is deliberately refused by preflight in v1; the
  path is documented (swap Horizon URL + passphrase + real funding) but not enabled.
- Native XLM payments are paid; issued-asset intents are preflighted
  (incl. trustline check) but not yet paid.
- Single treasury key, local SQLite — no multi-sig, no hosted dashboard, no
  x402/MPP protocol endpoint yet. The preflight core is transport-agnostic and
  designed to sit in front of one.
- Secrets are local testnet keys in a gitignored file — fine for testnet,
  not a production key-management story.

## Licence

MIT — see `LICENSE`.
