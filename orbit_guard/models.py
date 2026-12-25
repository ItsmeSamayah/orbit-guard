from __future__ import annotations
from dataclasses import dataclass, field, asdict
from decimal import Decimal

@dataclass
class Envelope:
    name: str
    daily_cap_xlm: str
    per_payment_cap_xlm: str
    allowlist: list = field(default_factory=list)  # destination public keys; empty = any
    auto_approve_under_xlm: str = "0"

@dataclass
class Intent:
    envelope: str
    destination: str
    amount_xlm: str
    task_id: str
    idempotency_key: str
    memo: str = ""
    asset: str = "native"  # "native" or "CODE:ISSUER"

@dataclass
class Check:
    name: str
    passed: bool
    detail: str

@dataclass
class Report:
    intent: dict
    checks: list
    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)
    def to_dict(self):
        return {"intent": self.intent, "passed": self.passed,
                "checks": [asdict(c) for c in self.checks]}
    def render(self) -> str:
        lines = [f"PREFLIGHT {'PASS' if self.passed else 'REFUSED'}  "
                 f"{self.intent['amount_xlm']} XLM -> {self.intent['destination'][:12]}... "
                 f"task={self.intent['task_id']} key={self.intent['idempotency_key']}"]
        for c in self.checks:
            lines.append(f"  [{'ok' if c.passed else 'XX'}] {c.name}: {c.detail}")
        return "\n".join(lines)
