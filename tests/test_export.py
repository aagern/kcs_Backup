import json

import pytest
import respx

from src.client import KcsClient
from src.export import export_all

BASE = "https://kcs"

REGISTRY_RESP = {
    "items": [
        {
            "id": "r1",
            "description": "hub",
            "authenticationType": "basic",
            "apiUrl": "https://hub.docker.com",
            "enabled": True,
        }
    ],
    "page": 1,
    "total": 1,
}

SCANNER_POL_RESP = {
    "items": [
        {"id": "pol-1", "name": "default", "enabled": True, "useMalware": True}
    ],
    "page": 1,
    "total": 1,
}


def _stub_all_empty():
    """Register catch-all routes returning empty responses for all GET paths."""
    respx.get(url__regex=f"{BASE}/v1/integrations/ldap.*").respond(200, json=[])
    respx.get(url__regex=f"{BASE}/v1/integrations/sso.*").respond(200, json={})
    respx.get(url__regex=f"{BASE}/v1/integrations/llm.*").respond(200, json={})
    respx.get(url__regex=f"{BASE}/v1/integrations/agent-group.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/integrations/notification.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/integrations/sign-validators.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/policies/scanner.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/policies/assurance.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/policies/runtime-profile.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/policies/runtime$").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/policies/response.*").respond(200, json={"items": []})
    respx.get(url__regex=f"{BASE}/v1/policies/custom-reputation/export.*").respond(200, content=b"")
    respx.get(url__regex=f"{BASE}/v1/scanners/priority.*").respond(200, json={})
    respx.get(url__regex=f"{BASE}/v1/reports/storage/config.*").respond(200, json={})


@pytest.mark.anyio
async def test_export_writes_image_registries(tmp_path):
    async with respx.mock:
        respx.get(f"{BASE}/v1/integrations/image-registries").respond(
            200, json=REGISTRY_RESP
        )
        _stub_all_empty()
        client = KcsClient(BASE, "tok", verify_tls=False)
        bundle = await export_all(client, output_dir=tmp_path)

        reg_file = bundle / "integrations" / "image-registries.json"
        assert reg_file.exists()
        data = json.loads(reg_file.read_text())
        assert len(data) == 1
        assert data[0]["id"] == "r1"


@pytest.mark.anyio
async def test_export_writes_scanner_policies(tmp_path):
    async with respx.mock:
        respx.get(f"{BASE}/v1/integrations/image-registries").respond(200, json={"items": []})
        respx.get(f"{BASE}/v1/policies/scanner").respond(200, json=SCANNER_POL_RESP)
        _stub_all_empty()
        client = KcsClient(BASE, "tok", verify_tls=False)
        bundle = await export_all(client, output_dir=tmp_path)

        pol_file = bundle / "policies" / "scanner.json"
        assert pol_file.exists()
        data = json.loads(pol_file.read_text())
        assert data[0]["id"] == "pol-1"


@pytest.mark.anyio
async def test_export_creates_manifest(tmp_path):
    async with respx.mock:
        respx.get(f"{BASE}/v1/integrations/image-registries").respond(200, json={"items": []})
        _stub_all_empty()
        client = KcsClient(BASE, "tok", verify_tls=False)
        bundle = await export_all(client, output_dir=tmp_path)

        manifest = json.loads((bundle / "manifest.json").read_text())
        assert manifest["tool_version"] == "0.1.0"
        assert manifest["source_url"] == BASE
        assert "timestamp" in manifest


@pytest.mark.anyio
async def test_export_bundle_name_contains_timestamp(tmp_path):
    async with respx.mock:
        respx.get(f"{BASE}/v1/integrations/image-registries").respond(200, json={"items": []})
        _stub_all_empty()
        client = KcsClient(BASE, "tok", verify_tls=False)
        bundle = await export_all(client, output_dir=tmp_path)

        assert bundle.name.startswith("kcs-export-")


@pytest.mark.anyio
async def test_export_writes_notifications_reference(tmp_path):
    async with respx.mock:
        respx.get(f"{BASE}/v1/integrations/image-registries").respond(200, json={"items": []})
        respx.get(f"{BASE}/v1/integrations/notification-settings/email").respond(
            200, json={"items": [{"id": "em-1", "email": "ops@corp.com"}]}
        )
        _stub_all_empty()
        client = KcsClient(BASE, "tok", verify_tls=False)
        bundle = await export_all(client, output_dir=tmp_path)

        ref = json.loads(
            (bundle / "integrations" / "notifications-REFERENCE.json").read_text()
        )
        assert "email" in ref
        assert "telegram" in ref
        assert "webhook" in ref


@pytest.mark.anyio
async def test_export_writes_network_reputation_bin(tmp_path):
    async with respx.mock:
        respx.get(f"{BASE}/v1/integrations/image-registries").respond(200, json={"items": []})
        respx.get(f"{BASE}/v1/policies/custom-reputation/export").respond(
            200, content=b"binary-data"
        )
        _stub_all_empty()
        client = KcsClient(BASE, "tok", verify_tls=False)
        bundle = await export_all(client, output_dir=tmp_path)

        bin_file = bundle / "policies" / "network-reputation.bin"
        assert bin_file.exists()
        assert bin_file.read_bytes() == b"binary-data"
