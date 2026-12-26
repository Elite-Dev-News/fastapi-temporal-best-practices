from datetime import timedelta

import httpx
from temporalio import workflow
from temporalio.exceptions import ApplicationError

with workflow.unsafe.imports_passed_through():
    from orders.activities import charge_card, send_receipt
    from orders.models import Order

REVIEW_LIMIT = 5000


@workflow.defn
class OrderWorkflow:
    def __init__(self) -> None:
        self.step = "received"

    @workflow.run
    async def run(self, order: Order) -> str:
        if order.total > REVIEW_LIMIT:
            raise ApplicationError(
                f"order {order.order_id} needs manual review",
                type="ManualReview",
            )
        self.step = "charging card"
        charge_id = await workflow.execute_activity(
            charge_card,
            order,
            start_to_close_timeout=timedelta(seconds=30),
            heartbeat_timeout=timedelta(seconds=3),
        )
        self.step = "sending receipt"
        await workflow.execute_activity(
            send_receipt, order, start_to_close_timeout=timedelta(seconds=30)
        )
        self.step = "done"
        return charge_id

    @workflow.query
    def status(self) -> str:
        return self.step
