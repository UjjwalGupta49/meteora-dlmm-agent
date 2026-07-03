---
name: binance-spot-api
description: Binance Spot API read-only strategy and implementation guide for REST, WebSocket Streams, WebSocket API methods, user-data events, and SBE feeds. Use when users need Binance Spot market/account data workflows, endpoint or method routing, auth/signing constraints, rate-limit-safe polling/subscription plans, or API surface selection for analytics and strategy systems (including Meteora LP signal pipelines) without placing trades.
---

# Binance Spot API

Use this skill to plan and execute read-only Binance Spot data workflows.
Load only the specific reference files required by the request.

All source Markdown files in this skill are directly copied from the `binance-spot` corpus and are the primary references.

## Scope and Boundaries

- Restrict to read-only usage: market data reads, account/order/trade reads, user data stream events, and stream subscription control.
- Refuse or redirect any request to place/cancel/amend orders or perform trading writes.
- Separate production and testnet context when reading `00-sources.md`; do not mix endpoints implicitly.

## Surface Selection Decision Tree

1. Use REST when the task needs deterministic snapshots, pagination, or historical backfill.
2. Use WebSocket Streams when the task needs real-time market push channels.
3. Use WebSocket API when the task needs request/response over WebSocket, account queries, or session-level user stream control.
4. Use SBE streams only when low-latency binary feed handling is required and Ed25519/API-key prerequisites are satisfied.
5. Use hybrid mode when the task needs both event-driven updates and periodic reconciliation.

## Mandatory Workflow

1. Identify intent: `snapshot`, `stream monitor`, `historical backfill`, `private account monitor`, `low-latency feed`, or `incident/debug`.
2. Choose surface with the decision tree.
3. Load the minimum reference set for the intent.
4. Define auth/security mode explicitly: `NONE`, `USER_DATA`, `SIGNED`, or `USER_STREAM`.
5. Define rate-limit and retry policy before endpoint/method execution.
6. Define reconciliation policy for event-driven flows (periodic REST/WS API snapshots).
7. Return output with explicit source file citations from `references/`.

## Strategy Patterns

### Pattern A: REST Baseline (Most Reliable)
Use for analytics jobs and repeatable pipelines.

1. Check connectivity and server time.
2. Load exchange metadata (`exchangeInfo`) and symbol filters.
3. Pull symbol-scoped market snapshots first; avoid all-symbol queries unless required.
4. For history, page with `fromId` or `startTime/endTime` and persist cursors.
5. For private reads, sign each request correctly and bound `recvWindow`.

### Pattern B: Stream-First Monitoring
Use for live dashboards, alerts, and signal engines.

1. Select raw (`/ws`) or combined (`/stream`) stream mode.
2. Subscribe to only required channels; validate via `LIST_SUBSCRIPTIONS`.
3. Route channels by purpose:
- Price/trades: `@trade`, `@aggTrade`, `@bookTicker`
- Momentum/statistics: `@miniTicker`, `@ticker`, `@ticker_<window>`
- Structure/liquidity: `@depth`, `@depth<levels>`
4. Reconcile stream state with periodic snapshots.
5. Handle reconnect and subscription replay deterministically.

### Pattern C: WebSocket API Private Monitoring
Use when account/order state and events are required.

1. Establish session and call `session.logon` when needed.
2. Subscribe to user stream.
3. Build event router for `executionReport`, `listStatus`, `outboundAccountPosition`, and `balanceUpdate`.
4. Reconcile with query methods (`account.status`, `openOrders.status`, `allOrders`, `myTrades`) after reconnects or event gaps.
5. Treat `eventStreamTerminated` as immediate resubscribe/reconcile trigger.

### Pattern D: SBE Low-Latency Feed
Use only when the runtime can decode binary SBE frames.

1. Validate Ed25519 API key availability.
2. Connect to SBE endpoint and set `X-MBX-APIKEY`.
3. Use JSON control frames for subscribe/unsubscribe.
4. Decode binary events for `<symbol>@trade`, `<symbol>@bestBidAsk`, `<symbol>@depth`, `<symbol>@depth20`.
5. Keep fallback to JSON streams when binary parsing support is unavailable.

## Safety and Correctness Rules

- Do not assume UTC-day stats when using rolling-window ticker streams/endpoints.
- Do not mix `symbol` and `symbols` when methods mark them as mutually exclusive.
- Do not issue wide all-symbol requests by default due to heavy request weight.
- Honor 429 backoff and 418 cooldown semantics.
- Keep host failover for availability only; never use it to bypass limits.
- Validate time-window constraints (commonly 24h max in several history methods).
- Keep clock sync tight for signed/private requests.

## Meteora LP Strategy Data Usage

When the user asks for Meteora LP strategy assistance that depends on centralized exchange context:

1. Use this skill to source market structure and flow signals from Binance Spot.
2. Map requested horizon to data mode:
- Intraday trigger checks: streams + periodic snapshots
- Backtesting and historical validation: REST backfill endpoints
- Execution sanity checks: order book + trade flow channels
3. Keep recommendations explicit about read-only limitations and data freshness.

## Output Contract

Always return:

1. Chosen API surface and why it matches the intent.
2. Exact endpoints/methods/channels to use.
3. Required security mode and signing/auth requirements.
4. Rate-limit and reliability plan.
5. Reconciliation approach for streaming flows.
6. File-level citations from `references/`.

## Reference Loading Guide

Load only the files needed for the task:

1. Start with `references/README.md` and `references/01-how-to-work-with-read-only-spot-apis.md`.
2. Add one action table file (`02`, `03`, or `04`) for quick routing.
3. Add one detailed file (`07`, `08`, or `09`) for implementation specifics.
4. Add `05` for event routing and `06` only for SBE tasks.
5. Use `00` when validating doc provenance and production vs testnet scope.

## Reference Index

- `references/README.md`: Corpus overview, generation timestamp, and file map.
- `references/00-sources.md`: Full Binance Spot source URL inventory, including production/testnet/demo coverage.
- `references/01-how-to-work-with-read-only-spot-apis.md`: High-level operating model for surfaces, base endpoints, security modes, and reliability behavior.
- `references/02-rest-read-only-actions.md`: REST `GET` endpoint catalog grouped by General, Market Data, and Account/Order Data.
- `references/03-websocket-streams-read-only-actions.md`: WebSocket Streams connection/control methods and channel catalog with update speeds.
- `references/04-websocket-api-read-only-actions.md`: WebSocket API read-oriented method map, including session auth and user stream controls.
- `references/05-user-data-stream-events.md`: Canonical list of user data event types for event-router design.
- `references/06-sbe-market-data-streams.md`: SBE endpoint prerequisites and low-latency channel list.
- `references/07-rest-url-functions-detailed.md`: Detailed REST endpoint behavior, parameters, constraints, weight notes, and data-source hints.
- `references/08-websocket-api-method-functions-detailed.md`: Detailed WebSocket API method behavior for market/account/session/user-stream operations.
- `references/09-websocket-stream-channel-functions-detailed.md`: Detailed stream-channel semantics and live subscription control behavior.
