"""Contratos dos modelos de móvel: regras do móvel guardadas para reescalar ao inserir."""

from datetime import datetime
from typing import Annotated

from pydantic import Field

from app.modules.montador.dtos.base import Contrato
from app.modules.montador.dtos.orcamento import Nome
from app.modules.montador.dtos.projeto import ChavePeca, Elemento, Medida, TexturaDaPeca


class PedidoModeloMovel(Contrato):
    """Guardar um modelo: medidas de origem e elementos com posição relativa ao canto do móvel."""

    nome: Nome
    largura: Medida = Field(alias="L")
    altura: Medida = Field(alias="A")
    profundidade: Medida = Field(alias="P")
    elementos: Annotated[list[Elemento], Field(min_length=1, max_length=500)]
    ov: Annotated[dict[ChavePeca, TexturaDaPeca], Field(max_length=5_000)] = {}


class ModeloMovel(PedidoModeloMovel):
    """Modelo guardado, para a lista de "Inserir modelo"."""

    id: int
    autor: str
    criado_em: datetime
