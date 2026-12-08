"""Linha de cozinha: gera os móveis encostados na parede do fundo, da esquerda para a direita.

Pés ou rodapé, balcões com tampo de pedra contínuo e cuba, fogão e geladeira em vão com o
aparelho centralizado, aéreos com LED, coifa sobre o fogão e torre quente por andares.
"""

from typing import Any

from pydantic import TypeAdapter

from app.modules.montador.dtos.cozinha import Andar, LinhaCozinha, ModuloLinha
from app.modules.montador.dtos.projeto import Ambiente, Elemento, Projeto
from app.modules.montador.services.aparelhos import MEDIDAS_PADRAO, arred
from app.modules.montador.services.geometria import pecas_do_elemento

ANDARES_PADRAO = (
    Andar(t="porta", A=700),
    Andar(t="forno", A=450),
    Andar(t="micro", A=450),
    Andar(t="basculante", A=0),
)
NOMES_MOVEIS = {
    "m1": "Torre quente",
    "m2": "Balcões",
    "m3": "Fogão",
    "m4": "Geladeira",
    "m5": "Aéreos",
}
SEM_TEXTURA = {
    "ap-corpo",
    "ap-porta",
    "ap-escuro",
    "ap-vidro",
    "ap-inox",
    "ap-pe",
    "ap-madeira",
    "ap-luz",
    "ap-borracha",
    "ap-visor",
    "ap-tecido",
    "ap-garrafa",
    "ap-lacre",
    "ap-papel",
    "cooktop",
    "queimador",
    "cuba",
    "led",
    "dobradica",
    "trilho",
    "rodabanca",
    "rev-tijolo",
    "rev-cimento",
    "ap-couro",
    "ap-tapete",
    "ap-tapete2",
}
BALCOES = {"portas", "pia", "gav"}
_elemento = TypeAdapter(Elemento)


def dob_recomendadas(altura_porta: float) -> int:
    """Dobradiças recomendadas pela altura da porta: 2, 3, 4 ou 5."""
    if altura_porta <= 900:
        return 2
    if altura_porta <= 1600:
        return 3
    return 4 if altura_porta <= 2200 else 5


def _portas(n: int, lado: str | None, altura: float) -> list[dict[str, Any]]:
    """Configuração das portas: lado de abertura e dobradiças pela altura."""
    return [
        {
            "lado": lado or ("esquerda" if i < n / 2 else "direita"),
            "dob": 2 if lado == "cima" else dob_recomendadas(altura),
        }
        for i in range(n)
    ]


