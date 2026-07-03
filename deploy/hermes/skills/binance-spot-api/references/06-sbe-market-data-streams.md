# SBE Market Data Streams (Spot)

Key requirements from official docs:
- Endpoint: `stream-sbe.binance.com` (or `stream-sbe.binance.com:9443`)
- API key required in `X-MBX-APIKEY` header
- Only Ed25519 API keys are supported for SBE stream access
- Events are delivered as binary SBE frames; live subscribe/unsubscribe control remains JSON text frames

| Action | Stream Name | Update Speed | Docs |
| --- | --- | --- | --- |
| Trades Streams | `<symbol>@trade` | Real time | [link](https://developers.binance.com/docs/binance-spot-api-docs/sbe-market-data-streams) |
| Best Bid/Ask Streams | `<symbol>@bestBidAsk` | Real time | [link](https://developers.binance.com/docs/binance-spot-api-docs/sbe-market-data-streams) |
| Diff. Depth Streams | `<symbol>@depth` | 50ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/sbe-market-data-streams) |
| Partial Book Depth Streams | `<symbol>@depth20` | 50ms | [link](https://developers.binance.com/docs/binance-spot-api-docs/sbe-market-data-streams) |
