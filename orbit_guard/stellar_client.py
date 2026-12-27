from __future__ import annotations
import http.client, json, time, urllib.request, urllib.error
from decimal import Decimal

HORIZON = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"

def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "orbit-guard/1.0"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError:
            raise
        except (http.client.IncompleteRead, http.client.RemoteDisconnected,
                TimeoutError, ConnectionError, urllib.error.URLError):
            if attempt == 5:
                raise
            time.sleep(1.5 * (attempt + 1))

def account(public_key):
    """Return Horizon account dict, or None if the account does not exist."""
    try:
        return _get(f"{HORIZON}/accounts/{public_key}")
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise

def native_balance_xlm(public_key) -> Decimal:
    acct = account(public_key)
    if not acct: return Decimal("0")
    for b in acct.get("balances", []):
        if b.get("asset_type") == "native":
            return Decimal(b["balance"])
    return Decimal("0")

def trustlines(public_key):
    acct = account(public_key)
    if not acct: return []
    return [f"{b['asset_code']}:{b['asset_issuer']}" for b in acct.get("balances", [])
            if b.get("asset_type") not in ("native", "liquidity_pool_shares")]

def friendbot_fund(public_key) -> str:
    """Fund a fresh testnet account. Returns the real transaction hash."""
    data = _get(f"{FRIENDBOT}/?addr={public_key}", timeout=60)
    return data["hash"]

def pay_native(secret: str, destination: str, amount_xlm: str, memo: str = "") -> str:
    """Sign + submit one native payment on testnet. Returns tx hash.
    The secret is used in memory only and never written anywhere."""
    from stellar_sdk import Keypair, Server, Network, TransactionBuilder, Asset, TextMemo
    kp = Keypair.from_secret(secret)
    server = Server(HORIZON)
    source = server.load_account(kp.public_key)
    builder = (TransactionBuilder(source_account=source,
               network_passphrase=Network.TESTNET_NETWORK_PASSPHRASE,
               base_fee=100)
               .append_payment_op(destination=destination, asset=Asset.native(),
                                  amount=str(amount_xlm)))
    if memo:
        builder = builder.add_memo(TextMemo(memo[:28]))
    tx = builder.set_timeout(180).build()
    tx.sign(kp)
    resp = server.submit_transaction(tx)
    return resp["hash"]
