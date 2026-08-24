from app.urls import is_blocked_host, is_skipped_external, normalize_url, same_host


def test_normalize_remove_utm_e_barra_final() -> None:
    url = normalize_url("https://Loja.TESTE/oferta/?utm_source=x&ref=1")
    assert url == "https://loja.teste/oferta?ref=1"


def test_bloqueia_localhost_e_ip_privado() -> None:
    assert is_blocked_host("localhost")
    assert is_blocked_host("127.0.0.1")
    assert is_blocked_host("10.0.0.8")
    assert normalize_url("http://127.0.0.1/admin") is None
    assert normalize_url("http://127.0.0.1/admin", allow_blocked=True) == "http://127.0.0.1/admin"


def test_ignora_instagram_e_esquemas_nao_http() -> None:
    assert is_skipped_external("https://www.instagram.com/marca")
    assert normalize_url("https://instagram.com/marca") is None
    assert normalize_url("mailto:ola@exemplo.pt") is None


def test_mesmo_anfitriao_ignora_www() -> None:
    assert same_host("https://www.loja.teste/a", "https://loja.teste/b")
