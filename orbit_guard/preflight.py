from __future__ import annotations
import re
from decimal import Decimal, InvalidOperation
from .models import Check, Report, Intent, Envelope

FEE_XLM = Decimal("0.00001")
RESERVE_XLM = Decimal("1.0")  # keep at least this in the source account after paying
TASK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{3,127}$")

def valid_public_key(k: str) -> bool:
    try:
        from stellar_sdk import StrKey
        return bool(StrKey.is_valid_ed25519_public_key(k))
    except Exception:
        return bool(re.fullmatch(r"G[A-Z2-7]{55}", k or ""))

def preflight(intent: Intent, envelope: Envelope | None, *, network: str,
              source_balance_xlm, destination_exists: bool,
              destination_trustlines=(), spent_today_xlm=Decimal("0"),
              key_already_paid: bool = False) -> Report:
    """Deterministic checks. Nothing is signed here. All money in Decimal XLM."""
    c = []
    c.append(Check("network", network == "testnet",
                   f"network={network} (Orbit Guard v1 pays on testnet only)"))
    c.append(Check("envelope", envelope is not None,
                   f"envelope '{intent.envelope}' {'found' if envelope else 'NOT FOUND'}"))
    try:
        amount = Decimal(str(intent.amount_xlm)); amount_ok = amount > 0
    except (InvalidOperation, ValueError):
        amount = Decimal("0"); amount_ok = False
    c.append(Check("amount", amount_ok, f"amount={intent.amount_xlm} XLM must be > 0"))
    dest_ok = valid_public_key(intent.destination)
    c.append(Check("destination_format", dest_ok,
                   "destination is a valid Stellar public key" if dest_ok else "destination is NOT a valid Stellar public key"))
    c.append(Check("destination_exists", bool(destination_exists),
                   "destination account exists on testnet" if destination_exists else "destination account does not exist (unfunded)"))
    if intent.asset == "native":
        c.append(Check("trustline", True, "native XLM needs no trustline"))
    else:
        ok = intent.asset in set(destination_trustlines)
        c.append(Check("trustline", ok,
                       f"destination {'has' if ok else 'LACKS'} trustline for {intent.asset}"))
    if envelope is not None and amount_ok:
        per = Decimal(envelope.per_payment_cap_xlm)
        c.append(Check("per_payment_cap", amount <= per,
                       f"{amount} XLM vs per-payment cap {per} XLM"))
        daily = Decimal(envelope.daily_cap_xlm)
        c.append(Check("daily_cap", spent_today_xlm + amount <= daily,
                       f"spent today {spent_today_xlm} + {amount} vs daily cap {daily} XLM"))
        if envelope.allowlist:
            ok = intent.destination in envelope.allowlist
            c.append(Check("allowlist", ok,
                           "destination is allowlisted" if ok else "destination NOT in envelope allowlist"))
        else:
            c.append(Check("allowlist", True, "no allowlist set (any destination)"))
    bal = Decimal(str(source_balance_xlm))
    need = amount + FEE_XLM + RESERVE_XLM
    c.append(Check("balance", bal >= need,
                   f"source balance {bal} XLM, need amount+fee+reserve = {need} XLM"))
    c.append(Check("task_id", bool(TASK_RE.match(intent.task_id or "")),
                   f"task_id '{intent.task_id}' format"))
    c.append(Check("idempotency_key", bool(KEY_RE.match(intent.idempotency_key or "")) and not key_already_paid,
                   "key already PAID — replay refused, this payment can never double-pay"
                   if key_already_paid else f"key '{intent.idempotency_key}' unused"))
    memo_ok = len((intent.memo or "").encode()) <= 28
    c.append(Check("memo", memo_ok, f"memo {len((intent.memo or '').encode())}/28 bytes"))
    return Report(intent=vars(intent), checks=c)
