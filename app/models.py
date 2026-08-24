"""Modelos da análise — só estados qualitativos, sem métricas inventadas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

PilarEstado = Literal["presente", "pouco_claro", "ausente", "nao_visivel", "quebrado"]
PapelPagina = Literal["inicio", "landing", "formulario", "checkout", "obrigado", "outra"]


class AnalisarPedido(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=5)

    @field_validator("urls")
    @classmethod
    def limpar_urls(cls, values: list[str]) -> list[str]:
        limpos = [item.strip() for item in values if item and item.strip()]
        if not limpos:
            raise ValueError("Indica pelo menos um URL")
        return limpos[:5]


class SinalPilar(BaseModel):
    estado: PilarEstado
    notas: list[str] = Field(default_factory=list)


class PaginaRelatorio(BaseModel):
    url: str
    url_final: str | None = None
    estado_http: int | None = None
    erro: str | None = None
    titulo: str | None = None
    papel: PapelPagina
    papel_etiqueta: str
    h1: list[str] = Field(default_factory=list)
    sinais: dict[str, SinalPilar] = Field(default_factory=dict)


class PassoMapa(BaseModel):
    papel: PapelPagina
    etiqueta: str
    url: str | None = None
    visivel: bool
    nota: str


class PilarResumo(BaseModel):
    pilar: str
    etiqueta: str
    estado: PilarEstado
    resumo: str
    evidencia: list[str] = Field(default_factory=list)


class Lacuna(BaseModel):
    tipo: Literal["em_falta", "quebrado", "fuga", "pouco_claro", "nao_visivel"]
    texto: str


class AnaliseFunil(BaseModel):
    seed_urls: list[str]
    paginas: list[PaginaRelatorio]
    mapa: list[PassoMapa]
    existe: list[PilarResumo]
    lacunas: list[Lacuna]
    potencial: str
    avisos: list[str] = Field(default_factory=list)
