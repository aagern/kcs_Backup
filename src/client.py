import httpx
from typing import Any


class KcsClient:
    def __init__(self, base_url: str, token: str, verify_tls: bool = True, host_header: str | None = None):
        self._base = base_url.rstrip("/")
        self._token = token
        self._verify = verify_tls
        self._host_header = host_header

    def _headers(self, content_type: str = "application/json") -> dict[str, str]:
        h = {"Tron-Token": self._token, "Content-Type": content_type}
        if self._host_header:
            h["Host"] = self._host_header
        return h

    async def get(self, path: str, params: dict | None = None) -> Any:
        async with httpx.AsyncClient(verify=self._verify) as http:
            r = await http.get(
                f"{self._base}{path}", headers=self._headers(), params=params
            )
            r.raise_for_status()
            return r.json()

    async def post(self, path: str, body: dict) -> Any:
        async with httpx.AsyncClient(verify=self._verify) as http:
            r = await http.post(
                f"{self._base}{path}", headers=self._headers(), json=body
            )
            r.raise_for_status()
            return r.json()

    async def put(
        self, path: str, body: dict | None = None, content: bytes | None = None
    ) -> Any:
        async with httpx.AsyncClient(verify=self._verify) as http:
            if content is not None:
                r = await http.put(
                    f"{self._base}{path}",
                    headers=self._headers("application/octet-stream"),
                    content=content,
                )
            else:
                r = await http.put(
                    f"{self._base}{path}", headers=self._headers(), json=body
                )
            r.raise_for_status()
            return r.json() if r.content else {}

    async def get_bytes(self, path: str) -> bytes:
        async with httpx.AsyncClient(verify=self._verify) as http:
            r = await http.get(
                f"{self._base}{path}", headers=self._headers()
            )
            r.raise_for_status()
            return r.content
