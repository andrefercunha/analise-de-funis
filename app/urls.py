"""Normalização e restrições de URL (sem SSRF óbvio, sem redes sociais)."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import parse_qsl, urljoin, urlparse, urlunparse

from app.config import BLOCKED_HOSTS, SKIP_HOST_SUFFIXES, SKIP_SCHEMES

_TRACKING_KEYS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
}


def looks_like_url(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return False
    parsed = urlparse(text if "://" in text else f"https://{text}")
    return bool(parsed.netloc and parsed.scheme in {"http", "https"})


def coerce_http_url(value: str) -> str:
    text = (value or "").strip()
    if not text:
        raise ValueError("URL vazio")
    if text.startswith(SKIP_SCHEMES):
        raise ValueError("Esquema de URL não suportado")
    if "://" not in text:
        text = "https://" + text
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Só são aceites URLs http ou https")
    if not parsed.netloc:
        raise ValueError("URL sem anfitrião")
    return text


def host_of(url: str) -> str:
    return urlparse(url).hostname or ""


def is_blocked_host(host: str) -> bool:
    name = (host or "").strip("[]").lower().rstrip(".")
    if not name:
        return True
    if name in BLOCKED_HOSTS or name.endswith(".localhost") or name.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(name)
    except ValueError:
        return False
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
    )


def is_skipped_external(url: str) -> bool:
    host = host_of(url).lower()
    return any(host == suffix or host.endswith("." + suffix) for suffix in SKIP_HOST_SUFFIXES)


def same_host(a: str, b: str) -> bool:
    return host_of(a).lower().lstrip("www.") == host_of(b).lower().lstrip("www.")


def normalize_url(url: str, base: str | None = None, *, allow_blocked: bool = False) -> str | None:
    raw = (url or "").strip()
    if not raw or raw.startswith("#") or raw.startswith(SKIP_SCHEMES):
        return None
    if base:
        raw = urljoin(base, raw)
    try:
        raw = coerce_http_url(raw)
    except ValueError:
        return None
    parsed = urlparse(raw)
    host = parsed.hostname or ""
    if not allow_blocked and (is_blocked_host(host) or is_skipped_external(raw)):
        return None
    query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_KEYS
    ]
    query_text = "&".join(f"{k}={v}" if v != "" else k for k, v in query)
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    cleaned = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=host.lower(),
        path=path,
        params="",
        query=query_text,
        fragment="",
    )
    return urlunparse(cleaned)


def path_tokens(url: str) -> list[str]:
    path = urlparse(url).path.lower()
    return [part for part in re.split(r"[/\-_]+", path) if part]
