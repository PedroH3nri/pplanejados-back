"""Eletrodomésticos e objetos da casa desenhados com detalhe (puxador com apoios, visor, botões).

São só volume de referência: ficam fora do plano de corte e do preço. As medidas seguem o
protótipo aprovado; o aparelho real segue o manual do fabricante.
"""

from collections.abc import Callable
from math import floor, hypot, sqrt

from app.modules.montador.dtos.projeto import Aparelho, Pes

Caixa6 = tuple[str, float, float, float, float, float, float]
Desenho = Callable[[str, float, float, float, float, float, float], None]

MEDIDAS_PADRAO: dict[str, dict[str, float]] = {
    "tv": {"L": 1450, "A": 840, "P": 50},
    "sofa": {"L": 2400, "A": 850, "P": 950},
    "parede": {"L": 1500, "A": 1000, "P": 15},
    "tapete": {"L": 2400, "A": 12, "P": 1700},
    "cama": {"L": 1580, "A": 550, "P": 1980},
    "beliche": {"L": 960, "A": 1650, "P": 1960},
    "geladeira": {"L": 700, "A": 1800, "P": 700},
    "fogao": {"L": 760, "A": 900, "P": 600},
    "forno": {"L": 450, "A": 300, "P": 380},
    "micro": {"L": 480, "A": 290, "P": 360},
    "coifa": {"L": 600, "A": 100, "P": 480},
    "lavalouca": {"L": 596, "A": 815, "P": 540},
    "lavadora": {"L": 600, "A": 850, "P": 600},
    "coifailha": {"L": 900, "A": 1100, "P": 600},
    "banqueta": {"L": 420, "A": 650, "P": 420},
    "pendente": {"L": 220, "A": 1000, "P": 220},
    "vinhos": {"L": 564, "A": 414, "P": 480},
    "barra": {"L": 800, "A": 220, "P": 110},
    "cuba": {"L": 500, "A": 320, "P": 470},
    "cubadupla": {"L": 800, "A": 320, "P": 500},
    "churrasqueira": {"L": 900, "A": 1300, "P": 600},
    "frigobar": {"L": 480, "A": 850, "P": 500},
    "adega": {"L": 595, "A": 820, "P": 570},
    "cafeteira": {"L": 250, "A": 380, "P": 400},
    "mesa": {"L": 1600, "A": 750, "P": 900},
    "cadeira": {"L": 450, "A": 900, "P": 500},
    "secadora": {"L": 600, "A": 850, "P": 600},
    "tanque": {"L": 600, "A": 850, "P": 550},
    "varal": {"L": 1200, "A": 400, "P": 500},
    "tabua": {"L": 1200, "A": 900, "P": 380},
    "vaso": {"L": 380, "A": 780, "P": 650},
    "box": {"L": 900, "A": 1900, "P": 900},
    "toalheiro": {"L": 600, "A": 80, "P": 100},
    "espelho": {"L": 600, "A": 600, "P": 25},
    "poltrona": {"L": 800, "A": 850, "P": 800},
    "mesacentro": {"L": 1000, "A": 400, "P": 600},
    "mesalateral": {"L": 450, "A": 550, "P": 450},
    "cadeiraescritorio": {"L": 650, "A": 1100, "P": 650},
    "monitor": {"L": 620, "A": 450, "P": 200},
    "luminaria": {"L": 400, "A": 1600, "P": 400},
    "ar": {"L": 900, "A": 300, "P": 220},
    "cortina": {"L": 2000, "A": 2500, "P": 100},
}
FAIXAS: dict[str, dict[str, tuple[int, int]]] = {  # mín. e máx. de L, A e P (mm)
    "tv": {"L": (700, 2000), "A": (400, 1150), "P": (30, 120)},
    "sofa": {"L": (1400, 4000), "A": (700, 1000), "P": (800, 2200)},
    "cama": {"L": (800, 2000), "A": (350, 700), "P": (1880, 2200)},
    "beliche": {"L": (880, 1100), "A": (1450, 1800), "P": (1880, 2100)},
    "geladeira": {"L": (550, 950), "A": (1500, 2000), "P": (600, 800)},
    "fogao": {"L": (500, 1000), "A": (850, 950), "P": (550, 700)},
    "lavadora": {"L": (550, 700), "A": (800, 1000), "P": (500, 700)},
    "secadora": {"L": (550, 700), "A": (800, 1000), "P": (500, 700)},
    "lavalouca": {"L": (450, 620), "A": (800, 870), "P": (500, 600)},
    "churrasqueira": {"L": (600, 1500), "A": (900, 2400), "P": (450, 800)},
    "frigobar": {"L": (400, 600), "A": (450, 900), "P": (400, 600)},
    "adega": {"L": (300, 700), "A": (450, 1800), "P": (500, 700)},
    "mesa": {"L": (800, 3000), "A": (720, 780), "P": (700, 1200)},
    "cadeira": {"L": (400, 600), "A": (800, 1000), "P": (450, 600)},
    "tanque": {"L": (450, 800), "A": (750, 900), "P": (400, 650)},
    "varal": {"L": (600, 2000), "A": (200, 800), "P": (300, 700)},
    "vaso": {"L": (350, 450), "A": (700, 850), "P": (550, 750)},
    "box": {"L": (700, 1600), "A": (1800, 2200), "P": (700, 1200)},
    "poltrona": {"L": (600, 1000), "A": (700, 1100), "P": (650, 950)},
    "mesacentro": {"L": (600, 1400), "A": (300, 500), "P": (400, 900)},
    "mesalateral": {"L": (350, 600), "A": (450, 650), "P": (350, 600)},
    "cadeiraescritorio": {"L": (550, 750), "A": (950, 1300), "P": (550, 750)},
    "monitor": {"L": (450, 900), "A": (350, 600), "P": (150, 250)},
    "ar": {"L": (700, 1200), "A": (250, 350), "P": (180, 300)},
    "cortina": {"L": (600, 6000), "A": (1500, 3200), "P": (60, 200)},
}
ATRAS_DA_CUBA = 70


def arred(v: float) -> int:
    """Arredonda como o Math.round do JavaScript (meio sobe)."""
    return floor(v + 0.5)


def caixas_pes(el: Pes) -> list[Caixa6]:
    """Quatro pés palito a 40 mm dos cantos."""
    d, r, lg, pf = el.diam, 40, el.largura, el.profundidade
    cantos = [(r, r), (lg - r - d, r), (r, pf - r - d), (lg - r - d, pf - r - d)]
    return [("ap-pe", x, x + d, 0, el.altura, z, z + d) for x, z in cantos]


