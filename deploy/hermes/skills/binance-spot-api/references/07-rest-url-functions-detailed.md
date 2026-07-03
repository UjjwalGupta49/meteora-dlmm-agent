# REST URL Functions (Detailed, Read-Only Spot)

Each section below explains what the URL does, where it fits, key parameters, and constraints.

## General

### GET `/api/v3/ping` — Test connectivity
- Security: `NONE`
- Weight: 1
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints)

What this URL does:
Test connectivity to the REST API.

When to use it:
Health-check your connectivity path to Binance Spot REST.

Key parameters:
- None

### GET `/api/v3/time` — Check server time
- Security: `NONE`
- Weight: 1
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints)

What this URL does:
Test connectivity and return the current server time.

When to use it:
Sync client time and prevent timestamp/signature drift errors.

Key parameters:
- None

### GET `/api/v3/exchangeInfo` — Exchange information
- Security: `NONE`
- Weight: 20
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints)

What this URL does:
Return exchange trading rules and symbol metadata.

When to use it:
Discover symbols, trading rules, permissions, and rate-limit metadata.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | No | Example: curl -X GET "https://api.binance.com/api/v3/exchangeInfo?symbol=BNBBTC" |
| `symbols` | ARRAY OF STRING | No | Examples: curl -X GET "https://api.binance.com/api/v3/exchangeInfo?symbols=%5B%22BNBBTC%22,%22BTCUSDT%22%5D" or curl -g -X GET 'https://api.binance.com/api/v3/exchangeInfo?symbols=["BTCUSDT","BNBBTC"]' |
| `permissions` | ENUM | No | Examples: curl -X GET "https://api.binance.com/api/v3/exchangeInfo?permissions=SPOT" or curl -X GET "https://api.binance.com/api/v3/exchangeInfo?permissions=%5B%22MARGIN%22%2C%22LEVERAGED%22%5D" or curl -g -X GET 'https://api.binance.com/api/v3/exchangeInfo?permissions=["MARGIN","LEVERAGED"]' |
| `showPermissionSets` | BOOLEAN | No | Controls whether the content of the permissionSets field is populated or not. Defaults to true |
| `symbolStatus` | ENUM | No | Filters for symbols that have this tradingStatus. Valid values: TRADING, HALT, BREAK Cannot be used in combination with symbols or symbol. |

Operational notes:
- If the value provided to symbol or symbols do not exist, the endpoint will throw an error saying the symbol is invalid.
- All parameters are optional.
- permissions can support single or multiple values (e.g. SPOT, ["MARGIN","LEVERAGED"]). This cannot be used in combination with symbol or symbols.
- If permissions parameter not provided, all symbols that have either SPOT, MARGIN, or LEVERAGED permission will be exposed. To display symbols with any permission you need to specify them explicitly in permissions: (e.g. ["SPOT","MARGIN",...].). See Account and Symbol Permissions for the full list.
- To display symbols with any permission you need to specify them explicitly in permissions: (e.g. ["SPOT","MARGIN",...].). See Account and Symbol Permissions for the full list.

## Market Data

### GET `/api/v3/depth` — Order book
- Security: `NONE`
- Weight: Adjusted based on the limit:
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get a current order-book snapshot for a symbol.

When to use it:
Build an order-book snapshot for a symbol before applying updates.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `limit` | INT | NO | Default: 100; Maximum: 5000. If limit > 5000, only 5000 entries will be returned. |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus. A status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. Valid values: TRADING, HALT, BREAK |

### GET `/api/v3/trades` — Recent trades list
- Security: `NONE`
- Weight: 25
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get recent public trades.

When to use it:
Read the latest public trades for recent market activity.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |

### GET `/api/v3/historicalTrades` — Old trade lookup
- Security: `NONE`
- Weight: 25
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get older public trades from database history.

When to use it:
Backfill older trade history from the database using trade IDs.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |
| `fromId` | LONG | NO | TradeId to fetch from. Default gets most recent trades. |

### GET `/api/v3/aggTrades` — Compressed/Aggregate trades list
- Security: `NONE`
- Weight: 4
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get compressed aggregate trades grouped by taker order/price/time.

