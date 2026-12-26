import os
from typing import Annotated

from fastapi import Depends, Request
from temporalio.client import Client

TASK_QUEUE = "orders"


async def connect() -> Client:
    return await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    )


def get_temporal(request: Request) -> Client:
    return request.app.state.temporal


Temporal = Annotated[Client, Depends(get_temporal)]
