> **APPLICABILITY WARNING (2026-07-04):** This digest was synthesized from memecoin-launch LP community threads ("LP Army"). For the live agent — a single verified pair configured in `config/trading_limits.json` — ONLY the DLMM shape mechanics apply (Spot/Curve/Bid-Ask trade-offs, OOR decision trees, fee-vs-volume sanity checks). The token-safety gates, play-type volume tables, launch-phase tactics, and the "always prefer the highest-TVL pool" doctrine do NOT apply and must never be cited as entry, venue, or sizing authority. The capital-posture doctrine in `.hermes.md` outranks everything in this file.

# Meteora DLMM Strategy Digest

Compact tactical reference for the heartbeat agent. Synthesized from 353 LP Army community strategy files.

---

## 1. ENTRY GATES — Should I Open This Position?

### Token Safety (mandatory, skip = capital loss)
- Rugcheck.xyz score: must pass. No mint authority, liquidity burned, no blacklist.
- Top-10 holders: 10-35% concentration max. Dev holding tokens = skip.
- Snipers < 15%, insiders < 15%, bundled wallets < 15%.
- Holders minimum: 500 for degen, 1500+ for mid-cap, 2000+ for safer plays.
- Verify token X/Twitter account is active (suspended = hard rug signal).
- Cross-check contract address from chart against pool page — never skip.
- Fake volume detection: if 288K/5min volume produces only 3 SOL fees, volume is bot-wash. Real runners show fees proportional to volume.

### Volume & Liquidity Thresholds
| Play Type | Min Volume | Min MC | Min Pool TVL | Base Fee |
|-----------|-----------|--------|-------------|----------|
| Heart Attack (1-5 min) | >100K/min | >$150K | any | 2-10% |
| Quick in/out (5-30 min) | >500K/5min | >$1M | >$15K | 2-5% |
| Multi-hour (1-6h) | >$500K/hr | >$5M | >$25K | 1-2% |
| Overnight (6-12h) | >$5M/day | >$5M, age >48h | >$100K | >1% |
| Multi-day slow-cook | >$5M/day | >$20M, age >48h | >$100K | 0.2-1% |
| Stable/LST pairs | >$1M/day | n/a | any | 0.01-0.2% |

### Disqualifying Signals — Do Not Enter
- Token narrative based on stale news (3+ years old).
- Token just pumped >50% — wait for consolidation before entering.
- Volume present but fees are disproportionately low (bot wash-trading).
- No price action history established — PA must be confirmed before LP.
- PVP-only KOL backing (they dump after one sell).
- Low-volume/flat chart with no oscillation in recent hours.

---

## 2. SHAPE SELECTION — Spot vs Bid-Ask vs Curve

### Decision Framework by Regime

**Ranging/Sideways (primary fee-farming condition)**
- Spot: uniform distribution, earns across full range. Best for established tokens with predictable oscillation. Use for SOL/USDC, correlated pairs, post-ATH ranging tokens.
- Curve: concentrated at center. Use ONLY for stable pairs (USDC/USDT, mSOL/SOL, jupSOL/SOL) or confirmed tight sideways action. Highest fee/$ when price stays near center. Goes OOR fast on any directional move — never use if big move expected.

**Expecting Downside / Uncertain Direction**
- Bid-Ask single-sided SOL: lowest risk shape. Liquidity concentrates at lower bins (your DCA target). Less IL than Spot if token dumps. Preferred for overnight, wide ranges, bear markets, and uncertain setups.
- Bid-Ask wins on winrate; Spot wins on fee magnitude when price stays in range.

**Strong Pump / Launch Phase**
- Spot for first leg up on new token (captures both directions symmetrically).
- Heart Attack: 2-8 bins in 80-200 binstep pool, 2-10% fee, SOL-only, exit in 1-5 minutes. Works because tight bins = near-zero slippage = wins routing priority over competitors.

**Post-Pump / Second Phase**
- Wide Bid-Ask: 100-125 binstep, -50% to -95% range, captures post-pump volatility decay.
- Bid-Ask flip: after dump converts SOL to token, withdraw and redeploy as token-sided to capture the bounce. Nets ~17% vs ~7-10% from equivalent Spot.

### Pool Configuration Cheatsheet
| Token Profile | Bin Step | Base Fee | Bins |
|--------------|----------|----------|------|
| >$10M MC, stabilized | 20 | 0.2% | 69-1400 |
| >$1M MC, volatile | 80-100 | 1-2% | 20-69 |
| <$1M MC, degen/new | 125-200 | 5-10% | 10-30 |
| Stable/LST pairs | 1-20 | 0.01-0.2% | 6-20 |

- 20-bin pools outperform 100-bin pools on identical ranges (4.41% vs 3.1%) because smaller bins capture more micro-transactions.
- Always prefer the highest-TVL pool for a given token — deeper liquidity = more routing = more fees.
- After 1400-bin update, 100/2 pools are largely obsolete; 20/2 or 20/5 cover same range with better fee capture.

---

