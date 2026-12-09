"""Base dos contratos do montador: modelo imutável e identificador curto."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Identificador = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]


class Contrato(BaseModel):
    """Base dos DTOs do montador: rejeita campo desconhecido e aceita os nomes do protótipo."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, frozen=True)
