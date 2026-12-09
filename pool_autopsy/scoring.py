"""Transparent, falsifiable risk rules.

Each rule either fires with cited evidence, passes with cited evidence, or
abstains ("unknown") when its input field is missing. The score is computed
only over evaluated weight, and coverage is reported next to it — a low score
on thin data must never read as "safe".
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

from .models import Autopsy, Finding, PoolSnapshot

# rule -> max risk points. Weights sum to 100.
WEIGHTS = {
    "mint_authority": 18,
    "freeze_authority": 10,
    "liquidity_depth": 18,
    "holder_concentration": 16,
    "fdv_vs_liquidity": 12,
    "volume_churn": 10,
    "sell_pressure": 8,
    "pool_age": 8,
}
assert sum(WEIGHTS.values()) == 100


def _f(rule, verdict, points, claim, evidence):
    return Finding(rule, verdict, points, WEIGHTS[rule], claim, evidence)


def _unknown(rule, field_name, source):
    return _f(rule, "unknown", 0.0,
              f"Cannot evaluate {rule}: `{field_name}` was not returned by the source.",
              {"missing_field": field_name, "source": source})


def _age_hours(iso: Optional[str], now: datetime) -> Optional[float]:
    if not iso:
        return None
    try:
        created = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return max(0.0, (now - created).total_seconds() / 3600.0)


def evaluate(snap: PoolSnapshot, now: Optional[datetime] = None) -> Autopsy:
    now = now or datetime.now(timezone.utc)
    src = snap.source
    findings: list[Finding] = []

    # --- Solana mint / freeze authority (RPC) ---
    if snap.mint_authority_active is None:
        findings.append(_unknown("mint_authority", "mint_authority", snap.rpc_source or "solana-rpc"))
    elif snap.mint_authority_active:
        findings.append(_f("mint_authority", "risk", 18,
            "Mint authority is still active: supply can be inflated after you buy.",
            {"mint_authority_active": True, "source": snap.rpc_source}))
    else:
        findings.append(_f("mint_authority", "ok", 0,
            "Mint authority is revoked (null): supply cannot be inflated via mint.",
            {"mint_authority_active": False, "source": snap.rpc_source}))

    if snap.freeze_authority_active is None:
        findings.append(_unknown("freeze_authority", "freeze_authority", snap.rpc_source or "solana-rpc"))
    elif snap.freeze_authority_active:
        findings.append(_f("freeze_authority", "risk", 10,
            "Freeze authority is still active: token accounts can be frozen.",
            {"freeze_authority_active": True, "source": snap.rpc_source}))
    else:
        findings.append(_f("freeze_authority", "ok", 0,
            "Freeze authority is revoked (null).",
            {"freeze_authority_active": False, "source": snap.rpc_source}))

    # --- Liquidity depth (CoinGecko onchain reserve) ---
    if snap.reserve_usd is None:
        findings.append(_unknown("liquidity_depth", "reserve_in_usd", src))
    else:
        r = snap.reserve_usd
        pts = 18 if r < 5_000 else 12 if r < 25_000 else 6 if r < 100_000 else 0
        findings.append(_f("liquidity_depth", "risk" if pts else "ok", pts,
            f"Pool reserve is ${r:,.0f}; exit slippage risk is "
            + ("severe (<$5k)." if r < 5_000 else "high (<$25k)." if r < 25_000
               else "moderate (<$100k)." if r < 100_000 else "low (>= $100k)."),
            {"reserve_in_usd": r, "source": src}))

    # --- Holder concentration (Solana RPC largest accounts / supply) ---
    if snap.top10_holder_share_pct is None:
        findings.append(_unknown("holder_concentration", "top10_holder_share_pct",
                                 snap.rpc_source or "solana-rpc"))
    else:
        s = snap.top10_holder_share_pct
        pts = 16 if s >= 60 else 10 if s >= 40 else 5 if s >= 25 else 0
        findings.append(_f("holder_concentration", "risk" if pts else "ok", pts,
            f"Top-10 token accounts hold {s:.1f}% of supply"
            + (" — a few wallets can move the price alone." if s >= 40 else "."),
            {"top10_holder_share_pct": round(s, 2), "source": snap.rpc_source,
             "note": "includes pool vaults/LP accounts; treat as an upper bound"}))

    # --- FDV vs liquidity ---
    if snap.fdv_usd is None or not snap.reserve_usd:
        findings.append(_unknown("fdv_vs_liquidity", "fdv_usd/reserve_in_usd", src))
    else:
        ratio = snap.fdv_usd / snap.reserve_usd
        pts = 12 if ratio >= 100 else 8 if ratio >= 40 else 4 if ratio >= 15 else 0
        findings.append(_f("fdv_vs_liquidity", "risk" if pts else "ok", pts,
            f"FDV ${snap.fdv_usd:,.0f} is {ratio:.1f}x the ${snap.reserve_usd:,.0f} reserve; "
            "paper valuation rests on thin liquidity." if pts else
            f"FDV ${snap.fdv_usd:,.0f} is {ratio:.1f}x the reserve.",
            {"fdv_usd": snap.fdv_usd, "reserve_in_usd": snap.reserve_usd,
             "ratio": round(ratio, 2), "source": src}))

    # --- Volume churn (wash-trading / exit-liquidity smell) ---
    if snap.volume_h24_usd is None or not snap.reserve_usd:
        findings.append(_unknown("volume_churn", "volume_usd.h24/reserve_in_usd", src))
    else:
        churn = snap.volume_h24_usd / snap.reserve_usd
        pts = 10 if churn >= 10 else 6 if churn >= 5 else 3 if churn >= 2.5 else 0
        findings.append(_f("volume_churn", "risk" if pts else "ok", pts,
            f"24h volume ${snap.volume_h24_usd:,.0f} is {churn:.1f}x the reserve in one day"
            + (" — churn consistent with wash trading or frantic exit." if churn >= 5 else "."),
            {"volume_h24_usd": snap.volume_h24_usd, "reserve_in_usd": snap.reserve_usd,
             "churn_x": round(churn, 2), "source": src}))

    # --- Sell pressure ---
    if snap.txns_h24_buys is None or snap.txns_h24_sells is None or \
            (snap.txns_h24_buys + snap.txns_h24_sells) == 0:
        findings.append(_unknown("sell_pressure", "transactions.h24.buys/sells", src))
    else:
        total = snap.txns_h24_buys + snap.txns_h24_sells
        sell_share = 100.0 * snap.txns_h24_sells / total
        pts = 8 if sell_share >= 65 else 4 if sell_share >= 55 else 0
        findings.append(_f("sell_pressure", "risk" if pts else "ok", pts,
            f"{snap.txns_h24_sells} of {total} trades in 24h were sells ({sell_share:.0f}%).",
            {"buys_h24": snap.txns_h24_buys, "sells_h24": snap.txns_h24_sells,
             "sell_share_pct": round(sell_share, 1), "source": src}))

    # --- Pool age ---
    age = _age_hours(snap.pool_created_at, now)
    if age is None:
        findings.append(_unknown("pool_age", "pool_created_at", src))
    else:
        pts = 8 if age < 1 else 5 if age < 6 else 2 if age < 24 else 0
        findings.append(_f("pool_age", "risk" if pts else "ok", pts,
            f"Pool is {age:.1f}h old" + (" — no track record; rug window is widest now."
                                          if age < 6 else "."),
            {"pool_created_at": snap.pool_created_at, "age_hours": round(age, 2), "source": src}))

    evaluated = sum(f.max_points for f in findings if f.verdict != "unknown")
    earned = sum(f.points for f in findings)
    coverage = round(100.0 * evaluated / 100.0, 1)
    score = round(100.0 * earned / evaluated, 1) if evaluated else 0.0

    if coverage < 50:
        decision = "ABSTAIN"  # not enough evidence to judge either way
    elif score >= 55:
        decision = "AVOID"
    elif score >= 30:
        decision = "WATCH"
    else:
        decision = "REVIEW"  # lowest-risk bucket; still not a buy signal

    counter = [f.claim for f in findings if f.verdict == "ok"]
    if decision == "AVOID" and not counter:
        counter = ["No mitigating evidence was found in the evaluated fields."]
    if decision in ("REVIEW", "WATCH"):
        counter.append("A low risk score is absence of detected red flags, "
                       "not evidence the token is a good investment.")

    canonical = json.dumps(snap.to_dict(), sort_keys=True, separators=(",", ":"))
    evidence_hash = hashlib.sha256(canonical.encode()).hexdigest()
    return Autopsy(snap, findings, score, coverage, decision, counter, evidence_hash)
