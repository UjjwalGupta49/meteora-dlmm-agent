# User Data Stream Events (Spot)

These are the push event types available on Spot user data streams.

| Section | Event Type(s) | Docs |
| --- | --- | --- |
| Account Update | `outboundAccountPosition` | [link](https://developers.binance.com/docs/binance-spot-api-docs/user-data-stream) |
| Balance Update | `balanceUpdate` | [link](https://developers.binance.com/docs/binance-spot-api-docs/user-data-stream) |
| Order Update | `executionReport, listStatus` | [link](https://developers.binance.com/docs/binance-spot-api-docs/user-data-stream) |
| Event Stream Terminated | `eventStreamTerminated` | [link](https://developers.binance.com/docs/binance-spot-api-docs/user-data-stream) |
| External Lock Update | `externalLockUpdate` | [link](https://developers.binance.com/docs/binance-spot-api-docs/user-data-stream) |

Notes:
- Event payload formats are defined in the official User Data Stream docs.
- Prefer WebSocket API user stream subscriptions for new integrations.
