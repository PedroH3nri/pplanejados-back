"""Lista de corte e plano de corte em faixas (guilhotina), usando primeiro o estoque.

Segue o protótipo aprovado: serra de 4 mm, refilo de 10 mm, madeirado não gira (veio),
retalhos antes de chapas inteiras e sobras de pelo menos 300 × 200 mm voltando ao estoque.
"""

from dataclasses import dataclass, field
from math import pi

from app.modules.montador.dtos.calculo import (
    ChapaCorte,
    GrupoCorte,
    ItemEstoque,
    PecaCorte,
    PosicaoCorte,
)
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.projeto import (
    Caixa,
    CaixaBase,
    Elemento,
    Gavetas,
    Gaveteiro,
    Metalon,
    Painel,
    Porta,
    Projeto,
)
from app.modules.montador.services.aparelhos import arred
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO
from app.modules.montador.services.conexoes import nome_tipo
from app.modules.montador.services.geometria import Peca, corpo_de, pecas_do_elemento

SERRA, REFILO = 4, 10
SOBRA_MIN_L, SOBRA_MIN_A = 300, 200
CHAPAS_NOVAS = {
    "mdf": (2750, 1850),
    "mdp": (2750, 1850),
    "compensado": (2200, 1600),
    "hdf": (2750, 1850),
    "flexivel": (2750, 1850),
}
MATERIAIS_CHAPA = set(CHAPAS_NOVAS)
ESTOQUE_EXEMPLO = (
    ItemEstoque(id="s1", tipo="chapa", mat="mdf", esp=18, L=2750, A=1850, local="Depósito"),
    ItemEstoque(
        id="s2", tipo="retalho", mat="mdf", esp=18, L=1200, A=900, local="Prateleira de retalhos"
    ),
    ItemEstoque(
        id="s3", tipo="retalho", mat="mdf", esp=18, L=800, A=450, qtd=2,
        local="Prateleira de retalhos",
    ),
    ItemEstoque(
        id="s4", tipo="retalho", mat="hdf", esp=3, L=1300, A=900, local="Prateleira de retalhos"
    ),
    ItemEstoque(
        id="s5", tipo="chapa", mat="mdf", esp=18, tex="freijo", L=2750, A=1850, qtd=2,
        local="Depósito",
    ),
)  # fmt: skip
TUBOS = {"montante", "travessa-fr", "travessa-lat", "quadro-met", "barra-met"}
FERRAGENS = {
    "dobradica",
    "tubo-cabide",
    "suporte-cabide",
    "trilho",
    "puxador",
    "trilho-correr",
    "perfil-porta",
    "pistao",
}
FITA_4_LADOS = {"porta", "frente", "gav-frente", "painel", "prat-met"}
SEM_FITA = {"fundo", "gav-fundo", "canto"}
NOMES = {
    "ripa": "Ripa",
    "miolo-met": "Miolo da porta",
    "fundo-met": "Fundo",
    "lateral": "Lateral",
    "divisoria": "Divisória",
    "prateleira": "Prateleira",
    "rodape": "Rodapé",
    "fundo": "Fundo",
    "porta": "Porta",
    "quadro-porta": "Régua da moldura",
    "quadro-frente": "Régua da moldura",
    "prat-met": "Prateleira",
    "frente": "Frente",
    "gav-lateral": "Lateral",
    "gav-traseira": "Contrafrente ou traseira",
    "gav-fundo": "Fundo",
    "gav-frente": "Frente interna",
    "calco": "Calço da gaveta interna",
    "batente": "Batente da sapateira",
    "canto": "Canto arredondado",
}
NOMES_BANDEJA = {
    "gav-frente": "Frente",
    "gav-traseira": "Traseira",
    "calco": "Calço da corrediça",
}
NOMES_CHAPA = {
    "horizontal": "Chapa deitada",
    "lateral": "Chapa lateral",
    "vertical": "Chapa de frente",
    "inclinada": "Chapa inclinada",
}


