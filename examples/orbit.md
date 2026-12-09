# Pool Autopsy — ORBIT (synthetic) on MockDEX

**Decision: WATCH** · risk score 30.0/100 · evidence coverage 100.0%

- Pool: `MOCKpoolMid2222222222222222222222222222222`
- Base mint: `MOCKmintMid22222222222222222222222222222222`
- Source: `mock:synthetic-fixture(data/mock_pools.json)` + `mock:synthetic-fixture`
- Evidence hash (sha256 of canonical snapshot): `01bc99ca5c5459991727f5d3e776ec3a00c828c4295b2acdc24d67019484dec5`

## Findings (every number cites its source field)

| Rule | Verdict | Points | Claim | Evidence |
|---|---|---|---|---|
| mint_authority | ok | 0/18 | Mint authority is revoked (null): supply cannot be inflated via mint. | mint_authority_active=False, source=mock:synthetic-fixture |
| freeze_authority | risk | 10/10 | Freeze authority is still active: token accounts can be frozen. | freeze_authority_active=True, source=mock:synthetic-fixture |
| liquidity_depth | risk | 6/18 | Pool reserve is $42,000; exit slippage risk is moderate (<$100k). | reserve_in_usd=42000, source=mock:synthetic-fixture(data/mock_pools.json) |
| holder_concentration | risk | 10/16 | Top-10 token accounts hold 44.0% of supply — a few wallets can move the price alone. | top10_holder_share_pct=44.0, source=mock:synthetic-fixture, note=includes pool vaults/LP accounts; treat as an upper bound |
| fdv_vs_liquidity | risk | 4/12 | FDV $900,000 is 21.4x the $42,000 reserve; paper valuation rests on thin liquidity. | fdv_usd=900000, reserve_in_usd=42000, ratio=21.43, source=mock:synthetic-fixture(data/mock_pools.json) |
| volume_churn | ok | 0/10 | 24h volume $61,000 is 1.5x the reserve in one day. | volume_h24_usd=61000, reserve_in_usd=42000, churn_x=1.45, source=mock:synthetic-fixture(data/mock_pools.json) |
| sell_pressure | ok | 0/8 | 300 of 620 trades in 24h were sells (48%). | buys_h24=320, sells_h24=300, sell_share_pct=48.4, source=mock:synthetic-fixture(data/mock_pools.json) |
| pool_age | ok | 0/8 | Pool is 30.0h old. | pool_created_at=2026-12-08T10:03:32.779200+00:00, age_hours=30.0, source=mock:synthetic-fixture(data/mock_pools.json) |

## Counter-evidence / what would change this call

- Mint authority is revoked (null): supply cannot be inflated via mint.
- 24h volume $61,000 is 1.5x the reserve in one day.
- 300 of 620 trades in 24h were sells (48%).
- Pool is 30.0h old.
- A low risk score is absence of detected red flags, not evidence the token is a good investment.

_Data by CoinGecko API (onchain) and Solana JSON-RPC._

_Research only — not financial advice. This agent never trades, signs, or moves funds. REVIEW means 'no red flag detected in the fields checked', never 'buy'._
