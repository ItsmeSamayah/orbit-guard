"""One-command end-to-end demo on Stellar testnet. Fresh keys, real txs, real refusals."""
from __future__ import annotations
import json
from .cli import HOME, ledger, load_keys, save_keys, run_preflight
from .models import Envelope, Intent
from . import stellar_client as sc

def run_demo() -> int:
    from stellar_sdk import Keypair
    led = ledger(); k = load_keys()
    evidence = {}
    for role in ("treasury", "merchant"):
        if role not in k:
            kp = Keypair.random()
            k[role] = {"public": kp.public_key, "secret": kp.secret}
            save_keys(k)
        pub = k[role]["public"]
        if sc.account(pub) is None:
            evidence[f"{role}_funding_tx"] = sc.friendbot_fund(pub)
            print(f"{role} funded by Friendbot, tx {evidence[f'{role}_funding_tx']}")
        print(f"{role}: {pub}  balance {sc.native_balance_xlm(pub)} XLM")
    merchant = k["merchant"]["public"]
    led.add_envelope(Envelope("research-agent", "50", "20", [merchant], "5"))
    print("\nEnvelope research-agent: daily 50 XLM, per-payment 20 XLM, allowlist=[merchant], auto-approve <=5")

    def attempt(amount, task, key, memo=""):
        if led.intent_by_key(key):
            print(f"\nREFUSED before signing: idempotency key '{key}' already used — replay can never double-pay.")
            return None
        iid = led.add_intent(Intent("research-agent", merchant, amount, task, key, memo))
        row = led.intent(iid)
        report = run_preflight(led, row, k["treasury"]["public"])
        print("\n" + report.render())
        if not report.passed:
            led.record_preflight(iid, report.to_dict(), "refused"); return None
        led.record_preflight(iid, report.to_dict(), "preflight_passed")
        tx = sc.pay_native(k["treasury"]["secret"], merchant, amount, memo)
        led.mark_paid(iid, tx)
        print(f"PAID {amount} XLM  tx: {tx}\nExplorer: https://stellar.expert/explorer/testnet/tx/{tx}")
        return tx

    evidence["payment_1_tx"] = attempt("3", "research-001", "demo-pay-001", "orbit-guard demo")
    print("\n--- deliberate over-cap attempt (25 XLM > 20 cap): must be refused ---")
    attempt("25", "research-002", "demo-pay-002")
    print("\n--- deliberate duplicate attempt (same key as payment 1): must be refused ---")
    attempt("3", "research-001", "demo-pay-001")
    print("\n--- second legitimate payment ---")
    evidence["payment_2_tx"] = attempt("2", "research-003", "demo-pay-003", "orbit-guard demo 2")
    (HOME / "evidence.json").write_text(json.dumps(
        {"treasury": k["treasury"]["public"], "merchant": merchant, **evidence}, indent=2))
    print("\nAudit ledger:"); print(led.export_json())
    print("Evidence (public keys + tx hashes only):", HOME / "evidence.json")
    return 0
