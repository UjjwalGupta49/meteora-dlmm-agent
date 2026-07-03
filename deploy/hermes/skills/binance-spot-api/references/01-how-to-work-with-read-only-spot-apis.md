# How To Work With Binance Spot Read-Only APIs

## API surfaces
- REST API docs root: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-api-information
- WebSocket Streams docs root: https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams
- WebSocket API docs root: https://developers.binance.com/docs/binance-spot-api-docs/websocket-api/general-api-information
- SBE Market Data docs root: https://developers.binance.com/docs/binance-spot-api-docs/sbe-market-data-streams

## Base endpoints
- REST: https://api.binance.com
- REST alternatives: https://api-gcp.binance.com, https://api1.binance.com, https://api2.binance.com, https://api3.binance.com, https://api4.binance.com
- Market-data-only REST endpoint: https://data-api.binance.vision
- WebSocket Streams: wss://stream.binance.com:9443 (or :443)
- WebSocket API: wss://ws-api.binance.com:443/ws-api/v3 (or :9443)
- SBE Streams: stream-sbe.binance.com (or stream-sbe.binance.com:9443)

## Security model for read-only
- `NONE`: Public market data, no signature needed.
- `USER_DATA`: Private account/order/trade read access; requires signed request with API key.
- `USER_STREAM`: User Data Stream subscription management.
- REST signed requests require `timestamp` and `signature`; optional `recvWindow` (max 60000ms; defaults to 5000ms).
- WebSocket API session authentication methods (`session.logon`, `session.status`, `session.logout`) are for session control; they are optional, because private methods can also include `apiKey` and `signature` per request.

## Rate limits and reliability
- REST and WebSocket API enforce request weight and order-count limits; inspect `exchangeInfo` and response headers/`rateLimits` fields.
- REST 429 indicates limit violation; repeated abuse can produce 418 IP ban with `Retry-After`.
- WebSocket connections are valid for 24 hours and require responding to ping frames with pong.

## Practical read-only flow
1. Public market data: start with REST `GET /api/v3/exchangeInfo`, then fetch ticker/orderbook/trade endpoints.
2. Real-time market data: subscribe via WebSocket Streams (`<symbol>@...` channels).
3. Private account data: use signed REST `USER_DATA` endpoints or WebSocket API account methods.
4. Real-time private events: open User Data Stream subscription and consume account/order events.
