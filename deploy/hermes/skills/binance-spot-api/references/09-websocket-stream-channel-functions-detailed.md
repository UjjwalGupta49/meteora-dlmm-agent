# WebSocket Stream Channel Functions (Detailed, Spot)

- Base endpoint: `wss://stream.binance.com:9443` (or `wss://stream.binance.com:443`)
- Raw path: `/ws/<streamName>`
- Combined path: `/stream?streams=<stream1>/<stream2>/...`
- Docs: [web-socket-streams](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams)

## Subscription Control Actions

### Subscribe to a stream
- Methods: `SUBSCRIBE`
- Function: Add one or more stream channels (for example `<symbol>@trade`, `<symbol>@depth`) to the current connection so live events start flowing.

### Unsubscribe to a stream
- Methods: `UNSUBSCRIBE`
- Function: Remove one or more stream channels from the current connection so those events stop.

### Listing Subscriptions
- Methods: `LIST_SUBSCRIPTIONS`
- Function: Return the list of stream names currently subscribed on this connection.

### Setting Properties
- Methods: `SET_PROPERTY`
- Function: Currently, the only property that can be set is whether combined stream payloads are enabled or not. The combined property is set to false when connecting using /ws/ ("raw streams") and true when connecting using /stream/.

### Retrieving Properties
- Methods: `GET_PROPERTY`
- Function: Query current connection property values (notably whether combined stream payload wrapping is enabled).

## Stream Channels

### Aggregate Trade Streams
- Stream name: `<symbol>@aggTrade`
- Update speed: Real-time
- Function: The Aggregate Trade Streams push trade information that is aggregated for a single taker order.

### Trade Streams
- Stream name: `<symbol>@trade`
- Update speed: Real-time
- Function: The Trade Streams push raw trade information; each trade has a unique buyer and seller.

### Kline/Candlestick Streams for UTC
- Stream name: `<symbol>@kline_<interval>`
- Update speed: 1000ms for 1s, 2000ms for the other intervals
- Function: The Kline/Candlestick Stream push updates to the current klines/candlestick every second in UTC+0 timezone

### Kline/Candlestick Streams with timezone offset
- Stream name: `<symbol>@kline_<interval>@+08:00`
- Update speed: 1000ms for 1s, 2000ms for the other intervals
- Function: The Kline/Candlestick Stream push updates to the current klines/candlestick every second in UTC+8 timezone

### Individual Symbol Mini Ticker Stream
- Stream name: `<symbol>@miniTicker`
- Update speed: 1000ms
- Function: 24hr rolling window mini-ticker statistics. These are NOT the statistics of the UTC day, but a 24hr rolling window for the previous 24hrs.

### All Market Mini Tickers Stream
- Stream name: `!miniTicker@arr`
- Update speed: 1000ms
- Function: 24hr rolling window mini-ticker statistics for all symbols that changed in an array. These are NOT the statistics of the UTC day, but a 24hr rolling window for the previous 24hrs. Note that only tickers that have changed will be present in the array.

### Individual Symbol Ticker Streams
- Stream name: `<symbol>@ticker`
- Update speed: 1000ms
- Function: 24hr rolling window ticker statistics for a single symbol. These are NOT the statistics of the UTC day, but a 24hr rolling window for the previous 24hrs.

### Individual Symbol Rolling Window Statistics Streams
- Stream name: `<symbol>@ticker_<window_size>`
- Update speed: 1000ms
- Function: Rolling window ticker statistics for a single symbol, computed over multiple windows.

### All Market Rolling Window Statistics Streams
- Stream name: `!ticker_<window-size>@arr`
- Update speed: 1000ms
- Function: Rolling window ticker statistics for all market symbols, computed over multiple windows. Note that only tickers that have changed will be present in the array.

### Individual Symbol Book Ticker Streams
- Stream name: `<symbol>@bookTicker`
- Update speed: Real-time
- Function: Pushes any update to the best bid or ask's price or quantity in real-time for a specified symbol. Multiple <symbol>@bookTicker streams can be subscribed to over one connection.

### Average Price
- Stream name: `<symbol>@avgPrice`
- Update speed: 1000ms
- Function: Average price streams push changes in the average price over a fixed time interval.

### Partial Book Depth Streams
- Stream name: `<symbol>@depth<levels> OR <symbol>@depth<levels>@100ms`
- Update speed: 1000ms or 100ms
- Function: Top <levels> bids and asks, pushed every second. Valid <levels> are 5, 10, or 20.

### Diff. Depth Stream
- Stream name: `<symbol>@depth OR <symbol>@depth@100ms`
- Update speed: 1000ms or 100ms
- Function: Order book price and quantity depth updates used to locally manage an order book.
