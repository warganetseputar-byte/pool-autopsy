# Pool Autopsy — HARBOR (synthetic) on MockDEX

**Decision: REVIEW** · risk score 0.0/100 · evidence coverage 100.0%

- Pool: `MOCKpoolCalm333333333333333333333333333333`
- Base mint: `MOCKmintCalm3333333333333333333333333333333`
- Source: `mock:synthetic-fixture(data/mock_pools.json)` + `mock:synthetic-fixture`
- Evidence hash (sha256 of canonical snapshot): `1d3b721c8697cc5239a81c5e1e87af7ab667d68abf9bdc0ce50652a9a49eb750`

## Findings (every number cites its source field)

| Rule | Verdict | Points | Claim | Evidence |
|---|---|---|---|---|
| mint_authority | ok | 0/18 | Mint authority is revoked (null): supply cannot be inflated via mint. | mint_authority_active=False, source=mock:synthetic-fixture |
| freeze_authority | ok | 0/10 | Freeze authority is revoked (null). | freeze_authority_active=False, source=mock:synthetic-fixture |
| liquidity_depth | ok | 0/18 | Pool reserve is $260,000; exit slippage risk is low (>= $100k). | reserve_in_usd=260000, source=mock:synthetic-fixture(data/mock_pools.json) |
| holder_concentration | ok | 0/16 | Top-10 token accounts hold 19.5% of supply. | top10_holder_share_pct=19.5, source=mock:synthetic-fixture, note=includes pool vaults/LP accounts; treat as an upper bound |
| fdv_vs_liquidity | ok | 0/12 | FDV $1,500,000 is 5.8x the reserve. | fdv_usd=1500000, reserve_in_usd=260000, ratio=5.77, source=mock:synthetic-fixture(data/mock_pools.json) |
| volume_churn | ok | 0/10 | 24h volume $180,000 is 0.7x the reserve in one day. | volume_h24_usd=180000, reserve_in_usd=260000, churn_x=0.69, source=mock:synthetic-fixture(data/mock_pools.json) |
| sell_pressure | ok | 0/8 | 500 of 1040 trades in 24h were sells (48%). | buys_h24=540, sells_h24=500, sell_share_pct=48.1, source=mock:synthetic-fixture(data/mock_pools.json) |
| pool_age | ok | 0/8 | Pool is 96.0h old. | pool_created_at=2026-12-05T16:03:32.779200+00:00, age_hours=96.0, source=mock:synthetic-fixture(data/mock_pools.json) |

## Counter-evidence / what would change this call

- Mint authority is revoked (null): supply cannot be inflated via mint.
- Freeze authority is revoked (null).
- Pool reserve is $260,000; exit slippage risk is low (>= $100k).
- Top-10 token accounts hold 19.5% of supply.
- FDV $1,500,000 is 5.8x the reserve.
- 24h volume $180,000 is 0.7x the reserve in one day.
- 500 of 1040 trades in 24h were sells (48%).
- Pool is 96.0h old.
- A low risk score is absence of detected red flags, not evidence the token is a good investment.

_Data by CoinGecko API (onchain) and Solana JSON-RPC._

_Research only — not financial advice. This agent never trades, signs, or moves funds. REVIEW means 'no red flag detected in the fields checked', never 'buy'._
