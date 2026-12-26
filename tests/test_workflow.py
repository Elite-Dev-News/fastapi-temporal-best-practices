from decimal import Decimal

import pytest
from temporalio.client import WorkflowFailureError
from temporalio.exceptions import ApplicationError
from temporalio.worker import Worker

from orders.activities import charge_card
from orders.client import TASK_QUEUE
from orders.models import Order
from orders.workflows import OrderWorkflow
from tests.fakes import charge_card_hangs_once, fake_send_receipt


def order(order_id: str, total: str = "24.90", card: str = "tok_visa"):
    return Order(
        order_id=order_id,
        email="a@example.com",
        total=Decimal(total),
        card=card,
    )


async def test_order_is_charged(env, worker):
    result = await env.client.execute_workflow(
        OrderWorkflow.run, order("w1"), id="order-w1", task_queue=TASK_QUEUE
    )
    assert result == "test_w1"


async def test_big_order_fails_for_review(env, worker):
    with pytest.raises(WorkflowFailureError) as failure:
        await env.client.execute_workflow(
            OrderWorkflow.run,
            order("w2", total="6000.00"),
            id="order-w2",
            task_queue=TASK_QUEUE,
        )
    assert isinstance(failure.value.cause, ApplicationError)
    assert failure.value.cause.type == "ManualReview"


async def test_declined_card_is_not_retried(env):
    async with Worker(
        env.client,
        task_queue="declined",
        workflows=[OrderWorkflow],
        activities=[charge_card, fake_send_receipt],
    ):
        with pytest.raises(WorkflowFailureError) as failure:
            await env.client.execute_workflow(
                OrderWorkflow.run,
                order("w3", card="tok_declined"),
                id="order-w3",
                task_queue="declined",
            )
    error = failure.value.cause.__cause__
    assert isinstance(error, ApplicationError)
    assert error.type == "CardDeclined"
    assert error.non_retryable


async def test_stuck_charge_is_retried(env):
    async with Worker(
        env.client,
        task_queue="stuck",
        workflows=[OrderWorkflow],
        activities=[charge_card_hangs_once, fake_send_receipt],
    ):
        result = await env.client.execute_workflow(
            OrderWorkflow.run, order("w4"), id="order-w4", task_queue="stuck"
        )
    assert result == "retried_w4"