def caixas_aparelho(el: Aparelho) -> list[Caixa6]:
    """Caixas do aparelho escolhido, com os detalhes que o fazem parecer o que é."""
    out: list[Caixa6] = []

    def b(g: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> None:
        """Acrescenta uma caixa do grupo g."""
        out.append((g, x0, x1, y0, y1, z0, z1))

    _DESENHOS.get(el.ap, _generico)(el, b)
    if el.ap == "sofa" and el.couro:
        out = [("ap-couro", *c[1:]) if c[0] == "ap-tecido" else c for c in out]
    return out


def _barra(b: Desenho, vertical: bool, a0: float, a1: float, c: float, z: float) -> None:
    """Puxador em barra com dois apoios, vertical ou horizontal."""
    w, d = 14, 26
    if vertical:
        b("ap-inox", c - w / 2, c + w / 2, a0, a1, z + d - 12, z + d)
        b("ap-inox", c - 5, c + 5, a0 + 20, a0 + 34, z, z + d)
        b("ap-inox", c - 5, c + 5, a1 - 34, a1 - 20, z, z + d)
    else:
        b("ap-inox", a0, a1, c - w / 2, c + w / 2, z + d - 12, z + d)
        b("ap-inox", a0 + 20, a0 + 34, c - 5, c + 5, z, z + d)
        b("ap-inox", a1 - 34, a1 - 20, c - 5, c + 5, z, z + d)


def _botao(b: Desenho, x: float, y: float, z: float, r: float) -> None:
    """Botão redondo escuro com marcador de inox."""
    b("ap-escuro", x - r, x + r, y - r, y + r, z, z + 14)
    b("ap-inox", x - r * 0.35, x + r * 0.35, y + r * 0.2, y + r * 0.8, z + 14, z + 17)


def _geladeira(el: Aparelho, b: Desenho) -> None:
    """Duplex inox: freezer em cima, dispenser na porta de baixo e grade no rodapé."""
    lg, a, p = el.largura, el.altura, el.profundidade
    yc, zf = arred(a * 0.66), p - 30
    b("ap-corpo", 0, lg, 0, a, 0, zf)
    b("ap-escuro", 8, lg - 8, 0, 70, zf, zf + 4)
    for k in range(1, 4):
        b("ap-pe", 20, lg - 20, k * 16, k * 16 + 4, zf + 4, zf + 6)
    b("ap-borracha", 0, lg, 70, a, zf, zf + 3)
    b("ap-porta", 2, lg - 2, 74, yc - 4, zf + 3, p)
    b("ap-porta", 2, lg - 2, yc + 4, a - 2, zf + 3, p)
    _barra(b, True, arred(a * 0.3), yc - 80, 46, p)
    _barra(b, True, yc + 60, arred(a * 0.93), 46, p)
    dx0, dx1 = arred(lg * 0.56), arred(lg * 0.86)
    b("ap-escuro", dx0, dx1, yc - 470, yc - 120, p, p + 2)
    b("ap-vidro", dx0 + 20, dx1 - 20, yc - 330, yc - 140, p + 2, p + 4)
    b("ap-inox", dx0 + 40, dx1 - 40, yc - 300, yc - 220, p + 2, p + 10)
    b("ap-visor", dx0 + 25, dx1 - 25, yc - 440, yc - 400, p + 2, p + 4)
    b("ap-inox", lg - 90, lg - 40, a - 60, a - 50, p, p + 2)


def _fogao(el: Aparelho, b: Desenho) -> None:
    """Fogão de piso: forno com vidro, painel de botões, mesa com trempes e pés."""
    lg, a, p = el.largura, el.altura, el.profundidade
    zf = p - 10
    for x0, x1 in ((20, 60), (lg - 60, lg - 20)):
        b("ap-pe", x0, x1, 0, 40, 30, 70)
    for x0, x1 in ((20, 60), (lg - 60, lg - 20)):
        b("ap-pe", x0, x1, 0, 40, zf - 70, zf - 30)
    b("ap-corpo", 0, lg, 40, a - 30, 0, zf)
    b("ap-escuro", 20, lg - 20, 50, 100, zf, zf + 4)
    b("ap-inox", 30, lg - 30, 110, a - 190, zf, zf + 3)
    b("ap-vidro", 70, lg - 70, 150, a - 260, zf + 3, p)
    _barra(b, False, 70, lg - 70, a - 215, zf + 3)
    b("ap-escuro", 0, lg, a - 140, a - 30, zf, p)
    for k in range(5):
        _botao(b, 70 + k * ((lg - 140) / 4), a - 85, p, 18)
    b("cooktop", 0, lg, a - 30, a - 18, 0, p)
    for fx, fz in ((0.27, 0.32), (0.73, 0.32), (0.27, 0.72), (0.73, 0.72)):
        b("queimador", lg * fx - 55, lg * fx + 55, a - 18, a - 4, p * fz - 55, p * fz + 55)
    for fz in (0.12, 0.5, 0.88):
        b("ap-escuro", 20, lg - 20, a - 4, a + 8, p * fz - 6, p * fz + 6)
    for fx in (0.08, 0.5, 0.92):
        b("ap-escuro", lg * fx - 6, lg * fx + 6, a - 4, a + 8, 20, p - 20)
    b("ap-inox", 0, lg, a - 18, a + 90, 0, 18)


def _forno(el: Aparelho, b: Desenho) -> None:
    """Forno de embutir: painel com visor e dois botões, porta de vidro preto com puxador."""
    lg, a, p = el.largura, el.altura, el.profundidade
    zf, ph = p - 6, min(90, arred(a * 0.18))
    b("ap-inox", 0, lg, 0, a, 0, zf)
    b("ap-escuro", 10, lg - 10, a - ph, a - 8, zf, p)
    b("ap-visor", lg / 2 - 50, lg / 2 + 50, a - ph / 2 - 12, a - ph / 2 + 12, p, p + 2)
    _botao(b, lg * 0.15, a - ph / 2 - 4, p, min(22, ph / 3))
    _botao(b, lg * 0.85, a - ph / 2 - 4, p, min(22, ph / 3))
    b("ap-vidro", 10, lg - 10, 10, a - ph - 6, zf, p)
    b("ap-escuro", 50, lg - 50, 60, a - ph - 70, p, p + 1)
    _barra(b, False, 40, lg - 40, a - ph - 32, p)


def _micro(el: Aparelho, b: Desenho) -> None:
    """Micro-ondas: porta de vidro com janela, teclado e visor ao lado."""
    lg, a, p = el.largura, el.altura, el.profundidade
    zf, xk = p - 6, arred(lg * 0.72)
    b("ap-escuro", 0, lg, 0, a, 0, zf)
    b("ap-vidro", 10, xk - 6, 10, a - 10, zf, p)
    b("ap-inox", 40, xk - 60, 40, a - 40, p, p + 1)
    b("ap-vidro", 46, xk - 66, 46, a - 46, p + 1, p + 2)
    b("ap-inox", xk - 40, xk - 22, 40, a - 40, p, p + 14)
    b("ap-borracha", xk, lg - 10, 10, a - 10, zf, p)
    b("ap-visor", xk + 14, lg - 24, a - 60, a - 30, p, p + 2)
    tecla = (lg - 10 - xk - 32) / 3
    for r in range(4):
        for c in range(3):
            bx, by = xk + 16 + c * tecla, a - 95 - r * 34
            b("ap-inox", bx, bx + tecla - 8, by - 22, by, p, p + 3)


def _filtro_coifa(b: Desenho, lg: float, p: float, y_luz: float) -> None:
    """Filtro de alumínio com frisos e as duas luzes por baixo da coifa."""
    b("ap-escuro", 20, lg - 20, -2, 0, 20, p - 20)
    for k in range(1, 6):
        x = 20 + k * ((lg - 40) / 6)
        b("ap-inox", x - 3, x + 3, -4, -2, 24, p - 24)
    b("ap-luz", 40, 100, y_luz, -2, p - 90, p - 40)
    b("ap-luz", lg - 100, lg - 40, y_luz, -2, p - 90, p - 40)


def _teclas_coifa(b: Desenho, lg: float, p: float, y0: float, y1: float, m: float) -> None:
    """Painel de botões no meio da frente da coifa."""
    b("ap-escuro", lg / 2 - 80, lg / 2 + 80, y0, y1, p, p + 3)
    for k in range(4):
        b("ap-inox", lg / 2 - 70 + k * 38, lg / 2 - 46 + k * 38, y0 + m, y1 - m, p + 3, p + 6)


def _coifa(el: Aparelho, b: Desenho) -> None:
    """Coifa de parede; com chaminé, sobe em degraus e duto de 300 mm até o teto."""
    lg, a, p = el.largura, el.altura, el.profundidade
    if not el.chamine:
        b("ap-inox", 0, lg, 0, a, 0, p)
        _filtro_coifa(b, lg, p, -6)
        _teclas_coifa(b, lg, p, 20, a - 20, 15)
        return
    hb, hm, cw = 110, 150, 300
    b("ap-inox", 0, lg, 0, hb, 0, p)
    b("ap-inox", lg * 0.12, lg * 0.88, hb, hb + hm / 2, 0, p * 0.8)
    b("ap-inox", lg * 0.25, lg * 0.75, hb + hm / 2, hb + hm, 0, p * 0.6)
    b("ap-inox", lg / 2 - cw / 2, lg / 2 + cw / 2, hb + hm, a, 0, 260)
    _filtro_coifa(b, lg, p, -6)
    _teclas_coifa(b, lg, p, 25, hb - 25, 15)


def grade_da_colmeia(
    lg: float, a: float, cols: int, rows: int, cw: float, rh: float, dv: float
) -> list[tuple[float, float, float, float]]:
    """Prateleiras entre as linhas e divisórias entre as colunas da colmeia de vinhos."""
    linhas = [(0, lg, i * (rh + dv) - dv, i * (rh + dv)) for i in range(1, rows)]
    return linhas + [(j * (cw + dv) - dv, j * (cw + dv), 0, a) for j in range(1, cols)]


RAIO_GARRAFA = 37


def _garrafas_na_colmeia(
    el: Aparelho, dv: float
) -> tuple[float, list[tuple[float, float, float, float]], list[tuple[float, float]]]:
    """Raio da garrafa, divisórias e centro de cada garrafa na colmeia."""
    lg, a, cols, rows = el.largura, el.altura, el.colunas, el.linhas
    cw, rh = (lg - dv * (cols - 1)) / cols, (a - dv * (rows - 1)) / rows
    r, vazias = min(RAIO_GARRAFA, cw / 2 - 4, rh / 2 - 4), set(el.vazias)
    centros = [
        (j * (cw + dv) + cw / 2, i * (rh + dv) + r)
        for i in range(rows)
        for j in range(cols)
        if i * cols + j not in vazias
    ]
    return r, grade_da_colmeia(lg, a, cols, rows, cw, rh, dv) if el.colmeia else [], centros


def _garrafas_no_xis(
    lg: float, a: float, r: float, e: float, maximo: int
) -> list[list[tuple[float, float]]]:
    """Garrafas apoiadas em cada vão do X (baixo, direita, cima, esquerda), até o máximo por vão."""
    diagonal = hypot(lg, a)
    c, s, d, m, passo = lg / diagonal, a / diagonal, r + e / 2, a / lg, 2 * r

    def folga(y: float) -> float:
        """Distância da parede até a garrafa que encosta na chapa, na altura y."""
        return (y + d / c) / m

    # no chão do vão, lado a lado, e a segunda fileira no encontro da primeira
    n, y2 = max(0, min(maximo, 1 + floor((lg - 2 * folga(r)) / passo))), r + r * sqrt(3)
    baixo = [(lg / 2 + (i - (n - 1) / 2) * passo, r) for i in range(n)]
    if 1 < n < maximo and folga(y2) <= lg / 2:
        baixo.append((lg / 2, y2))
    # no V de cima, a primeira no fundo e as outras subindo pelas duas chapas
    y0 = a / 2 + d / c
    cima = [(lg / 2 + k * passo * c, y0 + abs(k) * passo * s) for k in (0, -1, 1)]
    cima = [q for q in cima if q[1] <= a - r][:maximo]
    # nos lados, da parede para o meio, deitadas na chapa que sobe
    lado = [(r + k * passo * c, m * r + d / c + k * passo * s) for k in range(maximo)]
    lado = [(x, y) for x, y in lado if (a - m * x - y) * c >= d - 0.01]
    return [baixo, [(lg - x, y) for x, y in lado], cima, lado]


def _vinhos(el: Aparelho, b: Desenho) -> None:
    """Garrafas deitadas na colmeia ou no X, gargalo para a frente; casas vazias sem garrafa."""
    p, dv = el.profundidade, 18 if el.divisoria is None else el.divisoria
    if el.xis:
        vaos = _garrafas_no_xis(el.largura, el.altura, RAIO_GARRAFA, dv, el.colunas)
        r, grade = RAIO_GARRAFA, []
        centros = [q for i, vao in enumerate(vaos) if i not in el.vazias for q in vao]
    else:
        r, grade, centros = _garrafas_na_colmeia(el, dv)
    for x0, x1, y0, y1 in grade:
        b("ap-madeira", x0, x1, y0, y1, 0, p)
    for cx, cy in centros:
        for g, f, z0, z1 in (
            ("ap-garrafa", 1, 10, p - 120),
            ("ap-garrafa", 0.65, p - 120, p - 85),
            ("ap-garrafa", 0.38, p - 85, p - 30),
            ("ap-lacre", 0.42, p - 30, p),
        ):
            b(g, cx - r * f, cx + r * f, cy - r * f, cy + r * f, z0, z1)


def _barra_utensilios(el: Aparelho, b: Desenho) -> None:
    """Barra de utensílios na parede: tubo inox, ganchos, porta-rolo e cestinho."""
    lg, a, p = el.largura, el.altura, el.profundidade
    yb = a - 20
    b("ap-inox", 0, 20, yb - 20, yb + 20, 0, p)
    b("ap-inox", lg - 20, lg, yb - 20, yb + 20, 0, p)
    b("ap-inox", 0, lg, yb - 8, yb + 8, p - 30, p - 14)
    for f in (0.3, 0.38, 0.46):
        b("ap-inox", lg * f - 3, lg * f + 3, yb - 70, yb, p - 26, p - 18)
    b("ap-inox", 60, 66, yb - 150, yb, p - 26, p - 18)
    b("ap-inox", 230, 236, yb - 150, yb, p - 26, p - 18)
    b("ap-papel", 70, 226, yb - 160, yb - 60, p - 100, p - 10)
    b("ap-inox", lg - 260, lg - 60, 0, 6, p - 110, p - 10)
    b("ap-inox", lg - 260, lg - 254, 0, 90, p - 110, p - 10)
    b("ap-inox", lg - 66, lg - 60, 0, 90, p - 110, p - 10)
    b("ap-inox", lg - 260, lg - 60, 0, 90, p - 16, p - 10)
    b("ap-inox", lg - 166, lg - 160, 90, yb, p - 26, p - 18)


def _lavalouca(el: Aparelho, b: Desenho) -> None:
    """Lava-louças: porta inox com puxador, painel de controle no alto e rodapé escuro."""
    lg, a, p = el.largura, el.altura, el.profundidade
    zf = p - 25
    b("ap-corpo", 0, lg, 0, a, 0, zf)
    b("ap-escuro", 10, lg - 10, 0, 90, zf, p - 20)
    b("ap-porta", 2, lg - 2, 94, a - 84, zf, p)
    b("ap-escuro", 2, lg - 2, a - 80, a - 4, zf, p)
    b("ap-visor", lg - 170, lg - 70, a - 56, a - 30, p, p + 2)
    for k in range(4):
        _botao(b, 50 + k * 50, a - 42, p, 12)
    _barra(b, False, 60, lg - 60, a - 120, p)
    b("ap-inox", lg / 2 - 40, lg / 2 + 40, 140, 150, p, p + 1)


def _lavadora(el: Aparelho, b: Desenho) -> None:
    """Máquina de lavar de abrir na frente: corpo, painel com botões, aro e visor redondo."""
    lg, a, p = el.largura, el.altura, el.profundidade
    cx, cy, zf = lg / 2, (a - 120) / 2 + 40, p - 20
    b("ap-corpo", 0, lg, 0, a, 0, zf)
    b("ap-escuro", 0, lg, a - 120, a, zf, p)
    b("ap-inox", 20, 180, a - 100, a - 30, p, p + 4)
    for k in range(3):
        _botao(b, lg - 160 + k * 50, a - 60, p, 12)
    for meio, peca, fundo in ((210, "ap-inox", 6), (180, "ap-escuro", 8), (150, "ap-visor", 10)):
        b(peca, cx - meio, cx + meio, cy - meio, cy + meio, zf, p + fundo)
    b("ap-escuro", 40, lg - 40, 10, 40, zf, p)


def _coifa_ilha(el: Aparelho, b: Desenho) -> None:
    """Coifa de ilha: corpo inox, filtro, luzes, botões e duto até a laje."""
    lg, a, p = el.largura, el.altura, el.profundidade
    ch, cx, cz = 280, lg / 2, p / 2
    b("ap-escuro", 20, lg - 20, 0, 8, 20, p - 20)
    for k in range(1, 6):
        x = 20 + k * ((lg - 40) / 6)
        b("ap-inox", x - 3, x + 3, -2, 0, 24, p - 24)
    b("ap-luz", 50, 110, -4, 0, p / 2 - 30, p / 2 + 30)
    b("ap-luz", lg - 110, lg - 50, -4, 0, p / 2 - 30, p / 2 + 30)
    b("ap-inox", 0, lg, 8, 70, 0, p)
    b("ap-inox", 120, lg - 120, 70, 190, 80, p - 80)
    b("ap-inox", cx - ch / 2, cx + ch / 2, 190, a, cz - ch / 2, cz + ch / 2)
    b("ap-escuro", 30, 190, 20, 52, p, p + 4)
    for k in range(4):
        b("ap-inox", 40 + k * 38, 64 + k * 38, 28, 44, p + 4, p + 7)


def _banqueta(el: Aparelho, b: Desenho) -> None:
    """Banqueta com assento estofado, encosto, quatro pés e travessas."""
    lg, a, p = el.largura, el.altura, el.profundidade
    d, r = 28, 40
    b("ap-madeira", 0, lg, a - 45, a - 15, 0, p)
    b("ap-tecido", 12, lg - 12, a - 15, a, 12, p - 12)
    b("ap-madeira", 30, lg - 30, a + 40, a + 150, p - 24, p)
    b("ap-pe", 50, 70, a, a + 40, p - 22, p - 6)
    b("ap-pe", lg - 70, lg - 50, a, a + 40, p - 22, p - 6)
    for x, z in ((r, r), (lg - r - d, r), (r, p - r - d), (lg - r - d, p - r - d)):
        b("ap-pe", x, x + d, 0, a - 45, z, z + d)
    b("ap-pe", r, lg - r, 280, 296, r + 6, r + 22)
    b("ap-pe", r, lg - r, 280, 296, p - r - 22, p - r - 6)


def _tv(el: Aparelho, b: Desenho) -> None:
    """TV de parede: moldura fina, tela de vidro escuro e suporte atrás."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-escuro", 0, lg, 0, a, 12, p)
    b("ap-vidro", 10, lg - 10, 14, a - 10, p, p + 1)
    b("ap-pe", lg / 2 - 150, lg / 2 + 150, a / 2 - 100, a / 2 + 100, 0, 12)
    b("ap-luz", lg / 2 - 6, lg / 2 + 6, 4, 9, p, p + 1)


def _sofa(el: Aparelho, b: Desenho) -> None:
    """Sofá reto ou em L (chaise à esquerda ou à direita), com pés, assentos, encostos e braços."""
    lg, a, p = el.largura, el.altura, el.profundidade
    ab, pe, sa, enc = 160, 120, 220, 200
    ch = el.chaise != "nenhuma"
    pm = min(p, el.prof_assento or 950) if ch else p
    cw = min(lg - 2 * ab - 400, el.chaise_largura or 950) if ch else 0
    z0 = p - pm
    pes = [(30, z0 + 30), (lg - 60, z0 + 30), (30, p - 60), (lg - 60, p - 60)]
    if ch:
        pes += [(30, 30), (cw - 60, 30)]
    feitas: list[Caixa6] = []

    def c(g: str, x0: float, x1: float, y0: float, y1: float, z_0: float, z_1: float) -> None:
        """Guarda a caixa para espelhar quando a chaise fica à direita."""
        feitas.append((g, x0, x1, y0, y1, z_0, z_1))

    for x, z in pes:
        c("ap-pe", x, x + 30, 0, pe, z, z + 30)
    c("ap-tecido", 0, lg, pe, pe + 180, z0, p)
    if ch:
        c("ap-tecido", 0, cw, pe, pe + 180, 0, z0)
    c("ap-tecido", 0, ab, pe + 180, a - 120, 0 if ch else z0, p)
    c("ap-tecido", lg - ab, lg, pe + 180, a - 120, z0, p)
    xs = cw if ch else ab
    n = max(1 if ch else 2, arred((lg - ab - xs) / 700))
    w = (lg - ab - xs) / n
    if ch:
        c("ap-tecido", ab + 4, cw - 4, pe + 180, pe + 180 + sa / 2, 4, p - enc)
    for i in range(n):
        x = xs + i * w
        c("ap-tecido", x + 4, x + w - 4, pe + 180, pe + 180 + sa / 2, z0, p - enc)
    xb = [ab] + ([cw] if ch else []) + [xs + (i + 1) * w for i in range(n)]
    for i in range(n + (1 if ch else 0)):
        c("ap-tecido", xb[i] + 6, xb[i + 1] - 6, pe + 180, a, p - enc, p - 20)
    c("ap-tecido", ab, lg - ab, pe + 180, a - 60, p - 20, p)
    for g, x0, x1, y0, y1, z_0, z_1 in feitas:
        if el.chaise == "direita":
            x0, x1 = lg - x1, lg - x0
        b(g, x0, x1, y0, y1, z_0, z_1)


def _parede(el: Aparelho, b: Desenho) -> None:
    """Revestimento de parede em tijolinho ou cimento queimado."""
    g = "rev-cimento" if el.rev == "cimento" else "rev-tijolo"
    b(g, 0, el.largura, 0, el.altura, 0, el.profundidade)


def _cama(el: Aparelho, b: Desenho) -> None:
    """Cama box: base, colchão, travesseiros na cabeceira (z = 0) e manta nos pés."""
    lg, a, p = el.largura, el.altura, el.profundidade
    base = a * 0.55
    b("ap-tecido", 20, lg - 20, 0, base, 20, p)
    b("ap-papel", 0, lg, base, a, 0, p)
    n = 2 if lg >= 1200 else 1
    w = (lg - 60 - 40 * (n - 1)) / n
    for i in range(n):
        x = 30 + i * (w + 40)
        b("ap-papel", x, x + w, a, a + 110, 40, 440)
    b("ap-tapete2", 0, lg, a - 200, a + 15, p * 0.45, p)


def _beliche(el: Aparelho, b: Desenho) -> None:
    """Beliche comprado pronto: 4 colunas, duas camas, grade em cima e escada nos pés."""
    lg, a, p = el.largura, el.altura, el.profundidade
    c, y1, y2, colchao = 60, 250, a - 480, 150
    for x, z in ((0, 0), (lg - c, 0), (0, p - c), (lg - c, p - c)):
        b("ap-madeira", x, x + c, 0, a, z, z + c)
    for y in (y1, y2):
        b("ap-madeira", 0, lg, y - 60, y, c, p - c)
        b("ap-papel", 30, lg - 30, y, y + colchao, c + 10, p - c - 10)
        b("ap-papel", 60, lg - 60, y + colchao, y + colchao + 100, c + 30, c + 430)
    for x in (0, lg - 40):
        b("ap-madeira", x, x + 40, a - 60, a, c, p - c)
    b("ap-madeira", c, lg - c, a - 60, a, 0, c)
    y = y1 + 200
    while y < y2 + colchao:
        b("ap-madeira", c, lg - c, y, y + 40, p - c, p)
        y += 300


def _tapete(el: Aparelho, b: Desenho) -> None:
    """Tapete com a faixa interna em outro tom."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-tapete", 0, lg, 0, a, 0, p)
    b("ap-tapete2", 60, lg - 60, a, a + 1, 60, p - 60)


