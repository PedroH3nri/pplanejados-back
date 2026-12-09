"""Geometria da planta do cômodo: paredes, ângulos, teto, trechos livres e piso.

As mesmas contas estão em src/modules/montador/nucleo/planta.js no front, testadas pelos casos de
tests/modules/montador/casos/planta.json.
"""

from dataclasses import dataclass
from math import atan2, cos, degrees, floor, hypot, radians, sin

from app.modules.montador.dtos.planta import Planta

BALCAO_ATE = 950
AEREO_DESDE = 1500
GIRO_PERPENDICULAR = -0.99

Ponto2 = tuple[float, float]


@dataclass(frozen=True)
class Parede:
    """Parede i: do canto a ao canto b, direção u, normal n para fora e comprimento."""

    i: int
    a: Ponto2
    b: Ponto2
    u: Ponto2
    n: Ponto2
    comprimento: float

    def ponto(self, x: float, dentro: float = 0) -> Ponto2:
        """Ponto a x mm do canto esquerdo, recuado 'dentro' mm para dentro do cômodo."""
        return (
            self.a[0] + self.u[0] * x - self.n[0] * dentro,
            self.a[1] + self.u[1] * x - self.n[1] * dentro,
        )


def r1(v: float) -> float:
    """Arredonda a 0,1 mm, meio para cima (igual ao Math.round do front)."""
    return floor(v * 10 + 0.5) / 10 + 0.0


def paredes(cantos: list[list[float]]) -> list[Parede]:
    """Paredes do polígono, do canto i ao seguinte."""
    out = []
    n = len(cantos)
    for i in range(n):
        a, b = cantos[i], cantos[(i + 1) % n]
        dx, dz = b[0] - a[0], b[1] - a[1]
        c = hypot(dx, dz) or 1
        u = (dx / c, dz / c)
        out.append(Parede(i, (a[0], a[1]), (b[0], b[1]), u, (u[1], -u[0]), hypot(dx, dz)))
    return out


def area(cantos: list[list[float]]) -> float:
    """Área do piso em mm² (positiva no sentido horário visto de cima)."""
    n = len(cantos)
    return (
        sum(
            cantos[i][0] * cantos[(i + 1) % n][1] - cantos[(i + 1) % n][0] * cantos[i][1]
            for i in range(n)
        )
        / 2
    )


def angulo_interno(cantos: list[list[float]], i: int) -> float:
    """Ângulo no canto i, medido por dentro do cômodo (90 = esquadro)."""
    ps = paredes(cantos)
    p, u = ps[i - 1].u, ps[i].u
    giro = degrees(atan2(p[0] * u[1] - p[1] * u[0], p[0] * u[0] + p[1] * u[1]))
    return 180 - giro


def mudar_comprimento(cantos: list[list[float]], i: int, novo: float) -> list[list[float]]:
    """Muda o comprimento da parede i; a próxima parede paralela no sentido oposto absorve."""
    ps, n = paredes(cantos), len(cantos)
    u, d = ps[i].u, novo - ps[i].comprimento
    fim = next(
        (
            (i + k) % n
            for k in range(1, n)
            if ps[(i + k) % n].u[0] * u[0] + ps[(i + k) % n].u[1] * u[1] < GIRO_PERPENDICULAR
        ),
        None,
    )
    out = [list(c) for c in cantos]
    j = (i + 1) % n
    while not (j == 0 and fim is None):
        out[j] = [out[j][0] + u[0] * d, out[j][1] + u[1] * d]
        if j == fim:
            break
        j = (j + 1) % n
    return [[r1(x), r1(z)] for x, z in out]


def angulo_editavel(n: int, i: int) -> bool:
    """Só os cantos entre duas paredes que não fecham o cômodo têm ângulo digitado."""
    return 1 <= i <= n - 2


def mudar_angulo(cantos: list[list[float]], i: int, graus: float) -> list[list[float]]:
    """Muda o ângulo do canto i girando as paredes seguintes; a última parede fecha o cômodo."""
    if not angulo_editavel(len(cantos), i):
        raise ValueError("o ângulo deste canto sai das outras paredes")
    a = radians(angulo_interno(cantos, i) - graus)
    cx, cz = cantos[i]
    out = [list(c) for c in cantos]
    for j in range(i + 1, len(cantos)):
        dx, dz = cantos[j][0] - cx, cantos[j][1] - cz
        out[j] = [cx + dx * cos(a) - dz * sin(a), cz + dx * sin(a) + dz * cos(a)]
    return [[r1(x), r1(z)] for x, z in out]


