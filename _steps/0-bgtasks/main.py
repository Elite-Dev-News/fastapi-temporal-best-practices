import asyncio
import logging

from fastapi import BackgroundTasks, FastAPI

from orders.models import Order

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S"
)
log = logging.getLogger("orders")
app = FastAPI()


async def process(order: Order) -> None:
    log.info("charging %s $%s", order.order_id, order.total)
    await asyncio.sleep(4)
    log.info("charged %s", order.order_id)
    await asyncio.sleep(3)
    log.info("receipt sent to %s", order.email)


@app.post("/orders", status_code=202)
async def create_order(order: Order, tasks: BackgroundTasks) -> dict[str, str]:
    tasks.add_task(process, order)
    return {"order_id": order.order_id, "status": "accepted"}
