"""Contrato da planta do cômodo: cantos do piso, aberturas, pilares, pontos e detalhes das paredes.

Tudo em milímetros. Os cantos vão no sentido horário visto de cima (x à direita, z para a frente);
a parede i vai do canto i ao seguinte. "Esquerda" é a de quem olha a parede de dentro do cômodo.
"""

from math import hypot
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.modules.montador.dtos.base import Contrato, Identificador

COORDENADA_MAXIMA = 1_000_000
MAXIMO_CANTOS = 40
TOLERANCIA = 1.0

Coordenada = Annotated[float, Field(ge=-COORDENADA_MAXIMA, le=COORDENADA_MAXIMA)]
Canto = Annotated[list[Coordenada], Field(min_length=2, max_length=2)]
Comprimento = Annotated[float, Field(gt=0, le=COORDENADA_MAXIMA)]
Distancia = Annotated[float, Field(ge=0, le=COORDENADA_MAXIMA)]
AlturaTeto = Annotated[float, Field(ge=500, le=10_000)]
IndiceParede = Annotated[int, Field(ge=0, lt=MAXIMO_CANTOS)]
Observacao = Annotated[str, Field(max_length=200)]


class NaParede(Contrato):
    """Algo preso numa parede: índice da parede e distância do canto esquerdo."""

    id: Identificador
    parede: IndiceParede
    x: Distancia


class Abertura(NaParede):
    """Porta, porta de correr, janela ou vão livre."""

    tipo: Literal["porta", "correr", "janela", "vao"]
    largura: Comprimento
    altura: Comprimento
    peitoril: Distancia = 0
    lado: Literal["esq", "dir"] = "esq"
    abre: Literal["dentro", "fora"] = "dentro"


class Pilar(NaParede):
    """Pilar encostado na parede, avançando para dentro do cômodo."""

    largura: Comprimento
    prof: Comprimento


class Coluna(Contrato):
    """Pilar solto no meio do cômodo, do chão ao teto, pelo centro (x, z) visto de cima."""

    id: Identificador
    x: Coordenada
    z: Coordenada
    formato: Literal["ret", "redonda"] = "ret"
    largura: Annotated[float, Field(ge=50, le=5_000)]
    prof: Annotated[float, Field(ge=50, le=5_000)]


def _alcance(o: NaParede) -> float:
    """Quanto o item passa do x: a largura (do canto) ou meia largura do ponto (do centro)."""
    if isinstance(o, Ponto):
        return o.meia_largura()
    return getattr(o, "largura", None) or 0


def _vazio(valor: object) -> bool:
    """Campo de peça sem valor: fica fora do JSON salvo, como nos pontos comuns."""
    return valor is None or valor is False


TipoPonto = Literal[
    "tomada", "interruptor", "luz", "agua", "quente", "esgoto", "gas", "ar", "quadro"
]
PecaHidraulica = Literal["vaso", "cuba", "box", "maquina", "tanque", "secadora", "aquecedor"]
LadoPonto = Annotated[float, Field(ge=10, le=3_000)]


class Ocupa(Contrato):
    """Quanto o ponto ocupa na parede (largura × altura), em volta do centro."""

    largura: LadoPonto
    altura: LadoPonto


