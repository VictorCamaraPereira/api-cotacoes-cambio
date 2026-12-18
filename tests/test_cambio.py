from datetime import date, timedelta

import pytest

from app import cambio

HOJE = date(2026, 12, 18)


def test_moedas_esperadas():
    assert set(cambio.MOEDAS) >= {"BRL", "USD", "EUR", "GBP", "JPY", "ARS", "BTC"}
    assert len(cambio.MOEDAS) == 12


@pytest.mark.parametrize("codigo", list(cambio.MOEDAS))
def test_preco_de_hoje_eh_a_base(codigo):
    assert cambio.preco_no_dia(codigo, HOJE, HOJE) == cambio.MOEDAS[codigo][2]


@pytest.mark.parametrize("codigo", [c for c in cambio.MOEDAS if c != "BRL"])
def test_serie_deterministica_e_positiva(codigo):
    a = cambio.gerar_serie(codigo, 30, HOJE)
    b = cambio.gerar_serie(codigo, 30, HOJE)
    assert a == b
    assert len(a) == 30
    assert all(p["media"] > 0 and p["compra"] < p["venda"] for p in a)
    assert a[-1]["data"] == HOJE.isoformat()
    assert a[0]["data"] == (HOJE - timedelta(days=29)).isoformat()


def test_brl_sempre_um():
    serie = cambio.gerar_serie("BRL", 10, HOJE)
    assert all(p["media"] == 1.0 for p in serie)


@pytest.mark.parametrize("codigo", [c for c in cambio.MOEDAS if c != "BRL"])
def test_cotacao_atual_coerente(codigo):
    c = cambio.cotacao_atual(codigo, HOJE)
    assert c.compra < c.venda
    assert c.minima_30d <= c.maxima_30d
    assert c.data == HOJE.isoformat()
    # spread de 0,8% entre compra e venda (com tolerância de arredondamento)
    assert abs((c.venda / c.compra - 1) - cambio.SPREAD) < 0.01


def test_converter_usd_brl():
    r = cambio.converter("USD", "BRL", 100, HOJE)
    assert r["resultado"] == pytest.approx(100 * cambio.MOEDAS["USD"][2], abs=0.01)
    assert r["resultado_formatado"].startswith("R$ ")


def test_converter_ida_e_volta():
    ida = cambio.converter("EUR", "USD", 250, HOJE)
    volta = cambio.converter("USD", "EUR", ida["resultado"], HOJE)
    assert volta["resultado"] == pytest.approx(250, abs=0.05)


def test_converter_mesma_moeda():
    r = cambio.converter("USD", "USD", 77.7, HOJE)
    assert r["taxa"] == 1.0 and r["resultado"] == 77.7


@pytest.mark.parametrize("valor", [0, -1, float("inf"), float("nan")])
def test_converter_rejeita_valor_invalido(valor):
    with pytest.raises(ValueError):
        cambio.converter("USD", "BRL", valor, HOJE)


@pytest.mark.parametrize("codigo,valor,esperado", [
    ("BRL", 1234.5, "R$ 1.234,50"),
    ("USD", 1000000, "US$ 1.000.000,00"),
    ("EUR", 0.5, "€ 0,50"),
])
def test_formatar_moeda_pt_br(codigo, valor, esperado):
    assert cambio.formatar_moeda(codigo, valor) == esperado


@pytest.mark.parametrize("dias", [7, 30, 90, 365])
def test_ranking_ordenado_sem_brl(dias):
    r = cambio.ranking(dias, HOJE)
    assert len(r) == len(cambio.MOEDAS) - 1
    assert all(i["codigo"] != "BRL" for i in r)
    variacoes = [i["variacao_pct"] for i in r]
    assert variacoes == sorted(variacoes, reverse=True)


def test_resumo_mercado():
    r = cambio.resumo_mercado(HOJE)
    assert r["moedas_acompanhadas"] == 11
    assert r["em_alta_hoje"] + r["em_baixa_hoje"] <= 11
    assert r["maior_alta"] in cambio.MOEDAS
    assert r["maior_baixa"] in cambio.MOEDAS
