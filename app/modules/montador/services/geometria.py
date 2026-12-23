"""Geometria do montador: transforma cada elemento nas caixas (peças) que o desenham e o fabricam.

É a fonte oficial das medidas. O front repete esta geometria só para a prévia, e os dois lados
são conferidos pelos mesmos casos de teste em JSON.
"""

from collections import Counter
from dataclasses import dataclass, replace
from math import ceil, cos, radians, sin

from app.modules.montador.dtos.catalogo import ModeloPuxador
from app.modules.montador.dtos.projeto import (
    Acabamento,
    Aparelho,
    Barra,
    Cabideiro,
    Caixa,
    CaixaBase,
    ConfigPorta,
    Elemento,
    Gavetas,
    Gaveteiro,
    Metalon,
    Nicho,
    Painel,
    Pes,
    Porta,
)
from app.modules.montador.services.aparelhos import caixas_aparelho, caixas_pes
from app.modules.montador.services.catalogo import (
    PUXADOR_PADRAO,
    modelo_moldura,
    puxadores_por_id,
    tem_miolo,
)
from app.modules.montador.services.interno import (
    CALCO,
    FUNDO_DOBRADICA,
    Vao,
    fundo_da_gaveta,
    fundo_do_elemento,
    item_da_coluna,
    pecas_do_interno,
)
from app.modules.montador.services.solidos import (
    altura_puxador,
    envolvente,
    extrudar_z,
    pecas_puxador,
    quarto_de_anel,
    ret_arred,
)

SEM_PUXADOR = ModeloPuxador(id="toque", nome="Sem puxador", forma="toque")

TRILHOS_GAVETA = (250, 300, 350, 400, 450, 500, 550)
SOBREPOSICAO_CORRER = 40
FRESTA_PORTA = 3
PERFIL_VIDRO = 22
FUNDO_RECUO = 10  # espaço entre a parede e o fundo, para a parede torta
FUNDO_E = 3
FUNDO_CANAL = 8
# a lava-louças comprada pronta: aparece no 3D, fora do corte, da montagem e da AR
PECAS_DA_MAQUINA = {"ap-corpo", "ap-porta", "ap-cesto"}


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
    porta: int = 0
    gaveta: int = 0
    folha: str = ""
    miolo: str = ""
    regua: str = ""
    moldura: bool = False


class _Pecas:
    """Acumula peças numerando cada grupo na ordem em que aparece (lateral-1, lateral-2...)."""

    def __init__(self) -> None:
        """Começa a lista vazia."""
        self.lista: list[Peca] = []
        self._contagem: Counter[str] = Counter()

    def add(
        self, g: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, **meta
    ) -> None:
        """Acrescenta uma peça do grupo g com o próximo número do grupo (meta: porta, folha...)."""
        self._contagem[g] += 1
        self.lista.append(Peca(f"{g}-{self._contagem[g]}", g, x0, x1, y0, y1, z0, z1, **meta))

    def solido(self, g: str, pontos: list[tuple[float, float, float]], **meta) -> None:
        """Acrescenta uma peça de forma livre pela caixa que envolve os seus pontos."""
        self.add(g, *envolvente(pontos), **meta)


def modelo_puxador(el: Acabamento, puxadores: dict[str, ModeloPuxador] | None) -> ModeloPuxador:
    """Modelo de puxador do elemento no catálogo (padrão: alça 160)."""
    catalogo = puxadores if puxadores is not None else puxadores_por_id()
    escolhido = catalogo.get(el.puxador or PUXADOR_PADRAO)
    return escolhido or next(iter(catalogo.values()), SEM_PUXADOR)


def frente_de(el: Caixa | Nicho | Gaveteiro) -> float:
    """Quanto as frentes saem na frente do corpo: porta de giro ou gaveta, ou o trilho de correr."""
    if isinstance(el, Gaveteiro):
        return el.espessura
    if not isinstance(el, Caixa) or el.portas <= 0:
        return 0
    return 2 * el.espessura + 14 if el.abertura == "correr" else el.espessura


def corpo_de(el: Caixa | Nicho | Gaveteiro) -> float:
    """Profundidade do corpo: com medidaTotal, o P guardado é o do móvel inteiro com as frentes."""
    return el.profundidade - frente_de(el) if el.medida_total else el.profundidade


def _com_corpo[T: (Caixa, Nicho, Gaveteiro)](el: T) -> T:
    """O elemento com a profundidade do corpo, para desenhar as peças atrás das frentes."""
    if not el.medida_total or not frente_de(el):
        return el
    return el.model_copy(update={"profundidade": corpo_de(el)})


def pecas_do_elemento(
    el: Elemento, puxadores: dict[str, ModeloPuxador] | None = None
) -> list[Peca]:
    """Devolve as peças do elemento sem giro; puxadores é o catálogo da empresa."""
    if isinstance(el, Caixa | Nicho | Gaveteiro):
        el = _com_corpo(el)
    if isinstance(el, Painel):
        return _pecas_painel(el)
    if isinstance(el, Nicho):
        return _pecas_caixa(el, SEM_PUXADOR)
    if isinstance(el, Caixa):
        return _pecas_caixa(el, modelo_puxador(el, puxadores))
    if isinstance(el, Barra):
        return _pecas_barra(el)
    if isinstance(el, Cabideiro):
        return _pecas_cabideiro(el)
    if isinstance(el, Metalon):
        return _pecas_metalon(el)
    if isinstance(el, Porta):
        return _pecas_porta(el, modelo_puxador(el, puxadores))
    if isinstance(el, Gaveteiro):
        return _pecas_gaveteiro(el, modelo_puxador(el, puxadores))
    if isinstance(el, Gavetas):
        return _pecas_gavetas(el, modelo_puxador(el, puxadores))
    if isinstance(el, Aparelho | Pes):
        caixas = caixas_aparelho(el) if isinstance(el, Aparelho) else caixas_pes(el)
        return [Peca(f"ap{i}", *c) for i, c in enumerate(caixas, 1)]
    raise ValueError(f"tipo de elemento sem geometria: {el.tipo}")


