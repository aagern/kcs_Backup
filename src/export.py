import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from src.client import KcsClient


def _write(path: Path, data: list | dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))


async def _get_list(client: KcsClient, path: str, list_key: str = "items") -> list:
    try:
        data = await client.get(path)
    except httpx.HTTPStatusError as e:
        if e.response.status_code in (400, 404):
            return []
        raise
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get(list_key, [])
    return []


async def _get_single(client: KcsClient, path: str) -> dict:
    try:
        data = await client.get(path)
    except httpx.HTTPStatusError as e:
        if e.response.status_code in (400, 404):
            return {}
        raise
    return data if isinstance(data, dict) else {}


async def export_all(client: KcsClient, output_dir: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    bundle = output_dir / f"kcs-export-{ts}"

    # Integrations
    registries = await _get_list(client, "/v1/integrations/image-registries")
    _write(bundle / "integrations/image-registries.json", registries)

    ldap = await _get_list(client, "/v1/integrations/ldap")
    _write(bundle / "integrations/ldap.json", ldap)

    sso = await _get_single(client, "/v1/integrations/sso")
    _write(bundle / "integrations/sso.json", sso)

    llm = await _get_single(client, "/v1/integrations/llm")
    _write(bundle / "integrations/llm.json", llm)

    agent_groups = await _get_list(client, "/v1/integrations/agent-group")
    _write(bundle / "integrations/agent-groups.json", agent_groups)

    sign_validators = await _get_list(client, "/v1/integrations/sign-validators")
    _write(bundle / "integrations/sign-validators-REFERENCE.json", sign_validators)

    # Notification channels — reference only, no import endpoint
    notif_email = await _get_list(client, "/v1/integrations/notification-settings/email")
    notif_tg = await _get_list(client, "/v1/integrations/notification-settings/telegram")
    notif_wh = await _get_list(client, "/v1/integrations/notification-settings/webhook")
    _write(
        bundle / "integrations/notifications-REFERENCE.json",
        {"email": notif_email, "telegram": notif_tg, "webhook": notif_wh},
    )

    # Policies
    scanner_pols = await _get_list(client, "/v1/policies/scanner")
    _write(bundle / "policies/scanner.json", scanner_pols)

    assurance_pols = await _get_list(client, "/v1/policies/assurance")
    _write(bundle / "policies/assurance.json", assurance_pols)

    rt_profiles = await _get_list(client, "/v1/policies/runtime-profile")
    _write(bundle / "policies/runtime-profiles.json", rt_profiles)

    rt_pols = await _get_list(client, "/v1/policies/runtime")
    _write(bundle / "policies/runtime.json", rt_pols)

    resp_pols = await _get_list(client, "/v1/policies/response")
    _write(bundle / "policies/response.json", resp_pols)

    # Network reputation — raw binary via dedicated export endpoint
    net_rep = await client.get_bytes("/v1/policies/custom-reputation/export")
    rep_path = bundle / "policies" / "network-reputation.bin"
    rep_path.parent.mkdir(parents=True, exist_ok=True)
    rep_path.write_bytes(net_rep)

    # Components
    scanner_prio = await _get_single(client, "/v1/scanners/priority")
    _write(bundle / "components/scanner-priority.json", scanner_prio)

    # Config
    reports_cfg = await _get_single(client, "/v1/reports/storage/config")
    _write(bundle / "config/reports-storage.json", reports_cfg)

    # Manifest
    _write(
        bundle / "manifest.json",
        {"tool_version": "0.1.0", "timestamp": ts, "source_url": client._base},
    )

    return bundle
