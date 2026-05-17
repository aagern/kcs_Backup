"""Import engine: restore a KCS configuration bundle to a target instance."""
from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

from src.client import KcsClient
from src.id_mapper import IdMapper

# Fields that must be stripped from every resource body before POSTing.
STRIP_ON_CREATE = {
    "id",
    "createdAt",
    "updatedAt",
    "createdBy",
    "lastChecked",
    "status",
    "message",
    "deploymentToken",
}


def _strip(body: dict) -> dict:
    """Return a copy of *body* with STRIP_ON_CREATE and None-valued fields removed."""
    return {
        k: v
        for k, v in body.items()
        if k not in STRIP_ON_CREATE and v is not None
    }


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


async def import_bundle(client: KcsClient, bundle: Path) -> IdMapper:
    """Import all resources from *bundle* into the target KCS instance.

    Resources are imported in dependency order.  Returns an :class:`IdMapper`
    populated with all source-ID → target-ID mappings recorded during import.
    """
    mapper = IdMapper()

    # ------------------------------------------------------------------
    # 1. Reports storage config
    # ------------------------------------------------------------------
    reports_storage = _read_json(bundle / "config" / "reports-storage.json")
    if reports_storage:  # non-empty dict
        await client.put("/v1/reports/storage/config", body=reports_storage)

    # ------------------------------------------------------------------
    # 2. Scanner priority
    # ------------------------------------------------------------------
    scanner_priority = _read_json(bundle / "components" / "scanner-priority.json")
    if scanner_priority.get("controls"):
        await client.post("/v1/scanners/priority", body=scanner_priority)

    # ------------------------------------------------------------------
    # 3. LDAP — single resource, PUT (full replace, no ID mapping needed)
    # ------------------------------------------------------------------
    ldap_list = _read_json(bundle / "integrations" / "ldap.json")
    if isinstance(ldap_list, list):
        ldap_data = ldap_list[0] if ldap_list else {}
    else:
        ldap_data = ldap_list
    if ldap_data:
        await client.put("/v1/integrations/ldap", body=_strip(ldap_data))

    # ------------------------------------------------------------------
    # 4. SSO
    # ------------------------------------------------------------------
    sso: dict = _read_json(bundle / "integrations" / "sso.json")
    if sso.get("clientId"):
        await client.post("/v1/integrations/sso", body=_strip(sso))

    # ------------------------------------------------------------------
    # 5. LLM
    # ------------------------------------------------------------------
    llm: dict = _read_json(bundle / "integrations" / "llm.json")
    if llm.get("type"):
        await client.post("/v1/integrations/llm", body=_strip(llm))

    # ------------------------------------------------------------------
    # 6. Image registries
    # ------------------------------------------------------------------
    registries: list[dict] = _read_json(
        bundle / "integrations" / "image-registries.json"
    )
    for reg in registries:
        src_id = reg["id"]
        body = _strip(reg)
        result = await client.post("/v1/integrations/image-registries", body=body)
        mapper.register("image-registry", src_id, result["id"])

    # ------------------------------------------------------------------
    # 7. Agent groups
    # ------------------------------------------------------------------
    agent_groups: list[dict] = _read_json(
        bundle / "integrations" / "agent-groups.json"
    )
    for group in agent_groups:
        src_id = group["id"]
        body = _strip(group)
        result = await client.post("/v1/integrations/agent-group", body=body)
        mapper.register("agent-group", src_id, result["id"])

    # ------------------------------------------------------------------
    # 8. Scanner policies
    # ------------------------------------------------------------------
    scanner_policies: list[dict] = _read_json(bundle / "policies" / "scanner.json")
    for pol in scanner_policies:
        src_id = pol["id"]
        enabled = pol.get("enabled", False)
        body = _strip(pol)
        result = await client.post("/v1/policies/scanner", body=body)
        tgt_id = result["id"]
        mapper.register("scanner-policy", src_id, tgt_id)
        if enabled:
            await client.post(f"/v1/policies/scanner/{tgt_id}/enable", body={})

    # ------------------------------------------------------------------
    # 9. Assurance policies
    # ------------------------------------------------------------------
    assurance_policies: list[dict] = _read_json(
        bundle / "policies" / "assurance.json"
    )
    for pol in assurance_policies:
        src_id = pol["id"]
        enabled = pol.get("enabled", False)
        body = _strip(pol)
        result = await client.post("/v1/policies/assurance", body=body)
        tgt_id = result["id"]
        mapper.register("assurance-policy", src_id, tgt_id)
        if enabled:
            await client.post(f"/v1/policies/assurance/{tgt_id}/enable", body={})

    # ------------------------------------------------------------------
    # 10. Runtime profiles
    # ------------------------------------------------------------------
    runtime_profiles: list[dict] = _read_json(
        bundle / "policies" / "runtime-profiles.json"
    )
    for profile in runtime_profiles:
        src_id = profile["id"]
        body = _strip(profile)
        result = await client.post("/v1/policies/runtime-profile", body=body)
        mapper.register("runtime-profile", src_id, result["id"])

    # ------------------------------------------------------------------
    # 11. Runtime policies
    # ------------------------------------------------------------------
    runtime_policies: list[dict] = _read_json(bundle / "policies" / "runtime.json")
    for pol in runtime_policies:
        src_id = pol["id"]
        enabled = pol.get("enabled", False)
        body = _strip(pol)

        # Rewrite runtimeProfileId inside each runtimeProfileMatchBlock
        blocks = body.get("runtimeProfileMatchBlocks", [])
        rewritten_blocks = []
        for block in blocks:
            block = dict(block)
            old_id = block.get("runtimeProfileId")
            if old_id is not None:
                try:
                    block["runtimeProfileId"] = mapper.resolve("runtime-profile", old_id)
                except KeyError:
                    raise RuntimeError(
                        f"Runtime policy '{pol.get('name')}' references runtime profile ID '{old_id}' "
                        f"that was not registered during import. "
                        f"Check that runtime profiles were exported and imported successfully."
                    )
            rewritten_blocks.append(block)
        if rewritten_blocks:
            body["runtimeProfileMatchBlocks"] = rewritten_blocks

        result = await client.post("/v1/policies/runtime", body=body)
        tgt_id = result["id"]
        mapper.register("runtime-policy", src_id, tgt_id)
        if enabled:
            await client.post(f"/v1/policies/runtime/{tgt_id}/enable", body={})

    # ------------------------------------------------------------------
    # 12. Notification channels — reference only, warn operator
    # ------------------------------------------------------------------
    notif_ref: dict = _read_json(
        bundle / "integrations" / "notifications-REFERENCE.json"
    )
    counts = {k: len(notif_ref.get(k) or []) for k in ("email", "telegram", "webhook")}
    has_channels = any(counts.values())
    if has_channels:
        warnings.warn(
            "OPERATOR ACTION REQUIRED: Notification channels were exported as a "
            "reference only and cannot be imported automatically (credentials are "
            "not stored in the bundle). Please manually recreate the following "
            "channels in the target system and register their new IDs with the "
            "mapper before response policies that reference them will work.\n"
            f"  email   : {counts['email']} channel(s)\n"
            f"  telegram: {counts['telegram']} channel(s)\n"
            f"  webhook : {counts['webhook']} channel(s)",
            stacklevel=2,
        )

    # ------------------------------------------------------------------
    # 13. Response policies
    # ------------------------------------------------------------------
    response_policies: list[dict] = _read_json(bundle / "policies" / "response.json")
    for pol in response_policies:
        src_id = pol["id"]
        enabled = pol.get("enabled", False)
        body = _strip(pol)

        # Resolve notification IDs — abort if any are unmapped
        notif_ids: list[str] = body.get("notificationSettingsIds", [])
        if notif_ids:
            mapped_notif_ids: list[str] = []
            unmapped: list[str] = []
            for nid in notif_ids:
                try:
                    mapped_notif_ids.append(mapper.resolve("notification", nid))
                except KeyError:
                    unmapped.append(nid)
            if unmapped:
                raise RuntimeError(
                    f"Cannot import response policy '{pol.get('name', src_id)}': "
                    f"the following notification channel IDs are not mapped — "
                    f"{unmapped}. Register them with mapper.register('notification', "
                    f"src_id, tgt_id) before importing response policies."
                )
            body["notificationSettingsIds"] = mapped_notif_ids

        result = await client.post("/v1/policies/response", body=body)
        tgt_id = result["id"]
        mapper.register("response-policy", src_id, tgt_id)
        if enabled:
            await client.post(f"/v1/policies/response/{tgt_id}/enable", body={})

    # ------------------------------------------------------------------
    # 14. Network reputation binary
    # ------------------------------------------------------------------
    netrep_path = bundle / "policies" / "network-reputation.bin"
    if netrep_path.exists():
        data = netrep_path.read_bytes()
        if data:
            await client.put("/v1/policies/custom-reputation/import", content=data)

    return mapper
