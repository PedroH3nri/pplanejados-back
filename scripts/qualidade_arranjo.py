"""Regras gerais do arranjo para a bancada (cômodos retangulares), iguais às do front.

O front confere o arranjo em conflitosDoArranjo (nucleo/gerador/index.js) e devolve os avisos
para a IA corrigir; aqui a mesma conta roda em Python para a bancada medir a qualidade sem o
navegador: canto batido, frente bloqueada, TV fora da frente da cama e parede aproveitada.
"""

import re
import unicodedata
from typing import Any

FRENTE_LIVRE = 700
ALTURA_BAIXA = 1100
Caixa = tuple[float, float, float, float]


def paredes(planta: dict) -> dict[str, dict]:
    """Início, direção ao longo e direção para dentro de cada parede do retângulo A, B, C, D."""
    c = {p["letra"]: p["comprimento"] for p in planta["paredes"]}
    largura, fundo = c["A"], c["B"]
    return {
        "A": {"a": (0, 0), "u": (1, 0), "n": (0, 1), "c": largura},
        "B": {"a": (largura, 0), "u": (0, 1), "n": (-1, 0), "c": fundo},
        "C": {"a": (largura, fundo), "u": (-1, 0), "n": (0, -1), "c": largura},
        "D": {"a": (0, fundo), "u": (0, -1), "n": (1, 0), "c": fundo},
    }


def _mundo(p: dict, s: float, d: float) -> tuple[float, float]:
    """Ponto da parede (s ao longo, d para dentro) no plano do cômodo."""
    return (p["a"][0] + p["u"][0] * s + p["n"][0] * d, p["a"][1] + p["u"][1] * s + p["n"][1] * d)


def _caixa(p: dict, s0: float, s1: float, d0: float, d1: float, folga: float = 0) -> Caixa:
    """Retângulo visto de cima que envolve o trecho da parede."""
    pts = [_mundo(p, s, d) for s in (s0, s1) for d in (d0, d1)]
    xs, zs = [q[0] for q in pts], [q[1] for q in pts]
    return (min(xs) + folga, max(xs) - folga, min(zs) + folga, max(zs) - folga)


