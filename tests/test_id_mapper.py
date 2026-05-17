import pytest
from src.id_mapper import IdMapper


def test_register_and_resolve():
    m = IdMapper()
    m.register(resource_type="runtime-profile", source_id="src-001", target_id="tgt-999")
    assert m.resolve("runtime-profile", "src-001") == "tgt-999"


def test_resolve_unknown_id_raises_key_error():
    m = IdMapper()
    with pytest.raises(KeyError):
        m.resolve("runtime-profile", "nonexistent")


def test_resolve_unknown_type_raises_key_error():
    m = IdMapper()
    with pytest.raises(KeyError):
        m.resolve("no-such-type", "any-id")


def test_rewrite_ids_list_field():
    m = IdMapper()
    m.register("notification", "n-1", "n-100")
    m.register("notification", "n-2", "n-200")
    body = {"notificationSettingsIds": ["n-1", "n-2"]}
    result = m.rewrite_ids(body, field="notificationSettingsIds", resource_type="notification")
    assert result["notificationSettingsIds"] == ["n-100", "n-200"]


def test_rewrite_ids_does_not_mutate_original():
    m = IdMapper()
    m.register("notification", "n-1", "n-100")
    original = {"notificationSettingsIds": ["n-1"]}
    m.rewrite_ids(original, field="notificationSettingsIds", resource_type="notification")
    assert original["notificationSettingsIds"] == ["n-1"]


def test_multiple_resource_types_are_independent():
    m = IdMapper()
    m.register("runtime-profile", "id-A", "id-X")
    m.register("scanner-policy", "id-A", "id-Y")
    assert m.resolve("runtime-profile", "id-A") == "id-X"
    assert m.resolve("scanner-policy", "id-A") == "id-Y"