## 3. OOR RECOVERY — Position Out of Range

### Decision Tree (do NOT auto-recenter blindly)

**Step 1: Assess why you're OOR**
- Price dumped through range → check if token fundamentals still hold (volume, community, no rug signals).
- Price pumped above range → position converted to token. Decide: ride token upside or exit.

**Step 2: Choose action**

| Condition | Action |
|-----------|--------|
| OOR down, fundamentals intact, fees >20% earned | Open new position at lower range using earned fees as capital. Keep old position. |
| OOR down, fees ~20% earned but no bounce in sight | Close at breakeven, redeploy lower with fresh mindset. 4/5 times token does not immediately recover. |
| OOR down, fundamentals deteriorated (volume dying, narrative dead, rug signals) | Close immediately. Do not wait for recovery. Take the loss. |
| OOR down, wide Bid-Ask still earning some fees | Let it run. Bid-Ask OOR down means you hold SOL — acceptable outcome. |
| OOR up on strong token | Close and reopen at current price if still highly ranked. Or walk away with all claimed fees. |
| Position >30% through range toward lower boundary | Danger zone — rebalance immediately or close. |

**Step 3: Rebalancing options**
1. Full close/reopen — best for >20% projected drawdown. Zeros out IL, lets you re-enter lower.
2. Partial rebalance — close 40% liquidity, adjust range, reopen. Keeps skin in game.
3. Layer Cake — add a new position at the lower level without closing the original.

**Key rule**: Rebalance only when BOTH price drifts >35-40% toward range edge AND fee generation has dried up. Do not rebalance on price drift alone if fees are still printing.

---

## 4. PROFIT-TAKING — When to Exit Winners

### Hard Exit Triggers
- **Time-based**: Heart Attack = 5 min max. Quick degen (<$1M MC) = 30 min max, TP at 5%. Quick in/out = target 3-10% per play.
- **Indicator-based**: RSI(2) closes above 90 + price closes above Bollinger Band Upper (2 std devs from 20MA) = strongest exit signal. MACD histogram prints first green bar after Supertrend break = secondary signal.
- **Volume-based**: Fee generation drops from active to near-zero as volume dries up. When candles flatten and narrow = exit regardless of fee accumulation.
- **Fee-based**: Close after accumulating 10-20% fees on position size.

### Exit Discipline
- Always exit on a green candle / pump, not into weakness. Wait for the bounce even after indicators fire.
- When Supertrend support breaks: look for exit on next pump to nearest resistance (0.5 Fib or Supertrend resistance). Do not wait for return to ATH.
- If downside is -30% but upside only +10%, cut regardless of bullish feelings.
- Do not hold a bad position out of hope — a manageable -10% can become -40%.
- Never LP the same token until it dies. 99.9% of memecoins go to zero.

### RSI-Based Fee Management
- When RSI > 70 on 5min/15min: swap accumulated fees back to SOL. This removes token exposure from earned fees and locks in SOL value. Even with -50% drawdowns, this keeps overall PnL positive.

---

## 5. REGIME RECOGNITION — Market State Assessment

### Good Chart for DLMM
Strong upward trend with healthy swings (up AND down action), price pushing higher with volatility. High volume with price oscillating = prime fee-farming conditions.

### Okay Chart (Short Plays Only)
Had a run-up but appears topped out, slowly bleeding. Some volatility remains — suitable only for short plays or wide Bid-Ask.

### Bad Chart — Avoid
Downward trending, little fluctuation, flat action in last few hours. Do not lock liquidity here.

### Bear Market Regime
- Do NOT LP memecoins in bear — volume dies, positions bleed.
- LP majors only: SOL, BTC, ETH. More durable volume, no rug risk.
- Use LP as SOL accumulation engine: one-sided SOL bid on SOL/USDC, tight range for high fee density. Getting paid to DCA.
- Position sizing: ~2 SOL per entry for degen plays. Expected yield: 0.5-1 SOL/day on 2 SOL entries.
- Never hold through sleep in bear without a stop plan. One overnight crash = -37% IL.

### Shape Selection by Regime
| Regime | Shape | Entry Side | Range |
|--------|-------|-----------|-------|
| Euphoria / ATH | Mixed Bid-Ask (50% Spot + 50% BA) | SOL | -20% to -50% |
| Ranging sideways | Spot or Curve | 50/50 | ±10-20% |
| Expecting dump | Bid-Ask | SOL only | -50% to -95% |
| Bear / low volume | Bid-Ask | SOL only on majors | tight range |
| Token lifecycle: new + high vol | Spot | SOL only | wide (-80%+) |
| Token lifecycle: 24h+, stabilizing | Bid-Ask | SOL only | -20% to -50% |
| Token lifecycle: multiday runner | Bid-Ask | SOL only | -40% to -80% |

---

## 6. POSITION SIZING & MONITORING

### Sizing by Market Cap Tier
| Token MC | Max Position Size (% of SOL stack) |
|----------|-----------------------------------|
| <$1M | 1-2% |
| $1M-$5M | 5% |
| $5M-$30M | 10% |
| >$30M | 15% (2x for very high conviction) |
| Max single token exposure | 35% of total stack |

