# Pool Autopsy — MOONX (synthetic) on MockDEX

**Decision: AVOID** · risk score 100.0/100 · evidence coverage 100.0%

- Pool: `MOCKpoolRug1111111111111111111111111111111`
- Base mint: `MOCKmintRug11111111111111111111111111111111`
- Source: `mock:synthetic-fixture(data/mock_pools.json)` + `mock:synthetic-fixture`
- Evidence hash (sha256 of canonical snapshot): `575407fcea86068f9ecdda729f7155171815c639cfe54b707a548a0595981dcf`

## Findings (every number cites its source field)

| Rule | Verdict | Points | Claim | Evidence |
|---|---|---|---|---|
| mint_authority | risk | 18/18 | Mint authority is still active: supply can be inflated after you buy. | mint_authority_active=True, source=mock:synthetic-fixture |
| freeze_authority | risk | 10/10 | Freeze authority is still active: token accounts can be frozen. | freeze_authority_active=True, source=mock:synthetic-fixture |
| liquidity_depth | risk | 18/18 | Pool reserve is $3,200; exit slippage risk is severe (<$5k). | reserve_in_usd=3200, source=mock:synthetic-fixture(data/mock_pools.json) |
| holder_concentration | risk | 16/16 | Top-10 token accounts hold 71.4% of supply — a few wallets can move the price alone. | top10_holder_share_pct=71.4, source=mock:synthetic-fixture, note=includes pool vaults/LP accounts; treat as an upper bound |
| fdv_vs_liquidity | risk | 12/12 | FDV $2,400,000 is 750.0x the $3,200 reserve; paper valuation rests on thin liquidity. | fdv_usd=2400000, reserve_in_usd=3200, ratio=750.0, source=mock:synthetic-fixture(data/mock_pools.json) |
| volume_churn | risk | 10/10 | 24h volume $48,000 is 15.0x the reserve in one day — churn consistent with wash trading or frantic exit. | volume_h24_usd=48000, reserve_in_usd=3200, churn_x=15.0, source=mock:synthetic-fixture(data/mock_pools.json) |
| sell_pressure | risk | 8/8 | 490 of 700 trades in 24h were sells (70%). | buys_h24=210, sells_h24=490, sell_share_pct=70.0, source=mock:synthetic-fixture(data/mock_pools.json) |
| pool_age | risk | 8/8 | Pool is 0.7h old — no track record; rug window is widest now. | pool_created_at=2026-12-09T15:21:32.779200+00:00, age_hours=0.7, source=mock:synthetic-fixture(data/mock_pools.json) |

## Counter-evidence / what would change this call

- No mitigating evidence was found in the evaluated fields.

_Data by CoinGecko API (onchain) and Solana JSON-RPC._

_Research only — not financial advice. This agent never trades, signs, or moves funds. REVIEW means 'no red flag detected in the fields checked', never 'buy'._