def _pendente(el: Aparelho, b: Desenho) -> None:
    """Pendente: cúpula simples ou domo industrial em degraus com lâmpada aparente."""
    lg, a, p = el.largura, el.altura, el.profundidade
    c, r = lg / 2, min(lg, p) / 2
    if el.domo:
        zc, h = p / 2, 230
        b("ap-pe", c - 3, c + 3, h, a, zc - 3, zc + 3)
        for f, y0, y1 in ((0.18, h - 40, h), (0.45, h - 90, h - 40), (0.75, h - 150, h - 90)):
            b("ap-escuro", c - r * f, c + r * f, y0, y1, zc - r * f, zc + r * f)
        b("ap-escuro", c - r, c + r, h - 175, h - 150, zc - r, zc + r)
        b("ap-luz", c - 28, c + 28, h - 215, h - 150, zc - 28, zc + 28)
        return
    h = 200
    b("ap-pe", c - 3, c + 3, h, a, p / 2 - 3, p / 2 + 3)
    b("ap-escuro", c - r * 0.35, c + r * 0.35, h - 40, h, p / 2 - r * 0.35, p / 2 + r * 0.35)
    b("ap-escuro", c - r, c + r, 8, h - 40, p / 2 - r, p / 2 + r)
    b("ap-luz", c - r + 15, c + r - 15, 0, 8, p / 2 - r + 15, p / 2 + r - 15)


