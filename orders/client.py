import os
from typing import Annotated

from fastapi import Depends, Request
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter

TASK_QUEUE = "orders"


async def connect() -> Client:
    return await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        data_converter=pydantic_data_converter,
    )


def get_temporal(request: Request) -> Client:
    return request.app.state.temporal


Temporal = Annotated[Client, Depends(get_temporal)]
