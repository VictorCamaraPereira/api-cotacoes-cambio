"""Núcleo da mesa de câmbio.

ATENÇÃO: os dados são DEMONSTRATIVOS (mock local determinístico), gerados a
partir de uma semente fixa — NÃO são cotações reais de mercado. A estrutura
(compra/venda, variação, histórico) imita uma API de câmbio de verdade pra
demonstrar o desenho da API; trocar a fonte por uma API externa depois é só
substituir `gerar_serie`/`cotacao_atual` mantendo os contratos.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import date, timedelta

FONTE = "mock-local-demonstrativo"
AVISO = "Dados demonstrativos gerados localmente — não são cotações reais de mercado."

# código: (nome, símbolo, cotação-base em BRL, volatilidade diária, casas)
MOEDAS: dict[str, tuple[str, str, float, float, int]] = {
    "BRL": ("Real brasileiro", "R$", 1.0, 0.0, 2),
    "USD": ("Dólar americano", "US$", 5.42, 0.006, 4),
    "EUR": ("Euro", "€", 5.86, 0.005, 4),
    "GBP": ("Libra esterlina", "£", 6.91, 0.005, 4),
    "CHF": ("Franco suíço", "CHF", 6.14, 0.004, 4),
    "CAD": ("Dólar canadense", "C$", 3.88, 0.005, 4),
    "AUD": ("Dólar australiano", "A$", 3.52, 0.006, 4),
    "JPY": ("Iene japonês", "¥", 0.0362, 0.005, 6),
    "CNY": ("Yuan chinês", "CN¥", 0.748, 0.003, 4),
    "ARS": ("Peso argentino", "AR$", 0.0058, 0.012, 6),
    "MXN": ("Peso mexicano", "MX$", 0.318, 0.007, 4),
    "BTC": ("Bitcoin", "₿", 512000.0, 0.025, 2),
}

SPREAD = 0.008  # 0,8% entre compra e venda (demonstração)
DIAS_HISTORICO_MAX = 365


@dataclass(frozen=True)
class Cotacao:
    codigo: str
    nome: str
    simbolo: str
    compra: float  # quanto a casa paga por 1 unidade (em BRL)
    venda: float   # quanto a casa cobra por 1 unidade (em BRL)
    variacao_dia_pct: float
    variacao_30d_pct: float
    minima_30d: float
    maxima_30d: float
    data: str


def _ruido(codigo: str, dia: date) -> float:
    """Ruído determinístico em [-1, 1] a partir de (moeda, dia)."""
    h = hashlib.sha256(f"{codigo}:{dia.isoformat()}".encode()).digest()
    inteiro = int.from_bytes(h[:8], "big")
    return (inteiro / 2**64) * 2 - 1


def preco_no_dia(codigo: str, dia: date, hoje: date | None = None) -> float:
    """Preço médio (mid) demonstrativo da moeda em BRL num dia.

    Caminha pra trás a partir da cotação-base de hoje aplicando o ruído
    diário, então a série é estável entre chamadas e entre reinícios.
    """
    hoje = hoje or date.today()
    _, _, base, vol, _ = MOEDAS[codigo]
    if codigo == "BRL" or dia >= hoje:
        return base
    preco = base
    cursor = hoje
    while cursor > dia:
        cursor -= timedelta(days=1)
        # desfaz a variação do dia seguinte pra chegar no preço do cursor
        preco = preco / (1 + _ruido(codigo, cursor + timedelta(days=1)) * vol)
    return preco


def gerar_serie(codigo: str, dias: int, hoje: date | None = None) -> list[dict]:
    hoje = hoje or date.today()
    casas = MOEDAS[codigo][4]
    serie = []
    for i in range(dias - 1, -1, -1):
        dia = hoje - timedelta(days=i)
        preco = preco_no_dia(codigo, dia, hoje)
        serie.append({
            "data": dia.isoformat(),
            "compra": round(preco * (1 - SPREAD / 2), casas),
            "venda": round(preco * (1 + SPREAD / 2), casas),
            "media": round(preco, casas),
        })
    return serie


def _variacao(atual: float, anterior: float) -> float:
    if anterior == 0:
        return 0.0
    return round((atual / anterior - 1) * 100, 2)


def cotacao_atual(codigo: str, hoje: date | None = None) -> Cotacao:
    hoje = hoje or date.today()
    nome, simbolo, _, _, casas = MOEDAS[codigo]
    serie30 = gerar_serie(codigo, 30, hoje)
    atual = serie30[-1]["media"]
    ontem = preco_no_dia(codigo, hoje - timedelta(days=1), hoje)
    medias = [p["media"] for p in serie30]
    return Cotacao(
        codigo=codigo, nome=nome, simbolo=simbolo,
        compra=round(atual * (1 - SPREAD / 2), casas),
        venda=round(atual * (1 + SPREAD / 2), casas),
        variacao_dia_pct=_variacao(atual, ontem),
        variacao_30d_pct=_variacao(atual, medias[0]),
        minima_30d=min(medias), maxima_30d=max(medias),
        data=hoje.isoformat(),
    )


def converter(de: str, para: str, valor: float, hoje: date | None = None) -> dict:
    """Converte usando a cotação média em BRL como ponte (cross rate)."""
    if valor <= 0 or not math.isfinite(valor):
        raise ValueError("O valor precisa ser um número positivo.")
    preco_de = preco_no_dia(de, hoje or date.today(), hoje)
    preco_para = preco_no_dia(para, hoje or date.today(), hoje)
    taxa = preco_de / preco_para
    resultado = valor * taxa
    return {
        "de": de, "para": para, "valor": valor,
        "taxa": round(taxa, 8),
        "resultado": round(resultado, 2),
        "resultado_formatado": formatar_moeda(para, resultado),
        "valor_formatado": formatar_moeda(de, valor),
    }


def formatar_moeda(codigo: str, valor: float) -> str:
    simbolo = MOEDAS[codigo][1]
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{simbolo} {texto}"


def ranking(periodo_dias: int = 30, hoje: date | None = None) -> list[dict]:
    """Moedas (sem BRL) ordenadas pela variação no período."""
    hoje = hoje or date.today()
    itens = []
    for codigo in MOEDAS:
        if codigo == "BRL":
            continue
        atual = preco_no_dia(codigo, hoje, hoje)
        anterior = preco_no_dia(codigo, hoje - timedelta(days=periodo_dias), hoje)
        itens.append({
            "codigo": codigo, "nome": MOEDAS[codigo][0],
            "variacao_pct": _variacao(atual, anterior),
            "preco_brl": round(atual, MOEDAS[codigo][4]),
        })
    return sorted(itens, key=lambda i: i["variacao_pct"], reverse=True)


def resumo_mercado(hoje: date | None = None) -> dict:
    hoje = hoje or date.today()
    cotacoes = [cotacao_atual(c, hoje) for c in MOEDAS if c != "BRL"]
    altas = [c for c in cotacoes if c.variacao_dia_pct > 0]
    baixas = [c for c in cotacoes if c.variacao_dia_pct < 0]
    return {
        "data": hoje.isoformat(),
        "moedas_acompanhadas": len(cotacoes),
        "em_alta_hoje": len(altas),
        "em_baixa_hoje": len(baixas),
        "maior_alta": max(cotacoes, key=lambda c: c.variacao_dia_pct).codigo,
        "maior_baixa": min(cotacoes, key=lambda c: c.variacao_dia_pct).codigo,
    }