def material_da_peca(el: Elemento, p: Peca) -> str:
    """Material de que a peça é feita (chapa, metalon, vidro, pedra, ferragem...)."""
    if p.miolo:
        return p.miolo
    if p.g.startswith(("ap-", "rev-")) or p.g in ("cooktop", "queimador", "cuba"):
        return "aparelho"
    if p.g in ("rodabanca", "saia"):
        return "pedra"
    if p.g == "painel" and isinstance(el, Painel):
        return el.mat
    if p.g in TUBOS:
        return "metalon"
    if p.g in FERRAGENS:
        return "ferragem"
    especiais = {"led": "led", "vidro-met": "vidro", "canto": "flexivel", "recorte": "usinagem"}
    if p.g in especiais:
        return especiais[p.g]
    if p.g == "porta" and p.folha in ("vidro", "espelho"):
        return p.folha
    return _material_chapa(el, p)


def _material_chapa(el: Elemento, p: Peca) -> str:
    """Material das peças em chapa conforme o grupo e os campos do elemento."""
    if p.g == "fundo":
        return "hdf"
    if p.g == "gav-fundo":
        # fundo da gaveta pelo peso; a gaveta interna do roupeiro é de HDF
        if isinstance(el, Gaveteiro | Gavetas):
            return "hdf" if el.fundo_gav == "hdf3" else "mdf"
        return "hdf"
    if p.g in ("frente", "quadro-frente", "gav-frente") and isinstance(el, Gaveteiro | Gavetas):
        return el.mat_frentes
    if p.g in ("porta", "quadro-porta") and isinstance(el, Caixa | Porta):
        return el.mat_portas
    if p.g == "prat-met" and isinstance(el, Metalon):
        return el.mat_prat
    if p.g == "ripa" and isinstance(el, Painel):
        return el.mat
    if isinstance(el, CaixaBase) and not p.g.startswith("gav-"):
        return el.mat_caixa
    return "mdf"


def _texturas_madeira(texturas: tuple[Textura, ...]) -> set[str]:
    """Ids das texturas madeiradas (a peça não gira no plano por causa do veio)."""
    return {t.id for t in texturas if t.tipo == "madeira"}


def nome_elemento(projeto: Projeto, el: Elemento) -> str:
    """Nome do elemento como no montador (Caixa em chapa 2, Gaveteiro...)."""
    nome = nome_tipo(el)
    mesmos = [o for o in projeto.elementos if nome_tipo(o) == nome]
    return f"{nome} {mesmos.index(el) + 1}" if len(mesmos) > 1 else nome


def _numero(p: Peca) -> int:
    """Número da peça dentro do grupo (lateral-2 dá 2)."""
    return int(p.id.rsplit("-", 1)[1])


def nome_da_peca(el: Elemento, p: Peca, n_niveis: int = 0) -> str:
    """Nome da peça para a lista de corte e a etiqueta (Base, Tampo, Prateleira 2...)."""
    i = _numero(p)
    if p.g == "basetampo":
        return "Base" if i == 1 else "Tampo"
    if p.g == "prat-met" and n_niveis:
        return "Base" if i == 1 else "Tampo" if i == n_niveis else f"Prateleira {i - 1}"
    if p.g == "painel" and isinstance(el, Painel):
        return NOMES_CHAPA[el.orient]
    nome = NOMES.get(p.g, p.g)
    if getattr(el, "bandeja", False):
        return f"{NOMES_BANDEJA.get(p.g, nome)} da prateleira {p.gaveta}"
    return f"{nome} da gaveta {p.gaveta}" if p.gaveta else f"{nome} {i}"


def _fita(p: Peca, c: float, larg: float) -> tuple[float, str]:
    """Metros de fita de borda da peça (em mm) e a descrição dos lados."""
    if p.moldura:
        return 0, "sem fita (pintada)"
    if p.regua:
        return 2 * c, "2 lados (borda de fora e de dentro)"
    if p.g in SEM_FITA:
        return 0, "sem fita"
    if p.g in FITA_4_LADOS:
        return 2 * (c + larg), "4 lados"
    return c, "1 lado"