def _cuba(el: Aparelho, b: Desenho) -> None:
    """Cuba de inox: borda sobre o tampo, bacia(s) por baixo, válvula e torneira atrás."""
    lg, a, p = el.largura, el.altura, el.profundidade
    z0, aba, w, fundo = ATRAS_DA_CUBA, 15, 1.2, -200
    b("ap-inox", 0, lg, 0, 2, z0, z0 + aba)
    b("ap-inox", 0, lg, 0, 2, p - aba, p)
    b("ap-inox", 0, aba, 0, 2, z0 + aba, p - aba)
    b("ap-inox", lg - aba, lg, 0, 2, z0 + aba, p - aba)
    dupla = el.ap == "cubadupla"
    bacias = (
        [(aba + 2, lg / 2 - 12), (lg / 2 + 12, lg - aba - 2)]
        if dupla
        else [(aba + 2, lg - aba - 2)]
    )
    if dupla:
        b("ap-inox", lg / 2 - 12, lg / 2 + 12, -2, 2, z0 + aba, p - aba)
    for x0, x1 in bacias:
        zz0, zz1 = z0 + aba + 2, p - aba - 2
        b("cuba", x0, x1, fundo, fundo + w, zz0, zz1)
        b("cuba", x0, x0 + w, fundo, 0, zz0, zz1)
        b("cuba", x1 - w, x1, fundo, 0, zz0, zz1)
        b("cuba", x0, x1, fundo, 0, zz0, zz0 + w)
        b("cuba", x0, x1, fundo, 0, zz1 - w, zz1)
        cx, cz = (x0 + x1) / 2, (zz0 + zz1) / 2
        b("ap-escuro", cx - 22, cx + 22, fundo + w, fundo + w + 3, cz - 22, cz + 22)
        b("ap-inox", cx - 12, cx + 12, fundo + w + 3, fundo + w + 4, cz - 12, cz + 12)
    tx, bico = (lg * 0.3 if dupla else lg / 2), z0 + (p - z0) * 0.42
    b("ap-inox", tx - 28, tx + 28, 0, 30, 12, 64)
    b("ap-inox", tx - 14, tx + 14, 30, a - 22, 24, 52)
    b("ap-inox", tx - 12, tx + 12, a - 22, a, 24, bico)
    b("ap-inox", tx - 10, tx + 10, a - 70, a - 22, bico - 22, bico)
    b("ap-escuro", tx - 7, tx + 7, a - 72, a - 70, bico - 18, bico - 4)
    b("ap-inox", tx + 14, tx + 22, a - 120, a - 110, 30, 46)
    b("ap-inox", tx + 22, tx + 80, a - 118, a - 112, 34, 42)


