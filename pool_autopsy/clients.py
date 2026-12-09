"""Data clients: CoinGecko onchain API + read-only Solana JSON-RPC.

CoinGecko modes (key from env only, never committed):
  pro/Analyst : https://pro-api.coingecko.com/api/v3/onchain/...  header x-cg-pro-api-key
  demo        : https://api.coingecko.com/api/v3/onchain/...      header x-cg-demo-api-key
No key: falls back to the keyless GeckoTerminal public API (the onchain
engine behind CoinGecko's onchain data) and labels the source honestly as
"geckoterminal-public" — it never claims CoinGecko-key usage it did not make.

Solana: public JSON-RPC, read-only methods only (getAccountInfo,
getTokenLargestAccounts, getTokenSupply). No wallet, no signing, no funds.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

from .models import PoolSnapshot

Transport = Callable[[str, dict, Optional[bytes]], dict]


def _http_transport(url: str, headers: dict, body: Optional[bytes]) -> dict:
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method="POST" if body else "GET")
    with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310 (https URLs only below)
        return json.loads(resp.read().decode("utf-8"))


class CoinGeckoOnchain:
    def __init__(self, api_key: Optional[str] = None, plan: str = "pro",
                 transport: Transport = _http_transport):
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY") or None
        self.plan = (plan or os.environ.get("COINGECKO_PLAN", "pro")).lower()
        self.transport = transport
        if self.api_key and self.plan == "demo":
            self.base, self.header = "https://api.coingecko.com/api/v3/onchain", "x-cg-demo-api-key"
            self.label = "coingecko-demo"
        elif self.api_key:
            self.base, self.header = "https://pro-api.coingecko.com/api/v3/onchain", "x-cg-pro-api-key"
            self.label = "coingecko-pro"
        else:
            self.base, self.header = "https://api.geckoterminal.com/api/v2", None
            self.label = "geckoterminal-public(no-key-fallback)"

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {"Accept": "application/json", "User-Agent": "pool-autopsy/0.1"}
        if self.header and self.api_key:
            headers[self.header] = self.api_key
        return self.transport(url, headers, None)

    def new_solana_pools(self, pages: int = 1) -> list[PoolSnapshot]:
        out: list[PoolSnapshot] = []
        for page in range(1, pages + 1):
            payload = self._get("/networks/solana/new_pools",
                                {"page": page, "include": "base_token,dex"})
            out.extend(parse_pools(payload, f"{self.label}:onchain/networks/solana/new_pools"))
        return out

    def token_pools(self, mint: str) -> list[PoolSnapshot]:
        payload = self._get(f"/networks/solana/tokens/{mint}/pools",
                            {"page": 1, "include": "base_token,dex"})
        return parse_pools(payload, f"{self.label}:onchain/networks/solana/tokens/{{mint}}/pools")


def _num(v: Any) -> Optional[float]:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def parse_pools(payload: dict, source: str) -> list[PoolSnapshot]:
    """Normalize GeckoTerminal/CoinGecko-onchain JSON:API pool objects."""
    included = {(i.get("type"), i.get("id")): i for i in payload.get("included", [])}
    snaps = []
    for item in payload.get("data", []):
        attr = item.get("attributes", {}) or {}
        rel = item.get("relationships", {}) or {}
        base_ref = (rel.get("base_token", {}).get("data") or {})
        dex_ref = (rel.get("dex", {}).get("data") or {})
        base = included.get(("token", base_ref.get("id")), {}).get("attributes", {})
        dex = included.get(("dex", dex_ref.get("id")), {}).get("attributes", {})
        base_id = base_ref.get("id", "")  # shape: "solana_<mint>"
        mint = base.get("address") or (base_id.split("_", 1)[1] if "_" in base_id else base_id)
        txns = (attr.get("transactions") or {}).get("h24") or {}
        snaps.append(PoolSnapshot(
            pool_address=attr.get("address") or item.get("id", ""),
            base_symbol=base.get("symbol") or (attr.get("name", "?").split("/")[0].strip()),
            base_mint=mint,
            dex=dex.get("name") or dex_ref.get("id", "unknown-dex"),
            source=source,
            reserve_usd=_num(attr.get("reserve_in_usd")),
            volume_h24_usd=_num((attr.get("volume_usd") or {}).get("h24")),
            fdv_usd=_num(attr.get("fdv_usd")),
            price_usd=_num(attr.get("base_token_price_usd")),
            price_change_h1_pct=_num((attr.get("price_change_percentage") or {}).get("h1")),
            price_change_h24_pct=_num((attr.get("price_change_percentage") or {}).get("h24")),
            txns_h24_buys=txns.get("buys"),
            txns_h24_sells=txns.get("sells"),
            pool_created_at=attr.get("pool_created_at"),
        ))
    return snaps


class SolanaRPC:
    """Read-only Solana checks. There is deliberately no signing code path."""

    def __init__(self, url: Optional[str] = None, transport: Transport = _http_transport,
                 sleep=time.sleep):
        self.url = url or os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
        self.transport = transport
        self.sleep = sleep
        self.label = "solana-json-rpc:getAccountInfo/getTokenLargestAccounts/getTokenSupply"
        self._mint_cache: dict[str, tuple] = {}

    def _call(self, method: str, params: list) -> Any:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        # Public RPC rate-limits heavy calls (observed HTTP 429 on
        # getTokenLargestAccounts): bounded backoff retry, then abstain.
        for attempt in range(3):
            try:
                payload = self.transport(self.url, {"Content-Type": "application/json"}, body)
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 503) or attempt == 2:
                    raise
                self.sleep(1.5 * (attempt + 1))
        if "error" in payload:
            raise RuntimeError(f"Solana RPC {method} error: {payload['error']}")
        return payload.get("result")

    def enrich(self, snap: PoolSnapshot) -> PoolSnapshot:
        """Add mint/freeze authority + top-10 holder share. Failures leave
        fields None so the scorer abstains instead of guessing. Results are
        cached per mint within a run (the same mint often has several pools)."""
        snap.rpc_source = self.label
        if snap.base_mint in self._mint_cache:
            (snap.mint_authority_active, snap.freeze_authority_active,
             snap.top10_holder_share_pct) = self._mint_cache[snap.base_mint]
            return snap
        try:
            info = self._call("getAccountInfo",
                              [snap.base_mint, {"encoding": "jsonParsed"}])
            parsed = (((info or {}).get("value") or {}).get("data") or {}).get("parsed") or {}
            mint_info = parsed.get("info") or {}
            if "mintAuthority" in mint_info:
                snap.mint_authority_active = mint_info["mintAuthority"] is not None
            if "freezeAuthority" in mint_info:
                snap.freeze_authority_active = mint_info["freezeAuthority"] is not None
        except Exception:
            pass
        try:
            supply = self._call("getTokenSupply", [snap.base_mint])
            total = _num(((supply or {}).get("value") or {}).get("uiAmount"))
            self.sleep(0.35)  # heaviest call; stay under public RPC rate limits
            largest = self._call("getTokenLargestAccounts", [snap.base_mint])
            accounts = ((largest or {}).get("value") or [])[:10]
            held = sum(_num(a.get("uiAmount")) or 0.0 for a in accounts)
            if total and total > 0 and accounts:
                snap.top10_holder_share_pct = round(100.0 * held / total, 2)
        except Exception:
            pass
        self._mint_cache[snap.base_mint] = (
            snap.mint_authority_active, snap.freeze_authority_active,
            snap.top10_holder_share_pct)
        return snap
