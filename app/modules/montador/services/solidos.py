"""Formas que não são caixas (cantos curvos, puxadores, moldura com miolo) reduzidas a pontos.

O back só precisa da caixa que envolve cada peça (corte, lista e preço); o desenho fino fica no
front. As formas seguem o protótipo aprovado ponto a ponto.
"""

from collections.abc import Iterable
from math import cos, pi, radians, sin

from app.modules.montador.dtos.catalogo import ModeloPuxador

Ponto2 = tuple[float, float]
Ponto3 = tuple[float, float, float]
Caixa = tuple[float, float, float, float, float, float]


def envolvente(pontos: Iterable[Ponto3]) -> Caixa:
    """Caixa alinhada aos eixos que envolve os pontos."""
    xs, ys, zs = zip(*pontos, strict=True)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def extrudar_z(contorno: list[Ponto2], z0: float, z1: float) -> list[Ponto3]:
    """Pontos do contorno (x, y) levado de z0 a z1."""
    return [(x, y, z) for z in (z0, z1) for x, y in contorno]


def ret_arred(
    u0: float, u1: float, v0: float, v1: float, rr: float, seg: int, so: list[str] | None = None
) -> list[Ponto2]:
    """Retângulo com cantos arredondados (só os cantos citados em so, ou todos)."""
    saida: list[Ponto2] = []
    cantos = (
        (u1 - rr, v1 - rr, 0, "tr"),
        (u0 + rr, v1 - rr, 90, "tl"),
        (u0 + rr, v0 + rr, 180, "bl"),
        (u1 - rr, v0 + rr, 270, "br"),
    )
    for cu, cv, a0, nome in cantos:
        if so is not None and nome not in so:
            saida.append((u1 if nome[1] == "r" else u0, v1 if nome[0] == "t" else v0))
            continue
        for k in range(seg + 1):
            a = radians(a0 + 90 * k / seg)
            saida.append((cu + rr * cos(a), cv + rr * sin(a)))
    return saida


def quarto_de_anel(cx: float, cy: float, a0: float, r: float, ri: float) -> list[Ponto2]:
    """Pontos do canto curvo em MDF flexível: 8 gomos entre os raios interno e externo."""
    pontos: list[Ponto2] = []
    for k in range(8):
        for a in (radians(a0 + 90 * k / 8), radians(a0 + 90 * (k + 1) / 8)):
            pontos += [(cx + r * cos(a), cy + r * sin(a)), (cx + ri * cos(a), cy + ri * sin(a))]
    return pontos


def contorno_puxador(
    m: ModeloPuxador, sc: float, r0: float, comp: float, ins: float, contorno: str | None = None
) -> list[Ponto2]:
    """Contorno 2D do puxador em (ao longo da borda, a partir da borda), com recuo interno."""
    forma = contorno or m.contorno
    alt, larg, rc = m.altura - 2 * ins, comp - 2 * ins, r0 + m.altura / 2
    if forma == "redondo":
        return [
            (sc + alt / 2 * cos(k * pi / 12), rc + alt / 2 * sin(k * pi / 12)) for k in range(24)
        ]
    if forma == "meia-lua":
        h = max(0.5, m.altura - ins)
        return [(sc + larg / 2 * cos(pi * k / 16), r0 + h * sin(pi * k / 16)) for k in range(17)]
    rr = alt / 2 - 0.01 if forma == "oblongo" else min(4, alt / 3)
    return ret_arred(sc - larg / 2, sc + larg / 2, rc - alt / 2, rc + alt / 2, rr, 3)


def _circulo(sc: float, rc: float, raio: float) -> list[Ponto2]:
    """Círculo de 24 pontos (pino do puxador)."""
    return [(sc + raio * cos(k * pi / 12), rc + raio * sin(k * pi / 12)) for k in range(24)]


def pecas_puxador(
    m: ModeloPuxador, w: float, h: float, borda: str, sc: float, centro: bool
) -> list[tuple[str, list[Ponto3]]]:
    """Peças do puxador na face (u largura, v altura, t para fora); borda é o lado que abre."""
    lateral = borda in ("dir", "esq")
    comp, para_dentro = (h, w) if lateral else (w, h)

    def uv(s: float, r: float) -> Ponto2:
        """Leva (ao longo da borda, a partir da borda) para a face da porta."""
        return {"dir": (w - r, s), "esq": (r, s), "cima": (s, h - r)}.get(borda, (s, r))

    def ext(pol: list[Ponto2], t0: float, t1: float) -> list[Ponto3]:
        """Contorno na face levado de t0 a t1 para fora."""
        return [(*uv(*q), t) for t in (t0, t1) for q in pol]

    larg = comp if m.inteiro else m.altura if m.contorno == "redondo" else m.comprimento
    s0 = comp / 2 if m.inteiro else sc
    r0 = para_dentro / 2 - m.altura / 2 if centro else m.recuo
    pj = m.projecao
    if m.forma == "sobreposto" and m.entre_furos > 0:
        rc = r0 + m.altura / 2
        pinos = [ext(_circulo(s0 + d * m.entre_furos / 2, rc, 5), 0, pj - 10) for d in (-1, 1)]
        barra = ext(contorno_puxador(m, s0, r0, m.comprimento, 0, "oblongo"), pj - 10, pj)
        return [("puxador", pinos[0] + pinos[1] + barra)]
    if m.forma == "sobreposto":
        pes = ext(contorno_puxador(m, s0, r0, larg, -2), 0, 4)
        return [("puxador", pes + ext(contorno_puxador(m, s0, r0, larg, 0), 4, pj))]
    if m.forma == "perfil":
        l0, l1 = s0 - larg / 2, s0 + larg / 2
        aba = ext([(l0, r0), (l1, r0), (l1, r0 + m.altura), (l0, r0 + m.altura)], 0, 3)
        topo = [
            (l0, r0 + m.altura - 5),
            (l1, r0 + m.altura - 5),
            (l1, r0 + m.altura),
            (l0, r0 + m.altura),
        ]
        return [("puxador", aba + ext(topo, 3, pj))]
    if m.forma == "embutido":
        return [
            ("puxador", ext(contorno_puxador(m, s0, r0, larg, 0), 0, 1.5)),
            ("recorte", ext(contorno_puxador(m, s0, r0, larg, 5), 1.5, 1.8)),
        ]
    if m.forma == "recorte":
        pontos = ext(contorno_puxador(m, s0, r0, larg, 0), 0, 0.6)
        if m.inteiro and m.contorno == "retangulo" and r0 > 0:
            l0, l1, pa = s0 - larg / 2, s0 + larg / 2, min(m.altura * 0.45, m.profundidade)
            pontos += ext([(l0, r0), (l1, r0), (l1, r0 + pa), (l0, r0 + pa)], 0.6, 0.9)
        return [("recorte", pontos)]
    return []


def altura_puxador(y: float, alt: float, py0: float, h_porta: float, comp: float) -> float:
    """Centro do puxador na porta: aéreo embaixo, balcão em cima, torre a 1 m do chão."""
    m = comp / 2 + 60
    if y >= 1200:
        v = m
    elif y + alt <= 1100:
        v = h_porta - m
    else:
        v = 1000 - y - py0
    return min(h_porta - m, max(m, v))
