"""Connection reuse must not forward provider cookies or wait after DONE."""

import httpx

from ultron.server import ultron_brain as brain


def test_pool_keeps_requests_independent():
    client = brain._chat_client()
    assert client is brain._chat_client()
    request = httpx.Request(
        "POST",
        "https://example.invalid",
        headers={"Cookie": "session=old", "Authorization": "Bearer new"},
    )
    for hook in client.event_hooks["request"]:
        hook(request)
    assert "Cookie" not in request.headers
    assert request.headers["Authorization"] == "Bearer new"


def test_finish_only_drains_buffered_lines():
    for headers, drained in [
        ({"Content-Length": "0"}, True),
        ({"Content-Length": "20"}, False),
        ({"Transfer-Encoding": "chunked"}, False),
    ]:
        remaining = iter([""])
        response = httpx.Response(200, headers=headers, stream=httpx.ByteStream(b""))
        brain._finish_buffered(response, remaining)
        assert list(remaining) == ([] if drained else [""])