def dims_barra(el: Barra) -> tuple[float, float, float]:
    """Largura, altura e profundidade da barra: o comprimento vai no eixo da orientação."""
    t, c = el.tubo, el.largura
    if el.orient == "vertical":
        return t, c, t
    if el.orient == "profundidade":
        return t, t, c
    return c, t, t


def _pecas_barra(el: Barra) -> list[Peca]:
    """Barra de metalon avulsa: um tubo quadrado inteiro."""
    pc = _Pecas()
    x, y, z = dims_barra(el)
    pc.add("barra-met", 0, x, 0, y, 0, z)
    return pc.lista


def _pecas_cabideiro(el: Cabideiro) -> list[Peca]:
    """Cabideiro solto num módulo: tubo oval 30 × 15 mm e um suporte em cada ponta."""
    pc = _Pecas()
    zc = min(el.profundidade / 2, 300)
    pc.add("tubo-cabide", 3, el.largura - 3, 6, 36, zc - 7.5, zc + 7.5)
    for x in (0, el.largura - 3):
        pc.add("suporte-cabide", x, x + 3, 0, 42, zc - 20, zc + 20)
    return pc.lista


def pecas_giradas(el: Elemento, puxadores: dict[str, ModeloPuxador] | None = None) -> list[Peca]:
    """Devolve as peças do elemento já giradas em torno do eixo vertical (0, 90, 180 ou 270)."""
    pecas = pecas_do_elemento(el, puxadores)
    if el.rot == 0:
        return pecas
    largura, prof = _dims_base(el)
    return [_girar(p, el.rot, largura, prof) for p in pecas]


def pecas_no_ambiente(
    el: Elemento, puxadores: dict[str, ModeloPuxador] | None = None
) -> list[Peca]:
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
        for p in pecas_giradas(el, puxadores)
    ]


def _dims_base(el: Elemento) -> tuple[float, float]:
    """Largura e profundidade da pegada do elemento antes do giro."""
    if isinstance(el, Barra):
        x, _, z = dims_barra(el)
        return x, z
    if isinstance(el, Painel) and el.orient == "lateral":
        return el.espessura, el.profundidade
    if isinstance(el, Painel) and el.orient == "vertical":
        return el.largura, el.espessura
    if isinstance(el, Painel) and el.orient == "inclinada":
        return el.largura * _rumo(el)[0] + el.espessura * abs(_rumo(el)[1]), el.profundidade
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


def _rumo(el: Painel) -> tuple[float, float]:
    """Cosseno e seno da chapa inclinada (graus, positivo sobe para a direita)."""
    return cos(radians(el.ang)), sin(radians(el.ang))


def _painel_inclinado(pc: _Pecas, el: Painel) -> None:
    """Chapa inteira girada no plano da frente, com o canto mínimo da pegada em zero."""
    (c, s), lg, e = _rumo(el), el.largura, el.espessura
    x0, y0 = max(0, e * s), max(0, -lg * s)
    cantos = [(0, 0), (lg, 0), (lg, e), (0, e)]
    contorno = [(x0 + u * c - v * s, y0 + u * s + v * c) for u, v in cantos]
    pc.solido("painel", extrudar_z(contorno, 0, el.profundidade))


def _pecas_painel(el: Painel) -> list[Peca]:
    """Chapa lateral, deitada, de frente (lisa ou ripada) ou inclinada; tampo de pedra."""
    pc = _Pecas()
    if el.orient == "inclinada":
        _painel_inclinado(pc, el)
    elif el.orient == "lateral":
        pc.add("painel", 0, el.espessura, 0, el.altura, 0, el.profundidade)
    elif el.orient == "horizontal" and el.forma_l:
        perna = el.forma_l
        pc.add(
            "painel", 0, el.largura, 0, el.espessura, 0, max(el.profundidade, perna.profundidade)
        )
    elif el.raio > 0:
        _painel_arredondado(pc, el)
    elif el.orient == "horizontal" and recortes_tampo(el):
        _tampo_recortado(pc, el)
    elif el.orient == "horizontal":
        pc.add("painel", 0, el.largura, 0, el.espessura, 0, el.profundidade)
    elif el.ripado:
        _ripas(pc, el)
    else:
        pc.add("painel", 0, el.largura, 0, el.altura, 0, el.espessura)
    pecas = pc.lista
    if el.mat == "pedra" and el.orient == "horizontal":
        pecas += _extras_pedra(el)
    return pecas


@dataclass(frozen=True)
class Recorte:
    """Recorte de cooktop ou cuba no tampo, com o centro e as medidas típicas de mercado."""

    tipo: str
    nome: str
    cx: float
    cz: float
    w: float
    d: float
    aw: float = 0
    ad: float = 0
    sem_corpo: bool = False


COOKTOPS = {
    4: ("Cooktop 4 bocas", 560, 490, 580, 510),
    5: ("Cooktop 5 bocas", 730, 500, 750, 520),
}
CUBAS = {
    "simples": ("Cuba inox 50 × 40", 470, 370),
    "dupla": ("Cuba dupla 80 × 43", 780, 400),
    "banho": ("Cuba de embutir do banheiro", 440, 320),
    "tanque": ("Cuba de lavanderia inox 55 × 45", 500, 400),
    "tanquep": ("Cuba de lavanderia inox 40 × 38", 360, 340),
}
CUBAS_SEM_CORPO = {"banho"}


