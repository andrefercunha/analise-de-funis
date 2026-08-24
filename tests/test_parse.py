from app.parse import parse_html
from tests.conftest import html


def test_parse_encontra_formulario_email_e_cta() -> None:
    pagina = parse_html(html("inscricao.html"), "https://loja.teste/inscricao")
    assert pagina.formularios
    assert pagina.formularios[0].tem_email
    assert any("checkout" in c.url for c in pagina.ligacoes)


def test_parse_encontra_testemunho() -> None:
    pagina = parse_html(html("oferta.html"), "https://loja.teste/oferta")
    assert pagina.h1
    assert pagina.blocos_prova
    assert any("inscrever" in c.texto.lower() for c in pagina.ctas)


def test_parse_cta_sem_destino() -> None:
    pagina = parse_html(html("cta_quebrado.html"), "https://loja.teste/")
    assert pagina.ctas
    assert pagina.ctas[0].url in {"#", ""}
