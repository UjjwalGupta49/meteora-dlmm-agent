# WebSocket API Method Functions (Detailed, Spot Read-Oriented)

Includes market/account read methods and session/user-stream control methods needed to receive private data safely.

## General

### `ping` — Test connectivity
- Security: `NONE`
- Weight: 1
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests)

What this method does:
Test connectivity to the WebSocket API.

When to use it:
Check WebSocket API connectivity with minimal overhead.

Key parameters:
- None

### `time` — Check server time
- Security: `NONE`
- Weight: 1
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests)

What this method does:
Test connectivity and get current server time.

When to use it:
Sync against server time for signed requests and latency checks.

Key parameters:
- None

### `exchangeInfo` — Exchange information
- Security: `NONE`
- Weight: 20
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests)

What this method does:
Query exchange trading rules, symbol information, and rate limits.

When to use it:
Discover symbol metadata, permissions, and rate limits over WS API.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Describe a single symbol |
| `symbols` | ARRAY of STRING | See docs | Describe multiple symbols |
| `permissions` | ARRAY of STRING | See docs | Filter symbols by permissions |
| `showPermissionSets` | BOOLEAN | See docs | Controls whether the content of the permissionSets field is populated or not. Defaults to true. |
| `symbolStatus` | ENUM | See docs | Filters for symbols that have this tradingStatus. Valid values: TRADING, HALT, BREAK Cannot be used in combination with symbol or symbols |

