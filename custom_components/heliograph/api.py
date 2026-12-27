"""Read-only client for the Heliograph REST API."""

import asyncio
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout

TIMEOUT = ClientTimeout(total=10)
RETRY_DELAY = 1


class HeliographError(Exception):
    """The bridge could not be reached or answered with an error."""


class HeliographInvalidResponse(HeliographError):
    """Something answered, but not with the Heliograph API."""


@dataclass(slots=True)
class Inverter:
    """One inverter behind the bridge."""

    id: str
    online: bool
    label: str | None
    identity: dict[str, str]
    measurements: dict[str, dict[str, Any]]


@dataclass(slots=True)
class BridgeData:
    """Everything read in one poll."""

    bridge: dict[str, Any]
    inverters: dict[str, Inverter]


class HeliographClient:
    """Reads one bridge. Only ever sends GET requests."""

    def __init__(self, session: ClientSession, host: str) -> None:
        self._session = session
        self._base = f"http://{host}/api/v1"

    async def _get(self, path: str) -> dict[str, Any]:
        url = f"{self._base}/{path}"
        try:
            response = await self._session.get(url, timeout=TIMEOUT)
            if response.status == HTTPStatus.SERVICE_UNAVAILABLE:
                # The bridge is short of memory for a moment and expects a second try.
                response.release()
                await asyncio.sleep(RETRY_DELAY)
                response = await self._session.get(url, timeout=TIMEOUT)
            async with response:
                response.raise_for_status()
                body = await response.json(content_type=None)
        except (ClientError, TimeoutError) as err:
            raise HeliographError(f"GET /{path} failed: {err or type(err).__name__}") from err
        except ValueError as err:
            raise HeliographInvalidResponse(f"GET /{path} did not return JSON") from err
        if not isinstance(body, dict):
            raise HeliographInvalidResponse(f"GET /{path} did not return an object")
        return body

    async def async_get_bridge(self) -> dict[str, Any]:
        """Return the bridge block, which identifies the bridge."""
        return _bridge(await self._get("status"))

    async def async_get_data(self) -> BridgeData:
        """Return the bridge and every inverter with its measurements.

        One request at a time: the bridge is a microcontroller.
        """
        status = await self._get("status")
        inverters: dict[str, Inverter] = {}
        try:
            for row in status["devices"]:
                path = f"devices/{quote(row['id'], safe='')}"
                device = await self._get(path)
                measurements = (await self._get(f"{path}/measurements"))["measurements"]
                inverters[row["id"]] = Inverter(
                    id=row["id"],
                    online=row["online"],
                    label=device.get("label"),
                    identity=device["identity"],
                    measurements=measurements,
                )
        except (KeyError, TypeError) as err:
            raise HeliographInvalidResponse(f"Unexpected response: {err!r}") from err
        return BridgeData(_bridge(status), inverters)


def _bridge(status: dict[str, Any]) -> dict[str, Any]:
    bridge = status.get("bridge")
    if not isinstance(bridge, dict) or not bridge.get("id"):
        raise HeliographInvalidResponse("The status response has no bridge id")
    return bridge
