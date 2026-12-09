"""Contratos das formas de pagamento."""

import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.shared.campos import texto

Parcelas = Annotated[int, Field(ge=1, le=48)]
Taxa = Annotated[Decimal, Field(ge=0, le=30, max_digits=5, decimal_places=2)]
Dias = Annotated[int, Field(ge=0, le=180)]


class FormaCriar(BaseModel):
    """Nova forma de pagamento."""

    model_config = ConfigDict(extra="forbid")

    nome: texto(40)
    ativa: bool = True
    parcelas_max: Parcelas = 1
    taxa: Taxa = Decimal(0)
    dias: Dias = 0


class FormaAtualizar(BaseModel):
    """Campos da forma que mudaram."""

    model_config = ConfigDict(extra="forbid")

    nome: texto(40) | None = None
    ativa: bool | None = None
    parcelas_max: Parcelas | None = None
    taxa: Taxa | None = None
    dias: Dias | None = None


class FormaSaida(BaseModel):
    """Forma de pagamento com taxa (%) e dias até o dinheiro cair na conta."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    frase: str
    ativa: bool
    parcelas_max: int
    taxa: float
    dias: int
