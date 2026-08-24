"""Segue só ligações óbvias de funil no mesmo anfitrião."""

from __future__ import annotations

from dataclasses import dataclass

from app.classify import classificar_papel, pontuar_ligacao
from app.config import MAX_PAGES
from app.fetch import Fetcher, PaginaBruta
from app.parse import PaginaParseada, parse_html
from app.urls import normalize_url, same_host


@dataclass
class PaginaLida:
    bruta: PaginaBruta
    parsed: PaginaParseada | None
    papel: str


def _candidatos(paginas: list[PaginaLida], seeds: list[str]) -> list[str]:
    origem = seeds[0]
    pontuados: list[tuple[int, str]] = []
    vistos: set[str] = set()
    for pagina in paginas:
        if not pagina.parsed:
            continue
        base = pagina.bruta.url_final or pagina.bruta.url
        for ligacao in pagina.parsed.ligacoes + pagina.parsed.ctas:
            url = normalize_url(ligacao.url, base)
            if not url or url in vistos or not same_host(url, origem):
                continue
            vistos.add(url)
            score = pontuar_ligacao(url, ligacao.texto, base)
            if score <= 0:
                continue
            pontuados.append((score, url))
    pontuados.sort(key=lambda item: item[0], reverse=True)
    return [url for _, url in pontuados]


def ler_funil(urls: list[str], fetcher: Fetcher | None = None) -> list[PaginaLida]:
    owns = fetcher is None
    client = fetcher or Fetcher()
    try:
        seeds: list[str] = []
        for raw in urls:
            normalizado = normalize_url(raw, allow_blocked=True)
            if normalizado and normalizado not in seeds:
                seeds.append(normalizado)

        lidas: list[PaginaLida] = []
        fila = list(seeds)
        visitados: set[str] = set()

        while fila and len(lidas) < MAX_PAGES:
            actual = fila.pop(0)
            chave = normalize_url(actual) or actual
            if chave in visitados:
                continue
            visitados.add(chave)

            bruta = client.fetch(actual)
            parsed = None
            if bruta.html:
                parsed = parse_html(bruta.html, bruta.url_final or bruta.url)
            papel = classificar_papel(
                bruta.url_final or bruta.url,
                parsed,
                e_semente=actual in seeds or chave in seeds,
            )
            lidas.append(PaginaLida(bruta=bruta, parsed=parsed, papel=papel))

            for candidato in _candidatos(lidas, seeds or [actual]):
                if candidato not in visitados and candidato not in fila:
                    fila.append(candidato)
        return lidas
    finally:
        if owns:
            client.close()
