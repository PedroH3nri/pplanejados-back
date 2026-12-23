"""Contratos do cálculo de produção: estoque de chapas, plano de corte, custo e preço."""

from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.projeto import Contrato, Identificador, Projeto

MaterialChapa = Literal["mdf", "mdp", "compensado", "hdf", "flexivel"]
Dinheiro = Annotated[float, Field(ge=0, le=10_000_000)]


class ItemEstoque(Contrato):
    """Chapa inteira ou retalho no estoque (no sistema vem do módulo de estoque)."""

    id: Identificador
    tipo: Literal["chapa", "retalho"]
    mat: MaterialChapa
    esp: Annotated[float, Field(gt=0, le=100)]
    tex: Identificador = "padrao"
    largura: Annotated[float, Field(gt=0, le=5000)] = Field(alias="L")
    altura: Annotated[float, Field(gt=0, le=5000)] = Field(alias="A")
    qtd: Annotated[int, Field(ge=0, le=1000)] = 1
    local: Annotated[str, Field(max_length=80)] = ""


class ParametrosCusto(Contrato):
    """Valores da tela de custo: fita, mão de obra, frete, margem e indicação."""

    fita: Literal["045", "1"] = "045"
    valor_hora: Dinheiro = Field(45, alias="valorHora")
    hora_instalacao: Dinheiro | None = Field(None, alias="horaInstalacao")
    recorte: Dinheiro | None = None
    instalacao_h: Annotated[float, Field(ge=0, le=1000)] = Field(4, alias="instalacaoH")
    frete: Dinheiro = 150
    outros: Dinheiro = 0
    margem: Annotated[float, Field(ge=0, le=90)] = 35
    minima: Annotated[float, Field(ge=0, le=90)] = 25
    indicacao: Annotated[float, Field(ge=0, le=50)] = 0


class PedidoCalculo(Contrato):
    """Projeto e opções do cálculo (estoque e parâmetros de custo)."""

    projeto: Projeto
    estoque: Annotated[list[ItemEstoque], Field(max_length=2000)] = []
    usar_estoque: bool = Field(True, alias="usarEstoque")
    parametros: ParametrosCusto = ParametrosCusto()


class PecaCorte(Contrato):
    """Peça em chapa na lista de corte: código P01.., medidas, material e fita de borda."""

    n: int
    id: str
    el: str
    g: str
    nome: str
    el_nome: str
    mat: MaterialChapa
    esp: float
    tex: str
    c: float
    l: float  # noqa: E741 (largura da peça, como no protótipo e na etiqueta)
    girar: bool
    fita: float
    fita_txt: str


class PosicaoCorte(Contrato):
    """Onde a peça n fica na chapa (mm a partir do canto, já com o refilo)."""

    n: int
    x: float
    y: float
    w: float
    h: float


class ChapaCorte(Contrato):
    """Chapa usada no plano: nova (comprar), inteira do estoque ou retalho."""

    origem: Literal["comprar", "chapa", "retalho"]
    sid: str | None = None
    local: str = ""
    largura: float = Field(alias="L")
    altura: float = Field(alias="A")
    aprov: float
    sobras: list[tuple[float, float]]
    pos: list[PosicaoCorte]


class GrupoCorte(Contrato):
    """Peças do mesmo material, espessura e textura e as chapas onde elas saem."""

    k: str
    mat: MaterialChapa
    esp: float
    tex: str
    pecas: list[int]
    nao_cabe: list[int]
    chapas: list[ChapaCorte]


class ItemFerragem(Contrato):
    """Ferragem ou parafuso do móvel, somado por nome."""

    nome: str
    qtd: float
    un: str
    obs: str = ""


class LinhaCusto(Contrato):
    """Linha do custo: grupo, quantidade, preço unitário e total."""

    grupo: str
    nome: str
    qtd: float
    un: str
    unit: float
    total: float


class Preco(Contrato):
    """Custo, preço de venda, indicação, lucro e margem final do móvel."""

    custo: float
    preco: float
    indicacao: float
    lucro: float
    margem_final: float
    abaixo_minima: bool
    horas_marcenaria: float


class Calculo(Contrato):
    """Resultado do cálculo: lista de corte, plano, ferragens, custo e preço."""

    pecas: list[PecaCorte]
    plano: list[GrupoCorte]
    ferragens: list[ItemFerragem]
    linhas: list[LinhaCusto]
    preco: Preco