def _generico(el: Aparelho, b: Desenho) -> None:
    """Volume inox com rodapé escuro."""
    b("ap-inox", 0, el.largura, 0, el.altura, 0, el.profundidade)
    b("ap-escuro", 0, el.largura, 0, 12, el.profundidade - 70, el.profundidade)


def _volume(el: Aparelho, b: Desenho) -> None:
    """Volume solto (estofado ou bloco): a caixa cheia que o envolve."""
    b("ap-volume", 0, el.largura, 0, el.altura, 0, el.profundidade)


def _estofado(el: Aparelho, b: Desenho) -> None:
    """Estofado solto (sofá curvo, pufe): a caixa cheia no tecido."""
    b("ap-tecido", 0, el.largura, 0, el.altura, 0, el.profundidade)


def _churrasqueira(el: Aparelho, b: Desenho) -> None:
    """Churrasqueira pré-moldada: boca em tijolo refratário, grelha, braseiro e coifa em cima."""
    lg, a, p = el.largura, el.altura, el.profundidade
    boca, y0 = min(600, a * 0.45), a * 0.25
    b("rev-tijolo", 0, lg, 0, y0, 0, p)
    b("rev-tijolo", 0, 80, y0, y0 + boca, 0, p)
    b("rev-tijolo", lg - 80, lg, y0, y0 + boca, 0, p)
    b("ap-escuro", 80, lg - 80, y0, y0 + boca, 0, 40)
    b("ap-escuro", 80, lg - 80, y0, y0 + 60, 40, p - 40)
    b("ap-luz", 120, lg - 120, y0 + 60, y0 + 75, 80, p - 80)
    x = 110
    while x < lg - 110:
        b("ap-inox", x, x + 6, y0 + 300, y0 + 306, 60, p - 30)
        x += 60
    b("ap-inox", 100, lg - 100, y0 + 300, y0 + 310, p - 40, p - 30)
    b("ap-escuro", 0, lg, y0 + boca, y0 + boca + 60, 0, p)
    b("ap-escuro", lg * 0.2, lg * 0.8, y0 + boca + 60, a, p * 0.25, p * 0.75)


