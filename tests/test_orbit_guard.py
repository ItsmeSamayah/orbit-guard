import json, tempfile, unittest
from decimal import Decimal
from orbit_guard.ledger import Ledger
from orbit_guard.models import Envelope, Intent
from orbit_guard.preflight import preflight

DEST = "G" + "A"*55  # format-shaped; replaced below if SDK present
try:
    from stellar_sdk import Keypair
    DEST = Keypair.random().public_key
    OTHER = Keypair.random().public_key
except Exception:
    OTHER = "G" + "B"*55

ENV = Envelope("research-agent", "50", "20", [DEST], "5")
def intent(**kw):
    base = dict(envelope="research-agent", destination=DEST, amount_xlm="3",
                task_id="research-001", idempotency_key="pay-0001", memo="hi")
    base.update(kw); return Intent(**base)
def run(i, env=ENV, **kw):
    d = dict(network="testnet", source_balance_xlm=Decimal("10000"),
             destination_exists=True, spent_today_xlm=Decimal("0"))
    d.update(kw); return preflight(i, env, **d)
def failed(report): return {c.name for c in report.checks if not c.passed}

class PreflightTests(unittest.TestCase):
    def test_happy_path_passes(self): self.assertTrue(run(intent()).passed)
    def test_mainnet_refused(self): self.assertIn("network", failed(run(intent(), network="public")))
    def test_over_per_payment_cap(self): self.assertIn("per_payment_cap", failed(run(intent(amount_xlm="25"))))
    def test_over_daily_cap(self):
        self.assertIn("daily_cap", failed(run(intent(amount_xlm="10"), spent_today_xlm=Decimal("45"))))
    def test_allowlist_blocks_stranger(self):
        self.assertIn("allowlist", failed(run(intent(destination=OTHER))))
    def test_unfunded_destination(self):
        self.assertIn("destination_exists", failed(run(intent(), destination_exists=False)))
    def test_bad_destination_format(self):
        self.assertIn("destination_format", failed(run(intent(destination="not-a-key"))))
    def test_zero_and_negative_amount(self):
        self.assertIn("amount", failed(run(intent(amount_xlm="0"))))
        self.assertIn("amount", failed(run(intent(amount_xlm="-5"))))
    def test_balance_must_cover_reserve(self):
        self.assertIn("balance", failed(run(intent(amount_xlm="20"), source_balance_xlm=Decimal("20.5"))))
    def test_replay_key_refused(self):
        self.assertIn("idempotency_key", failed(run(intent(), key_already_paid=True)))
    def test_missing_envelope(self): self.assertIn("envelope", failed(run(intent(), env=None)))
    def test_trustline_required_for_issued_asset(self):
        i = intent(asset="USD:GISSUER")
        self.assertIn("trustline", failed(run(i)))
        self.assertTrue(run(i, destination_trustlines=["USD:GISSUER"]).passed)
    def test_long_memo_refused(self): self.assertIn("memo", failed(run(intent(memo="x"*29))))
    def test_report_renders(self): self.assertIn("PREFLIGHT PASS", run(intent()).render())

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.led = Ledger(f"{self.tmp.name}/l.db")
        self.led.add_envelope(ENV)
    def tearDown(self): self.tmp.cleanup()
    def test_envelope_roundtrip(self):
        e = self.led.envelope("research-agent")
        self.assertEqual(e.daily_cap_xlm, "50"); self.assertEqual(e.allowlist, [DEST])
    def test_duplicate_key_rejected_by_db(self):
        self.led.add_intent(intent())
        with self.assertRaises(Exception): self.led.add_intent(intent())
    def test_spent_today_counts_paid_only(self):
        a = self.led.add_intent(intent()); b = self.led.add_intent(intent(idempotency_key="pay-0002"))
        self.led.mark_paid(a, "abc123")
        self.assertEqual(self.led.spent_today("research-agent"), Decimal("3"))
    def test_export_json_and_csv(self):
        iid = self.led.add_intent(intent()); self.led.mark_paid(iid, "deadbeef")
        data = json.loads(self.led.export_json())
        self.assertEqual(data["intents"][0]["tx_hash"], "deadbeef")
        self.assertIn("deadbeef", self.led.export_csv())

if __name__ == "__main__": unittest.main()
