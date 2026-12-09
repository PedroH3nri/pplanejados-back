"""Contratos da agenda da equipe: visitas marcadas, montagens do período e o que foi feito."""

import uuid
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.agenda.models import SituacaoVisita, TipoVisita
from app.shared.campos import texto

Lembrete = Literal[30, 60, 90]


def _com_fuso(valor: datetime) -> datetime:
    """Recusa horário sem fuso e guarda em UTC."""
    if valor.tzinfo is None:
        raise ValueError("Informe o horário com o fuso.")
    return valor.astimezone(UTC)


class VisitaCriar(BaseModel):
    """Nova visita: cliente, responsável, o quê, quando, quanto tempo e lembrete."""

    model_config = ConfigDict(extra="forbid")

    cliente_id: uuid.UUID
    endereco_id: uuid.UUID | None = None
    responsavel_id: uuid.UUID
    tipo: TipoVisita
    inicio: datetime
    duracao_min: int = Field(ge=15, le=720)
    lembrete_min: Lembrete | None = 60

    @field_validator("inicio")
    @classmethod
    def _fuso(cls, valor: datetime) -> datetime:
        """Horário com fuso."""
        return _com_fuso(valor)


class VisitaRemarcar(BaseModel):
    """Novo horário, duração, responsável ou lembrete."""

    model_config = ConfigDict(extra="forbid")

    inicio: datetime | None = None
    duracao_min: int | None = Field(default=None, ge=15, le=720)
    responsavel_id: uuid.UUID | None = None
    lembrete_min: Lembrete | None = None

    @field_validator("inicio")
    @classmethod
    def _fuso(cls, valor: datetime | None) -> datetime | None:
        """Horário com fuso."""
        return _com_fuso(valor) if valor else valor


class Relato(BaseModel):
    """O que foi feito na visita (vai para o histórico do cliente)."""

    model_config = ConfigDict(extra="forbid")

    relato: texto(2000, 3)


class PessoaAgenda(BaseModel):
    """Quem aparece nas colunas da agenda."""

    id: uuid.UUID
    nome: str
    perfil: str


class VisitaSaida(BaseModel):
    """Visita na grade; de outra pessoa, para quem não é gerente, só o horário (ocupado)."""

    id: uuid.UUID
    responsavel_id: uuid.UUID
    responsavel: str
    inicio: datetime
    duracao_min: int
    situacao: SituacaoVisita
    ocupado: bool
    tipo: TipoVisita | None = None
    cliente_id: uuid.UUID | None = None
    cliente: str | None = None
    bairro: str | None = None


class MontagemAgenda(BaseModel):
    """Passo de montagem marcado no dia (sem hora), com as pessoas da equipe."""

    id: uuid.UUID
    dia: date
    titulo: str
    nota: str | None
    bairro: str
    pessoas: list[uuid.UUID]
    equipe: str


class AgendaSaida(BaseModel):
    """Período pedido: pessoas, visitas e montagens."""

    de: date
    ate: date
    pessoas: list[PessoaAgenda]
    visitas: list[VisitaSaida]
    montagens: list[MontagemAgenda]


class Ligado(BaseModel):
    """Registro feito na visita (por enquanto, orçamentos abertos nela)."""

    tipo: str
    id: uuid.UUID
    codigo: str
    situacao: str


class VisitaDetalhe(VisitaSaida):
    """Janela da visita: endereço, lembrete, relato, links e o que foi feito nela."""

    endereco_id: uuid.UUID | None
    endereco: str | None
    lembrete_min: int | None
    relato: str | None
    encerrada_em: datetime | None
    whatsapp: str
    pode_editar: bool
    ligados: list[Ligado]
