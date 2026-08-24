"""Leitura HTTP de páginas públicas, com limites e transport injectável."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.config import MAX_BODY_BYTES, REQUEST_TIMEOUT_S, USER_AGENT
from app.urls import coerce_http_url, is_blocked_host, host_of


@dataclass
class PaginaBruta:
    url: str
    url_final: str | None
    estado_http: int | None
    erro: str | None
    html: str | None


class Fetcher:
    def __init__(self, client: httpx.Client | None = None) -> None:
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(REQUEST_TIMEOUT_S),
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
            max_redirects=5,
        )

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def fetch(self, url: str) -> PaginaBruta:
        try:
            target = coerce_http_url(url)
        except ValueError as exc:
            return PaginaBruta(url, None, None, str(exc), None)

        if is_blocked_host(host_of(target)):
            return PaginaBruta(url, None, None, "Anfitrião bloqueado (rede local ou reservada)", None)

        try:
            with self.client.stream("GET", target) as response:
                content_type = (response.headers.get("content-type") or "").lower()
                if response.status_code >= 400:
                    return PaginaBruta(
                        url,
                        str(response.url),
                        response.status_code,
                        f"HTTP {response.status_code}",
                        None,
                    )
                if "html" not in content_type and "text/plain" not in content_type and content_type:
                    return PaginaBruta(
                        url,
                        str(response.url),
                        response.status_code,
                        f"Tipo de conteúdo não HTML: {content_type}",
                        None,
                    )
                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_BODY_BYTES:
                        return PaginaBruta(
                            url,
                            str(response.url),
                            response.status_code,
                            "Página demasiado grande para esta versão",
                            None,
                        )
                    chunks.append(chunk)
                html = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
                return PaginaBruta(url, str(response.url), response.status_code, None, html)
        except httpx.TimeoutException:
            return PaginaBruta(url, None, None, "Tempo esgotado ao ler a página", None)
        except httpx.RequestError as exc:
            return PaginaBruta(url, None, None, f"Não foi possível ler a página: {exc.__class__.__name__}", None)
