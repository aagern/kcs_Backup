"""Tests for import_bundle — TDD: write tests first, then implement."""
import json
import pytest
import respx

from src.client import KcsClient
from src.importer import import_bundle

BASE = "https://kcs"


def _make_bundle(tmp_path, *, scanner_policies=None, assurance_policies=None,
                 runtime_profiles=None, runtime_policies=None,
                 response_policies=None, image_registries=None,
                 agent_groups=None, ldap=None, sso=None, llm=None,
                 reports_storage=None, scanner_priority=None,
                 notifications=None, network_reputation=None):
    """Helper: create a minimal bundle directory with the given data."""
    bundle = tmp_path / "kcs-export-2026-01-01_00-00-00"

    (bundle / "integrations").mkdir(parents=True)
    (bundle / "policies").mkdir(parents=True)
    (bundle / "components").mkdir(parents=True)
    (bundle / "config").mkdir(parents=True)

    # manifest
    (bundle / "manifest.json").write_text(json.dumps({"tool_version": "0.1.0"}))

    # integrations
    (bundle / "integrations" / "image-registries.json").write_text(
        json.dumps(image_registries or [])
    )
    (bundle / "integrations" / "ldap.json").write_text(
        json.dumps(ldap or [])
    )
    (bundle / "integrations" / "sso.json").write_text(
        json.dumps(sso or {})
    )
    (bundle / "integrations" / "llm.json").write_text(
        json.dumps(llm or {})
    )
    (bundle / "integrations" / "agent-groups.json").write_text(
        json.dumps(agent_groups or [])
    )
    notif = notifications or {"email": [], "telegram": [], "webhook": []}
    (bundle / "integrations" / "notifications-REFERENCE.json").write_text(
        json.dumps(notif)
    )

    # policies
    (bundle / "policies" / "scanner.json").write_text(
        json.dumps(scanner_policies or [])
    )
    (bundle / "policies" / "assurance.json").write_text(
        json.dumps(assurance_policies or [])
    )
    (bundle / "policies" / "runtime-profiles.json").write_text(
        json.dumps(runtime_profiles or [])
    )
    (bundle / "policies" / "runtime.json").write_text(
        json.dumps(runtime_policies or [])
    )
    (bundle / "policies" / "response.json").write_text(
        json.dumps(response_policies or [])
    )

    if network_reputation is not None:
        (bundle / "policies" / "network-reputation.bin").write_bytes(network_reputation)

    # components / config
    (bundle / "components" / "scanner-priority.json").write_text(
        json.dumps(scanner_priority or {})
    )
    (bundle / "config" / "reports-storage.json").write_text(
        json.dumps(reports_storage or {})
    )

    return bundle


# ---------------------------------------------------------------------------
# Test 1: scanner policy creates + enables
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_import_scanner_policy_creates_and_enables(tmp_path):
    bundle = _make_bundle(
        tmp_path,
        scanner_policies=[
            {"id": "pol-src-1", "name": "My Scanner", "enabled": True, "useMalware": True}
        ],
    )

    async with respx.mock:
        create_route = respx.post(f"{BASE}/v1/policies/scanner").respond(
            201, json={"id": "pol-tgt-99"}
        )
        enable_route = respx.post(
            f"{BASE}/v1/policies/scanner/pol-tgt-99/enable"
        ).respond(200, json={})

        client = KcsClient(BASE, "tok", verify_tls=False)
        mapper = await import_bundle(client, bundle)

    assert create_route.called, "POST /v1/policies/scanner must be called"
    assert enable_route.called, "POST /v1/policies/scanner/pol-tgt-99/enable must be called"
    assert mapper.resolve("scanner-policy", "pol-src-1") == "pol-tgt-99"


# ---------------------------------------------------------------------------
# Test 2: runtime profile ID rewriting inside runtime policies
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_import_runtime_policy_rewrites_profile_ids(tmp_path):
    bundle = _make_bundle(
        tmp_path,
        runtime_profiles=[
            {"id": "rp-src-1", "name": "Profile A"},
        ],
        runtime_policies=[
            {
                "id": "rt-src-1",
                "name": "Runtime Policy",
                "enabled": False,
                "runtimeProfileMatchBlocks": [
                    {"runtimeProfileId": "rp-src-1", "namespacePattern": "*"}
                ],
            }
        ],
    )

    async with respx.mock:
        profile_create = respx.post(f"{BASE}/v1/policies/runtime-profile").respond(
            201, json={"id": "rp-tgt-1"}
        )

        def runtime_handler(request):
            body = json.loads(request.content)
            # Verify the ID was rewritten in the request body
            blocks = body.get("runtimeProfileMatchBlocks", [])
            assert blocks[0]["runtimeProfileId"] == "rp-tgt-1", (
                f"Expected rewritten ID 'rp-tgt-1', got: {blocks[0]['runtimeProfileId']}"
            )
            return respx.MockResponse(201, json={"id": "rt-tgt-1"})

        runtime_create = respx.post(f"{BASE}/v1/policies/runtime").mock(
            side_effect=runtime_handler
        )

        client = KcsClient(BASE, "tok", verify_tls=False)
        mapper = await import_bundle(client, bundle)

    assert profile_create.called
    assert runtime_create.called
    assert mapper.resolve("runtime-profile", "rp-src-1") == "rp-tgt-1"
    assert mapper.resolve("runtime-policy", "rt-src-1") == "rt-tgt-1"


