# Santa's Dispatch Hub: Handler Guide

## Challenge Context

Greetings! This Christmas, Santa is preparing to deliver gifts to homes all across
Singapore. But trouble is brewing at the North Pole. **FrostByte**, a malicious threat
actor, has been launching periodic attacks on Santa's gift dispatch hub.

Santa used to rely on a trusty Python handler to ACKnowledge every gift the
dispatch centre sent out. However, FrostByte's campaign has been triggering new
disruptions that the handler has never seen before, and Christmas is on the line.

You have been tasked with helping Santa fight back. The dispatch server sends out sleighs
(packaged as JSON), each carrying one or more gifts. Your job is to improve the handler
so that it survives the disruptions FrostByte throws at it while still acknowledging
every gift on time. The disruptions escalate across **four stages**. Clear all four and
you will earn the flag.

You may rewrite the starter client however you like, in any language, as long as it can
speak to Santa's dispatch hub.

## Getting Started

```
python relay_client.py --url <dispatch server url> --launch-key <DR1-...> --stage <1|2|3|4>
```

* Your unique launch key should have been issued when you registered. 
* Stages must be completed in ascending order.
* Clearing a stage releases the notes for the next one (see `GET /v1/guide`).

## Dispatch Server API Reference

All request and response bodies are JSON. Times are Unix timestamps in seconds (floats).
Every JSON response that carries a time also includes `server_time`.

### Authentication

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/v1/auth/login` | Body: `{"launch_key": "DR1-..."}` |
| POST | `/v1/auth/refresh` | Body: `{"refresh_token": "eyJ..."}` |

Send `Authorization: Bearer <access_token>` on every other call, except those marked as
using the `X-Launch-Key` header.

### Runs

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/v1/runs` | Body: `{"stage": 1}`. Starts a run and returns `run_id`, `nonce` and `ends_at`. |
| GET | `/v1/runs/{run_id}` | Run status: `running`, `passed` or `failed`. |
| DELETE | `/v1/runs/{run_id}` | Abandons the run. |

Only one run may be active at a time. You pass a stage when you've successfully
acknowledged all the deliveries.

### Deliveries

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/v1/runs/{run_id}/feed?cursor=<seq>&limit=<n>` | The sleighs currently on their way. |
| POST | `/v1/runs/{run_id}/acks` | Acknowledges a delivery. Requires an `Idempotency-Key` header. |

A feed item looks like this:

```json
{"id": "GIFT-5e542cb430", "seq": 1, "revision": 1,
 "payload": {"sleigh": "SLEIGH-07", "route": "CC", "from": "CC9", "to": "CC2", "gifts": 14},
 "not_before": 1791729031.20, "due_by": 1791729033.70}
```

Each delivery must be acknowledged exactly once, no earlier than `not_before` and no
later than `due_by`. An acknowledgement looks like this:

```json
{"item_id": "GIFT-5e542cb430", "checksum": "<hex>"}
```

`checksum` is the SHA-256 hex digest of `"<nonce>:<item_id>:<payload>"`, where
`<payload>` is the item's payload serialised as JSON with sorted keys and no whitespace
(`separators=(",", ":")`), and `<nonce>` is the run nonce.

### Reference

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/v1/guide` | Header `X-Launch-Key`. Returns the notes for every stage you have unlocked, as Markdown. |
| GET | `/v1/report` | Header `X-Launch-Key`. Shows your progress, recent runs, and your flag once earned. |

## Errors

Errors come back as JSON with an `error` code and a human-readable `error_description`.

Each stage introduces new kinds of trouble. Some of them are survivable; others, if you
trip over them too often, will end your run and you'll need to restart.

When a run fails, `/v1/report` tells you what went wrong. From there it is up to you:
reading the symptoms, applying sound software engineering, and reforging your handler
through trial and error will get the job done.

## Rules of Engagement
- Do not attempt to denial-of-service, fuzz or brute-force the server, and do not attempt
  to tamper with tokens or forge launch keys.
- Only use the launch key issued to you, and do not share it or your solutions with other
  teams.
- Attack the problem, not the infrastructure: if something looks broken in the platform
  itself rather than in your handler, tell us (the organisers) instead of exploiting it.
