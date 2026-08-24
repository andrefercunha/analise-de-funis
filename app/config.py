"""Limites conservadores para a primeira versão."""

MAX_SEED_URLS = 5
MAX_PAGES = 8
REQUEST_TIMEOUT_S = 12.0
MAX_BODY_BYTES = 2_000_000
MAX_LINKS_SCORED = 40

USER_AGENT = (
    "REDNA-AnalisadorDeFunis/1.0 "
    "(ferramenta interna; https://github.com/andrefercunha/analise-de-funis)"
)

SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "file:")
SKIP_HOST_SUFFIXES = (
    "instagram.com",
    "facebook.com",
    "fb.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "tiktok.com",
    "youtube.com",
    "whatsapp.com",
    "wa.me",
    "t.me",
    "pinterest.com",
)

BLOCKED_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
}
