from typing import Any, TypedDict
import asyncio

import httpx

from environment import FLARESOLVERR_HOST, FLARESOLVERR_PORT


class FlaresolverrSolution(TypedDict):
    url: str
    status: int
    headers: dict[str, str]
    response: str
    cookies: list[dict[str, str | int]]
    userAgent: str


class FlareSolverrError(Exception):
    pass


class FlaresolverrClient:
    def __init__(self, base_url: str, session_id: str) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.client = httpx.AsyncClient()
        self.session_id = session_id
        self._refresh_lock = asyncio.Lock()

    @staticmethod
    def _is_challenge_response(response: httpx.Response) -> bool:
        if response.status_code not in (403, 503):
            return False
        # Cloudflare challenge headers/markers; fall back to status check if your helper strips headers
        mitigated = response.headers.get("cf-mitigated", "").lower()
        if mitigated == "challenge":
            return True
        if response.headers.get("server", "").lower().startswith("cloudflare"):
            body = response.text.lower()
            return "just a moment" in body or "cf_chl_" in body or "challenge-platform" in body
        return True

    async def refresh_clearance(self, target_url: str | None = None) -> None:
        async with self._refresh_lock:
            solve_url = target_url or self.base_url
            solution = await get(solve_url, self.session_id)
            self.client.headers["User-Agent"] = solution["userAgent"]

            for cookie in solution.get("cookies", []):
                if cookie.get("name") and cookie.get("value") is not None and cookie.get("domain"):
                    self.client.cookies.set(
                        name=str(cookie["name"]),
                        value=str(cookie["value"]),
                        domain=str(cookie["domain"]),
                        path=str(cookie.get("path") or "/"),
                    )

            await destroy_session(self.session_id)

    async def get(self, url: str, **kwargs: Any):
        response = await self.client.get(url, **kwargs)
        if self._is_challenge_response(response):
            print("Challenge detected; refreshing cookies...")
            await self.refresh_clearance()
            response = await self.client.get(url, **kwargs)
            if self._is_challenge_response(response):
                raise FlareSolverrError("The saved cookies and user agent doesn't work.")
            print("Done!")

        return response


async def get(url: str, session: str, client: httpx.AsyncClient | None = None) -> FlaresolverrSolution:
    if client is None:
        client = httpx.AsyncClient()

    headers = {"Content-Type": "application/json"}
    data = {"session": session, "cmd": "request.get", "url": url, "maxTimeout": 60000}
    raw_response = await client.post(
        f"http://{FLARESOLVERR_HOST}:{FLARESOLVERR_PORT}/v1", headers=headers, json=data, timeout=70
    )
    response = raw_response.json()
    if response["status"] != "ok":
        raise FlareSolverrError("Challenge not solved for some reasons")

    return response["solution"]


async def destroy_session(session: str, client: httpx.AsyncClient | None = None):
    if client is None:
        client = httpx.AsyncClient()

    headers = {"Content-Type": "application/json"}
    data = {"session": session, "cmd": "sessions.destroy"}
    await client.post(f"http://{FLARESOLVERR_HOST}:{FLARESOLVERR_PORT}/v1", headers=headers, json=data)
