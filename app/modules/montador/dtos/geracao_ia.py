"""Contratos da geração do ambiente com IA: resumo da planta na ida, plano de peças na volta."""

from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.ambientes import Estilo
from app.modules.montador.dtos.base import Contrato
from app.modules.montador.dtos.projeto import TipoComodo

Texto = Annotated[str, Field(pattern=r"^[^<>\x00-\x08\x0b-\x1f]*$")]
Letra = Annotated[str, Field(pattern=r"^[A-Z]{1,2}$")]
Milimetros = Annotated[int, Field(ge=0, le=1_000_000)]
Faixa = tuple[Milimetros, Milimetros]
PecaIa = Literal[
    "guarda_roupa",
    "cama_casal",
    "cama_solteiro",
    "escrivaninha",
    "parede_tv",
    "estante",
    "cozinha",
    "closet",
    "gabinete",
    "lavanderia",
    "estante_metalon",
]


class AberturaResumo(Contrato):
    """Porta, janela ou vão na parede, medido do canto esquerdo olhando de dentro."""

    tipo: Literal["porta", "correr", "janela", "vao"]
    inicio: Milimetros
    largura: Annotated[int, Field(gt=0, le=100_000)]


class ParedeResumo(Contrato):
    """Parede do cômodo com o que tem nela e os trechos livres para móvel baixo e alto."""

    letra: Letra
    comprimento: Annotated[int, Field(gt=0, le=1_000_000)]
    diagonal: bool
    aberturas: Annotated[list[AberturaResumo], Field(max_length=20)] = []
    pontos: Annotated[
        list[
            Literal[
                "tomada", "interruptor", "luz", "agua", "quente", "esgoto", "gas", "ar", "quadro"
            ]
        ],
        Field(max_length=9),
    ] = []
    livre_baixo: Annotated[list[Faixa], Field(max_length=20)] = []
    livre_alto: Annotated[list[Faixa], Field(max_length=20)] = []


class ResumoPlanta(Contrato):
    """Planta resumida que vai para a IA: só medidas, sem nada do cliente."""

    pe_direito: Annotated[int, Field(ge=1000, le=10_000)]
    paredes: Annotated[list[ParedeResumo], Field(min_length=3, max_length=40)]
    colunas: Annotated[int, Field(ge=0, le=50)] = 0


class OpcoesPeca(Contrato):
    """Escolhas da peça; vazio deixa a regra do gerador decidir."""

    correr: bool | None = None
    vidro: bool | None = None
    ripada: bool | None = None
    nichos: bool | None = None
    palhinha: bool | None = None


class PecaPlano(Contrato):
    """Uma peça do plano: qual, em que parede, onde começa, largura, opções e o porquê."""

    peca: PecaIa
    parede: Letra
    inicio_mm: Milimetros
    largura_mm: Annotated[int, Field(ge=300, le=20_000)]
    opcoes: OpcoesPeca = OpcoesPeca()
    porque: Annotated[Texto, Field(max_length=200)] = ""


class PlanoIa(Contrato):
    """Plano do ambiente devolvido pela IA; o gerador do front monta as peças a partir dele."""

    resumo: Annotated[Texto, Field(max_length=300)] = ""
    pecas: Annotated[list[PecaPlano], Field(max_length=12)]


class PedidoGeracaoIa(Contrato):
    """Pedido de geração: planta resumida, tipo, estilo, o pedido e o retorno da vez anterior."""

    planta: ResumoPlanta
    tipo: TipoComodo
    estilo: Estilo
    pedido: Annotated[Texto, Field(max_length=500)] = ""
    ajuste: Annotated[Texto, Field(max_length=300)] = ""
    plano_anterior: PlanoIa | None = None
    avisos: Annotated[list[Annotated[Texto, Field(max_length=200)]], Field(max_length=20)] = []


class RespostaGeracaoIa(Contrato):
    """Plano pronto, peças descartadas pela conferência do back e gerações que restam hoje."""

    plano: PlanoIa
    descartadas: list[str]
    modelo: str
    restantes_hoje: int
