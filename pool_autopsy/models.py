from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Optional


@dataclass
class PoolSnapshot:
    """One Solana pool, normalized from CoinGecko onchain (GeckoTerminal) data.

    `source` records exactly where the numbers came from so a memo can cite
    endpoint + field for every claim. Fields that an API did not return stay
    None and the scorer abstains on them instead of inventing a value.
    """

    pool_address: str
    base_symbol: str
    base_mint: str
    dex: str
    source: str  # e.g. "coingecko:onchain/networks/solana/new_pools" or "mock:synthetic-fixture"
    reserve_usd: Optional[float] = None
    volume_h24_usd: Optional[float] = None
    fdv_usd: Optional[float] = None
    price_usd: Optional[float] = None
    price_change_h1_pct: Optional[float] = None
    price_change_h24_pct: Optional[float] = None
    txns_h24_buys: Optional[int] = None
    txns_h24_sells: Optional[int] = None
    pool_created_at: Optional[str] = None  # ISO-8601
    # Filled from Solana JSON-RPC (read-only), never from a wallet.
    mint_authority_active: Optional[bool] = None
    freeze_authority_active: Optional[bool] = None
    top10_holder_share_pct: Optional[float] = None
    rpc_source: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Finding:
    rule: str
    verdict: str  # "risk" | "ok" | "unknown"
    points: float  # risk points contributed (0 when ok/unknown)
    max_points: float
    claim: str  # human sentence; every number in it appears in `evidence`
    evidence: dict[str, Any] = field(default_factory=dict)  # field -> value, plus source

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Autopsy:
    snapshot: PoolSnapshot
    findings: list[Finding]
    risk_score: float  # 0..100 over the rules that could be evaluated
    coverage_pct: float  # share of total rule weight that had data
    decision: str  # "AVOID" | "WATCH" | "REVIEW" | "ABSTAIN" — never "BUY"
    counter_evidence: list[str]
    evidence_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot": self.snapshot.to_dict(),
            "findings": [f.to_dict() for f in self.findings],
            "risk_score": self.risk_score,
            "coverage_pct": self.coverage_pct,
            "decision": self.decision,
            "counter_evidence": self.counter_evidence,
            "evidence_hash": self.evidence_hash,
        }
