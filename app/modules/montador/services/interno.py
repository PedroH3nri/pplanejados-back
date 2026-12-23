"""Interno de cada coluna da caixa: cabideiros, gaveteiro interno, prateleiras e sapateira.

Funções puras sobre o vão da coluna, em mm, no sistema da caixa. O front tem a mesma conta em
nucleo/interno.js; os dois passam pelo caso "guarda-roupa com interno" de casos/geometria.json.
"""

from collections.abc import Callable
from dataclasses import dataclass

from app.modules.montador.dtos.projeto import CaixaBase, ItemInterno

NOMES_INTERNO = {
    "cabideiro_longo": "Cabideiro longo",
    "cabideiro_curto": "Cabideiro curto",
    "cabideiro_duplo": "Cabideiro duplo",
    "cabideiro_gaveteiro": "Cabideiro com gaveteiro",
    "prateleiras": "Prateleiras",
    "sapateira": "Sapateira",
}
MINIMO_INTERNO = {
    "cabideiro_longo": 1600,
    "cabideiro_curto": 1100,
    "cabideiro_duplo": 1950,
    "cabideiro_gaveteiro": 1800,
}
TRILHOS = (250, 300, 350, 400, 450, 500, 550)
TUBO, DO_TUBO, RECUO = 30, 60, 20
# O calço passa da dobradiça (25,5 mm da lateral) e termina antes dos 62 mm da frente que ela ocupa.
CALCO, FUNDO_DOBRADICA = 30, 62
ALTURA_GAVETA, SAPATO, BATENTE = 180, 180, 20
PROF_CABIDE, LARGURA_TUBO, GAVETA_MAX = 520, 1000, 1500

Adicionar = Callable[..., None]

# Fundo da gaveta pelo peso (Pedro, 19/12): HDF 3 para coisa leve, MDF 6 para panelas (padrão),
# MDF 15 para gavetão muito pesado. O de 3 e o de 6 entram num canal de 8 mm a 10 mm da base;
# o de 15 vai entre as laterais, rente à base, parafusado. Fundo e altura do canal vêm da gaveta
# (padrão dos Ajustes da empresa quando ela é criada). Mesma conta em nucleo/interno.js.
FUNDOS_GAVETA = {
    "hdf3": {"esp": 3, "canal": 8, "base": 10},
    "mdf6": {"esp": 6, "canal": 8, "base": 10},
    "mdf15": {"esp": 15, "canal": 0, "base": 0},
}


def fundo_gaveta(tipo: str | None, canal: int | None = None, altura: int | None = None) -> dict:
    """Medidas do fundo da gaveta escolhido (mdf6 quando não diz), com o canal da gaveta."""
    f = FUNDOS_GAVETA.get(tipo or "mdf6", FUNDOS_GAVETA["mdf6"])
    if not f["canal"]:
        return f
    return {**f, "canal": canal or f["canal"], "base": altura or f["base"]}


def fundo_do_elemento(el: object) -> dict:
    """Fundo da gaveta do gaveteiro ou das gavetas no vão (o interno do roupeiro usa HDF 3)."""
    tipo = getattr(el, "fundo_gav", "hdf3")
    return fundo_gaveta(tipo, getattr(el, "canal_prof", None), getattr(el, "canal_alt", None))


def fundo_da_gaveta(
    add: Adicionar, f: dict, caixa: tuple, yb: float, lados: tuple = (1, 1, 1, 1), **sai
) -> None:
    """Fundo da gaveta entre as faces internas (x0, x1, z0, z1), no canal dos lados com parede."""
    x0, x1, z0, z1 = caixa
    e, d, t, fr = (f["canal"] if lado else 0 for lado in lados)
    y0 = yb + f["base"]
    add("gav-fundo", x0 - e, x1 + d, y0, y0 + f["esp"], z0 - t, z1 + fr, **sai)


@dataclass(frozen=True)
class Vao:
    """Vão livre de uma coluna: entre laterais ou divisórias, base e tampo, e a profundidade."""

    x0: float
    x1: float
    y0: float
    y1: float
    prof: float
    z0: float = 0


def item_da_coluna(el: CaixaBase, v: int) -> ItemInterno:
    """Item de interno da coluna v, com o padrão das prateleiras da caixa quando não há interno."""
    if el.interno and v < len(el.interno):
        return el.interno[v]
    return ItemInterno(tipo="prateleiras", n=el.prateleiras)


def trilho_interno(prof: float, e: float) -> int:
    """Corrediça da gaveta interna: a maior que cabe atrás da frente rebaixada (0 se nenhuma)."""
    return max((t for t in TRILHOS if t <= prof - RECUO - e - 10), default=0)


def _prateleira(add: Adicionar, c: Vao, y: float, e: float) -> None:
    """Prateleira inteira na coluna, 20 mm mais rasa que a caixa."""
    add("prateleira", c.x0 + 1, c.x1 - 1, y, y + e, c.z0, c.prof - RECUO)


def _prateleiras_entre(add: Adicionar, c: Vao, y0: float, y1: float, n: int, e: float) -> None:
    """Prateleiras iguais entre y0 e y1."""
    gap = (y1 - y0 - n * e) / (n + 1)
    for k in range(n):
        _prateleira(add, c, y0 + (k + 1) * gap + k * e, e)


