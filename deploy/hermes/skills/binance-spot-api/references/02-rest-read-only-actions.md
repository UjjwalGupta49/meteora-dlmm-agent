# REST Read-Only Actions (Spot)

Only `GET` routes are listed below.

| Category | Action | HTTP | Path | Security | Docs |
| --- | --- | --- | --- | --- | --- |
| General | Test connectivity | GET | `/api/v3/ping` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints) |
| General | Check server time | GET | `/api/v3/time` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints) |
| General | Exchange information | GET | `/api/v3/exchangeInfo` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-endpoints) |
| Market Data | Order book | GET | `/api/v3/depth` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Recent trades list | GET | `/api/v3/trades` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Old trade lookup | GET | `/api/v3/historicalTrades` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Compressed/Aggregate trades list | GET | `/api/v3/aggTrades` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Kline/Candlestick data | GET | `/api/v3/klines` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | UIKlines | GET | `/api/v3/uiKlines` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Current average price | GET | `/api/v3/avgPrice` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | 24hr ticker price change statistics | GET | `/api/v3/ticker/24hr` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Trading Day Ticker | GET | `/api/v3/ticker/tradingDay` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Symbol price ticker | GET | `/api/v3/ticker/price` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Symbol order book ticker | GET | `/api/v3/ticker/bookTicker` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Market Data | Rolling window price change statistics | GET | `/api/v3/ticker` | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) |
| Account / Order Data | Account information (USER_DATA) | GET | `/api/v3/account` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query order (USER_DATA) | GET | `/api/v3/order` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Current open orders (USER_DATA) | GET | `/api/v3/openOrders` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | All orders (USER_DATA) | GET | `/api/v3/allOrders` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Order list (USER_DATA) | GET | `/api/v3/orderList` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query all Order lists (USER_DATA) | GET | `/api/v3/allOrderList` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Open Order lists (USER_DATA) | GET | `/api/v3/openOrderList` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Account trade list (USER_DATA) | GET | `/api/v3/myTrades` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Unfilled Order Count (USER_DATA) | GET | `/api/v3/rateLimit/order` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Prevented Matches (USER_DATA) | GET | `/api/v3/myPreventedMatches` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Allocations (USER_DATA) | GET | `/api/v3/myAllocations` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Commission Rates (USER_DATA) | GET | `/api/v3/account/commission` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query Order Amendments (USER_DATA) | GET | `/api/v3/order/amendments` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
| Account / Order Data | Query relevant filters (USER_DATA) | GET | `/api/v3/myFilters` | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) |
