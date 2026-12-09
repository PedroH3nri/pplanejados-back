"""Contratos das montagens: cartão, agenda da equipe, fotos e pedido de avaliação."""

import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Nota = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class AgendaMontagem(BaseModel):
    """Equipe e próximo compromisso da montagem; vazio limpa."""

    model_config = ConfigDict(extra="forbid")

    equipe_id: uuid.UUID | None = None
    proximo_em: date | None = None
    proximo_nota: Nota | None = None


class PendenciaMontagem(BaseModel):
    """Tampo de pedra da ordem que a marmoraria ainda não instalou."""

    codigo: str
    titulo: str
    etapa_nome: str


class FotoMontagemSaida(BaseModel):
    """Foto da montagem (o arquivo sai por rota própria)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    criado_em: datetime


class MontagemSaida(BaseModel):
    """Cartão da montagem: cliente, passos, equipe, próximo, pendências, fotos e avaliação."""

    id: uuid.UUID
    codigo: str
    venda: str
    ordem_id: uuid.UUID
    ordem: str
    cliente: str
    ambientes: str
    bairro: str
    moveis: list[str]
    etapa: int
    etapa_nome: str
    proximo_passo: str | None
    equipe_id: uuid.UUID | None
    equipe: str | None
    proximo_em: date | None
    proximo_nota: str | None
    atrasada: bool
    pendencias: list[PendenciaMontagem]
    fotos: list[FotoMontagemSaida]
    passos: dict[str, datetime]
    concluida_em: datetime | None
    avaliacao: str | None


class MontagemConcluida(BaseModel):
    """Montagem entregue, para criar projeto do portfólio."""

    id: uuid.UUID
    codigo: str
    cliente: str
    ambientes: str
    fotos: list[FotoMontagemSaida]


class PedidoAvaliacao(BaseModel):
    """Link de avaliação gerado e a conversa do WhatsApp já com a mensagem."""

    link: str
    whatsapp: str
    expira_em: datetime