def _tubo(add: Adicionar, c: Vao, h: float) -> None:
    """Tubo oval de 30 × 15 mm com um suporte em cada ponta; h é a base do tubo."""
    zc = min(c.prof / 2, 300)
    add("tubo-cabide", c.x0 + 3, c.x1 - 3, h, h + TUBO, zc - 7.5, zc + 7.5)
    for x in (c.x0, c.x1 - 3):
        add("suporte-cabide", x, x + 3, h - 6, h + TUBO + 6, zc - 20, zc + 20)


def _cabide_no_topo(add: Adicionar, c: Vao, topo: float, livre: float, e: float) -> float:
    """Cabideiro sob a prateleira de cima: devolve a altura de baixo do trecho de pendurar."""
    prat = topo - 300 - e if topo - c.y0 >= livre + DO_TUBO + e + 300 else None
    if prat is not None:
        _prateleira(add, c, prat, e)
    h = (topo if prat is None else prat) - DO_TUBO
    _tubo(add, c, h)
    return h - livre


def _gavetas_internas(add: Adicionar, c: Vao, g: int, e: float, k0: int) -> float:
    """Gavetas atrás da porta, com o calço que passa da dobradiça; devolve o topo do gaveteiro."""
    x0, x1, zf = c.x0 + CALCO, c.x1 - CALCO, c.prof - RECUO
    tl = trilho_interno(c.prof, e)
    topo = c.y0 + g * ALTURA_GAVETA + (g - 1) * 3
    add("calco", c.x0, x0, c.y0, topo, c.z0, c.prof - FUNDO_DOBRADICA)
    add("calco", x1, c.x1, c.y0, topo, c.z0, c.prof - FUNDO_DOBRADICA)
    for k in range(g):
        y0 = c.y0 + k * (ALTURA_GAVETA + 3)
        y1, sai = y0 + ALTURA_GAVETA, {"gaveta": k0 + k + 1}
        add("gav-frente", x0 + 2, x1 - 2, y0, y1, zf - e, zf, **sai)
        meio = (x0 + x1) / 2
        add("recorte", meio - 60, meio + 60, y1 - 30, y1, zf - 1, zf + 0.5, **sai)
        if not tl:
            continue
        xb0, xb1, yb, t = x0 + 12.5, x1 - 12.5, y0 + 12, 15
        ya, z0 = yb + ALTURA_GAVETA - 40, zf - e - tl
        add("gav-lateral", xb0, xb0 + t, yb, ya, z0, zf - e, **sai)
        add("gav-lateral", xb1 - t, xb1, yb, ya, z0, zf - e, **sai)
        add("gav-traseira", xb0 + t, xb1 - t, yb, ya, z0, z0 + t, **sai)
        fundo_da_gaveta(add, fundo_gaveta("hdf3"), (xb0 + t, xb1 - t, z0 + t, zf - e), yb, **sai)
        for a0, a1 in ((x0, xb0), (xb1, x1)):
            add("trilho", a0, a1, y0 + 37 - 22.5, y0 + 37 + 22.5, z0, zf - e, **sai)
    _prateleira(add, c, topo + 3, e)
    return topo + 3 + e


def pecas_do_interno(add: Adicionar, c: Vao, item: ItemInterno, e: float, k0: int = 0) -> int:
    """Peças do interno de uma coluna; devolve quantas gavetas internas ela pôs."""
    h = c.y1 - c.y0
    tipo = item.tipo if h >= MINIMO_INTERNO.get(item.tipo, 0) else "prateleiras"
    if tipo == "cabideiro_longo":
        livre = 1500 if h >= 1500 + DO_TUBO + e + 300 else h - DO_TUBO
        fim = _cabide_no_topo(add, c, c.y1, livre, e)
        if fim - c.y0 > 400:
            _prateleiras_entre(add, c, c.y0, fim, 1, e)
    elif tipo == "cabideiro_curto":
        fim = _cabide_no_topo(add, c, c.y1, 1000, e)
        if fim - c.y0 > 2 * e:
            _prateleira(add, c, fim - e, e)
            n = max(0, int((fim - e - c.y0) / 350 + 0.5) - 1)
            _prateleiras_entre(add, c, c.y0, fim - e, n, e)
    elif tipo == "cabideiro_duplo":
        meio = _cabide_no_topo(add, c, c.y1, 950, e)
        _tubo(add, c, max(c.y0 + 950, meio - TUBO - 10))
    elif tipo == "cabideiro_gaveteiro":
        g = min(4, max(1, item.gavetas))
        base = _gavetas_internas(add, c, g, e, k0)
        sub = Vao(c.x0, c.x1, base, c.y1, c.prof, c.z0)
        _cabide_no_topo(add, sub, c.y1, min(1000, c.y1 - base - DO_TUBO), e)
        return g
    elif tipo == "sapateira":
        n = max(1, int(h // (SAPATO + e)) - 1)
        passo = (h - n * e) / (n + 1)
        for k in range(n):
            y = c.y0 + (k + 1) * passo + k * e
            _prateleira(add, c, y, e)
            z1 = c.prof - RECUO
            add("batente", c.x0 + 1, c.x1 - 1, y + e, y + e + BATENTE, z1 - e, z1)
    else:
        _prateleiras_entre(add, c, c.y0, c.y1, item.n, e)
    return 0
