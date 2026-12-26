import pytest
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from orders.client import TASK_QUEUE
from orders.workflows import OrderWorkflow
from tests.fakes import fake_charge_card, fake_send_receipt


@pytest.fixture(scope="session")
async def env():
    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        yield env


@pytest.fixture
async def worker(env):
    async with Worker(
        env.client,
        task_queue=TASK_QUEUE,
        workflows=[OrderWorkflow],
        activities=[fake_charge_card, fake_send_receipt],
    ):
        yield