When to use it:
Analyze taker-flow using aggregated trade records.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `fromId` | LONG | NO | ID to get aggregate trades from INCLUSIVE. |
| `startTime` | LONG | NO | Timestamp in ms to get aggregate trades from INCLUSIVE. |
| `endTime` | LONG | NO | Timestamp in ms to get aggregate trades until INCLUSIVE. |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |

### GET `/api/v3/klines` — Kline/Candlestick data
- Security: `NONE`
- Weight: 2
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get candlestick bars identified by open time.

When to use it:
Fetch canonical candlestick data for charting and time-series analysis.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `interval` | ENUM | YES | - |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `timeZone` | STRING | NO | Default: 0 (UTC) |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |

Operational notes:
- If startTime and endTime are not sent, the most recent klines are returned.
- Supported values for timeZone: Hours and minutes (e.g. -1:00, 05:45) Only hours (e.g. 0, 8, 4) Accepted range is strictly [-12:00 to +14:00] inclusive
- Hours and minutes (e.g. -1:00, 05:45)
- Only hours (e.g. 0, 8, 4)
- Accepted range is strictly [-12:00 to +14:00] inclusive
- If timeZone provided, kline intervals are interpreted in that timezone instead of UTC.
- Note that startTime and endTime are always interpreted in UTC, regardless of timeZone.

### GET `/api/v3/uiKlines` — UIKlines
- Security: `NONE`
- Weight: 2
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get UI-optimized candlestick bars.

When to use it:
Fetch chart-optimized candlestick output intended for UI display.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `interval` | ENUM | YES | See klines |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `timeZone` | STRING | NO | Default: 0 (UTC) |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |

### GET `/api/v3/avgPrice` — Current average price
- Security: `NONE`
- Weight: 2
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get current average price for a symbol.

When to use it:
Read short-window average price reference for a symbol.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |

### GET `/api/v3/ticker/24hr` — 24hr ticker price change statistics
- Security: `NONE`
- Weight: Parameter Symbols Provided Weight symbol 1 2 symbol parameter is omitted 80 symbols 1-20 2 21-100 40 101 or more 80 symbols parameter is omitted 80
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get 24-hour ticker price change statistics.

When to use it:
Get 24-hour rolling stats like price change and volume.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Parameter symbol and symbols cannot be used in combination. If neither parameter is sent, tickers for all symbols will be returned in an array. Examples of accepted format for the symbols parameter: ["BTCUSDT","BNBUSDT"] or %5B%22BTCUSDT%22,%22BNBUSDT%22%5D |
| `symbols` | STRING | See docs | NO |
| `type` | ENUM | NO | Supported values: FULL or MINI. If none provided, the default is FULL |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple or all symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

### GET `/api/v3/ticker/tradingDay` — Trading Day Ticker
- Security: `NONE`
- Weight: 4 for each requested symbol. The weight for this request will cap at 200 once the number of symbols in the request is more than 50.
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get trading-day ticker statistics.

When to use it:
Get exchange trading-day statistics rather than generic rolling windows.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | Either symbol or symbols must be provided Examples of accepted format for the symbols parameter: ["BTCUSDT","BNBUSDT"] or %5B%22BTCUSDT%22,%22BNBUSDT%22%5D The maximum number of symbols allowed in a request is 100. |
| `symbols` | - | See docs | - |
| `timeZone` | STRING | NO | Default: 0 (UTC) |
| `type` | ENUM | NO | Supported values: FULL or MINI. If none provided, the default is FULL |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

Operational notes:
- Supported values for timeZone: Hours and minutes (e.g. -1:00, 05:45) Only hours (e.g. 0, 8, 4)
- Hours and minutes (e.g. -1:00, 05:45)
- Only hours (e.g. 0, 8, 4)

### GET `/api/v3/ticker/price` — Symbol price ticker
- Security: `NONE`
- Weight: Parameter Symbols Provided Weight symbol 1 2 symbol parameter is omitted 4 symbols Any 4
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get latest price ticker data.