def recortes_tampo(el: Painel) -> list[Recorte]:
    """Recortes do tampo; a medida final segue o manual do aparelho."""
    out: list[Recorte] = []

    def zc(d: float) -> float:
        """Centro padrão do recorte na profundidade do tampo."""
        return max(d / 2 + 50, min(el.profundidade - d / 2 - 60, el.profundidade / 2 + 10))

    if el.cooktop in COOKTOPS:
        nome, w, d, aw, ad = COOKTOPS[el.cooktop]
        cx = el.largura / 2 if el.cooktop_x is None else el.cooktop_x
        cz = zc(d) if el.cooktop_z is None else el.cooktop_z
        out.append(Recorte("cooktop", nome, cx, cz, w, d, aw, ad))
    if el.cuba in CUBAS:
        nome, w, d = CUBAS[el.cuba]
        w, d = el.cuba_largura or w, el.cuba_fundo or d
        cx = el.largura / 4 if el.cuba_x is None else el.cuba_x
        cz = zc(d) if el.cuba_z is None else el.cuba_z
        out.append(Recorte("cuba", nome, cx, cz, w, d, sem_corpo=el.cuba in CUBAS_SEM_CORPO))
    return out


QUEIMADORES_5 = ((0.2, 0.3, 55), (0.2, 0.72, 45), (0.5, 0.5, 70), (0.8, 0.3, 45), (0.8, 0.72, 55))
QUEIMADORES_4 = ((0.27, 0.3, 50), (0.27, 0.72, 40), (0.73, 0.3, 40), (0.73, 0.72, 55))


def _tampo_recortado(pc: _Pecas, el: Painel) -> None:
    """Tampo com os furos, o cooktop com queimadores e a cuba pendurada por baixo."""
    lg, e, p = el.largura, el.espessura, el.profundidade
    furos = sorted(
        (
            (r, max(1, r.cx - r.w / 2), min(lg - 1, r.cx + r.w / 2))
            + (max(1, r.cz - r.d / 2), min(p - 1, r.cz + r.d / 2))
            for r in recortes_tampo(el)
        ),
        key=lambda f: f[1],
    )
    pc.add("painel", 0, lg, 0, e, 0, p)
    for r, x0, x1, z0, z1 in furos:
        if r.tipo == "cooktop":
            m, n = (r.aw - r.w) / 2, (r.ad - r.d) / 2
            pc.add("cooktop", x0 - m, x1 + m, e, e + 6, z0 - n, z1 + n)
            for u, v, raio in QUEIMADORES_5 if r.w > 600 else QUEIMADORES_4:
                cx, cz = x0 - m + u * r.aw, z0 - n + v * r.ad
                pc.add("queimador", cx - raio, cx + raio, e + 6, e + 9, cz - raio, cz + raio)
        elif not r.sem_corpo:
            pc.add("cuba", x0 + 2, x1 - 2, -180, e, z0 + 2, z1 - 2)


def _extras_pedra(el: Painel) -> list[Peca]:
    """Rodabanca encostada na parede e saia de 40 mm na frente do tampo de pedra."""
    out = []
    if el.rodabanca > 0:
        e = el.espessura
        out.append(Peca("rodabanca-1", "rodabanca", 0, el.largura, e, e + el.rodabanca, 0, e))
    if el.borda == "saia":
        p = el.profundidade
        out.append(Peca("saia-1", "saia", 0, el.largura, -40, 0, p - el.espessura, p))
    return out


def _painel_arredondado(pc: _Pecas, el: Painel) -> None:
    """Chapa com cantos curvos: todos ou só os da frente (tampo) / de cima (painel)."""
    deitada = el.orient == "horizontal"
    lado = min(el.largura, el.profundidade if deitada else el.altura)
    r = min(el.raio, lado / 2 - 1)
    so = ["tr", "tl"] if el.cantos == "frente" else None
    contorno = ret_arred(0, el.largura, 0, el.profundidade if deitada else el.altura, r, 8, so)
    if deitada:
        pc.solido("painel", [(u, y, v) for y in (0, el.espessura) for u, v in contorno])
    else:
        pc.solido("painel", extrudar_z(contorno, 0, el.espessura))