def lista_de_corte(
    projeto: Projeto,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
) -> list[PecaCorte]:
    """Todas as peças em chapa do projeto, numeradas P01.., com medidas, textura e fita."""
    madeira, out = _texturas_madeira(texturas), []
    for el in projeto.elementos:
        n_niveis = _niveis(el)
        for p in pecas_do_elemento(el, puxadores):
            mat = material_da_peca(el, p)
            if mat not in MATERIAIS_CHAPA:
                continue
            comp, larg, esp = _medidas(el, p, mat)
            ov = projeto.ov.get(f"{el.id}/{p.id}")
            tex = ov.tex if ov else "padrao"
            fita, fita_txt = _fita(p, comp, larg)
            out.append(
                PecaCorte(
                    n=len(out) + 1,
                    id=p.id,
                    el=el.id,
                    g=p.g,
                    nome=nome_da_peca(el, p, n_niveis),
                    el_nome=nome_elemento(projeto, el),
                    mat=mat,
                    esp=esp,
                    tex=tex,
                    c=comp,
                    l=larg,
                    girar=tex not in madeira,
                    fita=fita,
                    fita_txt=fita_txt,
                )
            )
    return out


def _niveis(el: Elemento) -> int:
    """Quantidade de níveis de prateleira da estrutura de metalon de piso (0 nos outros)."""
    if isinstance(el, Metalon) and not el.suspenso:
        return el.prateleiras + 2
    return 0


def _medidas(el: Elemento, p: Peca, mat: str) -> tuple[float, float, float]:
    """Comprimento, largura e espessura da peça (o canto curvo é a chapa flexível aberta)."""
    if p.g == "canto" and isinstance(el, CaixaBase):
        return arred(corpo_de(el)), arred(pi / 2 * el.raio), 10
    if isinstance(el, Painel) and el.orient == "inclinada":
        lados = sorted((el.largura, el.profundidade), reverse=True)
        return arred(lados[0]), arred(lados[1]), 3 if mat == "hdf" else arred(el.espessura)
    d = sorted((p.x1 - p.x0, p.y1 - p.y0, p.z1 - p.z0), reverse=True)
    return arred(d[0]), arred(d[1]), 3 if mat == "hdf" else arred(d[2])


@dataclass
class _Faixa:
    """Faixa horizontal da chapa: começa em y, tem altura h e já está usada até x."""

    y: float
    h: float
    x: float


@dataclass
class _Chapa:
    """Chapa aberta durante o plano, com a área útil (sem refilo) e as peças posicionadas."""

    origem: str
    largura: float
    altura: float
    sid: str | None = None
    local: str = ""
    faixas: list[_Faixa] = field(default_factory=list)
    y_uso: float = 0
    pos: list[PosicaoCorte] = field(default_factory=list)

    @property
    def util_l(self) -> float:
        """Largura útil, descontado o refilo dos dois lados."""
        return self.largura - 2 * REFILO

    @property
    def util_a(self) -> float:
        """Altura útil, descontado o refilo dos dois lados."""
        return self.altura - 2 * REFILO

    def caber(self, p: PecaCorte) -> bool:
        """Põe a peça numa faixa existente ou abre uma faixa nova; diz se coube."""
        for fx in self.faixas:
            for w, h in _orientacoes(p):
                if fx.x + w <= self.util_l + 0.1 and h <= fx.h + 0.1:
                    self.pos.append(PosicaoCorte(n=p.n, x=REFILO + fx.x, y=REFILO + fx.y, w=w, h=h))
                    fx.x += w + SERRA
                    return True
        livre = self.util_a + 0.1 - self.y_uso
        opcoes = sorted(
            ((w, h) for w, h in _orientacoes(p) if w <= self.util_l and h <= livre),
            key=lambda o: o[1],
        )
        if not opcoes:
            return False
        w, h = opcoes[0]
        self.faixas.append(_Faixa(self.y_uso, h, w + SERRA))
        self.pos.append(PosicaoCorte(n=p.n, x=REFILO, y=REFILO + self.y_uso, w=w, h=h))
        self.y_uso += h + SERRA
        return True

    def fechar(self) -> ChapaCorte:
        """Calcula o aproveitamento e as sobras que voltam ao estoque como retalho."""
        area = sum(q.w * q.h for q in self.pos)
        sobras = [
            (arred(self.util_l - fx.x), arred(fx.h))
            for fx in self.faixas
            if self.util_l - fx.x >= SOBRA_MIN_L and fx.h >= SOBRA_MIN_A
        ]
        resto = self.util_a - self.y_uso
        if resto >= SOBRA_MIN_A and self.util_l >= SOBRA_MIN_L:
            sobras.append((arred(self.util_l), arred(resto)))
        return ChapaCorte(
            origem=self.origem,
            sid=self.sid,
            local=self.local,
            L=self.largura,
            A=self.altura,
            aprov=area / (self.largura * self.altura),
            sobras=sobras,
            pos=self.pos,
        )


