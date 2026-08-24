from pathlib import Path

import httpx
import pytest

from app.fetch import Fetcher

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def html(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


def fetcher_de(paginas: dict[str, str]) -> Fetcher:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path or "/"
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/")
        corpo = paginas.get(path)
        if corpo is None:
            return httpx.Response(404, text="não encontrado", headers={"content-type": "text/html"})
        return httpx.Response(200, text=corpo, headers={"content-type": "text/html; charset=utf-8"})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    return Fetcher(client=client)


@pytest.fixture
def funil_completo() -> Fetcher:
    return fetcher_de(
        {
            "/": html("inicio.html"),
            "/oferta": html("oferta.html"),
            "/inscricao": html("inscricao.html"),
            "/checkout": html("checkout.html"),
            "/obrigado": html("obrigado.html"),
        }
    )