def _frigobar(el: Aparelho, b: Desenho) -> None:
    """Frigobar: porta lisa com puxador no alto e grade embaixo."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-corpo", 0, lg, 0, a, 0, p - 30)
    b("ap-porta", 4, lg - 4, 60, a - 4, p - 30, p)
    b("ap-inox", lg - 60, lg - 30, a - 250, a - 40, p, p + 22)
    b("ap-escuro", 20, lg - 20, 15, 50, p - 30, p)


def _adega(el: Aparelho, b: Desenho) -> None:
    """Adega climatizada: porta de vidro escuro com moldura, garrafas deitadas e luz."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-escuro", 0, lg, 0, a, 0, p - 25)
    b("ap-inox", 0, lg, 50, a, p - 25, p - 20)
    b("ap-vidro", 30, lg - 30, 80, a - 30, p - 20, p - 15)
    for i in range(max(2, floor((a - 140) / 110))):
        y = 110 + i * 110
        b("ap-madeira", 40, lg - 40, y, y + 12, 40, p - 40)
        x = 60
        while x + 75 <= lg - 50:
            b("ap-garrafa", x, x + 75, y + 12, y + 87, 60, p - 60)
            x += 85
    b("ap-luz", 40, lg - 40, a - 30, a - 25, 60, p - 60)
    b("ap-inox", lg - 50, lg - 35, 200, a - 200, p - 15, p + 5)