def _cruza(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Intervalos com sobreposição de mais de 2 mm."""
    return min(a[1], b[1]) - max(a[0], b[0]) > 2


def _cruza_planta(a: Caixa, b: Caixa) -> bool:
    """Retângulos vistos de cima que se sobrepõem."""
    return _cruza((a[0], a[1]), (b[0], b[1])) and _cruza((a[2], a[3]), (b[2], b[3]))


def _texto(mv: dict) -> str:
    """Nome e intenção sem acento e em minúsculas."""
    bruto = f"{mv['nome']} {mv.get('intencao', '')}"
    return unicodedata.normalize("NFD", bruto).encode("ascii", "ignore").decode().lower()


def _cama(mv: dict) -> bool:
    """Móvel que é (ou leva) a cama."""
    return bool(re.search(r"\bcama|cabeceira", _texto({"nome": mv["nome"]})))


def _tv(mv: dict) -> bool:
    """Móvel da TV."""
    return bool(re.search(r"\btv\b|televis|home theater", _texto(mv))) and not _cama(mv)


def avaliar(planta: dict, moveis: list[dict]) -> dict[str, Any]:
    """Avisos das regras gerais e a parte da parede livre (baixa) que ganhou móvel."""
    ps, postos, avisos = paredes(planta), [], []
    for mv in moveis:
        p = ps.get(mv["parede"])
        if p is None:
            continue
        s0, chao = mv["inicio_mm"], mv.get("altura_do_chao_mm", 0)
        ocupa = _caixa(p, s0, s0 + mv["largura_mm"], 0, mv["profundidade_mm"])
        faixa = (chao, chao + mv["altura_mm"])
        bate = next(
            (o for o in postos if o["mv"]["parede"] != mv["parede"]
             and _cruza_planta(o["ocupa"], ocupa) and _cruza(o["faixa"], faixa)), None,
        )  # fmt: skip
        if bate:
            avisos.append(f"{mv['nome']} bate em {bate['mv']['nome']} no canto.")
        else:
            postos.append({"mv": mv, "p": p, "ocupa": ocupa, "faixa": faixa})
    avisos += _bloqueios(postos) + _tv_e_cama(ps, postos)
    return {"avisos": avisos, "aproveitamento": _aproveitamento(planta, moveis)}


def _bloqueios(postos: list[dict]) -> list[str]:
    """Móveis que ocupam os 700 mm na frente de armário, balcão ou estante."""
    avisos = []
    for a in postos:
        mv = a["mv"]
        if _cama(mv) or mv["profundidade_mm"] < 300:
            continue
        s0, d0 = mv["inicio_mm"], mv["profundidade_mm"]
        frente = _caixa(a["p"], s0, s0 + mv["largura_mm"], d0, d0 + FRENTE_LIVRE, folga=2)
        for o in postos:
            if (
                o is not a
                and _cruza_planta(o["ocupa"], frente)
                and _cruza(o["faixa"], a["faixa"])
                and not _so_no_canto(a, o, frente)
            ):
                avisos.append(f"{o['mv']['nome']} bloqueia a frente de {mv['nome']}.")
                break
    return avisos


def _so_no_canto(a: dict, o: dict, frente: Caixa) -> bool:
    """Móvel de outra parede (até 700 mm) só na frente da ponta morta do canto em L."""
    if o["mv"]["parede"] == a["mv"]["parede"] or o["mv"]["profundidade_mm"] > 700:
        return False
    p, oc = a["p"], o["ocupa"]
    cantos = [
        (max(oc[0], frente[0]), max(oc[2], frente[2])),
        (min(oc[1], frente[1]), min(oc[3], frente[3])),
    ]
    ss = [(x - p["a"][0]) * p["u"][0] + (z - p["a"][1]) * p["u"][1] for x, z in cantos]
    s0, s1, faixa = min(ss), max(ss), o["mv"]["profundidade_mm"] + 50
    mv, fim = a["mv"], p["c"] - faixa
    no_inicio = mv["inicio_mm"] <= faixa and s1 <= faixa
    return no_inicio or (mv["inicio_mm"] + mv["largura_mm"] >= fim and s0 >= fim)


def _tv_e_cama(ps: dict, postos: list[dict]) -> list[str]:
    """TV que não fica na parede oposta à da cama."""
    cama = next((o for o in postos if _cama(o["mv"])), None)
    tv = next((o for o in postos if _tv(o["mv"])), None)
    if not cama or not tv:
        return []
    a, b = cama["p"]["n"], tv["p"]["n"]
    if a[0] * b[0] + a[1] * b[1] < -0.9:
        return []
    return [f"{tv['mv']['nome']} não fica de frente para {cama['mv']['nome']}."]


def _aproveitamento(planta: dict, moveis: list[dict]) -> float:
    """Fração dos trechos livres baixos cobertos por móveis que nascem no chão."""
    livre = usado = 0
    for parede in planta["paredes"]:
        if parede.get("diagonal"):
            continue
        no_chao = [
            (m["inicio_mm"], m["inicio_mm"] + m["largura_mm"]) for m in moveis
            if m["parede"] == parede["letra"] and m.get("altura_do_chao_mm", 0) < ALTURA_BAIXA
        ]  # fmt: skip
        for a, b in parede.get("livre_baixo", []):
            livre += b - a
            usado += _coberto((a, b), no_chao)
    return round(usado / livre, 2) if livre else 0.0


def _coberto(trecho: tuple[float, float], partes: list[tuple[float, float]]) -> float:
    """Comprimento do trecho coberto pela união das partes."""
    total, fim = 0.0, trecho[0]
    for a, b in sorted(partes):
        a, b = max(a, fim), min(b, trecho[1])
        if b > a:
            total, fim = total + b - a, b
    return total
