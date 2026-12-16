"""Contratos dos móveis do montador dentro do orçamento (um item por móvel, com versões)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.orcamento import Foto, GrupoMateriais, LinhaDiferenca, Nome
from app.modules.montador.dtos.projeto import Projeto


class MovelEntrada(PedidoCalculo):
    """Móvel feito no montador para um cômodo: item novo ou versão seguinte de um item."""

    item: Annotated[int, Field(ge=1)] | None = None
    nome: Nome
    quantidade: Annotated[int, Field(ge=1, le=50)] = 1
    foto: Foto | None = None


class FotoObraEntrada(BaseModel):
    """Foto da obra (câmera da AR, sem edição) com legenda curta."""

    foto: Foto
    legenda: Annotated[str, Field(max_length=120, pattern=r"^[^<>\x00-\x1f]*$")] = ""


class RenderEntrada(BaseModel):
    """Imagem do modo render para a folha da proposta, com a luz usada e legenda curta."""

    imagem: Foto
    luz: Literal["dia", "tarde", "noite"] = "dia"
    legenda: Annotated[str, Field(max_length=120, pattern=r"^[^<>\x00-\x1f]*$")] = ""


class MovelSaida(BaseModel):
    """Última versão de um item do orçamento; custo e margem só para quem vê custos."""

    id: int
    item: int
    versao: int
    comodo_id: uuid.UUID | None
    nome: str
    quantidade: int
    medidas: str
    preco_unitario: float
    preco_total: float
    custo_total: float | None
    margem_final: float | None
    abaixo_minima: bool
    materiais: list[GrupoMateriais]
    foto: str | None
    autor: str
    criado_em: datetime


class DiferencaMovel(BaseModel):
    """Quanto o item custaria com os preços de hoje (o item congelado não muda)."""

    versao: int
    preco_congelado: float
    preco_atual: float
    diferenca: float
    linhas: list[LinhaDiferenca] | None


class ProjetoMovel(BaseModel):
    """Projeto congelado de uma versão, para abrir de novo no montador."""

    item: int
    versao: int
    comodo_id: uuid.UUID | None
    nome: str
    quantidade: int
    projeto: Projeto