When to use it:
Fetch last price for one or many symbols with minimal payload.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Parameter symbol and symbols cannot be used in combination. If neither parameter is sent, prices for all symbols will be returned in an array. Examples of accepted format for the symbols parameter: ["BTCUSDT","BNBUSDT"] or %5B%22BTCUSDT%22,%22BNBUSDT%22%5D |
| `symbols` | STRING | See docs | NO |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple or all symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

### GET `/api/v3/ticker/bookTicker` — Symbol order book ticker
- Security: `NONE`
- Weight: Parameter Symbols Provided Weight symbol 1 2 symbol parameter is omitted 4 symbols Any 4
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get best bid/ask for symbols.

When to use it:
Read best bid/ask top-of-book quotes for one or many symbols.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | Parameter symbol and symbols cannot be used in combination. If neither parameter is sent, bookTickers for all symbols will be returned in an array. Examples of accepted format for the symbols parameter: ["BTCUSDT","BNBUSDT"] or %5B%22BTCUSDT%22,%22BNBUSDT%22%5D |
| `symbols` | STRING | See docs | NO |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS. For multiple or all symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

### GET `/api/v3/ticker` — Rolling window price change statistics
- Security: `NONE`
- Weight: 4 for each requested symbol regardless of windowSize. The weight for this request will cap at 200 once the number of symbols in the request is more than 50.
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)

What this URL does:
Get rolling-window price change statistics.

When to use it:
Query rolling-window ticker stats over configurable windows.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | Either symbol or symbols must be provided Examples of accepted format for the symbols parameter: ["BTCUSDT","BNBUSDT"] or %5B%22BTCUSDT%22,%22BNBUSDT%22%5D The maximum number of symbols allowed in a request is 100. |
| `symbols` | - | See docs | - |
| `windowSize` | ENUM | NO | Defaults to 1d if no parameter provided Supported windowSize values: 1m,2m....59m for minutes 1h, 2h....23h - for hours 1d...7d - for days Units cannot be combined (e.g. 1d2h is not allowed) |
| `type` | ENUM | NO | Supported values: FULL or MINI. If none provided, the default is FULL |
| `symbolStatus` | ENUM | NO | Filters for symbols that have this tradingStatus.For a single symbol, a status mismatch returns error -1220 SYMBOL_DOES_NOT_MATCH_STATUS.For multiple symbols, non-matching ones are simply excluded from the response.Valid values: TRADING, HALT, BREAK |

## Account / Order Data

### GET `/api/v3/account` — Account information (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get current account information and balances.

