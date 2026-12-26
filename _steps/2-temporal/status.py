from fastapi import HTTPException
from temporalio.client import WorkflowExecutionStatus as Status
from temporalio.client import WorkflowFailureError, WorkflowHandle
from temporalio.service import RPCError, RPCStatusCode

from orders.workflows import OrderWorkflow


async def order_status(handle: WorkflowHandle) -> dict[str, str]:
    try:
        info = await handle.describe()
    except RPCError as err:
        if err.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "order not found") from err
        raise
    body = {"status": info.status.name if info.status else "UNKNOWN"}
    if info.status == Status.RUNNING:
        body["step"] = await handle.query(OrderWorkflow.status)
    elif info.status == Status.COMPLETED:
        body["charge_id"] = await handle.result()
    elif info.status == Status.FAILED:
        try:
            await handle.result()
        except WorkflowFailureError as err:
            cause = err.cause
            while cause.__cause__:
                cause = cause.__cause__
            body["error"] = str(cause)
    return body
