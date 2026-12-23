"""Contratos das avaliações: resposta do cliente, cartão interno e o que o site público lê."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)]


class RespostaAvaliacao(BaseModel):
    """O que o cliente envia pelo link: nota, texto e se autoriza publicar."""

    model_config = ConfigDict(extra="forbid")

    nota: int = Field(ge=1, le=5)
    texto: Texto
    autoriza_publicar: bool = False


class Convite(BaseModel):
    """O que a página do link mostra antes da resposta (sem dado pessoal além do primeiro nome)."""

    primeiro_nome: str
    ambientes: str
    expira_em: datetime


class AvaliacaoSaida(BaseModel):
    """Cartão da avaliação no app interno."""

    id: uuid.UUID
    montagem_id: uuid.UUID
    montagem: str
    cliente: str
    ambientes: str
    situacao: str
    nota: int | None
    texto: str | None
    nome_publico: str | None
    bairro: str | None
    autoriza_publicar: bool
    foto_id: uuid.UUID | None
    enviado_em: datetime
    expira_em: datetime
    envios: int
    respondida_em: datetime | None
    moderada_em: datetime | None


class ResumoAvaliacoes(BaseModel):
    """Quantas avaliações em cada aba."""

    aprovar: int
    aguardando: int
    publicada: int
    nota_media: float | None


class AvaliacaoPublica(BaseModel):
    """Avaliação aprovada e autorizada, como o site mostra."""

    id: uuid.UUID
    nome: str
    bairro: str | None
    nota: int
    texto: str
    ambientes: str
    tem_foto: bool
    publicada_em: datetime