class _Gerador:
    """Acumula os elementos da linha com ids e1, e2... e o x de cada módulo."""

    def __init__(self, linha: LinhaCozinha) -> None:
        """Lê alturas e acabamento e prepara as medidas que se repetem."""
        self.linha, self.alt, self.ac = linha, linha.alturas, linha.acab
        self.els: list[dict[str, Any]] = []
        self.pes = self.ac.base == "pes"
        self.yb = self.alt.pes if self.pes else 0
        self.rodape = 0 if self.pes else self.alt.pes
        self.prof = self.alt.prof_balcao
        self.prof_torre = self.alt.prof_balcao + 20

    def ad(self, **o: Any) -> None:
        """Acrescenta um elemento com o próximo id."""
        self.els.append({"id": f"e{len(self.els) + 1}", "z": 0, "rot": 0, **o})

    def caixa(self, **o: Any) -> None:
        """Caixa com uma prateleira, fundo e o puxador da linha."""
        base = {"tipo": "caixa", "e": 18, "D": 0, "N": 1, "R": 0, "fundo": True}
        self.ad(**(base | {"matCaixa": "mdf", "matPortas": "mdf", "puxModelo": self.ac.pux} | o))

    def gaveteiro(self, **o: Any) -> None:
        """Gaveteiro com trilho telescópico e o puxador da linha."""
        base = {"tipo": "gaveteiro", "e": 18, "trilho": "telescopico", "fundo": True}
        self.ad(**(base | {"matCaixa": "mdf", "matFrentes": "mdf", "puxModelo": self.ac.pux} | o))

    def torre(self, x: float, lg: float, mod: ModuloLinha) -> None:
        """Torre quente por andares; o último vai até o topo."""
        if self.pes:
            self.ad(
                movel="m1", tipo="pes", x=x, y=0, L=lg, A=self.alt.pes, P=self.prof_torre, diam=30
            )
        y, andares = self.yb, mod.andares or list(ANDARES_PADRAO)
        for j, a in enumerate(andares):
            ult, r0 = j == len(andares) - 1, self.rodape if j == 0 else 0
            alt = max(150, self.alt.topo - y if ult else arred(a.altura)) + r0
            self._andar(x, y, lg, alt, r0, a)
            y += alt

    def _andar(self, x: float, y: float, lg: float, alt: float, r0: float, a: Andar) -> None:
        """Um andar da torre: porta, basculante, gavetas, nicho ou nicho com aparelho."""
        pt = self.prof_torre
        if a.t in ("porta", "basculante"):
            lado = "cima" if a.t == "basculante" else "direita"
            n_prat = 1 if a.t == "porta" else 0
            cfg = _portas(1, lado, alt)
            self.caixa(movel="m1", x=x, y=y, L=lg, A=alt, P=pt, N=n_prat, n=1, R=r0, cfgPortas=cfg)
        elif a.t == "gavetas":
            self.gaveteiro(movel="m1", x=x, y=y, L=lg, A=alt, P=pt, R=r0, G=2)
        else:
            nicho = {"e": 18, "D": 0, "N": 1 if a.t == "nicho" else 0, "n": 0, "R": 0, "raio": 0}
            self.ad(
                movel="m1",
                tipo="nicho",
                x=x,
                y=y,
                L=lg,
                A=alt,
                P=pt,
                **nicho,
                fundo=True,
                matCaixa="mdf",
                nichoEscuro=self.ac.nicho_preto,
            )
            d = MEDIDAS_PADRAO.get(a.t)
            if d:
                ap = {"x": x + arred((lg - d["L"]) / 2), "y": y + 18, "z": pt - d["P"] - 20}
                medidas = {**d, "L": min(d["L"], lg - 60)}
                self.ad(movel="m1", tipo="aparelho", ap=a.t, **ap, **medidas)

    def balcao(self, x: float, lg: float, mod: ModuloLinha) -> None:
        """Balcão com portas, da pia ou gaveteiro, sobre pés ou rodapé."""
        if self.pes:
            self.ad(movel="m2", tipo="pes", x=x, y=0, L=lg, A=self.alt.pes, P=self.prof, diam=30)
        r, alt = self.rodape, self.alt.corpo + self.rodape
        if mod.tipo == "gav":
            self.gaveteiro(
                movel="m2", x=x, y=self.yb, L=lg, A=alt, P=self.prof, R=r, G=mod.gavetas or 2
            )
            return
        n = mod.portas or (2 if lg > 600 else 1)
        cfg = _portas(n, "direita" if n == 1 else None, self.alt.corpo)
        self.caixa(movel="m2", x=x, y=self.yb, L=lg, A=alt, P=self.prof, n=n, R=r, cfgPortas=cfg)

    def aparelho_no_vao(self, x: float, lg: float, ap: str, movel: str) -> None:
        """Fogão ou geladeira centralizado no vão."""
        d = MEDIDAS_PADRAO[ap]
        largura = min(d["L"], lg)
        self.ad(
            movel=movel,
            tipo="aparelho",
            ap=ap,
            x=x + arred((lg - largura) / 2),
            y=0,
            **{**d, "L": largura},
        )

    def aereo(self, x: float, lg: float, mod: ModuloLinha) -> None:
        """Aéreo em cima do módulo; sobre fogão e geladeira é baixo (400 mm) e basculante."""
        curto = mod.tipo in ("fogao", "geladeira")
        alt = 400 if curto else self.alt.aereo
        n = 1 if curto else (2 if lg > 600 else 1)
        lado = "cima" if curto else ("direita" if n == 1 else None)
        self.caixa(
            movel="m5",
            x=x,
            y=self.alt.topo - alt,
            L=lg,
            A=alt,
            P=self.alt.prof_aereo,
            N=0 if curto else 1,
            n=n,
            cfgPortas=_portas(n, lado, alt),
            led="nenhum" if curto else "embaixo",
            ledCor="neutra",
            ledAcion="interruptor",
        )
        if mod.tipo == "fogao":
            cl = min(600, lg - 100)
            self.ad(
                movel="m5",
                tipo="aparelho",
                ap="coifa",
                x=x + arred((lg - cl) / 2),
                y=self.alt.topo - alt - 100,
                L=cl,
                A=100,
                P=480,
            )

    def tampo(self, x0: float, x1: float, pias: list[float]) -> None:
        """Tampo de pedra contínuo sobre os balcões lado a lado, com a cuba na primeira pia."""
        self.ad(
            movel="m2",
            tipo="painel",
            x=x0,
            y=self.alt.pes + self.alt.corpo,
            L=x1 - x0,
            A=600,
            P=self.prof + 40,
            orient="horizontal",
            raio=0,
            cantos="todos",
            mat="pedra",
            pedra=self.ac.pedra,
            e=self.alt.tampo,
            borda="reta",
            rodabanca=0,
            cooktop=0,
            cuba="simples" if pias else "nenhum",
            cubaX=arred(pias[0] - x0) if pias else 0,
        )