def _ripas(pc: _Pecas, el: Painel) -> None:
    """Chapa de fundo de 15 mm e ripas iguais na frente, com o mesmo vão nas duas pontas."""
    rl, rv, rp = el.ripa_largura, el.ripa_vao, el.ripa_profundidade
    n = max(1, int((el.largura + rv) // (rl + rv)))
    sobra = (el.largura - (n * rl + (n - 1) * rv)) / 2
    pc.add("painel", 0, el.largura, 0, el.altura, 0, 15)
    for i in range(n):
        x = sobra + i * (rl + rv)
        pc.add("ripa", x, x + rl, 0, el.altura, 15, 15 + rp)


def _pecas_caixa(el: Caixa | Nicho, pux: ModeloPuxador) -> list[Peca]:
    """Corpo da caixa, as portas de giro ou de correr e o LED."""
    if isinstance(el, Caixa) and el.embutido:
        return _pecas_lavalouca(el, pux)
    pc = _Pecas()
    _corpo_caixa(pc, el, el.divisorias, el.prateleiras)
    if isinstance(el, Caixa) and el.portas > 0 and el.abertura == "correr":
        _portas_correr(pc, el, pux)
    elif isinstance(el, Caixa) and el.portas > 0:
        porta = _Porta(el.largura, el.altura, el.profundidade, el.espessura, el.rodape, el.y)
        _portas_giro(pc, porta, configs_portas(el.config_portas, el.portas, el), el, pux, _raio(el))
    _led(pc, el, el.divisorias)
    return pc.lista


def _pecas_lavalouca(el: Caixa, pux: ModeloPuxador) -> list[Peca]:
    """Lava-louças de embutir: frente e rodapé de MDF, e a máquina com porta e dois cestos."""
    pc = _Pecas()
    lg, alt, prof, e, rod = el.largura, el.altura, el.profundidade, el.espessura, el.rodape
    if rod > 0:
        pc.add("rodape", 0, lg, 0, rod, prof - 50 - e, prof - 50)
    corpo = _Porta(lg, alt, prof, e, rod, el.y)
    _portas_giro(pc, corpo, configs_portas(el.config_portas, 1, el), el, pux, 0)
    x0, x1, y0, y1, z0, z1, t = 4, lg - 4, rod + 4, alt - 6, 20, prof - 24, 20
    pc.add("ap-corpo", x0, x0 + t, y0, y1, z0, z1)
    pc.add("ap-corpo", x1 - t, x1, y0, y1, z0, z1)
    pc.add("ap-corpo", x0 + t, x1 - t, y0, y0 + 50, z0, z1)
    pc.add("ap-corpo", x0 + t, x1 - t, y1 - t, y1, z0, z1)
    pc.add("ap-corpo", x0 + t, x1 - t, y0 + 50, y1 - t, z0, z0 + 12)
    pc.add("ap-porta", x0, x1, y0, y1, prof - 22, prof, porta=1)
    vao = y1 - t - (y0 + 50)
    for base in (0.08, 0.54):
        y = y0 + 50 + vao * base
        cesto = (x0 + t + 16, x1 - t - 16, y, y + vao * 0.3, z0 + 30, z1 - 12)
        pc.add("ap-cesto", *cesto, porta=1)
    return pc.lista


def _raio(el: CaixaBase) -> float:
    """Raio dos cantos que cabe na caixa."""
    return max(0, min(el.raio, (el.altura - el.rodape) / 2 - 1, el.largura / 2 - 1))


def _corpo_caixa(pc: _Pecas, el: CaixaBase, d: int, n: int) -> None:
    """Laterais, base, tampo (ou cantos curvos), divisórias, prateleiras, rodapé e fundo."""
    largura, alt, prof, e, rod = el.largura, el.altura, el.profundidade, el.espessura, el.rodape
    r = _raio(el)
    if r > 0:
        pc.add("lateral", 0, e, rod + r, alt - r, 0, prof)
        pc.add("lateral", largura - e, largura, rod + r, alt - r, 0, prof)
        pc.add("basetampo", r, largura - r, rod, rod + e, 0, prof)
        pc.add("basetampo", r, largura - r, alt - e, alt, 0, prof)
        for cx, cy, a0 in (
            (r, rod + r, 180),
            (largura - r, rod + r, 270),
            (largura - r, alt - r, 0),
            (r, alt - r, 90),
        ):
            pc.solido("canto", extrudar_z(quarto_de_anel(cx, cy, a0, r, max(0, r - e)), 0, prof))
    else:
        pc.add("lateral", 0, e, 0, alt, 0, prof)
        pc.add("lateral", largura - e, largura, 0, alt, 0, prof)
        pc.add("basetampo", e, largura - e, rod, rod + e, 0, prof)
        _tampo_da_caixa(pc, el, largura, alt, prof, e)
    zi = FUNDO_RECUO + FUNDO_E if el.fundo else 0
    larg_vao = (largura - 2 * e - d * e) / (d + 1)
    for i in range(d):
        x = e + (i + 1) * larg_vao + i * e
        pc.add("divisoria", x, x + e, rod + e, alt - e, zi, prof)
    gap = (alt - rod - 2 * e - n * e) / (n + 1)
    gavetas_internas = 0
    for v in range(d + 1):
        x = e + v * (larg_vao + e)
        if el.interno:
            vao = Vao(x, x + larg_vao, rod + e, alt - e, prof, zi)
            item = item_da_coluna(el, v)
            gavetas_internas += pecas_do_interno(pc.add, vao, item, e, gavetas_internas)
            continue
        for k in range(n):
            y = rod + e + (k + 1) * gap + k * e
            pc.add("prateleira", x + 1, x + larg_vao - 1, y, y + e, zi, prof - 20)
    if rod > 0:
        pc.add("rodape", e, largura - e, 0, rod, prof - 50 - e, prof - 50)
    if el.fundo:
        meios = [e + (i + 1) * larg_vao + i * e + e / 2 for i in range(d)]
        _fundo_no_canal(pc, (largura, alt, rod, e, r), meios)


HDF_UTIL = (2730, 1830)


def faixas_do_fundo(
    x0: float, x1: float, altura: float, meios: list[float]
) -> list[tuple[float, float]]:
    """Faixas do fundo: inteiro se cabe na chapa; senão emendado no meio de uma divisória."""
    g, p = HDF_UTIL

    def cabe(w: float) -> bool:
        """A faixa de largura w cabe numa chapa de HDF, deitada ou em pé."""
        return (w <= g and altura <= p) or (w <= p and altura <= g)

    if cabe(x1 - x0) or altura > g:
        return [(x0, x1)]
    maximo = g if altura <= p else p
    faixas, ini = [], x0
    while x1 - ini > maximo:
        cabem = [m for m in meios if ini + 1 < m <= ini + maximo]
        fim = cabem[-1] if cabem else ini + maximo
        faixas.append((ini, fim))
        ini = fim
    faixas.append((ini, x1))
    return faixas


def _fundo_no_canal(
    pc: _Pecas, medidas: tuple[float, float, float, float, float], meios: list[float]
) -> None:
    """Fundo de 3 mm no canal das laterais, da base e do tampo, emendado atrás de divisória."""
    largura, alt, rod, e, r = medidas
    c = e - min(FUNDO_CANAL, e / 2)
    z0, z1 = FUNDO_RECUO, FUNDO_RECUO + FUNDO_E
    if r > 0:
        contorno = ret_arred(c, largura - c, rod + c, alt - c, max(1, r - c), 6)
        pc.solido("fundo", extrudar_z(contorno, z0, z1))
        return
    for a, b in faixas_do_fundo(c, largura - c, alt - rod - 2 * c, meios):
        pc.add("fundo", a, b, rod + c, alt - c, z0, z1)


def _tampo_da_caixa(
    pc: _Pecas, el: CaixaBase, largura: float, alt: float, prof: float, e: float
) -> None:
    """Tampo inteiro ou, na caixa da pia, duas travessas de 100 mm (a cuba desce entre elas)."""
    faixas = ((0, 100), (prof - 100, prof)) if el.travessas else ((0, prof),)
    for z0, z1 in faixas:
        pc.add("basetampo", e, largura - e, alt - e, alt, z0, z1)


def _led(pc: _Pecas, el: CaixaBase, d: int) -> None:
    """Fita de LED 12 V em perfil: embaixo do móvel, sob as prateleiras ou nas laterais."""
    if not el.led or el.led == "nenhum":
        return
    largura, alt, prof, e, rod = el.largura, el.altura, el.profundidade, el.espessura, el.rodape
    larg_vao = (largura - 2 * e - d * e) / (d + 1)
    for v in range(d + 1):
        xv = e + v * (larg_vao + e)
        if el.led == "embaixo":
            pc.add("led", xv + 10, xv + larg_vao - 10, -8, 0, prof - 60, prof - 42)
        elif el.led == "prateleiras":
            pc.add("led", xv + 10, xv + larg_vao - 10, alt - e - 7, alt - e, prof - 45, prof - 28)
            for p in [p for p in pc.lista if p.g == "prateleira"]:
                if p.x0 >= xv - 1 and p.x1 <= xv + larg_vao + 1:
                    pc.add("led", p.x0 + 10, p.x1 - 10, p.y0 - 7, p.y0, p.z1 - 45, p.z1 - 28)
        else:
            for x, ponta in ((xv, v == 0), (xv + larg_vao - 7, v == d)):
                recuo = el.raio if ponta and el.raio > 0 else 0
                y0, y1 = rod + e + 10 + recuo, alt - e - 10 - recuo
                pc.add("led", x, x + 7, y0, y1, prof - 45, prof - 28)


def configs_portas(
    cfgs: list[ConfigPorta], n: int, el: Caixa | Porta | None = None
) -> list[ConfigPorta]:
    """Configuração de cada porta: lado padrão para fora do meio, dobradiças pela altura."""
    if isinstance(el, Caixa) and el.embutido:
        # a frente vai presa na porta da máquina, que desce: sem dobradiça da marcenaria
        return [ConfigPorta(dob=0, pistao=False).model_copy(update={"lado": "baixo"})]
    saida = []
    for i in range(n):
        c = cfgs[i] if i < len(cfgs) else ConfigPorta()
        lado = c.lado or ("esquerda" if i < n / 2 else "direita")
        dob = c.dobradicas if c.dobradicas is not None else _dobradicas_padrao(el, lado)
        saida.append(c.model_copy(update={"lado": lado, "dobradicas": dob}))
    return saida


def _dobradicas_padrao(el: Caixa | Porta | None, lado: str) -> int:
    """Dobradiças de quem não escolheu: as recomendadas pela altura da porta (2 no basculante)."""
    if el is None or lado == "cima":
        return 2
    altura = el.altura if isinstance(el, Porta) else el.altura - el.rodape
    return dobradicas_recomendadas(altura)


def dobradicas_recomendadas(altura_porta: float) -> int:
    """Dobradiças recomendadas pela altura da porta: 2, 3, 4 ou 5."""
    if altura_porta <= 900:
        return 2
    if altura_porta <= 1600:
        return 3
    return 4 if altura_porta <= 2200 else 5


@dataclass(frozen=True)
class _Porta:
    """Medidas do corpo onde as portas se apoiam e altura do elemento no ambiente."""

    largura: float
    altura: float
    prof: float
    e: float
    rodape: float
    y: float


def _portas_giro(
    pc: _Pecas, c0: _Porta, cfgs: list[ConfigPorta], ac: Acabamento, pux: ModeloPuxador, r: float
) -> None:
    """Portas sobrepostas (folga 2, 3 mm entre elas): folha, moldura, dobradiças e puxador."""
    n, e, prof = len(cfgs), c0.e, c0.prof
    wd = (c0.largura - 4 - FRESTA_PORTA * (n - 1)) / n
    py0, py1 = c0.rodape + 2, c0.altura - 2
    for i, c in enumerate(cfgs):
        x = 2 + i * (wd + FRESTA_PORTA)
        ponta = r > 0 and i in (0, n - 1)
        cantos = None if n == 1 else ["tl", "bl"] if i == 0 else ["tr", "br"] if i == n - 1 else []
        meta = {"porta": i + 1}
        margem = _margem_dobradica(c, i, n, r)
        if c.folha in ("vidro", "espelho") and not ponta:
            f = PERFIL_VIDRO
            z = prof + e / 2
            vidro = (x + f, x + wd - f, py0 + f, py1 - f, z - 2, z + 2)
            pc.add("porta", *vidro, folha=c.folha, **meta)
            pc.add("perfil-porta", x, x + wd, py0, py1, prof, prof + e, **meta)
        elif r > 0 and (cantos is None or cantos):
            contorno = ret_arred(x, x + wd, py0, py1, max(1, r - 2), 8, cantos)
            pc.solido("porta", extrudar_z(contorno, prof, prof + e), folha=c.folha, **meta)
        elif c.folha == "chapa" and tem_miolo(ac):
            ret = (x, x + wd, py0, py1)
            _quadro_miolo(pc, ac, ret, prof, e, "porta", "quadro-porta", **meta)
        else:
            shaker = ac.frente == "shaker" and c.folha == "chapa"
            pc.add("porta", x, x + wd, py0, py1, prof, prof + e, moldura=shaker, **meta)
        for k in range(c.dobradicas):
            pc.add("dobradica", *_dobradica(c, k, x, wd, py0, py1, prof, e, margem), **meta)
        if pux.forma != "toque":
            cima = c.lado == "cima"
            desce = c.lado == "baixo"
            borda = _borda_do_puxador(c.lado)
            sc = (
                wd / 2
                if cima or desce
                else altura_puxador(c0.y, c0.altura, py0, py1 - py0, _comp(pux))
            )
            for g, pts in pecas_puxador(pux, wd, py1 - py0, borda, sc, False):
                pc.solido(g, [(x + u, py0 + v, prof + e + t) for u, v, t in pts], **meta)


def _borda_do_puxador(lado: str | None) -> str:
    """Borda da folha em que o puxador fica: a oposta ao lado que gira."""
    return {"cima": "baixo", "baixo": "cima", "esquerda": "dir"}.get(lado or "", "esq")


def _comp(pux: ModeloPuxador) -> float:
    """Comprimento do puxador ao longo da porta, para a posição automática."""
    return pux.comprimento if pux.forma == "sobreposto" and pux.entre_furos > 0 else pux.altura


def _quadro_miolo(
    pc: _Pecas,
    ac: Acabamento,
    ret: tuple,
    z: float,
    e: float,
    g_miolo: str,
    g_quadro: str,
    **meta,
) -> None:
    """Moldura de 4 réguas com miolo (palhinha, vidro, perfurada) num rebaixo por trás."""
    x0, x1, y0, y1 = ret
    w = min(modelo_moldura(ac).larg or 65, (x1 - x0) / 2 - 20, (y1 - y0) / 2 - 20)
    th = {"palhinha": 2, "vidro": 4, "perfurado": 6}.get(ac.miolo, 3)
    zm = max(2, e - 10 - th)
    miolo = (x0 + w - 8, x1 - w + 8, y0 + w - 8, y1 - w + 8, z + zm, z + zm + th)
    pc.add(g_miolo, *miolo, miolo=ac.miolo, **meta)
    for k, (rx0, rx1, ry0, ry1) in enumerate(
        (
            (x0, x0 + w, y0, y1),
            (x1 - w, x1, y0, y1),
            (x0 + w, x1 - w, y0, y0 + w),
            (x0 + w, x1 - w, y1 - w, y1),
        )
    ):
        regua = "montante" if k < 2 else "travessa"
        pc.add(g_quadro, rx0, rx1, ry0, ry1, z, z + e, regua=regua, **meta)


def _caixa_dobradica(ov: float) -> tuple[float, float, float, float, float, float]:
    """Caixa da dobradiça de caneco 35 mm fechada, nas coordenadas da dobradiça."""
    xs = (0, 9, 4, 13, 5, ov + 2, -ov + 30, -ov + 14, -ov + 16, -ov + 29, -ov + 5, -ov + 40)
    return min(xs), max(xs), -26, 26, -60, 0


def _margem_dobradica(c: ConfigPorta, i: int, n: int, r: float) -> float:
    """Distância da 1ª dobradiça à ponta: 100 mm (80 no basculante) ou depois do canto curvo."""
    base = 80 if c.lado == "cima" else 100
    na_curva = r > 0 and (
        c.lado == "cima"
        or (i == 0 and c.lado == "esquerda")
        or (i == n - 1 and c.lado == "direita")
    )
    return max(base, r + 50) if na_curva else base


def _dobradica(
    c: ConfigPorta,
    k: int,
    x: float,
    wd: float,
    py0: float,
    py1: float,
    prof: float,
    e: float,
    margem: float,
) -> tuple[float, float, float, float, float, float]:
    """Caixa da k-ésima dobradiça da porta, a partir das pontas ou na altura escolhida."""
    hx0, hx1, hy0, hy1, hz0, hz1 = _caixa_dobradica(e - 2)
    dob, alt = c.dobradicas, py1 - py0
    if c.lado == "cima":
        m = min(margem, wd / 2 - 1)
        xx = x + wd / 2 if dob == 1 else x + m + (wd - 2 * m) * k / (dob - 1)
        by = py1 - (e - 2)
        return xx + hy0, xx + hy1, by - hx1, by - hx0, prof + hz0, prof + hz1
    m = min(margem, alt / 2 - 1)
    if c.alturas_dobradicas and len(c.alturas_dobradicas) == dob:
        yy = py0 + c.alturas_dobradicas[k]
    else:
        yy = py0 + alt / 2 if dob == 1 else py0 + m + (alt - 2 * m) * k / (dob - 1)
    if c.lado == "esquerda":
        bx = x + e - 2
        return bx + hx0, bx + hx1, yy + hy0, yy + hy1, prof + hz0, prof + hz1
    bx = x + wd - (e - 2)
    return bx - hx1, bx - hx0, yy + hy0, yy + hy1, prof + hz0, prof + hz1


def _portas_correr(pc: _Pecas, el: Caixa, pux: ModeloPuxador) -> None:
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
        _folha_correr(pc, el, i, (x, x + wd, py0, py1), z0, e)
        if pux.forma == "toque":
            continue
        borda = "dir" if i == n - 1 and n > 1 else "esq"
        sc = altura_puxador(el.y, alt, py0, py1 - py0, _comp(pux))
        for g, pts in pecas_puxador(pux, wd, py1 - py0, borda, sc, False):
            pc.solido(g, [(x + u, py0 + v, z0 + e + t) for u, v, t in pts], porta=i + 1)


def _folha_correr(pc: _Pecas, el: Caixa, i: int, ret: tuple, z0: float, e: float) -> None:
    """Folha de correr de vidro, com moldura e miolo, com moldura shaker ou lisa."""
    vidro = i < len(el.folhas_correr) and el.folhas_correr[i] == "vidro"
    if vidro:
        pc.add("porta", *ret, z0, z0 + e, porta=i + 1, folha="vidro")
    elif tem_miolo(el):
        _quadro_miolo(pc, el, ret, z0, e, "porta", "quadro-porta", porta=i + 1)
    else:
        pc.add("porta", *ret, z0, z0 + e, porta=i + 1, moldura=el.frente == "shaker")


def _pecas_porta(el: Porta, pux: ModeloPuxador) -> list[Peca]:
    """Porta avulsa: a mesma porta sobreposta de uma caixa, sem a caixa."""
    pc = _Pecas()
    corpo = _Porta(el.largura + 4, el.altura + 4, 0, el.espessura, 0, el.y)
    _portas_giro(pc, corpo, configs_portas(el.config_portas, 1, el), el, pux, 0)
    return [_deslocar(p, -2, -2, 0) for p in pc.lista]


def _deslocar(p: Peca, dx: float, dy: float, dz: float) -> Peca:
    """Move a peça."""
    return replace(
        p, x0=p.x0 + dx, x1=p.x1 + dx, y0=p.y0 + dy, y1=p.y1 + dy, z0=p.z0 + dz, z1=p.z1 + dz
    )


def _pecas_gaveteiro(el: Gaveteiro, pux: ModeloPuxador) -> list[Peca]:
    """Caixa sem divisórias nem prateleiras, o LED e as gavetas no padrão de mercado."""
    pc = _Pecas()
    _corpo_caixa(pc, el, 0, 0)
    _led(pc, el, 0)
    _gavetas(pc, el, el.largura, el.altura, el.espessura, el.rodape, pux)
    return pc.lista


def _gavetas(
    pc: _Pecas,
    el: Gaveteiro | Gavetas,
    largura: float,
    alt: float,
    e: float,
    r: float,
    pux: ModeloPuxador,
) -> None:
    """Frentes com 3 mm entre si, caixa da gaveta em 15 mm e trilho a 37 mm da base da frente."""
    prof, g, trilho = el.profundidade, el.gavetas, el.trilho
    hf = (alt - r - 4 - 3 * (g - 1)) / g
    tl = max((t for t in TRILHOS_GAVETA if t <= prof - 10), default=0)
    folga = 21 if trilho == "oculto" else 12.5
    altura_caixa, t = max(60, hf - 40), 15
    for k in range(g):
        y0, sai = r + 2 + k * (hf + 3), {"gaveta": k + 1}
        ret = (2, largura - 2, y0, y0 + hf)
        if tem_miolo(el):
            _quadro_miolo(pc, el, ret, prof, e, "frente", "quadro-frente", **sai)
        else:
            moldura = el.frente == "shaker"
            pc.add("frente", 2, largura - 2, y0, y0 + hf, prof, prof + e, moldura=moldura, **sai)
        if pux.forma != "toque":
            for gp, pts in pecas_puxador(
                pux, largura - 4, hf, "cima", (largura - 4) / 2, pux.onde == "centro"
            ):
                pc.solido(gp, [(2 + u, y0 + v, prof + e + w) for u, v, w in pts], **sai)
        if tl <= 0:
            continue
        xb0, xb1, yb, z0 = e + folga, largura - e - folga, y0 + 12, prof - 2 - tl
        y1, zf = yb + altura_caixa, prof - 2
        em_u = isinstance(el, Gaveteiro) and el.sifao and k == g - 1
        if em_u:
            y1 = max(yb + 80, min(y1, alt - e - 170))
        pc.add("gav-lateral", xb0, xb0 + t, yb, y1, z0, zf, **sai)
        pc.add("gav-lateral", xb1 - t, xb1, yb, y1, z0, zf, **sai)
        if not em_u:
            pc.add("gav-traseira", xb0 + t, xb1 - t, yb, y1, z0, z0 + t, **sai)
        pc.add("gav-traseira", xb0 + t, xb1 - t, yb, y1, zf - t, zf, **sai)
        if em_u:
            _caixa_em_u(pc, (xb0, xb1, yb, y1, z0, zf), t, sai, fundo_do_elemento(el))
        else:
            fundo_da_gaveta(
                pc.add, fundo_do_elemento(el), (xb0 + t, xb1 - t, z0 + t, zf - t), yb, **sai
            )
        if trilho == "oculto":
            for x in (xb0 + 4, xb1 - 30):
                pc.add("trilho", x, x + 26, yb - 10, yb, z0, zf, **sai)
        else:
            ty = y0 + 37
            for a0, a1 in ((e, e + folga), (largura - e - folga, largura - e)):
                pc.add("trilho", a0, a1, ty - 22.5, ty + 22.5, z0, zf, **sai)


def _caixa_em_u(pc: _Pecas, caixa: tuple, t: float, sai: dict, fundo: dict) -> None:
    """Traseira e fundo da gaveta em U: recorte no meio, atrás, para o sifão passar."""
    xb0, xb1, yb, y1, z0, zf = caixa
    cx = (xb0 + xb1) / 2
    wn, dn = min(220, (xb1 - xb0) / 3), min(220, (zf - z0) / 2)
    a, b, zn = cx - wn / 2, cx + wn / 2, z0 + dn
    pc.add("gav-traseira", xb0 + t, a - t, yb, y1, z0, z0 + t, **sai)
    pc.add("gav-traseira", b + t, xb1 - t, yb, y1, z0, z0 + t, **sai)
    pc.add("gav-lateral", a - t, a, yb, y1, z0, zn + t, **sai)
    pc.add("gav-lateral", b, b + t, yb, y1, z0, zn + t, **sai)
    pc.add("gav-traseira", a, b, yb, y1, zn, zn + t, **sai)
    fundo_da_gaveta(pc.add, fundo, (xb0 + t, a - t, z0 + t, zf - t), yb, (1, 0, 1, 1), **sai)
    fundo_da_gaveta(pc.add, fundo, (b + t, xb1 - t, z0 + t, zf - t), yb, (0, 1, 1, 1), **sai)
    fundo_da_gaveta(pc.add, fundo, (a - t, b + t, zn + t, zf - t), yb, (0, 0, 1, 1), **sai)


def _fim_do_calco(prof: float) -> float:
    """Fundo em que termina o calço: a gaveta fica 38 mm atrás da porta e ele para na dobradiça."""
    return prof + 38 - FUNDO_DOBRADICA


def _pecas_bandejas(el: Gavetas) -> list[Peca]:
    """Prateleiras deslizantes: calço que passa da dobradiça, corrediça e bandeja de borda baixa."""
    pc, prof, t = _Pecas(), el.profundidade, 15
    x0, x1 = CALCO, el.largura - CALCO
    tl = max((c for c in TRILHOS_GAVETA if c <= prof - 10), default=0)
    z0, passo = prof - tl, (el.altura + 3) / el.gavetas
    xb0, xb1 = x0 + 12.5, x1 - 12.5
    for k in range(el.gavetas):
        y0, sai = k * passo, {"gaveta": k + 1}
        yb, ya = y0 + 12, y0 + 72
        for a0, a1 in ((0, x0), (x1, el.largura)):
            pc.add("calco", a0, a1, yb, ya, z0, _fim_do_calco(prof), **sai)
        pc.add("gav-frente", x0 + 2, x1 - 2, yb, yb + 90, prof, prof + 18, **sai)
        pc.add("gav-lateral", xb0, xb0 + t, yb, ya, z0, prof, **sai)
        pc.add("gav-lateral", xb1 - t, xb1, yb, ya, z0, prof, **sai)
        pc.add("gav-traseira", xb0 + t, xb1 - t, yb, ya, z0, z0 + t, **sai)
        fundo_da_gaveta(pc.add, fundo_do_elemento(el), (xb0 + t, xb1 - t, z0 + t, prof), yb, **sai)
        for a0, a1 in ((x0, xb0), (xb1, x1)):
            pc.add("trilho", a0, a1, y0 + 14.5, y0 + 59.5, z0, prof, **sai)
    return pc.lista


def _pecas_gavetas_internas(el: Gavetas, pux: ModeloPuxador) -> list[Peca]:
    """Gavetas atrás da porta: um calço de cada lado, para sair sem bater na dobradiça."""
    pc, larg, fim = _Pecas(), el.largura, _fim_do_calco(el.profundidade)
    _gavetas(pc, el, larg - 2 * CALCO + 36, el.frente_y1 - el.frente_y0 + 4, 18, 0, pux)
    x0, x1 = max(el.frente_x0, CALCO + 2), min(el.frente_x1, larg - CALCO - 2)
    z0 = min(min(p.z0 for p in pc.lista), fim - 100)
    pecas = [_deslocar(p, CALCO - 18, el.frente_y0 - 2, 0) for p in pc.lista]
    calcos = _Pecas()
    for a0, a1 in ((0, CALCO), (larg - CALCO, larg)):
        calcos.add("calco", a0, a1, el.frente_y0, el.frente_y1, z0, fim)
    lisa = el.frente == "lisa"
    return calcos.lista + [
        replace(p, x0=x0, x1=x1) if p.g == "frente" and lisa else p for p in pecas
    ]


def _pecas_gavetas(el: Gavetas, pux: ModeloPuxador) -> list[Peca]:
    """Gavetas num vão de chapas: as do gaveteiro sem a caixa, com a frente sobreposta ao vão."""
    if el.bandeja:
        return _pecas_bandejas(el)
    if el.interna:
        return _pecas_gavetas_internas(el, pux)
    pc = _Pecas()
    _gavetas(pc, el, el.largura + 36, el.frente_y1 - el.frente_y0 + 4, 18, 0, pux)
    pecas = [_deslocar(p, -18, el.frente_y0 - 2, 0) for p in pc.lista]
    lisa = el.frente == "lisa"
    return [
        replace(p, x0=el.frente_x0, x1=el.frente_x1) if p.g == "frente" and lisa else p
        for p in pecas
    ]


PE_METALON = 100


def metalon_na_parede(el: Metalon) -> bool:
    """Estrutura presa na parede : começa na prateleira de baixo, sem pés nem sapatas."""
    return el.pendurado or el.y > PE_METALON


def niveis_metalon(el: Metalon) -> tuple[list[float], float]:
    """Alturas das travessas (da base) e espessura da prateleira da estrutura de piso ou parede."""
    e = 8 if el.mat_prat == "vidro" else el.espessura
    base = 0.0 if metalon_na_parede(el) else float(PE_METALON)
    topo = el.altura - e - el.tubo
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
