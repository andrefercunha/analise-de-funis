"""Classificação de papel da página e pontuação de ligações de funil."""

from __future__ import annotations

from app.models import PapelPagina
from app.parse import PaginaParseada
from app.urls import path_tokens

PAPEIS_FUNIL: list[tuple[PapelPagina, str]] = [
    ("inicio", "Início"),
    ("landing", "Oferta / landing"),
    ("formulario", "Formulário / captura"),
    ("checkout", "Checkout / pagamento"),
    ("obrigado", "Obrigado"),
]

_PATH_HINTS: dict[PapelPagina, tuple[str, ...]] = {
    "obrigado": (
        "obrigado",
        "thank",
        "thanks",
        "sucesso",
        "success",
        "confirmacao",
        "confirmation",
        "confirmed",
        "welcome",
    ),
    "checkout": (
        "checkout",
        "carrinho",
        "cart",
        "pagamento",
        "payment",
        "billing",
        "encomenda",
        "order",
        "comprar",
        "pay",
    ),
    "formulario": (
        "contacto",
        "contato",
        "contact",
        "formulario",
        "form",
        "inscricao",
        "subscribe",
        "newsletter",
        "lead",
        "orcamento",
        "demo",
        "trial",
        "agendar",
        "booking",
    ),
    "landing": (
        "lp",
        "landing",
        "oferta",
        "produto",
        "product",
        "pricing",
        "precos",
        "preco",
        "servico",
        "curso",
        "programa",
    ),
    "inicio": ("home", "inicio", "index", "start"),
}

_TEXT_HINTS: dict[PapelPagina, tuple[str, ...]] = {
    "obrigado": ("obrigado", "thank you", "thanks for", "encomenda confirmada", "inscrição confirmada"),
    "checkout": ("finalizar compra", "resumo da encomenda", "método de pagamento", "morada de faturação"),
    "formulario": ("o teu e-mail", "o seu e-mail", "your email", "deixa o e-mail", "pede um orçamento"),
}


def etiqueta_papel(papel: PapelPagina) -> str:
    for chave, etiqueta in PAPEIS_FUNIL:
        if chave == papel:
            return etiqueta
    return "Outra página"


def _path_score(url: str, papel: PapelPagina) -> int:
    tokens = path_tokens(url)
    path = "/" + "/".join(tokens)
    score = 0
    for hint in _PATH_HINTS.get(papel, ()):
        if hint in tokens or f"/{hint}" in path:
            score += 4
    return score


def classificar_papel(url: str, parsed: PaginaParseada | None, e_semente: bool = False) -> PapelPagina:
    tokens = path_tokens(url)
    if not tokens:
        return "inicio"

    for papel in ("obrigado", "checkout", "formulario", "landing", "inicio"):
        if _path_score(url, papel) >= 4:
            return papel

    if parsed:
        texto = " ".join([parsed.titulo or "", " ".join(parsed.h1), parsed.texto[:800]]).lower()
        for papel, hints in _TEXT_HINTS.items():
            if any(h in texto for h in hints):
                return papel
        if parsed.formularios and any(f.tem_email for f in parsed.formularios) and len(parsed.texto) < 1200:
            return "formulario"

    if e_semente:
        return "landing"
    return "outra"


def pontuar_ligacao(url: str, texto: str, origem: str) -> int:
    del origem
    score = 0
    for papel in ("obrigado", "checkout", "formulario", "landing"):
        score += _path_score(url, papel)
    blob = f"{url} {texto}".lower()
    extra = (
        "checkout",
        "carrinho",
        "pagamento",
        "obrigado",
        "contacto",
        "inscrever",
        "newsletter",
        "oferta",
        "comprar",
        "preco",
        "preço",
        "pricing",
        "thank",
        "form",
    )
    score += sum(2 for token in extra if token in blob)
    return score