def altura_canto(planta: Planta, i: int) -> float:
    """Pé-direito no canto i (o padrão quando o canto não tem altura própria)."""
    return planta.alturas.get(i % len(planta.cantos), planta.pe_direito)


def teto(planta: Planta, parede: int, x: float) -> float:
    """Altura do teto na parede, a x mm do canto esquerdo (teto inclinado entre cantos)."""
    p = paredes(planta.cantos)[parede]
    h0, h1 = altura_canto(planta, parede), altura_canto(planta, parede + 1)
    t = max(0.0, min(p.comprimento, x)) / p.comprimento
    return h0 + (h1 - h0) * t


def _livres(comprimento: float, blocos: list[tuple[float, float]]) -> list[list[float]]:
    """Trechos da parede que sobram fora dos blocos."""
    bs = sorted(
        (max(0.0, a), min(comprimento, b)) for a, b in blocos if min(comprimento, b) > max(0, a)
    )
    out, c = [], 0.0
    for a, b in bs:
        if a > c + 1:
            out.append([r1(c), r1(a)])
        c = max(c, b)
    if comprimento > c + 1:
        out.append([r1(c), r1(comprimento)])
    return out


def trechos_livres(planta: Planta, parede: int) -> dict:
    """Trechos livres para balcão e aéreo e a altura livre até o teto, numa parede."""
    p = paredes(planta.cantos)[parede]
    balcao, aereo = [], []
    for o in (o for o in planta.aberturas if o.parede == parede):
        topo = o.peitoril + o.altura if o.tipo == "janela" else o.altura
        if o.tipo != "janela" or o.peitoril < BALCAO_ATE:
            balcao.append((o.x, o.x + o.largura))
        if topo > AEREO_DESDE:
            aereo.append((o.x, o.x + o.largura))
    for pi in (pi for pi in planta.pilares if pi.parede == parede):
        balcao.append((pi.x, pi.x + pi.largura))
        aereo.append((pi.x, pi.x + pi.largura))
    h0, h1 = altura_canto(planta, parede), altura_canto(planta, parede + 1)
    livre = min(
        [h0, h1]
        + [
            min(teto(planta, parede, d.x), teto(planta, parede, d.x + d.largura)) - d.altura
            for d in planta.detalhes
            if d.parede == parede and d.tipo in ("viga", "rebaixo")
        ]
    )
    return {
        "balcao": _livres(p.comprimento, balcao),
        "aereo": _livres(p.comprimento, aereo),
        "altura_livre": r1(livre),
    }


def retangular(largura: float, profundidade: float, pe_direito: float) -> Planta:
    """Planta retangular equivalente ao ambiente antigo (largura, lateral e pé-direito)."""
    return Planta(
        cantos=[[0, 0], [largura, 0], [largura, profundidade], [0, profundidade]],
        pe_direito=pe_direito,
    )


def caixa(planta: Planta) -> tuple[float, float, float]:
    """Largura, profundidade e pé-direito máximo que envolvem a planta (para o ambiente antigo)."""
    xs, zs = [c[0] for c in planta.cantos], [c[1] for c in planta.cantos]
    alturas = [altura_canto(planta, i) for i in range(len(planta.cantos))]
    return r1(max(xs)), r1(max(zs)), r1(max(alturas))


def dentro(planta: Planta, x: float, z: float, folga: float = 0) -> bool:
    """O ponto (x, z) do piso está dentro do cômodo (com folga em mm até as paredes)."""
    cs, n, dentro_ = planta.cantos, len(planta.cantos), False
    for i in range(n):
        (x0, z0), (x1, z1) = cs[i], cs[(i + 1) % n]
        if (z0 > z) != (z1 > z) and x < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
            dentro_ = not dentro_
    if dentro_ or folga <= 0:
        return dentro_
    return min(distancia_parede(p, (x, z)) for p in paredes(cs)) <= folga


def distancia_parede(p: Parede, pt: Ponto2) -> float:
    """Distância do ponto ao segmento da parede."""
    dx, dz = pt[0] - p.a[0], pt[1] - p.a[1]
    t = max(0.0, min(p.comprimento, dx * p.u[0] + dz * p.u[1]))
    return hypot(pt[0] - (p.a[0] + p.u[0] * t), pt[1] - (p.a[1] + p.u[1] * t))