class Ponto(NaParede):
    """Ponto de elétrica, hidráulica, gás ou ar, ou peça da hidráulica da obra, pelo centro.

    As peças (vaso, cuba, box, máquina, tanque, secadora, aquecedor) guiam o motor do banheiro e
    da lavanderia: o box tem largura e fundo, a cuba pode ser dupla, a máquina tem modelo e o
    tanque, largura.
    """

    tipo: TipoPonto | PecaHidraulica
    y: Distancia
    obs: Observacao = ""
    largura: Annotated[float | None, Field(ge=300, le=5_000, exclude_if=_vazio)] = None
    prof: Annotated[float | None, Field(ge=300, le=5_000, exclude_if=_vazio)] = None
    dupla: Annotated[bool, Field(exclude_if=_vazio)] = False
    modelo: Annotated[Literal["topo", "frontal", "torre"] | None, Field(exclude_if=_vazio)] = None
    ocupa: Annotated[Ocupa | None, Field(exclude_if=_vazio)] = None
    zona: Annotated[float | None, Field(ge=0, le=1_000, exclude_if=_vazio)] = None
    sai: Annotated[float | None, Field(ge=0, le=500, exclude_if=_vazio)] = None
    variante: Annotated[str | None, Field(max_length=40, exclude_if=_vazio)] = None

    def meia_largura(self) -> float:
        """Meia largura do ponto (pelo tamanho que ocupa) ou da peça (box, tanque)."""
        if self.ocupa is not None:
            return self.ocupa.largura / 2
        return (self.largura or 0) / 2

    @model_validator(mode="after")
    def checar_peca(self) -> Self:
        """Box precisa de largura e fundo; campos de peça e de tamanho só valem no item certo."""
        e_peca = self.tipo not in TipoPonto.__args__
        if e_peca and any(v is not None for v in (self.ocupa, self.zona, self.sai, self.variante)):
            raise ValueError("tamanho, zona morta e modelo do ponto não valem para peças")
        if self.ocupa is not None and self.y < self.ocupa.altura / 2 - TOLERANCIA:
            raise ValueError("o ponto passaria do chão")
        if self.tipo == "box" and (self.largura is None or self.prof is None):
            raise ValueError("box precisa de largura e fundo")
        if self.prof is not None and self.tipo != "box":
            raise ValueError("só o box tem fundo")
        if self.largura is not None and self.tipo not in ("box", "tanque"):
            raise ValueError("só o box e o tanque têm largura")
        if self.dupla and self.tipo != "cuba":
            raise ValueError("só a cuba pode ser dupla")
        if self.modelo is not None and self.tipo != "maquina":
            raise ValueError("só a máquina tem modelo")
        return self


class Detalhe(NaParede):
    """Viga ou rebaixo (altura descendo do teto), cano (do chão) ou revestimento (do chão)."""

    tipo: Literal["viga", "rebaixo", "cano", "revestimento"]
    largura: Comprimento
    altura: Comprimento


class MovelNaPlanta(Contrato):
    """Retrato de um móvel do montador visto de cima, desenhado na planta da proposta."""

    nome: Annotated[str, Field(min_length=1, max_length=80)]
    x0: Coordenada
    z0: Coordenada
    x1: Coordenada
    z1: Coordenada

    @model_validator(mode="after")
    def checar_medidas(self) -> Self:
        """O retângulo do móvel precisa ter largura e profundidade."""
        if self.x1 <= self.x0 or self.z1 <= self.z0:
            raise ValueError("móvel da planta sem largura ou profundidade")
        return self


class ParedeInterna(Contrato):
    """Parede interna (divisória do chão ao teto) desenhada como uma linha de cantos."""

    id: Identificador
    pontos: Annotated[list[Canto], Field(min_length=2, max_length=MAXIMO_CANTOS)]
    espessura: Annotated[float, Field(ge=50, le=600)] = 100

    @model_validator(mode="after")
    def checar_trechos(self) -> Self:
        """Cada trecho da parede interna precisa ter comprimento."""
        for a, b in zip(self.pontos, self.pontos[1:], strict=False):
            if hypot(b[0] - a[0], b[1] - a[1]) < 10:
                raise ValueError(f"{self.id} tem trecho com menos de 10 mm")
        return self


def _cruza(a, b, c, d) -> bool:
    """Os segmentos ab e cd se cruzam (sem contar ponta com ponta)."""

    def lado(p, q, r) -> float:
        """Sinal da volta p, q, r."""
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2, d3, d4 = lado(c, d, a), lado(c, d, b), lado(a, b, c), lado(a, b, d)
    return d1 * d2 < 0 and d3 * d4 < 0


def _no_poligono(cantos: list[list[float]], x: float, z: float) -> bool:
    """O ponto (x, z) está dentro do polígono do piso."""
    dentro, n = False, len(cantos)
    for i in range(n):
        (x0, z0), (x1, z1) = cantos[i], cantos[(i + 1) % n]
        if (z0 > z) != (z1 > z) and x < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
            dentro = not dentro
    return dentro


