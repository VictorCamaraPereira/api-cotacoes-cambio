import pytest


def test_home_e_health(client):
    home = client.get("/")
    assert home.status_code == 200
    assert "Gazeta do Câmbio" in home.text
    assert "DEMONSTRATIVA" in home.text  # aviso de mock visível
    health = client.get("/api/health").json()
    assert health["ok"] is True
    assert health["fonte"] == "mock-local-demonstrativo"


def test_moedas(client):
    r = client.get("/api/moedas").json()
    codigos = [m["codigo"] for m in r["moedas"]]
    assert "USD" in codigos and "BRL" in codigos
    assert r["fonte"] == "mock-local-demonstrativo"
    assert "não são cotações reais" in r["aviso"]


def test_quadro_cotacoes(client):
    r = client.get("/api/cotacoes").json()
    assert len(r["cotacoes"]) == 11
    for c in r["cotacoes"]:
        assert c["compra"] < c["venda"]
        assert c["codigo"] != "BRL"


@pytest.mark.parametrize("codigo", ["USD", "EUR", "BTC", "JPY", "usd"])
def test_cotacao_individual(client, codigo):
    r = client.get(f"/api/cotacao/{codigo}")
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["codigo"] == codigo.upper()
    assert corpo["aviso"]


def test_cotacao_inexistente_404(client):
    assert client.get("/api/cotacao/XXX").status_code == 404


@pytest.mark.parametrize("dias", [2, 7, 30, 90, 365])
def test_historico(client, dias):
    r = client.get(f"/api/historico/USD?dias={dias}").json()
    assert len(r["serie"]) == dias
    assert r["minima"] <= r["maxima"]


@pytest.mark.parametrize("dias", [1, 0, -5, 366, 10000])
def test_historico_dias_invalidos(client, dias):
    assert client.get(f"/api/historico/USD?dias={dias}").status_code == 422


def test_converter(client):
    r = client.get("/api/converter", params={"de": "USD", "para": "BRL", "valor": 100}).json()
    assert r["resultado"] > 100  # dólar vale mais que 1 real na base demo
    assert r["resultado_formatado"].startswith("R$ ")
    assert r["valor_formatado"] == "US$ 100,00"


def test_converter_cross_eur_usd(client):
    r = client.get("/api/converter", params={"de": "EUR", "para": "USD", "valor": 100}).json()
    assert r["taxa"] > 1  # euro acima do dólar na base demo


@pytest.mark.parametrize("params,status", [
    ({"de": "XXX", "para": "BRL", "valor": 10}, 404),
    ({"de": "USD", "para": "XXX", "valor": 10}, 404),
    ({"de": "USD", "para": "BRL", "valor": 0}, 422),
    ({"de": "USD", "para": "BRL", "valor": -50}, 422),
    ({"de": "USD", "para": "BRL"}, 422),
    ({"para": "BRL", "valor": 10}, 422),
])
def test_converter_erros(client, params, status):
    assert client.get("/api/converter", params=params).status_code == status


@pytest.mark.parametrize("dias", [7, 30, 90])
def test_ranking(client, dias):
    r = client.get(f"/api/ranking?dias={dias}").json()
    assert r["periodo_dias"] == dias
    variacoes = [i["variacao_pct"] for i in r["ranking"]]
    assert variacoes == sorted(variacoes, reverse=True)


def test_resumo(client):
    r = client.get("/api/resumo").json()
    assert r["moedas_acompanhadas"] == 11
    assert r["maior_alta"] != r["maior_baixa"] or r["em_alta_hoje"] == 0


def test_estaticos(client):
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_openapi(client):
    spec = client.get("/openapi.json").json()
    for rota in ["/api/cotacoes", "/api/converter", "/api/historico/{codigo}"]:
        assert rota in spec["paths"]
