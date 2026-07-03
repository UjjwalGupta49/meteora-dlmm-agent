# WebSocket API Read-Only Methods (Spot)

This includes market-data queries, account-data queries, and required session/user-stream control methods for private data consumption.

| Category | Method | Action | Security | Docs |
| --- | --- | --- | --- | --- |
| General | `ping` | Test connectivity | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests) |
| General | `time` | Check server time | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests) |
| General | `exchangeInfo` | Exchange information | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-requests) |
| Market Data | `depth` | Order book | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `trades.recent` | Recent trades | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `trades.historical` | Historical trades | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `trades.aggregate` | Aggregate trades | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `klines` | Klines | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `uiKlines` | UI Klines | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `avgPrice` | Current average price | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `ticker.24hr` | 24hr ticker price change statistics | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `ticker.tradingDay` | Trading Day Ticker | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `ticker` | Rolling window price change statistics | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `ticker.price` | Symbol price ticker | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Market Data | `ticker.book` | Symbol order book ticker | `NONE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/market-data-requests) |
| Account / Order Data | `account.status` | Account information (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `order.status` | Query order (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `openOrders.status` | Current open orders (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `allOrders` | Account order history (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `orderList.status` | Query Order list (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `openOrderLists.status` | Current open Order lists (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `allOrderLists` | Account order list history (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `myTrades` | Account trade history (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `account.rateLimits.orders` | Unfilled Order Count (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `myPreventedMatches` | Account prevented matches (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `myAllocations` | Account allocations (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `account.commission` | Account Commission Rates (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `order.amendments` | Query Order Amendments (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Account / Order Data | `myFilters` | Query Relevant Filters (USER_DATA) | `USER_DATA` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/account-requests) |
| Session Auth | `session.logon` | Log in with API key (SIGNED) | `SIGNED` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests) |
| Session Auth | `session.status` | Query session status | `See method docs` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests) |
| Session Auth | `session.logout` | Log out of the session | `See method docs` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/authentication-requests) |
| User Stream Control | `userDataStream.subscribe` | Subscribe to User Data Stream (USER_STREAM) | `USER_STREAM` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests) |
| User Stream Control | `userDataStream.unsubscribe` | Unsubscribe from User Data Stream | `See method docs` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests) |
| User Stream Control | `session.subscriptions` | Listing all subscriptions | `See method docs` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests) |
| User Stream Control | `userDataStream.subscribe.signature` | Subscribe to User Data Stream through signature subscription (USER_STREAM) | `USER_STREAM` | [link](https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/user-data-stream-requests) |