When to use it:
Read balances, permissions, commissions, and account status flags.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `omitZeroBalances` | BOOLEAN | NO | When set to true, emits only the non-zero balances of an account. Default value: false |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/order` — Query order (USER_DATA)
- Security: `USER_DATA`
- Weight: 4
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get status/details for a specific order.

When to use it:
Check current status and execution fields for a specific order.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | NO | - |
| `origClientOrderId` | STRING | NO | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

Operational notes:
- Either orderId or origClientOrderId must be sent.
- If both orderId and origClientOrderId are provided, the orderId is searched first, then the origClientOrderId from that result is checked against that order. If both conditions are not met the request will be rejected.
- For some historical orders cummulativeQuoteQty will be < 0, meaning the data is not available at this time.

### GET `/api/v3/openOrders` — Current open orders (USER_DATA)
- Security: `USER_DATA`
- Weight: 6 for a single symbol; 80 when the symbol parameter is omitted
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get currently open orders.

When to use it:
List currently open orders by symbol or across the account.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | NO | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/allOrders` — All orders (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get current and historical orders for a symbol.

When to use it:
Review historical order records for a symbol (open, filled, canceled).

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | NO | - |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

Operational notes:
- If orderId is set, it will get orders >= that orderId. Otherwise most recent orders are returned.
- For some historical orders cummulativeQuoteQty will be < 0, meaning the data is not available at this time.
- If startTime and/or endTime provided, orderId is not required.
- The time between startTime and endTime can't be longer than 24 hours.

### GET `/api/v3/orderList` — Query Order list (USER_DATA)
- Security: `USER_DATA`
- Weight: 4
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get details for a specific order list.

When to use it:
Inspect a specific order list (e.g., OCO/OTO/OTOCO) by identifier.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `orderListId` | LONG | NO* | Query order list by orderListId. orderListId or origClientOrderId must be provided. |
| `origClientOrderId` | STRING | NO* | Query order list by listClientOrderId. orderListId or origClientOrderId must be provided. |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/allOrderList` — Query all Order lists (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get account order-list history.

When to use it:
Retrieve historical order-list records for reconciliation.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `fromId` | LONG | NO | If supplied, neither startTime or endTime can be provided |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `limit` | INT | NO | Default: 500; Maximum: 1000 |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/openOrderList` — Query Open Order lists (USER_DATA)
- Security: `USER_DATA`
- Weight: 6
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get currently open order lists.

When to use it:
Retrieve currently open order lists for active strategy tracking.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/myTrades` — Account trade list (USER_DATA)
- Security: `USER_DATA`
- Weight: ConditionWeightWithout orderId20With orderId5
- Data Source: Memory => Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get account trade-fill history.

When to use it:
Read your account trade fills for a symbol and time range.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | NO | This can only be used in combination with symbol. |
| `startTime` | LONG | NO | - |
| `endTime` | LONG | NO | - |
| `fromId` | LONG | NO | TradeId to fetch from. Default gets most recent trades. |
| `limit` | INT | NO | Default: 500; Maximum: 1000. |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

Operational notes:
- If fromId is set, it will get trades >= that fromId. Otherwise most recent trades are returned.
- The time between startTime and endTime can't be longer than 24 hours.
- These are the supported combinations of all parameters: symbol symbol + orderId symbol + startTime symbol + endTime symbol + fromId symbol + startTime + endTime symbol+ orderId + fromId
- symbol
- symbol + orderId
- symbol + startTime
- symbol + endTime
- symbol + fromId
- symbol + startTime + endTime
- symbol+ orderId + fromId

### GET `/api/v3/rateLimit/order` — Query Unfilled Order Count (USER_DATA)
- Security: `USER_DATA`
- Weight: 40
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get unfilled order count usage.

When to use it:
Monitor unfilled-order counters tied to order-rate limiting.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/myPreventedMatches` — Query Prevented Matches (USER_DATA)
- Security: `USER_DATA`
- Weight: CaseWeightIf symbol is invalid2Querying by preventedMatchId2Querying by orderId20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get prevented-match records.

When to use it:
Inspect STP prevented-match records for compliance/debugging.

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

### GET `/api/v3/myAllocations` — Query Allocations (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get allocation records.

When to use it:
Inspect allocation records for SOR-related executions.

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

### GET `/api/v3/account/commission` — Query Commission Rates (USER_DATA)
- Security: `USER_DATA`
- Weight: 20
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get account commission rates.

When to use it:
Read current maker/taker/buyer/seller commission rates.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |

### GET `/api/v3/order/amendments` — Query Order Amendments (USER_DATA)
- Security: `USER_DATA`
- Weight: 4
- Data Source: Database
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get order amendment history.

When to use it:
Audit amendment history for an order (keep-priority changes).

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `orderId` | LONG | YES | - |
| `fromExecutionId` | LONG | NO | - |
| `limit` | LONG | NO | Default:500; Maximum: 1000 |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

### GET `/api/v3/myFilters` — Query relevant filters (USER_DATA)
- Security: `USER_DATA`
- Weight: 40
- Data Source: Memory
- Docs: [https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints)

What this URL does:
Get filters relevant to this account.

When to use it:
Read account-relevant filters and constraints affecting your orders.

Key parameters:

| Name | Type | Required | Purpose |
| --- | --- | --- | --- |
| `symbol` | STRING | YES | - |
| `recvWindow` | DECIMAL | NO | The value cannot be greater than 60000. Supports up to three decimal places of precision (e.g., 6000.346) so that microseconds may be specified. |
| `timestamp` | LONG | YES | - |