Operational notes:
- Only one of symbol, symbols, permissions parameters can be specified.
- Without parameters, exchangeInfo displays all symbols with ["SPOT, "MARGIN", "LEVERAGED"] permissions. In order to list all active symbols on the exchange, you need to explicitly request all permissions.
- In order to list all active symbols on the exchange, you need to explicitly request all permissions.
- permissions accepts either a list of permissions, or a single permission name. E.g. "SPOT".
- Available Permissions

## Market Data

### `depth` — Order book
- Security: `NONE`
- Weight: Adjusted based on the limit:
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get current order book.

When to use it:
Get a current order-book snapshot via request-response WS API.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `limit` | INT | NO | Default: 100; Maximum: 5000 |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.A status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUSValid values: TRADING, HALT, BREAK |

### `trades.recent` — Recent trades
- Security: `NONE`
- Weight: 25
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get recent trades.

When to use it:
Fetch most recent public trades for a symbol.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |

### `trades.historical` — Historical trades
- Security: `NONE`
- Weight: 25
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get historical trades.

When to use it:
Backfill older trade history by ID.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `fromId` | INT | NO | Trade ID to begin at |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |

Operational notes:
- If fromId is not specified, the most recent trades are returned.

### `trades.aggregate` — Aggregate trades
- Security: `NONE`
- Weight: 4
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get aggregate trades.

When to use it:
Fetch taker-aggregated trade history.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `fromId` | LONG | NO | Aggregate trade ID to begin at |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `limit` | LONG | NO | Default: 500; Maximum: 1000 |

Operational notes:
- If fromId is specified, return aggtrades with aggregate trade ID >= fromId. Use fromId and limit to page through all aggtrades.
- If startTime and/or endTime are specified, aggtrades are filtered by execution time (T). fromId cannot be used together with startTime and endTime.
- If no condition is specified, the most recent aggregate trades are returned.

### `klines` — Klines
- Security: `NONE`
- Weight: 2
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get klines (candlestick bars).

When to use it:
Fetch candlestick arrays for analytics and charting.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `interval` | ENUM | YES | - |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `timeZone` | STRING | NO | Default: 0 (UTC) |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |

Operational notes:
- If startTime, endTime are not specified, the most recent klines are returned.
- Supported values for timeZone: Hours and minutes (e.g. -1:00, 05:45) Only hours (e.g. 0, 8, 4) Accepted range is strictly [-12:00 to +14:00] inclusive
- Hours and minutes (e.g. -1:00, 05:45)
- Only hours (e.g. 0, 8, 4)
- Accepted range is strictly [-12:00 to +14:00] inclusive
- If timeZone provided, kline intervals are interpreted in that timezone instead of UTC.
- Note that startTime and endTime are always interpreted in UTC, regardless of timeZone.

### `uiKlines` — UI Klines
- Security: `NONE`
- Weight: 2
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get klines optimized for presentation.

When to use it:
Fetch UI-tuned candlestick data.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `interval` | ENUM | YES | See klines |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `timeZone` | STRING | NO | Default: 0 (UTC) |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |

Operational notes:
- If startTime, endTime are not specified, the most recent klines are returned.
- Supported values for timeZone: Hours and minutes (e.g. -1:00, 05:45) Only hours (e.g. 0, 8, 4) Accepted range is strictly [-12:00 to +14:00] inclusive
- Hours and minutes (e.g. -1:00, 05:45)
- Only hours (e.g. 0, 8, 4)
- Accepted range is strictly [-12:00 to +14:00] inclusive
- If timeZone provided, kline intervals are interpreted in that timezone instead of UTC.
- Note that startTime and endTime are always interpreted in UTC, regardless of timeZone.

### `avgPrice` — Current average price
- Security: `NONE`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get current average price.

When to use it:
Read average-price reference over WS API.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |

### `ticker.24hr` — 24hr ticker price change statistics
- Security: `NONE`
- Weight: Adjusted based on the number of requested symbols:
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get 24-hour rolling-window price change statistics.

When to use it:
Read 24h rolling ticker statistics.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Query ticker for a single symbol |
| `symbols` | ARRAY of STRING | See docs | Query ticker for multiple symbols |
| `type` | ENUM | NO | Ticker type: FULL (default) or MINI |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS.For multiple or all symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

Operational notes:
- symbol and symbols cannot be used together.
- If no symbol is specified, returns information about all symbols currently trading on the exchange.

### `ticker.tradingDay` — Trading Day Ticker
- Security: `NONE`
- Weight: 4 for each requested symbol. The weight for this request will cap at 200 once the number of symbols in the request is more than 50.
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get trading-day ticker statistics.

When to use it:
Read stats aligned to Binance trading day calculations.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | Query ticker of a single symbol |
| `symbols` | ARRAY of STRING | See docs | Query ticker for multiple symbols |
| `timeZone` | STRING | NO | Default: 0 (UTC) |
| `type` | ENUM | NO | Supported values: FULL or MINI. If none provided, the default is FULL |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple symbols, non-matching ones are simply excluded from the response. Valid values: TRADING, HALT, BREAK |

Operational notes:
- Supported values for timeZone: Hours and minutes (e.g. -1:00, 05:45) Only hours (e.g. 0, 8, 4)
- Hours and minutes (e.g. -1:00, 05:45)
- Only hours (e.g. 0, 8, 4)

### `ticker` — Rolling window price change statistics
- Security: `NONE`
- Weight: Adjusted based on the number of requested symbols:
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get rolling-window price change statistics.

When to use it:
Read rolling-window ticker statistics over configurable windows.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | Query ticker of a single symbol |
| `symbols` | ARRAY of STRING | See docs | Query ticker for multiple symbols |
| `type` | ENUM | NO | Ticker type: FULL (default) or MINI |
| `windowSize` | ENUM | NO | Default 1d |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

Operational notes:
- Either symbol or symbols must be specified.
- Maximum number of symbols in one request: 200.
- Window size units cannot be combined. E.g., 1d 2h is not supported.

### `ticker.price` — Symbol price ticker
- Security: `NONE`
- Weight: Adjusted based on the number of requested symbols:
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get last price ticker.

When to use it:
Read last traded price for one or many symbols.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Query price for a single symbol |
| `symbols` | ARRAY of STRING | See docs | Query price for multiple symbols |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS.For multiple or all symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

Operational notes:
- symbol and symbols cannot be used together.
- If no symbol is specified, returns information about all symbols currently trading on the exchange.

### `ticker.book` — Symbol order book ticker
- Security: `NONE`
- Weight: Adjusted based on the number of requested symbols:
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests)

What this method does:
Get best bid/ask ticker.

When to use it:
Read best bid/ask top-of-book quotes.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Query ticker for a single symbol |
| `symbols` | ARRAY of STRING | See docs | Query ticker for multiple symbols |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple or all symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

