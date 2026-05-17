import json

import pytest
import respx
from src.client import KcsClient


@pytest.mark.anyio
async def test_client_injects_auth_header():
    async with respx.mock:
        route = respx.get("https://kcs.demo.lab/v1/healthz").respond(
            200, json={"status": "ok"}
        )
        client = KcsClient(
            base_url="https://kcs.demo.lab", token="test-token", verify_tls=False
        )
        resp = await client.get("/v1/healthz")
        assert route.called
        assert route.calls[0].request.headers["Tron-Token"] == "test-token"
        assert resp == {"status": "ok"}


@pytest.mark.anyio
async def test_client_post_sends_json_body():
    async with respx.mock:
        route = respx.post("https://kcs.demo.lab/v1/policies/scanner").respond(
            200, json={"id": "new-id"}
        )
        client = KcsClient(base_url="https://kcs.demo.lab", token="tok", verify_tls=False)
        resp = await client.post("/v1/policies/scanner", {"name": "test-pol"})
        assert route.called
        sent = json.loads(route.calls[0].request.content)
        assert sent["name"] == "test-pol"
        assert resp == {"id": "new-id"}


@pytest.mark.anyio
async def test_client_put_with_json_body():
    async with respx.mock:
        route = respx.put("https://kcs.demo.lab/v1/integrations/ldap").respond(
            200, json={"id": "ldap-1"}
        )
        client = KcsClient(base_url="https://kcs.demo.lab", token="tok", verify_tls=False)
        resp = await client.put("/v1/integrations/ldap", body={"name": "corp-ldap"})
        assert route.called
        assert resp == {"id": "ldap-1"}


@pytest.mark.anyio
async def test_client_put_with_raw_bytes():
    async with respx.mock:
        route = respx.put(
            "https://kcs.demo.lab/v1/policies/custom-reputation/import"
        ).respond(200, content=b"")
        client = KcsClient(base_url="https://kcs.demo.lab", token="tok", verify_tls=False)
        resp = await client.put(
            "/v1/policies/custom-reputation/import", content=b"raw-data"
        )
        assert route.called
        assert resp == {}


@pytest.mark.anyio
async def test_client_get_bytes():
    async with respx.mock:
        route = respx.get("https://kcs.demo.lab/v1/policies/custom-reputation/export").respond(
            200, content=b"raw-export-data"
        )
        client = KcsClient(base_url="https://kcs.demo.lab", token="tok", verify_tls=False)
        data = await client.get_bytes("/v1/policies/custom-reputation/export")
        assert route.called
        assert data == b"raw-export-data"
