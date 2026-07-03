# WebSocket Streams Read-Only Actions (Spot)

## Connection
- Base: `wss://stream.binance.com:9443` (or `wss://stream.binance.com:443`)
- Raw stream path: `/ws/<streamName>`
- Combined stream path: `/stream?streams=<stream1>/<stream2>/...`

## Live subscription control methods
| Action | Control Method(s) | Docs |
| --- | --- | --- |
| Subscribe to a stream | `SUBSCRIBE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Unsubscribe to a stream | `UNSUBSCRIBE` | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Listing Subscriptions | `LIST_SUBSCRIPTIONS` | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Setting Properties | `SET_PROPERTY` | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Retrieving Properties | `GET_PROPERTY` | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |

## Market data stream channels
| Action | Stream Name | Update Speed | Docs |
| --- | --- | --- | --- |
| Aggregate Trade Streams | `<symbol>@aggTrade` | Real-time | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Trade Streams | `<symbol>@trade` | Real-time | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Kline/Candlestick Streams for UTC | `<symbol>@kline_<interval>` | 1000ms for 1s, 2000ms for the other intervals | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Kline/Candlestick Streams with timezone offset | `<symbol>@kline_<interval>@+08:00` | 1000ms for 1s, 2000ms for the other intervals | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Individual Symbol Mini Ticker Stream | `<symbol>@miniTicker` | 1000ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| All Market Mini Tickers Stream | `!miniTicker@arr` | 1000ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Individual Symbol Ticker Streams | `<symbol>@ticker` | 1000ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Individual Symbol Rolling Window Statistics Streams | `<symbol>@ticker_<window_size>` | 1000ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| All Market Rolling Window Statistics Streams | `!ticker_<window-size>@arr` | 1000ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Individual Symbol Book Ticker Streams | `<symbol>@bookTicker` | Real-time | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Average Price | `<symbol>@avgPrice` | 1000ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Partial Book Depth Streams | `<symbol>@depth<levels> OR <symbol>@depth<levels>@100ms` | 1000ms or 100ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
| Diff. Depth Stream | `<symbol>@depth OR <symbol>@depth@100ms` | 1000ms or 100ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) |
