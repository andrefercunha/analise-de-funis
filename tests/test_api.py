from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_saude() -> None:
    resposta = client.get("/api/saude")
    assert resposta.status_code == 200
    assert resposta.json()["estado"] == "ok"


def test_pagina_inicial() -> None:
    resposta = client.get("/")
    assert resposta.status_code == 200
    assert "Analisador de funis" in resposta.text
    assert "pt-PT" in resposta.text


def test_analisar_rejeita_lista_vazia() -> None:
    resposta = client.post("/api/analisar", json={"urls": []})
    assert resposta.status_code == 422
