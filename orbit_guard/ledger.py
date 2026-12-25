from __future__ import annotations
import sqlite3, json, csv, io
from datetime import date
from decimal import Decimal
from .models import Envelope, Intent

SCHEMA = """
CREATE TABLE IF NOT EXISTS envelopes(name TEXT PRIMARY KEY, daily_cap TEXT, per_payment_cap TEXT, allowlist TEXT, auto_approve_under TEXT);
CREATE TABLE IF NOT EXISTS intents(id INTEGER PRIMARY KEY AUTOINCREMENT, envelope TEXT, destination TEXT, amount TEXT, task_id TEXT, idempotency_key TEXT UNIQUE, memo TEXT, asset TEXT, status TEXT DEFAULT 'proposed', tx_hash TEXT, preflight TEXT, created TEXT DEFAULT (datetime('now')));
"""
class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path); self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA); self.db.commit()
    def add_envelope(self, e: Envelope):
        self.db.execute("INSERT OR REPLACE INTO envelopes VALUES (?,?,?,?,?)",
            (e.name, e.daily_cap_xlm, e.per_payment_cap_xlm, json.dumps(e.allowlist), e.auto_approve_under_xlm))
        self.db.commit()
    def envelope(self, name):
        r = self.db.execute("SELECT * FROM envelopes WHERE name=?", (name,)).fetchone()
        if not r: return None
        return Envelope(r["name"], r["daily_cap"], r["per_payment_cap"], json.loads(r["allowlist"]), r["auto_approve_under"])
    def envelopes(self):
        return [self.envelope(r["name"]) for r in self.db.execute("SELECT name FROM envelopes ORDER BY name")]
    def add_intent(self, i: Intent) -> int:
        cur = self.db.execute(
            "INSERT INTO intents(envelope,destination,amount,task_id,idempotency_key,memo,asset) VALUES (?,?,?,?,?,?,?)",
            (i.envelope, i.destination, i.amount_xlm, i.task_id, i.idempotency_key, i.memo, i.asset))
        self.db.commit(); return cur.lastrowid
    def intent_by_key(self, key):
        return self.db.execute("SELECT * FROM intents WHERE idempotency_key=?", (key,)).fetchone()
    def intent(self, iid):
        return self.db.execute("SELECT * FROM intents WHERE id=?", (iid,)).fetchone()
    def spent_today(self, envelope) -> Decimal:
        rows = self.db.execute(
            "SELECT amount FROM intents WHERE envelope=? AND status='paid' AND date(created)=date('now')",
            (envelope,)).fetchall()
        return sum((Decimal(r["amount"]) for r in rows), Decimal("0"))
    def record_preflight(self, iid, report_dict, status):
        self.db.execute("UPDATE intents SET preflight=?, status=? WHERE id=?",
                        (json.dumps(report_dict), status, iid)); self.db.commit()
    def mark_paid(self, iid, tx_hash):
        self.db.execute("UPDATE intents SET status='paid', tx_hash=? WHERE id=?", (tx_hash, iid)); self.db.commit()
    def mark_failed(self, iid):
        self.db.execute("UPDATE intents SET status='failed' WHERE id=?", (iid,)); self.db.commit()
    def rows(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM intents ORDER BY id")]
    def export_json(self):
        return json.dumps({"envelopes": [vars(e) for e in self.envelopes()], "intents": self.rows()}, indent=2)
    def export_csv(self):
        rows = self.rows(); out = io.StringIO()
        if rows:
            w = csv.DictWriter(out, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        return out.getvalue()