def _cafeteira(el: Aparelho, b: Desenho) -> None:
    """Cafeteira de bancada: corpo, reservatório, bico e bandeja."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-escuro", 0, lg, 0, 20, 0, p)
    b("ap-escuro", 0, lg, 20, a, 0, p * 0.45)
    b("ap-escuro", 0, lg, a - 70, a, p * 0.45, p)
    b("ap-inox", lg / 2 - 20, lg / 2 + 20, a - 110, a - 70, p - 120, p - 80)
    b("ap-vidro", lg * 0.25, lg * 0.75, 20, a * 0.4, p * 0.55, p - 30)
    b("ap-visor", lg * 0.3, lg * 0.7, a - 50, a - 30, p, p + 2)


def _quatro_pes(b: Desenho, g: str, lg: float, p: float, m: float, w: float, y0: float, y1: float):
    """Quatro pés quadrados de lado w a m dos cantos, de y0 a y1."""
    for x, z in ((m, m), (lg - m - w, m), (m, p - m - w), (lg - m - w, p - m - w)):
        b(g, x, x + w, y0, y1, z, z + w)


def _mesa_jantar(el: Aparelho, b: Desenho) -> None:
    """Mesa de jantar: tampo de madeira e quatro pés."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-madeira", 0, lg, a - 40, a, 0, p)
    _quatro_pes(b, "ap-pe", lg, p, 60, 60, 0, a - 40)


def _cadeira(el: Aparelho, b: Desenho) -> None:
    """Cadeira: assento estofado, encosto e pés."""
    lg, a, p = el.largura, el.altura, el.profundidade
    s = min(460, a * 0.5)
    _quatro_pes(b, "ap-madeira", lg, p, 20, 30, 0, s - 40)
    b("ap-tecido", 10, lg - 10, s - 40, s, 10, p - 10)
    b("ap-madeira", 20, lg - 20, s, a, 10, 40)
    b("ap-tecido", 40, lg - 40, s + 120, a - 60, 40, 60)


def _secadora(el: Aparelho, b: Desenho) -> None:
    """Secadora: como a lavadora, com visor fumê e botão grande."""
    lg, a, p = el.largura, el.altura, el.profundidade
    cx, cy, zf = lg / 2, (a - 120) / 2 + 40, p - 20
    b("ap-corpo", 0, lg, 0, a, 0, zf)
    b("ap-escuro", 0, lg, a - 120, a, zf, p)
    b("ap-visor", 40, 220, a - 95, a - 35, p, p + 3)
    _botao(b, lg - 100, a - 60, p, 22)
    for meio, peca, fundo in ((210, "ap-inox", 6), (175, "ap-vidro", 9)):
        b(peca, cx - meio, cx + meio, cy - meio, cy + meio, zf, p + fundo)
    b("ap-escuro", 40, lg - 40, 10, 40, zf, p)


def _tanque(el: Aparelho, b: Desenho) -> None:
    """Tanque de piso: cuba de louça sobre coluna, com torneira de parede."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-louca", lg * 0.3, lg * 0.7, 0, a - 250, p * 0.2, p * 0.7)
    b("ap-louca", 0, lg, a - 250, a, 0, p)
    b("ap-escuro", 40, lg - 40, a - 230, a, 40, p - 40)
    b("ap-inox", lg / 2 - 12, lg / 2 + 12, a + 80, a + 200, 0, 30)
    b("ap-inox", lg / 2 - 8, lg / 2 + 8, a + 170, a + 185, 30, 160)


def _varal(el: Aparelho, b: Desenho) -> None:
    """Varal de teto: dois suportes e varetas de alumínio."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-inox", 0, 40, a - 40, a, 0, p)
    b("ap-inox", lg - 40, lg, a - 40, a, 0, p)
    b("ap-inox", 0, 40, 0, a - 40, p / 2 - 10, p / 2 + 10)
    b("ap-inox", lg - 40, lg, 0, a - 40, p / 2 - 10, p / 2 + 10)
    z = 30
    while z + 12 <= p - 20:
        b("ap-inox", 0, lg, 0, 12, z, z + 12)
        z += 80


def _tabua(el: Aparelho, b: Desenho) -> None:
    """Tábua de passar aberta: tampo forrado e pés."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-tecido", 0, lg, a - 30, a, 0, p)
    b("ap-inox", 0, 160, a - 45, a - 30, 40, p - 40)
    b("ap-pe", lg * 0.25, lg * 0.25 + 20, 0, a - 30, 40, p - 40)
    b("ap-pe", lg * 0.6, lg * 0.6 + 20, 0, a - 30, 40, p - 40)


def _vaso(el: Aparelho, b: Desenho) -> None:
    """Vaso sanitário com caixa acoplada, em louça branca."""
    lg, a, p = el.largura, el.altura, el.profundidade
    caixa, assento = min(200, p * 0.3), min(420, a * 0.55)
    b("ap-louca", lg * 0.2, lg * 0.8, 0, assento - 60, caixa, p - 60)
    b("ap-louca", lg * 0.05, lg * 0.95, assento - 60, assento - 20, caixa, p)
    b("ap-louca", lg * 0.05, lg * 0.95, assento - 20, assento, caixa, p)
    b("ap-louca", 0, lg, assento - 60, a, 0, caixa)
    b("ap-inox", lg / 2 - 25, lg / 2 + 25, a, a + 6, caixa / 2 - 25, caixa / 2 + 25)


def _box(el: Aparelho, b: Desenho) -> None:
    """Box de vidro com chuveiro, registro e piso do box."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-louca", 0, lg, 0, 20, 0, p)
    b("ap-cristal", 0, 10, 20, a, 0, p)
    b("ap-cristal", 10, lg, 20, a, p - 10, p)
    b("ap-inox", 0, lg, a - 30, a, p - 10, p)
    b("ap-inox", 20, lg - 20, a - 30, a, p - 30, p - 10)
    b("ap-inox", lg / 2 - 10, lg / 2 + 10, a - 200, a + 100, 0, 30)
    b("ap-inox", lg / 2 - 100, lg / 2 + 100, a - 220, a - 200, 30, 230)
    b("ap-inox", lg / 2 - 40, lg / 2 + 40, 1000, 1080, 0, 40)


