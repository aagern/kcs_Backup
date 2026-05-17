class IdMapper:
    def __init__(self) -> None:
        self._map: dict[str, dict[str, str]] = {}

    def register(self, resource_type: str, source_id: str, target_id: str) -> None:
        self._map.setdefault(resource_type, {})[source_id] = target_id

    def resolve(self, resource_type: str, source_id: str) -> str:
        if resource_type not in self._map:
            raise KeyError(f"No mappings registered for resource type '{resource_type}'")
        if source_id not in self._map[resource_type]:
            raise KeyError(
                f"Source ID '{source_id}' not mapped for resource type '{resource_type}'"
            )
        return self._map[resource_type][source_id]

    def rewrite_ids(self, body: dict, field: str, resource_type: str) -> dict:
        body = dict(body)
        body[field] = [self.resolve(resource_type, oid) for oid in body.get(field, [])]
        return body
