"""API de Cotações e Câmbio — FastAPI.

Dados DEMONSTRATIVOS (mock local determinístico), claramente marcados em
todas as respostas (`fonte` + `aviso`). Não são cotações reais.
"""
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import cambio

app = FastAPI(
    title="API de Cotações e Câmbio (demonstração)",
    description="Cotações, conversão e histórico com dados mock locais — não são valores reais de mercado.",
    version="1.0.0",
)
STATIC = Path(__file__).parent / "static"


def _meta(payload: dict) -> dict:
    return {**payload, "fonte": cambio.FONTE, "aviso": cambio.AVISO}


def _moeda_ou_404(codigo: str) -> str:
    codigo = codigo.upper()
    if codigo not in cambio.MOEDAS:
        raise HTTPException(404, f"Moeda '{codigo}' não encontrada. Veja /api/moedas.")
    return codigo


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "servico": "api-cotacoes-cambio", "fonte": cambio.FONTE}


@app.get("/api/moedas")
def moedas():
    return _meta({"moedas": [
        {"codigo": c, "nome": n, "simbolo": s}
        for c, (n, s, *_ ) in cambio.MOEDAS.items()
    ]})


@app.get("/api/cotacoes")
def cotacoes():
    """Quadro geral: todas as moedas contra o real."""
    return _meta({"cotacoes": [
        asdict(cambio.cotacao_atual(c)) for c in cambio.MOEDAS if c != "BRL"
    ]})


@app.get("/api/cotacao/{codigo}")
def cotacao(codigo: str):
    return _meta(asdict(cambio.cotacao_atual(_moeda_ou_404(codigo))))


@app.get("/api/historico/{codigo}")
def historico(codigo: str, dias: int = Query(30, ge=2, le=cambio.DIAS_HISTORICO_MAX)):
    codigo = _moeda_ou_404(codigo)
    serie = cambio.gerar_serie(codigo, dias)
    medias = [p["media"] for p in serie]
    return _meta({
        "codigo": codigo, "dias": dias, "serie": serie,
        "minima": min(medias), "maxima": max(medias),
        "variacao_periodo_pct": cambio._variacao(medias[-1], medias[0]),
    })


@app.get("/api/converter")
def converter(
    de: str = Query(..., description="Moeda de origem, ex.: USD"),
    para: str = Query(..., description="Moeda de destino, ex.: BRL"),
    valor: float = Query(..., gt=0, description="Valor a converter"),
):
    de, para = _moeda_ou_404(de), _moeda_ou_404(para)
    try:
        return _meta(cambio.converter(de, para, valor))
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/api/ranking")
def ranking(dias: int = Query(30, ge=1, le=cambio.DIAS_HISTORICO_MAX)):
    return _meta({"periodo_dias": dias, "ranking": cambio.ranking(dias)})


@app.get("/api/resumo")
def resumo():
    return _meta(cambio.resumo_mercado())


app.mount("/static", StaticFiles(directory=STATIC), name="static")
