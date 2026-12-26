import asyncio

from temporalio import activity

from orders.models import Order


@activity.defn(name="charge_card")
async def fake_charge_card(order: Order) -> str:
    return f"test_{order.order_id}"


@activity.defn(name="send_receipt")
async def fake_send_receipt(order: Order) -> None:
    return None


@activity.defn(name="charge_card")
async def charge_card_hangs_once(order: Order) -> str:
    if activity.info().attempt == 1:
        await asyncio.sleep(3600)
    return f"retried_{order.order_id}"
