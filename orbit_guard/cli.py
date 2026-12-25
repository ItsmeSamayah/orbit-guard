from __future__ import annotations
import argparse, json, os, sys
from decimal import Decimal
from pathlib import Path
from .ledger import Ledger
from .models import Envelope, Intent
from .preflight import preflight
from . import stellar_client as sc

HOME = Path(os.environ.get("ORBIT_GUARD_HOME", ".orbit-guard"))

def ledger():
    HOME.mkdir(parents=True, exist_ok=True)
    return Ledger(str(HOME / "ledger.db"))

def keys_path(): return HOME / "keys.json"  # testnet secrets, gitignored, never printed

def load_keys():
    return json.loads(keys_path().read_text()) if keys_path().exists() else {}

def save_keys(k):
    HOME.mkdir(parents=True, exist_ok=True)
    keys_path().write_text(json.dumps(k, indent=2))
    try: os.chmod(keys_path(), 0o600)
    except OSError: pass

def run_preflight(led, row, source_pub):
    env = led.envelope(row["envelope"])
    intent = Intent(row["envelope"], row["destination"], row["amount"], row["task_id"],
                    row["idempotency_key"], row["memo"] or "", row["asset"])
    dest = sc.account(intent.destination)
    prior = led.intent_by_key(intent.idempotency_key)
    return preflight(intent, env, network="testnet",
                     source_balance_xlm=sc.native_balance_xlm(source_pub),
                     destination_exists=dest is not None,
                     destination_trustlines=sc.trustlines(intent.destination),
                     spent_today_xlm=led.spent_today(intent.envelope),
                     key_already_paid=bool(prior and prior["status"] == "paid" and prior["id"] != row["id"]))

def main(argv=None):
    p = argparse.ArgumentParser(prog="orbit-guard",
        description="Preflight + budget envelopes for agent payments on Stellar (testnet).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create a fresh testnet treasury keypair (secret stays local) + Friendbot fund it")
    e = sub.add_parser("envelope"); es = e.add_subparsers(dest="ecmd", required=True)
    ec = es.add_parser("create"); ec.add_argument("name")
    ec.add_argument("--daily-cap", required=True); ec.add_argument("--per-payment-cap", required=True)
    ec.add_argument("--allow", action="append", default=[], help="allowlisted destination public key (repeatable)")
    ec.add_argument("--auto-approve-under", default="0")
    es.add_parser("list")
    pr = sub.add_parser("propose"); pr.add_argument("--envelope", required=True)
    pr.add_argument("--to", required=True); pr.add_argument("--amount", required=True)
    pr.add_argument("--task", required=True); pr.add_argument("--key", required=True)
    pr.add_argument("--memo", default=""); pr.add_argument("--asset", default="native")
    for name in ("preflight", "pay"):
        q = sub.add_parser(name); q.add_argument("intent_id", type=int)
        if name == "pay": q.add_argument("--approve", action="store_true", help="human approval (required unless under auto-approve threshold)")
    sub.add_parser("receipts")
    ex = sub.add_parser("export"); ex.add_argument("--format", choices=["json", "csv"], default="json")
    sub.add_parser("demo", help="full end-to-end testnet story: fund, pay, over-cap refusal, duplicate refusal, audit export")
    a = p.parse_args(argv)
    led = ledger()

    if a.cmd == "init":
        from stellar_sdk import Keypair
        k = load_keys()
        if "treasury" not in k:
            kp = Keypair.random()
            k["treasury"] = {"public": kp.public_key, "secret": kp.secret}
            save_keys(k)
        pub = k["treasury"]["public"]
        if sc.account(pub) is None:
            print("Friendbot funding tx:", sc.friendbot_fund(pub))
        print("Treasury (testnet):", pub)
        print("Balance:", sc.native_balance_xlm(pub), "XLM")
        return 0
    if a.cmd == "envelope" and a.ecmd == "create":
        led.add_envelope(Envelope(a.name, a.daily_cap, a.per_payment_cap, a.allow, a.auto_approve_under))
        print(f"Envelope '{a.name}': daily {a.daily_cap} XLM, per-payment {a.per_payment_cap} XLM, allowlist {len(a.allow)}")
        return 0
    if a.cmd == "envelope":
        for env in led.envelopes(): print(env)
        return 0
    if a.cmd == "propose":
        if led.intent_by_key(a.key):
            print(f"REFUSED: idempotency key '{a.key}' already exists — a retry can never double-pay.")
            return 2
        iid = led.add_intent(Intent(a.envelope, a.to, a.amount, a.task, a.key, a.memo, a.asset))
        print(f"Intent #{iid} proposed. Run: orbit-guard preflight {iid}")
        return 0
    if a.cmd in ("preflight", "pay"):
        row = led.intent(a.intent_id)
        if not row: print("No such intent."); return 2
        if row["status"] == "paid":
            print(f"Already paid. tx: {row['tx_hash']}"); return 0
        k = load_keys()
        if "treasury" not in k: print("Run `orbit-guard init` first."); return 2
        report = run_preflight(led, row, k["treasury"]["public"])
        print(report.render())
        if not report.passed:
            led.record_preflight(row["id"], report.to_dict(), "refused")
            return 3
        led.record_preflight(row["id"], report.to_dict(), "preflight_passed")
        if a.cmd == "preflight": return 0
        env = led.envelope(row["envelope"])
        auto = Decimal(row["amount"]) <= Decimal(env.auto_approve_under_xlm or "0")
        if not (a.approve or auto):
            print("Preflight passed. Human approval required: re-run with --approve")
            return 4
        if row["asset"] != "native":
            print("v1 pays native XLM only; non-native intent preflighted but not paid.")
            return 5
        try:
            tx = sc.pay_native(k["treasury"]["secret"], row["destination"], row["amount"], row["memo"] or "")
        except Exception as exc:
            led.mark_failed(row["id"]); print("Submit failed:", exc); return 6
        led.mark_paid(row["id"], tx)
        print(f"PAID {row['amount']} XLM  tx: {tx}")
        print(f"Explorer: https://stellar.expert/explorer/testnet/tx/{tx}")
        return 0
    if a.cmd == "receipts":
        for r in led.rows():
            print(f"#{r['id']} [{r['status']}] {r['amount']} XLM task={r['task_id']} key={r['idempotency_key']} tx={r['tx_hash'] or '-'}")
        return 0
    if a.cmd == "export":
        print(led.export_json() if a.format == "json" else led.export_csv())
        return 0
    if a.cmd == "demo":
        from .demo import run_demo
        return run_demo()
    return 0

if __name__ == "__main__":
    sys.exit(main())
