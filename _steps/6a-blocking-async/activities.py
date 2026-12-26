import asyncio
import logging
import time

from temporalio import activity
from temporalio.exceptions import ApplicationError

from orders.models import Order

log = logging.getLogger(__name__)


@activity.defn
async def charge_card(order: Order) -> str:
    attempt = activity.info().attempt
    log.info(
        "charging %s $%s (attempt %d)", order.order_id, order.total, attempt
    )
    if order.card == "tok_declined":
        raise ApplicationError(
            "card declined", type="CardDeclined", non_retryable=True
        )
    for second in range(4):
        activity.heartbeat(second)
        await asyncio.sleep(1)
    log.info("charged %s", order.order_id)
    return f"ch_{order.order_id}"


@activity.defn
async def send_receipt(order: Order) -> None:
    time.sleep(3)
    log.info("receipt sent to %s", order.email)