Operational notes:
- symbol and symbols cannot be used together.
- If no symbol is specified, returns information about all symbols currently trading on the exchange.

## Account / Order Data

### `account.status` — Account information (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query account information.

When to use it:
Read account balances, permissions, and account-level state.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `apiKey` | STRING | YES | - |
| `omitZeroBalances` | BOOLEAN | NO | When set to true, emits only the non-zero balances of an account. Default value: false |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

### `order.status` — Query order (USER_DATA)
- Security: `USER_DATA`
- Weight: 4
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Check execution status of an order.

When to use it:
Read lifecycle status and execution details for one order.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | YES | Lookup order by orderId |
| `origClientOrderId` | STRING | See docs | Lookup order by clientOrderId |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

Operational notes:
- If both orderId and origClientOrderId are provided, the orderId is searched first, then the origClientOrderId from that result is checked against that order. If both conditions are not met the request will be rejected.
- For some historical orders the cummulativeQuoteQty response field may be negative, meaning the data is not available at this time.

### `openOrders.status` — Current open orders (USER_DATA)
- Security: `USER_DATA`
- Weight: Adjusted based on the number of requested symbols:
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query open orders.

When to use it:
List currently open orders.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | If omitted, open orders for all symbols are returned |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

### `allOrders` — Account order history (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query account order history.

When to use it:
Read historical order records for a symbol.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | NO | Order ID to begin at |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

Operational notes:
- If startTime and/or endTime are specified, orderId is ignored. Orders are filtered by time of the last execution status update.
- If orderId is specified, return orders with order ID >= orderId.
- If no condition is specified, the most recent orders are returned.
- For some historical orders the cummulativeQuoteQty response field may be negative, meaning the data is not available at this time.
- The time between startTime and endTime can't be longer than 24 hours.

### `orderList.status` — Query Order list (USER_DATA)
- Security: `USER_DATA`
- Weight: 4
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query an order list.

When to use it:
Read a specific order list status/details.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `origClientOrderId` | STRING | NO* | Query order list by listClientOrderId.orderListId or origClientOrderId must be provided. |
| `orderListId` | INT | See docs | Query order list by orderListId.orderListId or origClientOrderId must be provided. |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

Operational notes:
- origClientOrderId refers to listClientOrderId of the order list itself.
- If both origClientOrderId and orderListId parameters are specified, only origClientOrderId is used and orderListId is ignored.

### `openOrderLists.status` — Current open Order lists (USER_DATA)
- Security: `USER_DATA`
- Weight: 6
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query open order lists.

When to use it:
Read currently open order lists.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

### `allOrderLists` — Account order list history (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query account order-list history.

When to use it:
Read historical order-list records.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `fromId` | INT | NO | Order list ID to begin at |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

Operational notes:
- If startTime and/or endTime are specified, fromId is ignored. Order lists are filtered by transactionTime of the last order list execution status update.
- If fromId is specified, return order lists with order list ID >= fromId.
- If no condition is specified, the most recent order lists are returned.
- The time between startTime and endTime can't be longer than 24 hours.

### `myTrades` — Account trade history (USER_DATA)
- Security: `USER_DATA`
- Weight: ConditionWeightWithout orderId20With orderId5
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query account trade history.

When to use it:
Read your trade-fill history.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | NO | - |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `fromId` | INT | NO | First trade ID to query |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

Operational notes:
- If fromId is specified, return trades with trade ID >= fromId.
- If startTime and/or endTime are specified, trades are filtered by execution time (time). fromId cannot be used together with startTime and endTime.
- If orderId is specified, only trades related to that order are returned. startTime and endTime cannot be used together with orderId.
- If no condition is specified, the most recent trades are returned.
- The time between startTime and endTime can't be longer than 24 hours.

### `account.rateLimits.orders` — Unfilled Order Count (USER_DATA)
- Security: `USER_DATA`
- Weight: 40
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query unfilled order count.

When to use it:
Read order-rate-limit counters for your account.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

### `myPreventedMatches` — Account prevented matches (USER_DATA)
- Security: `USER_DATA`
- Weight: CaseWeightIf symbol is invalid2Querying by preventedMatchId2Querying by orderId20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query prevented matches.

