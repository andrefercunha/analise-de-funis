"""Servidor web mínimo: cola URLs e recebe o mapa + lacunas."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.analyse import analisar
from app.models import AnalisarPedido, AnaliseFunil

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="REDNA · Analisador de funis",
    description="Ferramenta interna. Análise qualitativa do HTML visível. Sem métricas inventadas.",
    version=__version__,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def inicio() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/saude")
def saude() -> dict[str, str]:
    return {"estado": "ok", "versao": __version__}


@app.post("/api/analisar", response_model=AnaliseFunil)
def api_analisar(pedido: AnalisarPedido) -> AnaliseFunil:
    try:
        return analisar(pedido.urls)
    except Exception as exc:  # pragma: no cover - rede inesperada
        raise HTTPException(status_code=502, detail=f"Falha ao analisar: {exc.__class__.__name__}") from exc
