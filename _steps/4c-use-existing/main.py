from contextlib import asynccontextmanager

from fastapi import FastAPI
from temporalio.common import WorkflowIDConflictPolicy

from orders.client import TASK_QUEUE, Temporal, connect
from orders.models import Order
from orders.status import order_status
from orders.workflows import OrderWorkflow


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.temporal = await connect()
    yield


app = FastAPI(lifespan=lifespan)


@app.post("/orders", status_code=202)
async def create_order(order: Order, temporal: Temporal) -> dict[str, str]:
    handle = await temporal.start_workflow(
        OrderWorkflow.run,
        order,
        id=f"order-{order.order_id}",
        task_queue=TASK_QUEUE,
        id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
    )
    return {"workflow_id": handle.id, "run_id": handle.result_run_id or ""}


@app.get("/orders/{order_id}")
async def get_order(order_id: str, temporal: Temporal) -> dict[str, str]:
    handle = temporal.get_workflow_handle(f"order-{order_id}")
    return {"order_id": order_id, **await order_status(handle)}
