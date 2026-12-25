# AGENTS.md — Orbit Guard
Run: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m orbit_guard demo`
Tests: `.venv/bin/python -m unittest discover -s tests -v`
Network: Stellar testnet only (Horizon https://horizon-testnet.stellar.org, Friendbot funding).
Secrets: demo generates fresh testnet keys into gitignored `.orbit-guard/keys.json`; never commit or print them.
Evidence: examples/evidence.json (real testnet tx hashes), examples/demo-output.txt, examples/audit-export.json.
