"""Contratos do orçamento e da biblioteca: retrato congelado, diferença de preço e móvel salvo."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Contrato, Projeto

AMBIENTES = ("Cozinha", "Banheiro", "Quarto", "Sala", "Lavanderia")
FOTO_MAXIMA = 2_000_000

CodigoOrcamento = Annotated[str, Field(pattern=r"^ORC-\d{4}-\d{3,6}$")]
Nome = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^<>\x00-\x1f]+$")]
Foto = Annotated[
    str, Field(max_length=FOTO_MAXIMA, pattern=r"^data:image/(png|jpeg);base64,[A-Za-z0-9+/=]+$")
]


class PedidoRetrato(PedidoCalculo):
    """Salvar o móvel no orçamento: item novo ou versão seguinte, ambiente, quantidade e foto."""

    orcamento: CodigoOrcamento
    item: Annotated[int, Field(ge=1)] | None = None
    nome: Nome
    ambiente: Nome = "Cozinha"
    quantidade: Annotated[int, Field(ge=1, le=50)] = 1
    foto: Foto | None = None


class ItemMaterial(Contrato):
    """Linha da lista de materiais congelada (quantidade já multiplicada pela do item)."""

    nome: str
    qtd: float
    un: str


class GrupoMateriais(Contrato):
    """Materiais de um grupo do custo (Chapas, Ferragens, Pedra...)."""

    nome: str
    itens: list[ItemMaterial]


class Retrato(Contrato):
    """Item do orçamento como ficou congelado: preço, custo, margem, medidas e materiais."""

    id: int
    orcamento: str
    item: int
    versao: int
    nome: str
    ambiente: str
    quantidade: int
    medidas: str
    preco_unitario: float
    preco_total: float
    custo_total: float
    margem_final: float
    abaixo_minima: bool
    materiais: list[GrupoMateriais]
    foto: str | None
    autor: str
    criado_em: datetime


class LinhaDiferenca(Contrato):
    """Linha do custo que mudou entre o retrato e os preços de hoje."""

    grupo: str
    nome: str
    antes: float
    agora: float


class Diferenca(Contrato):
    """Quanto o item custaria hoje; o retrato não muda (quem decide aplicar é a pessoa)."""

    retrato: int
    versao: int
    preco_congelado: float
    preco_atual: float
    diferenca: float
    linhas: list[LinhaDiferenca]


AmbienteMovel = Literal["Cozinhas", "Dormitórios", "Salas", "Banheiros", "Escritórios", "Outros"]


class PedidoMovelSalvo(Contrato):
    """Guardar um móvel na biblioteca (Móveis salvos)."""

    nome: Nome
    projeto: Projeto
    ambiente: AmbienteMovel = "Outros"
    orcamento: CodigoOrcamento | None = None
    foto: Foto | None = None


class MovelSalvo(Contrato):
    """Móvel da biblioteca, para a lista de "Usar móvel salvo"."""

    id: int
    nome: str
    orcamento: str | None
    elementos: int
    ambiente: str = "Outros"
    medidas: str = ""
    preco: float | None = None
    usos: int = 0
    tem_foto: bool = False
    autor: str
    criado_em: datetime


class PedidoFotoObra(Contrato):
    """Foto tirada na obra (pela AR ou do móvel instalado) para o item do orçamento."""

    orcamento: CodigoOrcamento
    item: Annotated[int, Field(ge=1)]
    foto: Foto
    legenda: Annotated[str, Field(max_length=120, pattern=r"^[^<>\x00-\x1f]*$")] = ""


class FotoObra(Contrato):
    """Foto da obra guardada no item do orçamento."""

    id: int
    orcamento: str
    item: int
    legenda: str
    foto: str
    autor: str
    criado_em: datetime


LuzRender = Literal["dia", "tarde", "noite"]
LegendaCurta = Annotated[str, Field(max_length=120, pattern=r"^[^<>\x00-\x1f]*$")]


class PedidoRender(Contrato):
    """Imagem do modo render (feita no navegador) para a folha da proposta do item."""

    orcamento: CodigoOrcamento
    item: Annotated[int, Field(ge=1)]
    imagem: Foto
    luz: LuzRender = "dia"
    legenda: LegendaCurta = ""


class RenderDoItem(Contrato):
    """Imagem do render guardada no item do orçamento."""

    id: int
    orcamento: str
    item: int
    imagem: str
    luz: str
    legenda: str
    autor: str
    criado_em: datetime
