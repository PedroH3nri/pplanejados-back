"""Geometria do montador: transforma cada elemento nas caixas (peças) que o desenham e o fabricam.

É a fonte oficial das medidas. O front repete esta geometria só para a prévia, e os dois lados
são conferidos pelos mesmos casos de teste em JSON.
"""

from collections import Counter
from dataclasses import dataclass, replace
from math import ceil

from app.modules.montador.dtos.projeto import Caixa, CaixaBase, Elemento, Metalon, Nicho, Painel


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
    """Laterais, base, tampo, divisórias, prateleiras (recuo 20), rodapé (recuo 50) e fundo."""
    largura, alt, prof, e = el.largura, el.altura, el.profundidade, el.espessura
    d, n, r = el.divisorias, el.prateleiras, el.rodape
    vaos = d + 1
    larg_vao = (largura - 2 * e - d * e) / vaos
    pc = _Pecas()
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
    return pc.lista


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
