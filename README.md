# Meteora Agent Cockpit

A simple, agent-led cockpit for a self-improving Meteora LP agent.

Design principle: do not push the whole market into context. Hermes starts with a tiny mission-control view, then chooses small CLI helpers with explicit parameters.

The scripts are helpers, not decision makers:
- They do not choose a strategy.
- They do not rank using hidden thresholds.
- They do not enforce trading opinions.
- They only load, filter, calculate, summarize, append, or fetch what the agent asks for.

Hermes should decide what to inspect next, when to pause, and what lessons are durable enough for Honcho/skills.

## Layout

```text
/root/meteora-agent/
  .hermes.md                         # Project rules auto-loaded when cron workdir is here
  README.md
  mission_control.json               # Tiny starting snapshot for the agent
  learned_patterns.md                 # Compact repeated lessons only
  state/
    open_positions.json               # Agent-maintained/current positions summary
    candidates.json                   # Optional candidate pool summaries from any collector
    watchlist.json                    # Pools/tokens the agent wants to revisit
    active_hypotheses.json            # Experiments the agent is tracking
    risk_limits.json                  # User-defined limits only; helpers don't invent limits
    emergency_stop                    # Optional file; if present, agent should not open new risk
  logs/
    experiences.jsonl                 # Compact experience records
    decisions.jsonl                   # Optional decision records
  scripts/
    mission_control.py
    portfolio_brief.py
    scan_candidates.py
    inspect_record.py
    indicators.py
    http_json.py
    record_experience.py
    summarize_jsonl.py
```

## Typical heartbeat flow

1. Start small:
   `python3 scripts/mission_control.py`

2. If there are open positions or a risk flag:
   `python3 scripts/portfolio_brief.py --risk-only --limit 3`
   then inspect one chosen position:
   `python3 scripts/inspect_record.py --file state/open_positions.json --id <id>`

3. If no position needs attention, ask for a small candidate list:
   `python3 scripts/scan_candidates.py --file state/candidates.json --limit 5 --sort-by <agent_chosen_field>`

4. Deep-dive only one pool/position at a time.

5. Calculate only indicators the agent decides matter:
   `python3 scripts/indicators.py --candles state/example_candles.json --indicators rsi,sma,volatility --rsi-period 14 --sma-periods 20,50`

6. Record compact experience:
   `python3 scripts/record_experience.py --type lp_experience --market-condition volatile_ranging --action BidAskOneSide --result win --lesson "..."`

## Heartbeat final actions

Each Hermes run should end with one of:
- pause
- watch
- investigate_next
- propose_action
- execute_safe_action
- approval_needed
- emergency_stop

Do not load raw history unless deliberately reviewing.
