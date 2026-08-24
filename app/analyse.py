"""Análise qualitativa do funil a partir do HTML visível."""

from __future__ import annotations

import re

from app.classify import PAPEIS_FUNIL, etiqueta_papel
from app.crawl import PaginaLida, ler_funil
from app.fetch import Fetcher
from app.models import (
    AnaliseFunil,
    Lacuna,
    PaginaRelatorio,
    PassoMapa,
    PilarResumo,
    SinalPilar,
)
from app.parse import PaginaParseada
from app.urls import coerce_http_url

AVISOS_BASE = [
    "Só lemos o HTML que o servidor entrega. Conteúdo injetado por JavaScript pode não aparecer.",
    "Não estimamos taxas de conversão, receita nem tráfego. Se um passo não está visível, dizemos que não o vimos.",
]

_H1_GENERICO = {
    "home",
    "início",
    "inicio",
    "bem-vindo",
    "bem vindo",
    "welcome",
    "hello",
    "olá",
    "ola",
}

_OFERTA = (
    "preço",
    "preco",
    "€",
    "eur",
    "plano",
    "planos",
    "serviço",
    "servico",
    "produto",
    "oferta",
    "consultoria",
    "formação",
    "formacao",
    "pacote",
    "desde",
    "investimento",
    "programa",
    "curso",
)

_PAGAMENTO = (
    "stripe",
    "paypal",
    "mbway",
    "mb way",
    "multibanco",
    "visa",
    "mastercard",
    "pagamento",
    "checkout",
    "carrinho",
    "adicionar ao carrinho",
    "comprar agora",
)

_PROVA = (
    "testemunho",
    "testemunhos",
    "testimonial",
    "reviews",
    "avaliações",
    "avaliacoes",
    "casos de sucesso",
    "caso de estudo",
    "case study",
    "o que dizem",
    "clientes satisfeitos",
    "provas sociais",
    "success stories",
)

_METRICAS_PROIBIDAS = re.compile(
    r"(\d+\s*%|\bconvers[aã]o\b|\breceita\b|\btr[aá]fego\b|\bROI\b|\bfactura[cç][aã]o\b)",
    re.I,
)


def _texto_pagina(parsed: PaginaParseada) -> str:
    return " ".join(
        [
            parsed.titulo or "",
            parsed.descricao or "",
            " ".join(parsed.h1),
            " ".join(parsed.h2),
            parsed.texto[:4000],
        ]
    ).lower()


def _sinal_oferta(parsed: PaginaParseada) -> SinalPilar:
    notas: list[str] = []
    h1s = [h for h in parsed.h1 if h]
    if h1s:
        notas.append("Título principal: " + h1s[0][:140])
    if parsed.descricao:
        notas.append("Descrição: " + parsed.descricao[:140])

    texto = _texto_pagina(parsed)
    tem_preco = any(token in texto for token in ("€", "eur", "preço", "preco", "desde "))
    tem_oferta = any(token in texto for token in _OFERTA)
    h1_util = any(h and h.lower() not in _H1_GENERICO and len(h.split()) >= 2 for h in h1s)

    if h1_util and (tem_oferta or parsed.descricao):
        if tem_preco:
            notas.append("Há indicação de preço ou plano no HTML.")
        return SinalPilar(estado="presente", notas=notas)
    if h1s or tem_oferta:
        notas.append("Há texto de oferta, mas o que se vende não fica evidente.")
        return SinalPilar(estado="pouco_claro", notas=notas)
    notas.append("Não vimos um título ou proposta claros.")
    return SinalPilar(estado="ausente", notas=notas)


def _sinal_captura(parsed: PaginaParseada) -> SinalPilar:
    if not parsed.formularios:
        return SinalPilar(estado="ausente", notas=["Sem formulário visível no HTML."])

    com_email = [f for f in parsed.formularios if f.tem_email]
    sem_email = [f for f in parsed.formularios if not f.tem_email]
    if com_email:
        notas = [f"Formulário com campo de e-mail (método {f.metodo})." for f in com_email[:3]]
        return SinalPilar(estado="presente", notas=notas)
    if sem_email:
        return SinalPilar(
            estado="quebrado",
            notas=["Há formulário, mas sem campo de e-mail visível."],
        )
    return SinalPilar(estado="ausente", notas=["Sem captura de e-mail visível."])