def gerar_linha(linha: LinhaCozinha, ambiente: Ambiente, nome: str = "Cozinha") -> Projeto:
    """Monta a cozinha da linha como projeto: elementos, móveis e texturas."""
    g = _Gerador(linha)
    x, trechos, trecho = 0.0, [], None
    for mod in linha.mods:
        lg = max(100, arred(mod.largura))
        if mod.tipo in BALCOES:
            if trecho is None:
                trecho = [x, x, []]
                trechos.append(trecho)
            trecho[1] = x + lg
            if mod.tipo == "pia":
                trecho[2].append(x + lg / 2)
        else:
            trecho = None
        if mod.tipo == "torre":
            g.torre(x, lg, mod)
        elif mod.tipo in BALCOES:
            g.balcao(x, lg, mod)
        elif mod.tipo == "fogao":
            g.aparelho_no_vao(x, lg, "fogao", "m3")
        elif mod.tipo == "geladeira":
            g.aparelho_no_vao(x, lg, "geladeira", "m4")
        if mod.aereo and mod.tipo not in ("torre", "livre"):
            g.aereo(x, lg, mod)
        x += lg
    for x0, x1, pias in trechos:
        g.tampo(x0, x1, pias)
    moveis = [
        {"id": mid, "nome": n}
        for mid, n in NOMES_MOVEIS.items()
        if any(e["movel"] == mid for e in g.els)
    ]
    return Projeto.model_validate(
        {
            "nome": nome,
            "amb": ambiente,
            "moveis": moveis,
            "elementos": g.els,
            "ov": texturizar(g.els, linha.acab.tex),
        }
    )


def texturizar(els: list[dict[str, Any]], tex: str) -> dict[str, dict[str, str]]:
    """Textura única em toda peça de móvel; aparelhos, pedra, LED e ferragens ficam de fora."""
    ov: dict[str, dict[str, str]] = {}
    for bruto in els:
        el = _elemento.validate_python(bruto)
        if getattr(el, "mat", None) == "pedra":
            continue
        escuro = getattr(el, "nicho_escuro", False)
        for p in pecas_do_elemento(el):
            if p.g in SEM_TEXTURA or p.g.startswith("gav-"):
                continue
            ov[f"{el.id}/{p.id}"] = {"tex": "preto-tx" if escuro else tex}
    return ov
