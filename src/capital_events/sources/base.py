from __future__ import annotations

import asyncio
import time
from datetime import datetime
from typing import Protocol
from urllib.parse import urlparse

import httpx

from ..models import Event


def _safe_url(url: str) -> str:
    """오류 메시지에 쓸 수 있게 스킴과 호스트만 남긴다.

    서울 Open API는 인증키를 경로에, 문화포털은 쿼리에 담는다. 전체 URL을 오류
    문자열에 넣으면 그 문자열이 source_health.last_error로 저장되고 공개 피드까지
    흘러간다.
    """
    parsed = urlparse(url)
    if not parsed.hostname:
        return "(주소 없음)"
    # netloc을 그대로 쓰면 user:password@host 형태의 자격증명이 남는다.
    authority = parsed.hostname
    if parsed.port:
        authority = f"{authority}:{parsed.port}"
    return f"{parsed.scheme}://{authority}"


class SourceUnavailable(RuntimeError):
    """A source could not be collected safely in the current run."""


class SourceAdapter(Protocol):
    name: str
    source_key: str

    async def collect(self, now: datetime) -> list[Event]: ...


class HttpPolicy:
    def __init__(
        self,
        *,
        timeout_seconds: float = 15.0,
        retry_count: int = 2,
        per_host_delay_seconds: float = 0.05,
        follow_redirects: bool = True,
    ) -> None:
        self.follow_redirects = follow_redirects
        self.timeout_seconds = timeout_seconds
        self.retry_count = retry_count
        self.per_host_delay_seconds = per_host_delay_seconds
        self._last_request: dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def get(
        self,
        url: str,
        *,
        params: dict[str, object] | None = None,
    ) -> httpx.Response:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise SourceUnavailable(f"unsupported_url:{parsed.hostname or 'none'}")

        for attempt in range(self.retry_count + 1):
            await self._respect_host_spacing(parsed.netloc)
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout_seconds,
                    follow_redirects=self.follow_redirects,
                    headers={
                        "User-Agent": "CapitalEvents/0.1 (+family-event-index; respectful crawler)"
                    },
                ) as client:
                    response = await client.get(url, params=params)
                    if response.is_redirect:
                        # 키가 경로에 들어가는 출처는 리디렉션을 따라가면 키가 다른
                        # 호스트로 새어 나간다. 따라가지 않고 실패로 처리한다.
                        raise SourceUnavailable(
                            f"redirect_rejected:{parsed.hostname}"
                        )
                    response.raise_for_status()
                    return response
            except (httpx.HTTPError, TimeoutError):
                # 예외 객체를 들고 있지 않는다. 원본 메시지에 전체 URL(=키)이 들어 있다.
                if attempt < self.retry_count:
                    await asyncio.sleep(0.1 * (attempt + 1))
        # from None: httpx 원본 예외가 __cause__에 남으면 전체 URL(=키)이 따라온다.
        raise SourceUnavailable(f"source_unreachable:{parsed.hostname}") from None

    async def _respect_host_spacing(self, host: str) -> None:
        async with self._lock:
            now = time.monotonic()
            delay = self.per_host_delay_seconds - (now - self._last_request.get(host, 0.0))
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request[host] = time.monotonic()