def _sinal_checkout(parsed: PaginaParseada, papel: str) -> SinalPilar:
    texto = _texto_pagina(parsed)
    hits = [token for token in _PAGAMENTO if token in texto]
    destinos = [
        c.texto
        for c in parsed.ctas
        if any(k in (c.url + " " + c.texto).lower() for k in ("checkout", "carrinho", "pagamento", "comprar"))
    ]
    if papel == "checkout" or hits or destinos:
        notas: list[str] = []
        if papel == "checkout":
            notas.append("A página parece um passo de checkout ou carrinho.")
        if hits:
            notas.append("Linguagem de pagamento/compra no HTML: " + ", ".join(hits[:5]) + ".")
        if destinos:
            notas.append("CTA de compra: " + destinos[0][:80])
        return SinalPilar(estado="presente", notas=notas)
    return SinalPilar(estado="ausente", notas=["Sem checkout ou pagamento visível nesta página."])


def _sinal_prova(parsed: PaginaParseada) -> SinalPilar:
    if parsed.blocos_prova:
        return SinalPilar(
            estado="presente",
            notas=["Bloco que parece prova social: " + parsed.blocos_prova[0][:140]],
        )
    texto = _texto_pagina(parsed)
    if any(token in texto for token in _PROVA):
        return SinalPilar(
            estado="pouco_claro",
            notas=["Há palavras de prova social, mas sem bloco evidente de testemunho ou caso."],
        )
    return SinalPilar(estado="ausente", notas=["Não vimos testemunhos nem casos no HTML."])


def _sinal_cta(parsed: PaginaParseada) -> SinalPilar:
    if not parsed.ctas:
        return SinalPilar(estado="ausente", notas=["Sem chamada à ação evidente."])
    quebrados = [
        c
        for c in parsed.ctas
        if not c.url or c.url.startswith("#") or c.url.startswith("javascript:")
    ]
    if quebrados and len(quebrados) == len(parsed.ctas):
        return SinalPilar(
            estado="quebrado",
            notas=[f"CTA «{quebrados[0].texto[:60]}» sem destino utilizável."],
        )
    notas = [f"«{c.texto[:60]}» → {c.url[:80]}" for c in parsed.ctas[:4]]
    if quebrados:
        notas.append("Há pelo menos um CTA sem destino (âncora vazia ou javascript:).")
    return SinalPilar(estado="presente" if not quebrados else "pouco_claro", notas=notas)


def _sinais_pagina(lida: PaginaLida) -> dict[str, SinalPilar]:
    if not lida.parsed:
        invisivel = SinalPilar(estado="nao_visivel", notas=[lida.bruta.erro or "Página sem HTML legível."])
        return {
            "oferta": invisivel,
            "captura": invisivel,
            "checkout": invisivel,
            "prova": invisivel,
            "cta": invisivel,
        }
    return {
        "oferta": _sinal_oferta(lida.parsed),
        "captura": _sinal_captura(lida.parsed),
        "checkout": _sinal_checkout(lida.parsed, lida.papel),
        "prova": _sinal_prova(lida.parsed),
        "cta": _sinal_cta(lida.parsed),
    }


def _melhor_estado(estados: list[str]) -> str:
    ordem = ["presente", "quebrado", "pouco_claro", "ausente", "nao_visivel"]
    for estado in ordem:
        if estado in estados:
            return estado
    return "nao_visivel"


def _agregar_pilar(chave: str, etiqueta: str, paginas: list[PaginaRelatorio]) -> PilarResumo:
    sinais = [p.sinais[chave] for p in paginas if chave in p.sinais]
    if not sinais:
        return PilarResumo(
            pilar=chave,
            etiqueta=etiqueta,
            estado="nao_visivel",
            resumo="Não foi possível ver este pilar.",
            evidencia=[],
        )
    estado = _melhor_estado([s.estado for s in sinais])
    evidencia = []
    for sinal in sinais:
        for nota in sinal.notas:
            if nota not in evidencia:
                evidencia.append(nota)
    resumos = {
        "presente": f"{etiqueta}: visível no HTML lido.",
        "pouco_claro": f"{etiqueta}: há vestígios, mas não fica claro.",
        "quebrado": f"{etiqueta}: existe algo, mas está incompleto ou sem destino.",
        "ausente": f"{etiqueta}: não vimos isto no HTML lido.",
        "nao_visivel": f"{etiqueta}: não foi possível ver.",
    }
    return PilarResumo(
        pilar=chave,
        etiqueta=etiqueta,
        estado=estado,  # type: ignore[arg-type]
        resumo=resumos[estado],
        evidencia=evidencia[:6],
    )