def _toalheiro(el: Aparelho, b: Desenho) -> None:
    """Toalheiro de barra com dois suportes."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-inox", 0, 30, 0, a, 0, p)
    b("ap-inox", lg - 30, lg, 0, a, 0, p)
    b("ap-inox", 0, lg, a / 2 - 10, a / 2 + 10, p - 25, p - 5)


def _espelho(el: Aparelho, b: Desenho) -> None:
    """Espelho redondo, desenhado em oito degraus."""
    lg, a, p, n = el.largura, el.altura, el.profundidade, 8
    for i in range(n):
        t = (i + 0.5) / n
        meia = sqrt(max(0, 1 - (2 * t - 1) ** 2)) * lg / 2
        b("ap-espelho", lg / 2 - meia, lg / 2 + meia, i * a / n, (i + 1) * a / n, 0, p)


def _poltrona(el: Aparelho, b: Desenho) -> None:
    """Poltrona: pés, assento, braços e encosto."""
    lg, a, p = el.largura, el.altura, el.profundidade
    pe, ab = 120, 140
    _quatro_pes(b, "ap-pe", lg, p, 30, 30, 0, pe)
    b("ap-tecido", 0, lg, pe, pe + 260, 0, p)
    b("ap-tecido", 0, ab, pe + 260, a - 220, 0, p)
    b("ap-tecido", lg - ab, lg, pe + 260, a - 220, 0, p)
    b("ap-tecido", ab, lg - ab, pe + 260, a, 0, 200)
    b("ap-tecido", ab + 4, lg - ab - 4, pe + 260, pe + 360, 200, p - 4)


def _mesa_centro(el: Aparelho, b: Desenho) -> None:
    """Mesa de centro ou lateral: tampo de madeira sobre base preta."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-madeira", 0, lg, a - 30, a, 0, p)
    b("ap-pe", 40, lg - 40, 0, 30, 40, p - 40)
    _quatro_pes(b, "ap-pe", lg, p, 40, 30, 30, a - 30)


def _cadeira_escritorio(el: Aparelho, b: Desenho) -> None:
    """Cadeira de escritório: base giratória, assento, encosto e braços."""
    lg, a, p, s = el.largura, el.altura, el.profundidade, 480
    b("ap-pe", 0, lg, 0, 40, p / 2 - 20, p / 2 + 20)
    b("ap-pe", lg / 2 - 20, lg / 2 + 20, 0, 40, 0, p)
    b("ap-inox", lg / 2 - 25, lg / 2 + 25, 40, s - 60, p / 2 - 25, p / 2 + 25)
    b("ap-tecido", 40, lg - 40, s - 60, s, 60, p - 40)
    b("ap-tecido", 70, lg - 70, s + 60, a, 40, 90)
    b("ap-pe", 30, 60, s, s + 220, 120, p - 120)
    b("ap-pe", lg - 60, lg - 30, s, s + 220, 120, p - 120)


def _monitor(el: Aparelho, b: Desenho) -> None:
    """Monitor com tela fina, base e haste."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-pe", lg / 2 - 120, lg / 2 + 120, 0, 12, 0, p)
    b("ap-pe", lg / 2 - 20, lg / 2 + 20, 12, a * 0.45, 20, 50)
    b("ap-escuro", 0, lg, a * 0.25, a, 50, 75)
    b("ap-vidro", 8, lg - 8, a * 0.25 + 15, a - 8, 75, 77)


def _luminaria(el: Aparelho, b: Desenho) -> None:
    """Luminária de piso: base, haste e cúpula com luz."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-pe", 0, lg, 0, 25, 0, p)
    b("ap-pe", lg / 2 - 10, lg / 2 + 10, 25, a - 300, p / 2 - 10, p / 2 + 10)
    b("ap-papel", 0, lg, a - 300, a, 0, p)
    b("ap-luz", lg * 0.25, lg * 0.75, a - 310, a - 300, p * 0.25, p * 0.75)


def _ar(el: Aparelho, b: Desenho) -> None:
    """Ar-condicionado split de parede: corpo branco, aleta e visor."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-papel", 0, lg, 0, a, 0, p)
    b("ap-corpo", 20, lg - 20, 10, 50, p - 40, p + 2)
    b("ap-visor", lg - 140, lg - 60, a - 60, a - 45, p, p + 2)


def _cortina(el: Aparelho, b: Desenho) -> None:
    """Cortina em pregas, com trilho no alto."""
    lg, a, p = el.largura, el.altura, el.profundidade
    b("ap-inox", 0, lg, a - 30, a, 0, 30)
    n = max(2, arred(lg / 150))
    w = lg / n
    for i in range(n):
        z0, z1 = (20, p - 20) if i % 2 else (40, p)
        b("ap-cortina", i * w, (i + 1) * w, 0, a - 30, z0, z1)


_DESENHOS: dict[str, Callable[[Aparelho, Desenho], None]] = {
    "volume": _volume,
    "estofado": _estofado,
    "cuba": _cuba,
    "cubadupla": _cuba,
    "geladeira": _geladeira,
    "fogao": _fogao,
    "forno": _forno,
    "micro": _micro,
    "coifa": _coifa,
    "vinhos": _vinhos,
    "barra": _barra_utensilios,
    "lavalouca": _lavalouca,
    "lavadora": _lavadora,
    "coifailha": _coifa_ilha,
    "banqueta": _banqueta,
    "tv": _tv,
    "sofa": _sofa,
    "parede": _parede,
    "tapete": _tapete,
    "cama": _cama,
    "beliche": _beliche,
    "pendente": _pendente,
    "churrasqueira": _churrasqueira,
    "frigobar": _frigobar,
    "adega": _adega,
    "cafeteira": _cafeteira,
    "mesa": _mesa_jantar,
    "cadeira": _cadeira,
    "secadora": _secadora,
    "tanque": _tanque,
    "varal": _varal,
    "tabua": _tabua,
    "vaso": _vaso,
    "box": _box,
    "toalheiro": _toalheiro,
    "espelho": _espelho,
    "poltrona": _poltrona,
    "mesacentro": _mesa_centro,
    "mesalateral": _mesa_centro,
    "cadeiraescritorio": _cadeira_escritorio,
    "monitor": _monitor,
    "luminaria": _luminaria,
    "ar": _ar,
    "cortina": _cortina,
}
