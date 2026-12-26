import httpx
import pytest

from orders.main import app

BODY = {"order_id": "a1", "email": "a@example.com", "total": "24.90"}


@pytest.fixture
async def api(env, worker):
    app.state.temporal = env.client
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        yield client


async def test_double_post_starts_one_workflow(api):
    first = await api.post("/orders", json=BODY)
    second = await api.post("/orders", json=BODY)
    assert first.status_code == 202
    assert second.status_code == 200
    assert second.json() == first.json()


async def test_get_returns_charge_when_done(api, env):
    started = await api.post("/orders", json={**BODY, "order_id": "a2"})
    workflow_id = started.json()["workflow_id"]
    await env.client.get_workflow_handle(workflow_id).result()
    response = await api.get("/orders/a2")
    assert response.json() == {
        "order_id": "a2",
        "status": "COMPLETED",
        "charge_id": "test_a2",
    }


async def test_unknown_order_is_404(api):
    response = await api.get("/orders/nope")
    assert response.status_code == 404


async def test_bad_total_is_422(api):
    response = await api.post("/orders", json={**BODY, "total": "-1"})
    assert response.status_code == 422