def _mapa(paginas: list[PaginaLida]) -> list[PassoMapa]:
    por_papel: dict[str, PaginaLida] = {}
    for pagina in paginas:
        if pagina.papel not in por_papel:
            por_papel[pagina.papel] = pagina

    mapa: list[PassoMapa] = []
    for papel, etiqueta in PAPEIS_FUNIL:
        pagina = por_papel.get(papel)
        if pagina and pagina.parsed:
            mapa.append(
                PassoMapa(
                    papel=papel,
                    etiqueta=etiqueta,
                    url=pagina.bruta.url_final or pagina.bruta.url,
                    visivel=True,
                    nota=pagina.parsed.titulo or "Página lida.",
                )
            )
        elif pagina and not pagina.parsed:
            mapa.append(
                PassoMapa(
                    papel=papel,
                    etiqueta=etiqueta,
                    url=pagina.bruta.url,
                    visivel=False,
                    nota=pagina.bruta.erro or "Ligação encontrada, mas a página não foi lida.",
                )
            )
        else:
            mapa.append(
                PassoMapa(
                    papel=papel,
                    etiqueta=etiqueta,
                    url=None,
                    visivel=False,
                    nota="Não encontrado nas ligações óbvias a partir das páginas lidas.",
                )
            )
    return mapa


def _lacunas(
    mapa: list[PassoMapa],
    pilares: list[PilarResumo],
    paginas: list[PaginaRelatorio],
) -> list[Lacuna]:
    lacunas: list[Lacuna] = []
    por_pilar = {p.pilar: p for p in pilares}

    if por_pilar["oferta"].estado in {"ausente", "nao_visivel"}:
        lacunas.append(Lacuna(tipo="em_falta", texto="Não vimos uma oferta clara no HTML lido."))
    elif por_pilar["oferta"].estado == "pouco_claro":
        lacunas.append(Lacuna(tipo="pouco_claro", texto="A oferta está pouco clara (título ou proposta fracos)."))

    if por_pilar["captura"].estado == "ausente":
        lacunas.append(Lacuna(tipo="em_falta", texto="Não vimos captura de e-mail ou formulário."))
    elif por_pilar["captura"].estado == "quebrado":
        lacunas.append(Lacuna(tipo="quebrado", texto="Há formulário, mas sem campo de e-mail visível."))

    if por_pilar["prova"].estado in {"ausente", "nao_visivel"}:
        lacunas.append(Lacuna(tipo="em_falta", texto="Não vimos prova social (testemunhos ou casos)."))

    if por_pilar["cta"].estado == "ausente":
        lacunas.append(Lacuna(tipo="em_falta", texto="Não vimos uma chamada à ação evidente."))
    elif por_pilar["cta"].estado == "quebrado":
        lacunas.append(Lacuna(tipo="quebrado", texto="Os CTA visíveis não têm destino utilizável."))

    if por_pilar["checkout"].estado in {"ausente", "nao_visivel"}:
        checkout_passo = next(p for p in mapa if p.papel == "checkout")
        if not checkout_passo.visivel:
            lacunas.append(
                Lacuna(
                    tipo="nao_visivel",
                    texto="Não vimos checkout ou pagamento nas páginas e ligações lidas.",
                )
            )

    visiveis = [p for p in mapa if p.visivel]
    if visiveis:
        papeis = {p.papel for p in visiveis}
        if "landing" in papeis or "inicio" in papeis:
            if "formulario" not in papeis and "checkout" not in papeis:
                lacunas.append(
                    Lacuna(
                        tipo="fuga",
                        texto="Há página de entrada/oferta, mas o passo seguinte (captura ou checkout) não está ligado de forma óbvia.",
                    )
                )
        if "checkout" in papeis and "obrigado" not in papeis:
            lacunas.append(
                Lacuna(
                    tipo="fuga",
                    texto="Vimos checkout, mas não uma página de obrigado ligada a partir daí.",
                )
            )

    for pagina in paginas:
        if pagina.erro:
            lacunas.append(
                Lacuna(
                    tipo="quebrado",
                    texto=f"Não foi possível ler {pagina.url}: {pagina.erro}.",
                )
            )
        if pagina.sinais.get("cta") and pagina.sinais["cta"].estado == "quebrado":
            lacunas.append(
                Lacuna(
                    tipo="quebrado",
                    texto=f"CTA quebrado em {pagina.url}.",
                )
            )

    unicas: list[Lacuna] = []
    vistos: set[str] = set()
    for item in lacunas:
        if item.texto in vistos:
            continue
        vistos.add(item.texto)
        unicas.append(item)
    return unicas


