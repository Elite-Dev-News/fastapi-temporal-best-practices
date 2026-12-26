# FastAPI + Temporal best practices (Python SDK)

The full code from the Elite Dev News video **FastAPI Temporal Best Practices: Background Jobs That Survive Crashes (Python)**.

Video: https://youtu.be/K3Pmd5AxQJA

A small orders API on [FastAPI](https://fastapi.tiangolo.com) that hands its background work to
[Temporal](https://temporal.io) instead of running it inside the web process. `POST /orders` starts an
`OrderWorkflow` (charge the card, then send a receipt) and answers `202` right away. `GET /orders/{id}`
asks Temporal how the order is doing. A separate worker process does the actual work.

What it shows:

- Why `BackgroundTasks` isn't enough: the job dies with the web process ([_steps/0-bgtasks](_steps/0-bgtasks/main.py)).
- One Temporal client per process, created in the FastAPI lifespan and shared through a dependency.
- Start, don't execute: the endpoint returns `202` plus the workflow ID in a few milliseconds.
- A status endpoint built on `describe()`, with a short timeout on the query so it never hangs when no worker is up.
- The workflow ID as the idempotency key (`order-<order_id>`), and why `USE_EXISTING` alone still charges twice
  once the first run has finished. The fix is `WorkflowIDReusePolicy.REJECT_DUPLICATE`; a duplicate POST gets
  `200` with the existing workflow and run ID.
- The worker as its own process, with signal handling and `graceful_shutdown_timeout` (the default is 0).
- Blocking code in an `async def` activity freezes the whole worker. Blocking code goes in a plain `def` activity
  with an `activity_executor` thread pool.
- The workflow sandbox: what happens when you import `httpx` in a workflow file, and `imports_passed_through()`.
- A plain exception in a workflow leaves it stuck in RUNNING. `ApplicationError` fails it with a clear reason.
- Pydantic models (with a `Decimal` total) across the boundary need `pydantic_data_converter` on both sides.
- Tests on the Temporal test server with fake activities, plus endpoint tests through httpx.

Tested with **Python 3.12**, temporalio 1.38.0, fastapi 0.168.5, uvicorn 0.58.0, pydantic 2.14.4, uv 0.13, and the
dev server from the Docker image **temporalio/temporal:1.11.0** (Temporal CLI 1.11.0, Server 1.33.0, UI 2.61.0).

## Run it

```bash
git clone https://github.com/Elite-Dev-News/fastapi-temporal-best-practices
cd fastapi-temporal-best-practices
docker compose up -d                       # dev server: gRPC on localhost:7233, Web UI on http://localhost:8233
uv sync
uv run python -m orders.worker             # terminal 1: the worker
uv run uvicorn orders.main:app             # terminal 2: the API on http://localhost:8000
```

Or start the dev server without Compose:

```bash
docker run --rm -d --name temporal -p 7233:7233 -p 8233:8233 \
  temporalio/temporal:1.11.0 server start-dev --ip 0.0.0.0
```

Then, in a third terminal:

```bash
curl -s localhost:8000/orders -H 'content-type: application/json' \
  -d '{"order_id":"1001","email":"ana@example.com","total":"24.90"}'
# {"workflow_id":"order-1001","run_id":"..."}  (202)

curl -s localhost:8000/orders/1001
# {"order_id":"1001","status":"RUNNING","step":"charging card"}
# a few seconds later:
# {"order_id":"1001","status":"COMPLETED","charge_id":"ch_1001"}

# the same POST again: 200 with the same workflow and run ID, no second charge

# a declined card fails fast, without retries
curl -s localhost:8000/orders -H 'content-type: application/json' \
  -d '{"order_id":"1002","email":"ben@example.com","total":"9.50","card":"tok_declined"}'
curl -s localhost:8000/orders/1002
# {"order_id":"1002","status":"FAILED","error":"CardDeclined: card declined"}

# totals over 5000 fail with "needs manual review"
```

Try the durability demo: start an order, kill the worker with `kill -9` while it is charging, start the worker
again, and the order still completes. The retried `charge_card` shows up as attempt 2 in the Web UI.

`TEMPORAL_ADDRESS` overrides the server address (default `localhost:7233`).

## Tests

```bash
uv run pytest -q
```

The tests start Temporal's time-skipping test server (`WorkflowEnvironment.start_time_skipping()`), which
downloads itself on the first run, so they don't need Docker or the dev server. Activities are replaced by fakes
registered under the same names ([tests/fakes.py](tests/fakes.py)). The endpoint tests call the FastAPI app
through `httpx.ASGITransport` with the test server's client on `app.state`.

## The wrong-on-purpose versions

[_steps/](_steps) holds the earlier and broken versions of files shown in the video. Copy one over the file of
the same name in `orders/` to reproduce that step (`git checkout orders` puts everything back):

| Folder | What it reproduces |
| --- | --- |
| [0-bgtasks](_steps/0-bgtasks) | the plain `BackgroundTasks` version that loses the job on `kill -9` |
| [2-temporal](_steps/2-temporal) | the first Temporal version: no duplicate handling, a query with no timeout, no graceful shutdown |
| [4a-uuid4](_steps/4a-uuid4) | random workflow IDs: a double POST charges twice |
| [4c-use-existing](_steps/4c-use-existing) | `USE_EXISTING` alone: a POST after the first run finished charges again |
| [5b-graceful](_steps/5b-graceful) | the worker with a graceful shutdown but no thread pool |
| [6a-blocking-async](_steps/6a-blocking-async) | `time.sleep` inside an `async def` activity (use with `5b-graceful/worker.py`) |
| [7-httpx-in-workflow](_steps/7-httpx-in-workflow) | `import httpx` in the workflow file: `Failed validating workflow OrderWorkflow` |
| [8-valueerror](_steps/8-valueerror) | a plain `ValueError` in the workflow: stuck in RUNNING, retried every 10 s |
| [9-no-converter](_steps/9-no-converter) | no Pydantic converter: `TypeError: Object of type Decimal is not JSON serializable` |

The current `orders/activities.py` with `_steps/5b-graceful/worker.py` gives
`ValueError: Activity send_receipt is not async so an activity_executor must be present`.

## Chapters → code

| Chapter in the video | Code |
| --- | --- |
| [1:17 FastAPI BackgroundTasks Lose Jobs on Restart](https://youtu.be/K3Pmd5AxQJA?t=77) | [_steps/0-bgtasks/main.py](_steps/0-bgtasks/main.py) |
| [3:06 Start a Temporal Workflow from FastAPI (Lifespan Client, 202)](https://youtu.be/K3Pmd5AxQJA?t=186) | [orders/client.py](orders/client.py), [orders/main.py](orders/main.py), [orders/status.py](orders/status.py), [orders/workflows.py](orders/workflows.py) (`heartbeat_timeout`) |
| [6:35 Idempotent FastAPI Endpoints with Temporal Workflow IDs](https://youtu.be/K3Pmd5AxQJA?t=395) | [orders/main.py](orders/main.py), [_steps/4a-uuid4](_steps/4a-uuid4/main.py), [_steps/4c-use-existing](_steps/4c-use-existing/main.py) |
| [9:15 Temporal Python Worker: Graceful Shutdown and a Frozen Event Loop](https://youtu.be/K3Pmd5AxQJA?t=555) | [orders/worker.py](orders/worker.py), [orders/activities.py](orders/activities.py), [_steps/6a-blocking-async](_steps/6a-blocking-async/activities.py) |
| [11:57 Temporal Python Sandbox Errors and Workflows Stuck Forever](https://youtu.be/K3Pmd5AxQJA?t=717) | [orders/workflows.py](orders/workflows.py), [_steps/7-httpx-in-workflow](_steps/7-httpx-in-workflow/workflows.py), [_steps/8-valueerror](_steps/8-valueerror/workflows.py) |
| [13:53 Pydantic Data Converter and Testing Temporal with pytest](https://youtu.be/K3Pmd5AxQJA?t=833) | [orders/models.py](orders/models.py), [orders/client.py](orders/client.py), [tests/](tests) |

## License

MIT
