import re

from app.analyse import _METRICAS_PROIBIDAS, analisar
from tests.conftest import fetcher_de, html


def test_funil_completo_mapeia_passos(funil_completo) -> None:
    analise = analisar(["https://loja.teste/"], fetcher=funil_completo)
    visiveis = {passo.papel for passo in analise.mapa if passo.visivel}
    assert visiveis >= {"inicio", "landing", "formulario", "checkout", "obrigado"}
    estados = {p.pilar: p.estado for p in analise.existe}
    assert estados["oferta"] == "presente"
    assert estados["captura"] == "presente"
    assert estados["prova"] == "presente"
    assert estados["cta"] == "presente"
    assert not _METRICAS_PROIBIDAS.search(analise.potencial)
    assert "Há" in analise.potencial


def test_sem_prova_nem_captura_e_cta_sai_do_dominio() -> None:
    fetcher = fetcher_de({"/": html("sem_prova.html")})
    analise = analisar(["https://loja.teste/"], fetcher=fetcher)
    estados = {p.pilar: p.estado for p in analise.existe}
    assert estados["oferta"] == "presente"
    assert estados["prova"] == "ausente"
    assert estados["captura"] == "ausente"
    textos = " ".join(l.texto for l in analise.lacunas)
    assert "prova" in textos.lower()
    assert "captura" in textos.lower() or "fuga" in textos.lower()
    assert not re.search(r"\d+\s*%", analise.potencial)


def test_oferta_vaga_sem_cta() -> None:
    fetcher = fetcher_de({"/": html("oferta_vaga.html")})
    analise = analisar(["https://loja.teste/"], fetcher=fetcher)
    estados = {p.pilar: p.estado for p in analise.existe}
    assert estados["oferta"] in {"ausente", "pouco_claro"}
    assert estados["cta"] == "ausente"
    assert "pouco clara" in analise.potencial or "Não vimos" in analise.lacunas[0].texto


def test_cta_quebrado() -> None:
    fetcher = fetcher_de({"/oferta": html("cta_quebrado.html")})
    analise = analisar(["https://loja.teste/oferta"], fetcher=fetcher)
    assert analise.existe[-1].estado in {"quebrado", "pouco_claro"}
    assert any(l.tipo == "quebrado" for l in analise.lacunas)


def test_localhost_nao_e_lido() -> None:
    analise = analisar(["http://127.0.0.1/"])
    assert analise.paginas
    assert analise.paginas[0].erro
    assert "não foi possível ler nenhuma página" in analise.potencial.lower() or analise.paginas[0].erro


def test_url_invalido() -> None:
    analise = analisar(["ftp://exemplo.pt", "mailto:ola@exemplo.pt"])
    assert analise.lacunas
    assert analise.paginas == []