def _potencial(pilares: list[PilarResumo], lacunas: list[Lacuna], paginas_ok: int) -> str:
    if paginas_ok == 0:
        return "Não foi possível ler nenhuma página. Sem HTML, não há mapa nem juízo de potencial."

    estado = {p.pilar: p.estado for p in pilares}
    tem = {k for k, v in estado.items() if v == "presente"}
    fraco = {k for k, v in estado.items() if v in {"pouco_claro", "quebrado"}}
    partes: list[str] = []

    def juntar(nomes: list[str]) -> str:
        if len(nomes) == 1:
            return nomes[0]
        return ", ".join(nomes[:-1]) + " e " + nomes[-1]

    if tem:
        etiquetas = {
            "oferta": "oferta",
            "captura": "captura",
            "checkout": "checkout",
            "prova": "prova",
            "cta": "CTA",
        }
        nomes_ok = [etiquetas[k] for k in ("oferta", "captura", "checkout", "prova", "cta") if k in tem]
        partes.append("Há " + juntar(nomes_ok))
    if "oferta" in fraco:
        partes.append("a oferta está pouco clara")
    faltas = [k for k in ("prova", "captura", "cta", "checkout") if estado.get(k) in {"ausente", "nao_visivel"}]
    nomes = {
        "prova": "prova",
        "captura": "captura",
        "cta": "CTA",
        "checkout": "checkout visível",
    }
    if faltas:
        partes.append("falta " + juntar([nomes[k] for k in faltas]))
    if any(l.tipo == "fuga" for l in lacunas):
        partes.append("há fuga entre passos no que é visível")

    frase = "; ".join(partes).replace("Há ;", "Há")
    if not frase.endswith("."):
        frase += "."
    frase = frase[0].upper() + frase[1:]
    assert not _METRICAS_PROIBIDAS.search(frase)
    return frase


def analisar(urls: list[str], fetcher: Fetcher | None = None) -> AnaliseFunil:
    seeds: list[str] = []
    for raw in urls:
        try:
            seeds.append(coerce_http_url(raw))
        except ValueError:
            continue
    if not seeds:
        return AnaliseFunil(
            seed_urls=urls,
            paginas=[],
            mapa=_mapa([]),
            existe=[],
            lacunas=[Lacuna(tipo="quebrado", texto="Nenhum URL válido (http/https) foi indicado.")],
            potencial="Sem URL válido não há análise.",
            avisos=list(AVISOS_BASE),
        )

    lidas = ler_funil(seeds, fetcher=fetcher)
    relatorios: list[PaginaRelatorio] = []
    avisos = list(AVISOS_BASE)
    for lida in lidas:
        if lida.parsed and lida.parsed.parece_spa:
            avisos.append(
                f"{lida.bruta.url_final or lida.bruta.url}: pouco texto no HTML — pode ser uma aplicação JavaScript que não conseguimos ler."
            )
        relatorios.append(
            PaginaRelatorio(
                url=lida.bruta.url,
                url_final=lida.bruta.url_final,
                estado_http=lida.bruta.estado_http,
                erro=lida.bruta.erro,
                titulo=lida.parsed.titulo if lida.parsed else None,
                papel=lida.papel,  # type: ignore[arg-type]
                papel_etiqueta=etiqueta_papel(lida.papel),  # type: ignore[arg-type]
                h1=lida.parsed.h1 if lida.parsed else [],
                sinais=_sinais_pagina(lida),
            )
        )

    pilares = [
        _agregar_pilar("oferta", "Oferta", relatorios),
        _agregar_pilar("captura", "Captura (e-mail / formulário)", relatorios),
        _agregar_pilar("checkout", "Checkout / pagamento", relatorios),
        _agregar_pilar("prova", "Prova (testemunhos / casos)", relatorios),
        _agregar_pilar("cta", "Chamada à ação", relatorios),
    ]
    mapa = _mapa(lidas)
    lacunas = _lacunas(mapa, pilares, relatorios)
    paginas_ok = sum(1 for p in lidas if p.parsed is not None)
    potencial = _potencial(pilares, lacunas, paginas_ok)
    return AnaliseFunil(
        seed_urls=seeds,
        paginas=relatorios,
        mapa=mapa,
        existe=pilares,
        lacunas=lacunas,
        potencial=potencial,
        avisos=list(dict.fromkeys(avisos)),
    )