When to use it:
Read STP prevented match records.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `preventedMatchId` | LONG | NO | - |
| `orderId` | LONG | NO | - |
| `fromPreventedMatchId` | LONG | NO | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### `myAllocations` — Account allocations (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query allocations.

When to use it:
Read SOR allocation records.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | Yes | - |
| `startTime` | LONG | No | - |
| `endTime` | LONG | No | - |
| `fromAllocationId` | INT | No | - |
| `limit` | INT | No | Default: 500; Maximum: 1000 |
| `orderId` | LONG | No | - |
| `recvWindow` | DECIMAL | No | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | No | - |

### `account.commission` — Account Commission Rates (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query account commission rates.

When to use it:
Read account commission rate settings.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |

### `order.amendments` — Query Order Amendments (USER_DATA)
- Security: `USER_DATA`
- Weight: 4
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query order amendments.

When to use it:
Read amendment history for orders.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | YES | - |
| `fromExecutionId` | LONG | NO | - |
| `limit` | LONG | NO | Default:500; Maximum: 1000 |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### `myFilters` — Query Relevant Filters (USER_DATA)
- Security: `USER_DATA`
- Weight: 40
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests)

What this method does:
Query relevant filters.

When to use it:
Read account-relevant exchange filters and constraints.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

## Session Auth

### `session.logon` — Log in with API key (SIGNED)
- Security: `SIGNED`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests)

What this method does:
Authenticate WebSocket session using API key signature.

When to use it:
Authenticate session so subsequent private methods can omit per-request signatures.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `apiKey` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `signature` | STRING | YES | - |
| `timestamp` | LONG | YES | - |

### `session.status` — Query session status
- Security: `See method docs`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests)

What this method does:
Query WebSocket session status.

When to use it:
Read current session authentication/subscription state.

Key parameters:
- None

### `session.logout` — Log out of the session
- Security: `See method docs`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests)

What this method does:
Remove authentication state from current WebSocket session.

When to use it:
Clear authenticated session key state while keeping socket open.

Key parameters:
- None

## User Stream Control

### `userDataStream.subscribe` — Subscribe to User Data Stream (USER_STREAM)
- Security: `USER_STREAM`
- Weight: 2
- Data Source: See docs
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests)

What this method does:
Subscribe to User Data Stream on current session.

When to use it:
Start account event stream subscription on this WS API session.

Key parameters:
- None

Operational notes:
- This method requires an authenticated WebSocket connection using Ed25519 keys. Please refer to session.logon.
- To check the subscription status, use session.status, see the userDataStream flag indicating you have have an active subscription.
- User Data Stream events are available in both JSON and SBE sessions. Please refer to User Data Streams for the event format details. For SBE, only SBE schema 2:1 or later is supported.
- Please refer to User Data Streams for the event format details.
- For SBE, only SBE schema 2:1 or later is supported.

### `userDataStream.unsubscribe` — Unsubscribe from User Data Stream
- Security: `See method docs`
- Weight: 2
- Data Source: See docs
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests)

What this method does:
Unsubscribe from User Data Stream subscriptions.

When to use it:
Stop one/all user-data-stream subscriptions.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `subscriptionId` | INT | No | When called with no parameter, this will close all subscriptions. When called with the subscriptionId parameter, this will attempt to close the subscription with that subscription id, if it exists. |

### `session.subscriptions` — Listing all subscriptions
- Security: `See method docs`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests)

What this method does:
List all active User Data Stream subscriptions.

When to use it:
List active user-data-stream subscriptions on current session.

Key parameters:
- None

### `userDataStream.subscribe.signature` — Subscribe to User Data Stream through signature subscription (USER_STREAM)
- Security: `USER_STREAM`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests)

What this method does:
Subscribe to User Data Stream using per-request signature.

When to use it:
Start user-data-stream subscription using per-account signature.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `apiKey` | STRING | Yes | - |
| `timestamp` | LONG | Yes | - |
| `signature` | STRING | Yes | - |
| `recvWindow` | DECIMAL | No | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |

