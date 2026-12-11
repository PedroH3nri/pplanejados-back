"""Eletrodomésticos e objetos da casa desenhados com detalhe (puxador com apoios, visor, botões).

São só volume de referência: ficam fora do plano de corte e do preço. As medidas seguem o
protótipo aprovado; o aparelho real segue o manual do fabricante.
"""

from collections.abc import Callable
from math import floor

from app.modules.montador.dtos.projeto import Aparelho, Pes

Caixa6 = tuple[str, float, float, float, float, float, float]
Desenho = Callable[[str, float, float, float, float, float, float], None]

MEDIDAS_PADRAO: dict[str, dict[str, float]] = {
    "tv": {"L": 1450, "A": 840, "P": 50},
    "sofa": {"L": 2400, "A": 850, "P": 950},
    "parede": {"L": 1500, "A": 1000, "P": 15},
    "tapete": {"L": 2400, "A": 12, "P": 1700},
    "cama": {"L": 1580, "A": 550, "P": 1980},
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


def _vinhos(el: Aparelho, b: Desenho) -> None:
    """Garrafas deitadas na colmeia, gargalo para a frente; casas vazias ficam sem garrafa."""
    lg, a, p = el.largura, el.altura, el.profundidade
    cols, rows = el.colunas, el.linhas
    dv = 18 if el.divisoria is None else el.divisoria
    cw, rh = (lg - dv * (cols - 1)) / cols, (a - dv * (rows - 1)) / rows
    r, vazias = min(37, cw / 2 - 4, rh / 2 - 4), set(el.vazias)
    for i in range(rows):
        for j in range(cols):
            if i * cols + j in vazias:
                continue
            cx, cy = j * (cw + dv) + cw / 2, i * (rh + dv) + r + 2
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


_DESENHOS: dict[str, Callable[[Aparelho, Desenho], None]] = {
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
    "pendente": _pendente,
}