def _orientacoes(p: PecaCorte) -> list[tuple[float, float]]:
    """Como a peça pode ir na chapa: deitada e, se não for madeirado, também em pé."""
    return [(p.c, p.l), (p.l, p.c)] if p.girar else [(p.c, p.l)]


def _fontes(estoque: list[ItemEstoque], mat: str, esp: float, tex: str) -> list[_Chapa]:
    """Chapas do estoque que servem ao grupo: retalhos primeiro, do menor para o maior."""
    itens = sorted(
        (s for s in estoque if s.mat == mat and s.esp == esp and s.tex == tex),
        key=lambda s: (s.tipo != "retalho", s.largura * s.altura),
    )
    return [
        _Chapa(s.tipo, s.largura, s.altura, sid=s.id, local=s.local)
        for s in itens
        for _ in range(s.qtd)
    ]


def medida_da_chapa_nova(
    estoque: list[ItemEstoque], mat: str, esp: float, tex: str, novas: dict
) -> tuple[float, float]:
    """Medida da chapa a comprar: a do produto cadastrado (mesmo sem saldo), senão a padrão."""
    chapas = [s for s in estoque if s.tipo == "chapa" and s.mat == mat and s.esp == esp]
    produto = next((s for s in chapas if s.tex == tex), None) or next(iter(chapas), None)
    return (produto.largura, produto.altura) if produto else novas.get(mat, (2750, 1850))


def plano_corte(
    pecas: list[PecaCorte],
    estoque: list[ItemEstoque],
    usar_estoque: bool = True,
    chapas_novas: dict[str, tuple[float, float]] = CHAPAS_NOVAS,
) -> list[GrupoCorte]:
    """Plano de corte por material, espessura e textura, usando primeiro o estoque."""
    grupos: dict[str, list[PecaCorte]] = {}
    for p in pecas:
        grupos.setdefault(f"{p.mat}|{numero_js(p.esp)}|{p.tex}", []).append(p)
    fonte = estoque if usar_estoque else []
    return [_plano_grupo(k, ps, fonte, chapas_novas, estoque) for k, ps in grupos.items()]


def numero_js(v: float) -> str:
    """Número como o JavaScript escreve (18 e não 18.0)."""
    return str(int(v)) if float(v).is_integer() else str(v)


def _plano_grupo(
    k: str,
    pecas: list[PecaCorte],
    estoque: list[ItemEstoque],
    novas: dict,
    cadastro: list[ItemEstoque],
) -> GrupoCorte:
    """Plano de um grupo: peças da maior para a menor, abrindo chapas quando não cabem."""
    mat, esp, tex = pecas[0].mat, pecas[0].esp, pecas[0].tex
    fontes = _fontes(estoque, mat, esp, tex)
    nl, na = medida_da_chapa_nova(cadastro, mat, esp, tex, novas)
    chapas: list[_Chapa] = []
    nao_cabe: list[int] = []
    ordem = sorted(pecas, key=lambda p: (-max(p.c, p.l), -p.c * p.l))
    for p in ordem:
        if not any(w <= nl - 2 * REFILO and h <= na - 2 * REFILO for w, h in _orientacoes(p)):
            nao_cabe.append(p.n)
            continue
        if any(c.caber(p) for c in chapas):
            continue
        while True:
            c = fontes.pop(0) if fontes else _Chapa("comprar", nl, na)
            chapas.append(c)
            if c.caber(p):
                break
            if c.origem == "comprar":
                chapas.pop()
                nao_cabe.append(p.n)
                break
    return GrupoCorte(
        k=k,
        mat=mat,
        esp=esp,
        tex=tex,
        pecas=[p.n for p in pecas],
        nao_cabe=nao_cabe,
        chapas=[c.fechar() for c in chapas],
    )
