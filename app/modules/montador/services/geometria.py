"""Geometria do montador: transforma cada elemento nas caixas (peças) que o desenham e o fabricam.

É a fonte oficial das medidas. O front repete esta geometria só para a prévia, e os dois lados
são conferidos pelos mesmos casos de teste em JSON.
"""

from collections import Counter
from dataclasses import dataclass, replace
from math import ceil

from app.modules.montador.dtos.projeto import (
    Caixa,
    CaixaBase,
    ConfigPorta,
    Elemento,
    Gavetas,
    Gaveteiro,
    Metalon,
    Nicho,
    Painel,
    Porta,
)

TRILHOS_GAVETA = (250, 300, 350, 400, 450, 500, 550)
SOBREPOSICAO_CORRER = 40
FRESTA_PORTA = 3
PERFIL_VIDRO = 22


@dataclass(frozen=True)
class Peca:
    """Peça como caixa alinhada aos eixos, em mm, relativa ao canto mínimo do elemento."""

    id: str
    g: str
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float


class _Pecas:
    """Acumula peças numerando cada grupo na ordem em que aparece (lateral-1, lateral-2...)."""

    def __init__(self) -> None:
        """Começa a lista vazia."""
        self.lista: list[Peca] = []
        self._contagem: Counter[str] = Counter()

    def add(self, g: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> None:
        """Acrescenta uma peça do grupo g com o próximo número do grupo."""
        self._contagem[g] += 1
        self.lista.append(Peca(f"{g}-{self._contagem[g]}", g, x0, x1, y0, y1, z0, z1))


def pecas_do_elemento(el: Elemento) -> list[Peca]:
    """Devolve as peças do elemento sem giro."""
    if isinstance(el, Painel):
        return _pecas_painel(el)
    if isinstance(el, Caixa | Nicho):
        return _pecas_caixa(el)
    if isinstance(el, Metalon):
        return _pecas_metalon(el)
    if isinstance(el, Porta):
        return _pecas_porta(el)
    if isinstance(el, Gaveteiro):
        return _pecas_gaveteiro(el)
    if isinstance(el, Gavetas):
        return _pecas_gavetas(el)
    raise ValueError(f"tipo de elemento sem geometria: {el.tipo}")


def pecas_giradas(el: Elemento) -> list[Peca]:
    """Devolve as peças do elemento já giradas em torno do eixo vertical (0, 90, 180 ou 270)."""
    pecas = pecas_do_elemento(el)
    if el.rot == 0:
        return pecas
    largura, prof = _dims_base(el)
    return [_girar(p, el.rot, largura, prof) for p in pecas]


def pecas_no_ambiente(el: Elemento) -> list[Peca]:
    """Devolve as peças giradas e deslocadas para a posição do elemento no ambiente."""
    return [
        replace(
            p,
            x0=p.x0 + el.x,
            x1=p.x1 + el.x,
            y0=p.y0 + el.y,
            y1=p.y1 + el.y,
            z0=p.z0 + el.z,
            z1=p.z1 + el.z,
        )
        for p in pecas_giradas(el)
    ]


def _dims_base(el: Elemento) -> tuple[float, float]:
    """Largura e profundidade da pegada do elemento antes do giro."""
    if isinstance(el, Painel) and el.orient == "lateral":
        return el.espessura, el.profundidade
    if isinstance(el, Painel) and el.orient == "vertical":
        return el.largura, el.espessura
    if isinstance(el, Porta):
        return el.largura, el.espessura
    if isinstance(el, Gavetas):
        return el.largura, el.profundidade + 18
    return el.largura, el.profundidade


def _girar(p: Peca, rot: int, largura: float, prof: float) -> Peca:
    """Gira uma peça na pegada largura × profundidade, mantendo o canto mínimo em zero."""
    a = _girar_ponto(p.x0, p.z0, rot, largura, prof)
    b = _girar_ponto(p.x1, p.z1, rot, largura, prof)
    return replace(
        p, x0=min(a[0], b[0]), x1=max(a[0], b[0]), z0=min(a[1], b[1]), z1=max(a[1], b[1])
    )


def _girar_ponto(x: float, z: float, rot: int, largura: float, prof: float) -> tuple[float, float]:
    """Leva o ponto (x, z) para a posição girada."""
    if rot == 90:
        return z, largura - x
    if rot == 180:
        return largura - x, prof - z
    return prof - z, x


def _pecas_painel(el: Painel) -> list[Peca]:
    """Chapa lateral, deitada ou de frente; a de frente pode ser ripada."""
    pc = _Pecas()
    if el.orient == "lateral":
        pc.add("painel", 0, el.espessura, 0, el.altura, 0, el.profundidade)
    elif el.orient == "horizontal":
        pc.add("painel", 0, el.largura, 0, el.espessura, 0, el.profundidade)
    elif el.ripado:
        _ripas(pc, el)
    else:
        pc.add("painel", 0, el.largura, 0, el.altura, 0, el.espessura)
    return pc.lista


def _ripas(pc: _Pecas, el: Painel) -> None:
    """Chapa de fundo de 15 mm e ripas iguais na frente, com o mesmo vão nas duas pontas."""
    rl, rv, rp = el.ripa_largura, el.ripa_vao, el.ripa_profundidade
    n = max(1, int((el.largura + rv) // (rl + rv)))
    sobra = (el.largura - (n * rl + (n - 1) * rv)) / 2
    pc.add("painel", 0, el.largura, 0, el.altura, 0, 15)
    for i in range(n):
        x = sobra + i * (rl + rv)
        pc.add("ripa", x, x + rl, 0, el.altura, 15, 15 + rp)


def _pecas_caixa(el: CaixaBase) -> list[Peca]:
    """Corpo da caixa e, na caixa com portas, as portas de giro ou de correr."""
    pc = _Pecas()
    _corpo_caixa(pc, el, el.divisorias, el.prateleiras)
    if isinstance(el, Caixa) and el.portas > 0 and el.abertura == "correr":
        _portas_correr(pc, el)
    elif isinstance(el, Caixa) and el.portas > 0:
        _portas_giro(
            pc,
            el.largura,
            el.altura,
            el.profundidade,
            el.espessura,
            el.rodape,
            _configs(el.config_portas, el.portas),
        )
    return pc.lista


def _corpo_caixa(pc: _Pecas, el: CaixaBase, d: int, n: int) -> None:
    """Laterais, base, tampo, divisórias, prateleiras (recuo 20), rodapé (recuo 50) e fundo."""
    largura, alt, prof, e, r = el.largura, el.altura, el.profundidade, el.espessura, el.rodape
    vaos = d + 1
    larg_vao = (largura - 2 * e - d * e) / vaos
    pc.add("lateral", 0, e, 0, alt, 0, prof)
    pc.add("lateral", largura - e, largura, 0, alt, 0, prof)
    pc.add("basetampo", e, largura - e, r, r + e, 0, prof)
    pc.add("basetampo", e, largura - e, alt - e, alt, 0, prof)
    for i in range(d):
        x = e + (i + 1) * larg_vao + i * e
        pc.add("divisoria", x, x + e, r + e, alt - e, 0, prof)
    gap = (alt - r - 2 * e - n * e) / (n + 1)
    for v in range(vaos):
        x = e + v * (larg_vao + e)
        for k in range(n):
            y = r + e + (k + 1) * gap + k * e
            pc.add("prateleira", x + 1, x + larg_vao - 1, y, y + e, 0, prof - 20)
    if r > 0:
        pc.add("rodape", e, largura - e, 0, r, prof - 50 - e, prof - 50)
    if el.fundo:
        pc.add("fundo", 2, largura - 2, r + 2, alt - 2, -3, 0)


def _configs(cfgs: list[ConfigPorta], n: int) -> list[ConfigPorta]:
    """Configuração de cada porta; o lado padrão abre para fora a partir do meio."""
    saida = []
    for i in range(n):
        c = cfgs[i] if i < len(cfgs) else ConfigPorta()
        lado = c.lado or ("esquerda" if i < n / 2 else "direita")
        saida.append(c.model_copy(update={"lado": lado}))
    return saida


def _portas_giro(
    pc: _Pecas, largura: float, alt: float, prof: float, e: float, r: float, cfgs: list[ConfigPorta]
) -> None:
    """Portas sobrepostas (folga 2 mm, 3 mm entre elas), folha de vidro em perfil e dobradiças."""
    n = len(cfgs)
    wd = (largura - 4 - FRESTA_PORTA * (n - 1)) / n
    py0, py1 = r + 2, alt - 2
    for i, c in enumerate(cfgs):
        x = 2 + i * (wd + FRESTA_PORTA)
        if c.folha in ("vidro", "espelho"):
            f = PERFIL_VIDRO
            pc.add("porta", x + f, x + wd - f, py0 + f, py1 - f, prof + e / 2 - 2, prof + e / 2 + 2)
            pc.add("perfil-porta", x, x + wd, py0, py1, prof, prof + e)
        else:
            pc.add("porta", x, x + wd, py0, py1, prof, prof + e)
        for k in range(c.dobradicas):
            pc.add("dobradica", *_dobradica(c, k, x, wd, py0, py1, prof, e))


def _caixa_dobradica(ov: float) -> tuple[float, float, float, float, float, float]:
    """Caixa da dobradiça de caneco 35 mm fechada, nas coordenadas da dobradiça."""
    xs = (0, 9, 4, 13, 5, ov + 2, -ov + 30, -ov + 14, -ov + 16, -ov + 29, -ov + 5, -ov + 40)
    return min(xs), max(xs), -26, 26, -60, 0


def _dobradica(
    c: ConfigPorta, k: int, x: float, wd: float, py0: float, py1: float, prof: float, e: float
) -> tuple[float, float, float, float, float, float]:
    """Caixa da k-ésima dobradiça da porta, distribuída a 100 mm das pontas (80 no basculante)."""
    hx0, hx1, hy0, hy1, hz0, hz1 = _caixa_dobradica(e - 2)
    dob, alt = c.dobradicas, py1 - py0
    if c.lado == "cima":
        xx = x + wd / 2 if dob == 1 else x + 80 + (wd - 160) * k / (dob - 1)
        by = py1 - (e - 2)
        return xx + hy0, xx + hy1, by - hx1, by - hx0, prof + hz0, prof + hz1
    yy = py0 + alt / 2 if dob == 1 else py0 + 100 + (alt - 200) * k / (dob - 1)
    if c.lado == "esquerda":
        bx = x + e - 2
        return bx + hx0, bx + hx1, yy + hy0, yy + hy1, prof + hz0, prof + hz1
    bx = x + wd - (e - 2)
    return bx - hx1, bx - hx0, yy + hy0, yy + hy1, prof + hz0, prof + hz1


def _portas_correr(pc: _Pecas, el: Caixa) -> None:
    """Trilhos de alumínio em cima e embaixo e folhas alternando trilho de trás e da frente."""
    largura, alt, prof, e, r, n = (
        el.largura,
        el.altura,
        el.profundidade,
        el.espessura,
        el.rodape,
        el.portas,
    )
    ov = SOBREPOSICAO_CORRER
    wd = (largura - 4 + (n - 1) * ov) / n
    py0, py1, fundo_trilho = r + 14, alt - 24, 2 * e + 14
    pc.add("trilho-correr", 0, largura, alt - 22, alt, prof, prof + fundo_trilho)
    pc.add("trilho-correr", 0, largura, r, r + 12, prof, prof + fundo_trilho)
    for i in range(n):
        z0 = prof + 3 + (e + 5 if i % 2 == 1 else 0)
        x = 2 + i * (wd - ov)
        pc.add("porta", x, x + wd, py0, py1, z0, z0 + e)


def _pecas_porta(el: Porta) -> list[Peca]:
    """Porta avulsa: a mesma porta sobreposta de uma caixa, sem a caixa."""
    pc = _Pecas()
    _portas_giro(
        pc, el.largura + 4, el.altura + 4, 0, el.espessura, 0, _configs(el.config_portas, 1)
    )
    return [_deslocar(p, -2, -2, 0) for p in pc.lista]


def _deslocar(p: Peca, dx: float, dy: float, dz: float) -> Peca:
    """Move a peça."""
    return replace(
        p, x0=p.x0 + dx, x1=p.x1 + dx, y0=p.y0 + dy, y1=p.y1 + dy, z0=p.z0 + dz, z1=p.z1 + dz
    )


def _pecas_gaveteiro(el: Gaveteiro) -> list[Peca]:
    """Caixa sem divisórias nem prateleiras e as gavetas no padrão de mercado."""
    pc = _Pecas()
    _corpo_caixa(pc, el, 0, 0)
    _gavetas(
        pc, el.largura, el.altura, el.profundidade, el.espessura, el.rodape, el.gavetas, el.trilho
    )
    return pc.lista


def _gavetas(
    pc: _Pecas, largura: float, alt: float, prof: float, e: float, r: float, g: int, trilho: str
) -> None:
    """Frentes com 3 mm entre si, caixa da gaveta em 15 mm e trilho a 37 mm da base da frente."""
    hf = (alt - r - 4 - 3 * (g - 1)) / g
    tl = max((t for t in TRILHOS_GAVETA if t <= prof - 10), default=0)
    folga = 21 if trilho == "oculto" else 12.5
    altura_caixa, t = max(60, hf - 40), 15
    for k in range(g):
        y0 = r + 2 + k * (hf + 3)
        pc.add("frente", 2, largura - 2, y0, y0 + hf, prof, prof + e)
        if tl <= 0:
            continue
        xb0, xb1, yb, z0 = e + folga, largura - e - folga, y0 + 12, prof - 2 - tl
        y1, zf = yb + altura_caixa, prof - 2
        pc.add("gav-lateral", xb0, xb0 + t, yb, y1, z0, zf)
        pc.add("gav-lateral", xb1 - t, xb1, yb, y1, z0, zf)
        pc.add("gav-traseira", xb0 + t, xb1 - t, yb, y1, z0, z0 + t)
        pc.add("gav-traseira", xb0 + t, xb1 - t, yb, y1, zf - t, zf)
        pc.add("gav-fundo", xb0 + t, xb1 - t, yb, yb + 6, z0 + t, zf - t)
        if trilho == "oculto":
            for x in (xb0 + 4, xb1 - 30):
                pc.add("trilho", x, x + 26, yb - 10, yb, z0, zf)
        else:
            ty = y0 + 37
            for a0, a1 in ((e, e + folga), (largura - e - folga, largura - e)):
                pc.add("trilho", a0, a1, ty - 22.5, ty + 22.5, z0, zf)


def _pecas_gavetas(el: Gavetas) -> list[Peca]:
    """Gavetas num vão de chapas: as do gaveteiro sem a caixa, com a frente sobreposta ao vão."""
    pc = _Pecas()
    alt = el.frente_y1 - el.frente_y0 + 4
    _gavetas(pc, el.largura + 36, alt, el.profundidade, 18, 0, el.gavetas, el.trilho)
    pecas = [_deslocar(p, -18, el.frente_y0 - 2, 0) for p in pc.lista]
    return [replace(p, x0=el.frente_x0, x1=el.frente_x1) if p.g == "frente" else p for p in pecas]


def niveis_metalon(el: Metalon) -> tuple[list[float], float]:
    """Alturas das travessas (do chão) e espessura da prateleira da estrutura de piso."""
    e = 8 if el.mat_prat == "vidro" else el.espessura
    base, topo = 100.0, el.altura - e - el.tubo
    meio = [base + (topo - base) * k / (el.prateleiras + 1) for k in range(1, el.prateleiras + 1)]
    return [base, *meio, topo], e


def _pecas_metalon(el: Metalon) -> list[Peca]:
    """Estrutura de metalon: suspensa no teto ou de piso com fundo e portas de quadro."""
    if el.suspenso:
        return _pecas_metalon_suspenso(el)
    largura, alt, prof, t = el.largura, el.altura, el.profundidade, el.tubo
    ys, e = niveis_metalon(el)
    pc = _Pecas()
    for x0, z0 in ((0, 0), (largura - t, 0), (0, prof - t), (largura - t, prof - t)):
        pc.add("montante", x0, x0 + t, 0, alt, z0, z0 + t)
    for y in ys:
        pc.add("travessa-fr", t, largura - t, y, y + t, 0, t)
        pc.add("travessa-fr", t, largura - t, y, y + t, prof - t, prof)
        pc.add("travessa-lat", 0, t, y, y + t, t, prof - t)
        pc.add("travessa-lat", largura - t, largura, y, y + t, t, prof - t)
        pc.add(
            "prat-met", t, largura - t, y + t, y + t + e, t + 15 if el.fundo_met else t, prof - t
        )
    if el.fundo_met:
        pc.add("fundo-met", t, largura - t, 0, alt, t, t + 15)
    _portas_metalon(pc, el)
    return pc.lista


def _portas_metalon(pc: _Pecas, el: Metalon) -> None:
    """Portas com quadro de tubo de 20 mm, folha de vidro ou chapa, e puxador vertical."""
    n, q, fg, alt = el.portas_met, 20, 3, el.altura
    if n == 0:
        return
    wd = (el.largura - fg * (n + 1)) / n
    z0 = el.profundidade + 2
    z1 = z0 + q
    for i in range(n):
        x0 = fg + i * (wd + fg)
        x1 = x0 + wd
        pc.add("quadro-met", x0, x0 + q, 0, alt, z0, z1)
        pc.add("quadro-met", x1 - q, x1, 0, alt, z0, z1)
        pc.add("quadro-met", x0 + q, x1 - q, 0, q, z0, z1)
        pc.add("quadro-met", x0 + q, x1 - q, alt - q, alt, z0, z1)
        if el.folha_met == "chapa":
            pc.add("miolo-met", x0 + q, x1 - q, q, alt - q, z0 + 3, z0 + 18)
        else:
            pc.add("vidro-met", x0 + q, x1 - q, q, alt - q, z0 + 8, z0 + 12)
        esquerda = n > 1 and i < n / 2
        hx = x1 - q - 30 if esquerda else x0 + q + 18
        hy = 950 if alt > 900 else alt / 2
        pc.add("puxador", hx, hx + 12, max(q, hy - 110), min(alt - q, hy + 110), z1, z1 + 30)


def _pecas_metalon_suspenso(el: Metalon) -> list[Peca]:
    """Prateleira pendurada no teto: quadros de montantes com travessas e prateleiras de madeira."""
    largura, alt, prof, t = el.largura, el.altura, el.profundidade, el.tubo
    ys = [i * el.vao_prat for i in range(el.prats)]
    k = max(2, ceil(largura / 900) + 1)
    pc = _Pecas()
    for i in range(k):
        xq = i * (largura - t) / (k - 1)
        pc.add("montante", xq, xq + t, 0, alt, 0, t)
        pc.add("montante", xq, xq + t, 0, alt, prof - t, prof)
        for y in ys:
            pc.add("travessa-lat", xq, xq + t, y, y + t, t, prof - t)
    for y in ys:
        pc.add("travessa-fr", t, largura - t, y, y + t, prof - t, prof)
        pc.add("prat-met", 0, largura, y + t, y + t + el.espessura, t, prof - t)
    return pc.lista