### Operational Rules
- Max 3-6 simultaneous positions (more = monitoring overload).
- Single-sided SOL is structurally preferred: even -50% token drop can leave you breakeven or near it. 50/50 entry has worse long-term winrate due to IL.
- Check positions every 2 hours minimum for Bid-Ask. Close positions generating no fees despite price movement.
- Claim fees regularly — convert fee tokens back to SOL to lock gains and reduce token exposure.
- 10% of every winning play goes to stables as emergency buffer. Never recycle it.
- 1-2 SOL per position for degen plays. Spread across multiple pools so one rug does not wipe the session.

### Trading Session Awareness
- Some tokens pump 00:00-2:00 AM UTC and dump by 8:00-10:00 AM UTC. Close on the pump, re-enter after the dump.
- Rebalance BEFORE low-liquidity windows to avoid slippage and IL spikes.
- Before major token launches: close all standard memecoin-SOL positions to avoid IL from capital rotation.

---

## 7. COMMON MISTAKES (What This Agent Is Doing Wrong)

### Auto-Recentering After Every OOR
**Problem**: Automatically buying back at extremes after going OOR destroys profit. You're selling tokens at the bottom and rebuying at a worse price.
**Fix**: Follow the OOR decision tree in Section 3. Most of the time, the correct action is close + redeploy lower OR wait. 4/5 times the token does not immediately recover after going OOR downside.

### Only Using Spot Shape
**Problem**: Spot has the highest IL when token dumps. Experienced LPs use Bid-Ask for 80%+ of positions because it has lower IL, higher winrate, and functions as a DCA tool.
**Fix**: Default to single-sided SOL Bid-Ask for most plays. Use Spot only for confirmed ranging markets, correlated pairs, or short Heart Attack plays with high volume.

### No Exit Strategy Defined Before Entry
**Problem**: Without predefined TP/SL, every position becomes a prayer. Three psychological traps: Fear (exit too early), Greed (no TP), Impatience (unnecessary moves during quiet periods).
**Fix**: Define exit criteria before every entry: (a) target % profit, (b) max hold time, (c) specific price level or indicator trigger to close.

### Ignoring Price Action Before Entering
**Problem**: Opening positions without checking chart regime leads to LPing bad charts (downtrends, flat volume, dying tokens).
**Fix**: Check 5-min and 15-min chart before entry. Require: healthy volume, oscillating price action, identifiable support levels. Bad chart = skip regardless of pool metrics.

### Holding Positions Indefinitely
**Problem**: Holding until OOR guarantees maximum IL. Fees compound but IL accelerates past the 50% mark of range.
**Fix**: Use time limits (5 min for Heart Attack, 30 min for degen, hours for mid-cap). Exit on indicator signals. Never hold overnight in bear market without a wide safety range.

### Not Considering Fee/IL Breakeven
**Problem**: Optimizing for fee density while ignoring that token price direction determines overall PnL.
**Fix**: Track PnL in SOL terms. If position has earned 20% in fees but token dropped 40%, net PnL is still negative. RSI > 70 = swap fees to SOL. Exit on green candles, not into weakness.

### Unnecessary Position Changes During Quiet Periods
**Problem**: Rebalancing or closing during low activity generates transaction costs and slippage with no benefit.
**Fix**: Inaction is frequently the correct choice. Patience > activity in sideways regimes.

---

## 8. ADVANCED PATTERNS (Reference Only)

### Bid-Ask Flip (High-Impact, Requires Active Management)
1. Open single-sided SOL Bid-Ask at -20% to -25% below current price.
2. When price dumps and SOL converts to token, withdraw liquidity.
3. Redeploy as single-sided token Bid-Ask to capture the bounce.
4. Exit when price is up 15% from dip or when OOR bullish.
5. Net ~17% vs ~7-10% from equivalent Spot on same move.
Condition: only enter when dynamic fee > base fee (confirms volume spike). Exit when dynamic fees drop.
(source: 0xyunss_1986784798195806209.md)

### Stretched Spot (Multi-Position DCA)
Open stacked Spot positions at different price levels below current price. Smooth variant: each +50% larger. Aggressive variant: each 2x previous. Place at chart support levels, not arbitrary intervals. With 4 positions and token down -36%, can still net +7% from accumulated fees.
(source: 0xmrbeefman_1952757659905446276.md)

### 80/20 Hybrid (Bid-Ask + Curve)
80% capital in Bid-Ask for DCA protection, 20% in Curve for maximum center-price fee capture. Curve portion captured ~2x fees vs Spot in range-bound conditions.
(source: michaelzogot_1994385949535445412.md)

### DLMM as Slippage-Free Exit Tool
Instead of swapping large bags (5-10% slippage), open DLMM with tight range at target sell price. Buy pressure fills tokens into SOL naturally. Use 1-3 bins for rapid exit. Additional fees earned on top.
(source: narko_1954865627392311599.md)
