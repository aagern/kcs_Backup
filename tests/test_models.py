from src.models import (
    ImageRegistry,
    LdapSettings,
    ScannerPolicy,
    RuntimeProfile,
    ResponsePolicy,
    ReportsStorageConfig,
)


def test_image_registry_round_trip():
    raw = {
        "id": "abc-123",
        "description": "DockerHub",
        "authenticationType": "basic",
        "apiUrl": "https://hub.docker.com",
        "enabled": True,
        "additionalConditions": [],
        "alwaysPullTags": [],
        "neverPullTags": [],
    }
    obj = ImageRegistry.model_validate(raw)
    assert obj.id == "abc-123"
    dumped = obj.model_dump(exclude_none=True)
    assert dumped["authenticationType"] == "basic"


def test_image_registry_accepts_extra_fields():
    """KCS API may return fields not in our model — must not raise."""
    raw = {"id": "x", "unknownFieldFromFutureKcs": "ignored"}
    obj = ImageRegistry.model_validate(raw)
    assert obj.id == "x"


def test_ldap_settings_defaults():
    obj = LdapSettings()
    assert obj.id is None
    assert obj.enabled is None


def test_scanner_policy_roundtrip():
    raw = {
        "id": "pol-1",
        "name": "default-scanner",
        "enabled": True,
        "useMalware": True,
        "useVulnerability": True,
        "useMisconfiguration": False,
        "systemScopes": [{"id": "s1"}],
    }
    obj = ScannerPolicy.model_validate(raw)
    assert obj.name == "default-scanner"
    assert obj.systemScopes == [{"id": "s1"}]


def test_response_policy_notification_ids_default_empty():
    obj = ResponsePolicy()
    assert obj.notificationSettingsIds == []


def test_reports_storage_config_integer_fields():
    raw = {
        "rotate_by_days": True,
        "rotate_by_quota": False,
        "retention_days": 90,
        "rotation_period_hours": 24,
        "quota_percent": 80,
        "retention_quota_rotate_percent": 90,
    }
    obj = ReportsStorageConfig.model_validate(raw)
    assert obj.retention_days == 90
    assert obj.quota_percent == 80


def test_runtime_profile_list_fields_default_empty():
    obj = RuntimeProfile()
    assert obj.containerExecutablesRules == []
    assert obj.egressConnectionsRules == []
