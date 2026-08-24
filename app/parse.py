"""Extracção estruturada a partir de HTML estático."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, NavigableString, Tag

from app.urls import normalize_url

_WS = re.compile(r"\s+")


@dataclass
class Ligacao:
    url: str
    texto: str


@dataclass
class CampoFormulario:
    tipo: str
    nome: str
    placeholder: str


@dataclass
class Formulario:
    accao: str | None
    metodo: str
    campos: list[CampoFormulario] = field(default_factory=list)
    tem_email: bool = False
    tem_submissao: bool = False


@dataclass
class PaginaParseada:
    titulo: str | None
    descricao: str | None
    h1: list[str]
    h2: list[str]
    texto: str
    ligacoes: list[Ligacao]
    formularios: list[Formulario]
    ctas: list[Ligacao]
    blocos_prova: list[str]
    parece_spa: bool


def _texto(node: Tag | NavigableString | None) -> str:
    if node is None:
        return ""
    return _WS.sub(" ", node.get_text(" ", strip=True)).strip()


def _meta(soup: BeautifulSoup, *keys: str) -> str | None:
    for key in keys:
        tag = soup.find("meta", attrs={"name": key}) or soup.find("meta", attrs={"property": key})
        if tag and tag.get("content"):
            return _WS.sub(" ", str(tag["content"])).strip()
    return None


def _remove_noise(soup: BeautifulSoup) -> None:
    for tag in soup(["script", "style", "noscript", "svg", "template"]):
        tag.decompose()


def _tem_email(campo: CampoFormulario) -> bool:
    blob = " ".join([campo.tipo, campo.nome, campo.placeholder]).lower()
    return campo.tipo == "email" or any(
        token in blob for token in ("email", "e-mail", "e_mail", "correio")
    )


def _extrair_formularios(soup: BeautifulSoup, base: str) -> list[Formulario]:
    encontrados: list[Formulario] = []
    for form in soup.find_all("form"):
        accao_raw = form.get("action")
        accao = normalize_url(str(accao_raw), base) if accao_raw else None
        campos: list[CampoFormulario] = []
        tem_submissao = False
        for inp in form.find_all(["input", "textarea", "select", "button"]):
            tipo = (inp.get("type") or inp.name or "").lower()
            nome = str(inp.get("name") or inp.get("id") or "")
            placeholder = str(inp.get("placeholder") or "")
            if tipo in {"submit", "button", "image"} or inp.name == "button":
                tem_submissao = True
            if tipo in {"hidden", "submit", "button", "image", "reset"}:
                continue
            campos.append(CampoFormulario(tipo=tipo, nome=nome, placeholder=placeholder))
        formulario = Formulario(
            accao=accao,
            metodo=str(form.get("method") or "get").lower(),
            campos=campos,
            tem_submissao=tem_submissao,
        )
        formulario.tem_email = any(_tem_email(c) for c in campos)
        encontrados.append(formulario)
    return encontrados


def _parece_cta(texto: str) -> bool:
    t = texto.lower()
    if not t or len(t) > 80:
        return False
    palavras = (
        "comprar",
        "assinar",
        "subscrever",
        "subscreve",
        "começar",
        "comecar",
        "pedir",
        "contactar",
        "contacto",
        "marcar",
        "agendar",
        "descarregar",
        "inscrever",
        "inscreve",
        "saber mais",
        "quero",
        "experimentar",
        "adicionar ao carrinho",
        "pagar",
        "reservar",
        "candidatar",
        "orçamento",
        "orcamento",
        "falar",
        "buy",
        "get started",
        "subscribe",
        "book",
        "download",
        "sign up",
        "start now",
        "try free",
        "add to cart",
        "checkout",
    )
    return any(p in t for p in palavras)


def _extrair_ctas(soup: BeautifulSoup, base: str) -> list[Ligacao]:
    ctas: list[Ligacao] = []
    vistos: set[tuple[str, str]] = set()
    candidatos = soup.find_all("a", href=True)
    candidatos += soup.find_all("button")
    for tag in candidatos:
        texto = _texto(tag)
        href = tag.get("href")
        if not _parece_cta(texto) and tag.name != "button":
            classes = " ".join(tag.get("class") or []).lower()
            if not any(token in classes for token in ("btn", "button", "cta", "wp-block-button")):
                continue
        url = normalize_url(str(href), base) if href else ""
        chave = (url or str(href or ""), texto)
        if chave in vistos or not texto:
            continue
        vistos.add(chave)
        ctas.append(Ligacao(url=url or str(href or ""), texto=texto))
    return ctas[:20]


def _blocos_prova(soup: BeautifulSoup) -> list[str]:
    notas: list[str] = []
    selectores = [
        {"name": re.compile(r"testimonial|testemunho|review|caso", re.I)},
        {"class": re.compile(r"testimonial|testemunho|review|caso-de|casestudy|social-proof", re.I)},
        {"id": re.compile(r"testimonial|testemunho|reviews|prova", re.I)},
    ]
    for attrs in selectores:
        for tag in soup.find_all(attrs=attrs):
            texto = _texto(tag)
            if texto and len(texto) > 20:
                notas.append(texto[:160])
    for quote in soup.find_all("blockquote"):
        texto = _texto(quote)
        if texto and len(texto) > 20:
            notas.append(texto[:160])
    review = soup.find(attrs={"itemtype": re.compile(r"Review|AggregateRating", re.I)})
    if review:
        notas.append("Marcação semântica de avaliação (schema.org) no HTML")
    return list(dict.fromkeys(notas))[:8]


def parse_html(html: str, base_url: str) -> PaginaParseada:
    soup = BeautifulSoup(html, "lxml")
    scripts = len(soup.find_all("script"))
    _remove_noise(soup)

    titulo = _texto(soup.title) or None
    h1 = [_texto(tag) for tag in soup.find_all("h1") if _texto(tag)]
    h2 = [_texto(tag) for tag in soup.find_all("h2") if _texto(tag)][:12]
    texto = _texto(soup.body or soup)
    ligacoes: list[Ligacao] = []
    vistos: set[str] = set()
    for tag in soup.find_all("a", href=True):
        url = normalize_url(str(tag["href"]), base_url)
        if not url or url in vistos:
            continue
        vistos.add(url)
        ligacoes.append(Ligacao(url=url, texto=_texto(tag)))

    parece_spa = scripts >= 8 and len(texto) < 120
    return PaginaParseada(
        titulo=titulo,
        descricao=_meta(soup, "description", "og:description"),
        h1=h1,
        h2=h2,
        texto=texto,
        ligacoes=ligacoes,
        formularios=_extrair_formularios(soup, base_url),
        ctas=_extrair_ctas(soup, base_url),
        blocos_prova=_blocos_prova(soup),
        parece_spa=parece_spa,
    )