CorParede = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class Planta(Contrato):
    """Planta do cômodo: polígono do piso, pé-direito por canto e o que está nas paredes."""

    versao: Literal[1] = 1
    cantos: Annotated[list[Canto], Field(min_length=3, max_length=MAXIMO_CANTOS)]
    pe_direito: AlturaTeto = 2700
    alturas: Annotated[dict[IndiceParede, AlturaTeto], Field(max_length=MAXIMO_CANTOS)] = {}
    espessura: Annotated[float, Field(ge=50, le=600)] = 150
    aberturas: Annotated[list[Abertura], Field(max_length=100)] = []
    pilares: Annotated[list[Pilar], Field(max_length=50)] = []
    pontos: Annotated[list[Ponto], Field(max_length=300)] = []
    detalhes: Annotated[list[Detalhe], Field(max_length=100)] = []
    moveis: Annotated[list[MovelNaPlanta], Field(max_length=60)] = []
    internas: Annotated[list[ParedeInterna], Field(max_length=MAXIMO_CANTOS)] = []
    colunas: Annotated[list[Coluna], Field(max_length=20)] = []
    cor_parede: CorParede | None = Field(None, alias="corParede")
    cores_parede: Annotated[dict[IndiceParede, CorParede], Field(max_length=MAXIMO_CANTOS)] = Field(
        {}, alias="coresParede"
    )

    @model_validator(mode="after")
    def checar_planta(self) -> Self:
        """Polígono horário, sem parede zerada ou cruzada, e itens dentro das paredes."""
        n = len(self.cantos)
        comprimentos = [
            hypot(
                self.cantos[(i + 1) % n][0] - self.cantos[i][0],
                self.cantos[(i + 1) % n][1] - self.cantos[i][1],
            )
            for i in range(n)
        ]
        if min(comprimentos) < 10:
            raise ValueError("há parede com menos de 10 mm")
        area = sum(
            self.cantos[i][0] * self.cantos[(i + 1) % n][1]
            - self.cantos[(i + 1) % n][0] * self.cantos[i][1]
            for i in range(n)
        )
        if area <= 0:
            raise ValueError("os cantos precisam ir no sentido horário, vistos de cima")
        for i in range(n):
            for j in range(i + 2, n):
                if i == 0 and j == n - 1:
                    continue
                a, b = self.cantos[i], self.cantos[(i + 1) % n]
                if _cruza(a, b, self.cantos[j], self.cantos[(j + 1) % n]):
                    raise ValueError("há paredes se cruzando")
        if any(k >= n for k in self.cores_parede):
            raise ValueError("cor numa parede que não existe")
        if any(k >= n for k in self.alturas):
            raise ValueError("altura num canto que não existe")
        ids = [o.id for grupo in (*self._grupos(), self.internas, self.colunas) for o in grupo]
        if len(ids) != len(set(ids)):
            raise ValueError("há itens da planta com o mesmo id")
        for grupo in self._grupos():
            for o in grupo:
                if o.parede >= n:
                    raise ValueError(f"{o.id} está numa parede que não existe")
                fim = o.x + _alcance(o)
                if fim > comprimentos[o.parede] + TOLERANCIA:
                    raise ValueError(f"{o.id} passa do fim da parede")
                if isinstance(o, Ponto) and o.x - _alcance(o) < -TOLERANCIA:
                    raise ValueError(f"{o.id} passa do começo da parede")
        for pt in self.pontos:
            topo = pt.y + pt.ocupa.altura / 2 if pt.ocupa is not None else 0
            if topo > self._teto_minimo(pt) + TOLERANCIA:
                raise ValueError(f"{pt.id} passa do teto")
        for c in self.colunas:
            if not _no_poligono(self.cantos, c.x, c.z):
                raise ValueError(f"{c.id} está fora do cômodo")
        return self

    def _teto_minimo(self, pt: Ponto) -> float:
        """Teto mais baixo sob a largura do ponto (o teto pode ser inclinado entre os cantos)."""
        n = len(self.cantos)
        a, b = self.cantos[pt.parede], self.cantos[(pt.parede + 1) % n]
        comprimento = hypot(b[0] - a[0], b[1] - a[1])
        h0 = self.alturas.get(pt.parede, self.pe_direito)
        h1 = self.alturas.get((pt.parede + 1) % n, self.pe_direito)
        meia = pt.meia_largura()
        return min(
            h0 + (h1 - h0) * max(0.0, min(comprimento, x)) / comprimento
            for x in (pt.x - meia, pt.x + meia)
        )

    def _grupos(self) -> tuple[list, ...]:
        """Listas de itens presos nas paredes."""
        return (self.aberturas, self.pilares, self.pontos, self.detalhes)
