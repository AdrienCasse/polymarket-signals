"""Source live : historique des prix via Data API v2 (CLOB `/prices-history` renvoie 410 Gone)."""

from __future__ import annotations

import httpx
import pytest
import respx

from polysignals.config import Settings
from polysignals.http import HostNotAllowedError, ReadOnlyClient
from polysignals.models import ClobPriceHistory, check_contract
from polysignals.sources import LiveSource

PRICES = "https://data-api.polymarket.com/v2/prices-history"


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("polysignals.http.time.sleep", lambda _s: None)


def _page(points: list[tuple[int, float]], cursor: str | None = None) -> dict[str, object]:
    return {
        "data": [{"timestamp": t, "price": p, "resolution_seconds": 86400} for t, p in points],
        "pagination": {"has_more": cursor is not None, "next_cursor": cursor},
    }


@respx.mock
def test_price_history_follows_the_cursor_and_merges_pages(settings: Settings) -> None:
    route = respx.get(PRICES).mock(
        side_effect=[
            httpx.Response(200, json=_page([(100, 0.1), (200, 0.2)], cursor="c1")),
            httpx.Response(200, json=_page([(300, 0.3)])),
        ]
    )
    with ReadOnlyClient(settings) as client:
        payload = LiveSource(settings, client).price_history("tok")

    first, second = (dict(call.request.url.params) for call in route.calls)
    assert first == {"token_id": "tok", "interval": "1m", "bucket_seconds": "86400"}
    assert second == {"token_id": "tok", "cursor": "c1"}
    assert [pt["timestamp"] for pt in payload["data"]] == [100, 200, 300]
    assert check_contract(ClobPriceHistory, payload) == []


@respx.mock
def test_pagination_is_bounded(settings: Settings) -> None:
    bounded = settings.model_copy(update={"history_max_pages": 2})
    route = respx.get(PRICES).mock(return_value=httpx.Response(200, json=_page([(1, 0.5)], "c")))
    with ReadOnlyClient(bounded) as client:
        LiveSource(bounded, client).price_history("tok")
    assert route.call_count == 2


def test_retired_clob_host_is_no_longer_allowed(settings: Settings) -> None:
    with ReadOnlyClient(settings) as client, pytest.raises(HostNotAllowedError):
        client.get_json("https://clob.polymarket.com/prices-history")