# ---------------------------------------------------------------------------
# Test 2b: runtime policy raises RuntimeError when profile ID is not mapped
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_import_runtime_policy_raises_on_unmapped_profile_id(tmp_path):
    """A runtime policy referencing a profile not in the bundle must raise RuntimeError."""
    bundle = _make_bundle(
        tmp_path,
        runtime_profiles=[],  # no profiles exported / registered
        runtime_policies=[
            {
                "id": "rt-src-1",
                "name": "Broken Policy",
                "enabled": False,
                "runtimeProfileMatchBlocks": [
                    {"runtimeProfileId": "rp-ghost-99", "namespacePattern": "*"}
                ],
            }
        ],
    )

    async with respx.mock:
        client = KcsClient(BASE, "tok", verify_tls=False)
        with pytest.raises(RuntimeError, match="rp-ghost-99"):
            await import_bundle(client, bundle)


# ---------------------------------------------------------------------------
# Test 3: response policy aborts with RuntimeError on unmapped notification ID
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_import_response_policy_aborts_on_unmapped_notification(tmp_path):
    bundle = _make_bundle(
        tmp_path,
        response_policies=[
            {
                "id": "resp-src-1",
                "name": "Alert Policy",
                "enabled": False,
                "notificationSettingsIds": ["notif-unknown-99"],
            }
        ],
    )

    async with respx.mock:
        client = KcsClient(BASE, "tok", verify_tls=False)
        with pytest.raises(RuntimeError, match="notif-unknown-99"):
            await import_bundle(client, bundle)


# ---------------------------------------------------------------------------
# Test 4: network reputation binary is uploaded via PUT with raw bytes
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_import_network_reputation_uploads_binary(tmp_path):
    binary_data = b"\x00\x01\x02\xde\xad\xbe\xef"
    bundle = _make_bundle(
        tmp_path,
        network_reputation=binary_data,
    )

    async with respx.mock:
        def check_binary(request):
            assert request.content == binary_data
            assert request.headers["content-type"] == "application/octet-stream"
            return respx.MockResponse(200, json={})

        put_route = respx.put(
            f"{BASE}/v1/policies/custom-reputation/import"
        ).mock(side_effect=check_binary)

        client = KcsClient(BASE, "tok", verify_tls=False)
        await import_bundle(client, bundle)

    assert put_route.called, "PUT /v1/policies/custom-reputation/import must be called"


# ---------------------------------------------------------------------------
# Test 5: strip fields on create — id, createdAt, None-valued fields removed
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_import_strips_metadata_fields_before_post(tmp_path):
    bundle = _make_bundle(
        tmp_path,
        image_registries=[
            {
                "id": "reg-src-1",
                "name": "My Registry",
                "createdAt": "2024-01-01T00:00:00Z",
                "updatedAt": "2024-01-02T00:00:00Z",
                "lastChecked": "2024-01-03T00:00:00Z",
                "status": "active",
                "message": None,
                "apiUrl": "https://registry.example.com",
            }
        ],
    )

    async with respx.mock:
        def check_stripped(request):
            body = json.loads(request.content)
            assert "id" not in body, "id should be stripped"
            assert "createdAt" not in body, "createdAt should be stripped"
            assert "updatedAt" not in body, "updatedAt should be stripped"
            assert "lastChecked" not in body, "lastChecked should be stripped"
            assert "status" not in body, "status should be stripped"
            assert "message" not in body, "None-valued fields should be stripped"
            assert body["name"] == "My Registry"
            assert body["apiUrl"] == "https://registry.example.com"
            return respx.MockResponse(201, json={"id": "reg-tgt-1"})

        post_route = respx.post(f"{BASE}/v1/integrations/image-registries").mock(
            side_effect=check_stripped
        )

        client = KcsClient(BASE, "tok", verify_tls=False)
        mapper = await import_bundle(client, bundle)

    assert post_route.called
    assert mapper.resolve("image-registry", "reg-src-1") == "reg-tgt-1"
