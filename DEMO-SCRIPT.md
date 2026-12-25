# Orbit Guard — demo script (judge walkthrough, ~3 minutes; video optional)

1. (0:00) Problem, one line: "Agents retry. Retries double-pay. Budgets blow.
   Orbit Guard is the preflight layer that runs before any Stellar payment is signed."
2. (0:20) Clone + one command: `python -m orbit_guard demo`. Point at treasury +
   merchant testnet accounts being Friendbot-funded live (real tx hashes print).
3. (0:50) Envelope: research-agent capped 50/day, 20/payment, merchant allowlist.
   Payment 1 (3 XLM) — show the 13-check PREFLIGHT PASS report, then PAID + tx hash.
   Open the explorer link; hash verifies on testnet.
4. (1:40) The refusals — the heart of the demo: 25 XLM over-cap payment REFUSED
   before signing (per_payment_cap XX); duplicate idempotency key REFUSED
   ("a retry can never double-pay"). Nothing was signed either time.
5. (2:20) Second legitimate payment (2 XLM) pays; audit ledger export shows every
   proposal, refusal and payment with task IDs and tx hashes (JSON/CSV).
6. (2:45) Close: "Testnet v1, MIT, 18 offline unit tests. Mainnet + x402 endpoint
   are the documented next steps — the guardrail core is what runs today."
Screenshots fallback: examples/demo-output.txt is the full real run.
