"""The client against a real HTTP server."""

import pytest
from aiohttp import web

from custom_components.heliograph import api

from .conftest import STATUS


@pytest.mark.parametrize(("failures", "succeeds"), [(1, True), (2, False)])
async def test_retries_once_when_the_bridge_is_busy(
    aiohttp_client, socket_enabled, monkeypatch, failures, succeeds
):
    monkeypatch.setattr(api, "RETRY_DELAY", 0)
    requests = 0

    async def status(request):
        nonlocal requests
        requests += 1
        if requests <= failures:
            return web.json_response({"error": {"code": "low_memory"}}, status=503)
        return web.json_response(STATUS)

    app = web.Application()
    app.router.add_get("/api/v1/status", status)
    client = await aiohttp_client(app)
    bridge = api.HeliographClient(client.session, f"127.0.0.1:{client.port}")

    if succeeds:
        assert await bridge.async_get_bridge() == STATUS["bridge"]
    else:
        with pytest.raises(api.HeliographError):
            await bridge.async_get_bridge()
    assert requests == 2
