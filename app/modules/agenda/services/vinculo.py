"""Liga o orçamento aberto durante uma visita a ela (só consulta modelos)."""

import uuid
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.agenda.models import SituacaoVisita, Visita
from app.shared.datas import FUSO
from app.shared.entidade import agora_utc

ANTECEDENCIA = timedelta(hours=1)


def instante(valor: datetime) -> datetime:
    """Instante com fuso (o SQLite devolve sem fuso: é UTC)."""
    return valor if valor.tzinfo else valor.replace(tzinfo=UTC)


def visita_do_momento(
    sessao: Session, cliente_id: uuid.UUID, endereco_id: uuid.UUID
) -> Visita | None:
    """Visita do cliente hoje que já começou (ou começa em até 1 h); a mais próxima do horário."""
    agora = agora_utc()
    dia = agora.astimezone(FUSO).date()
    inicio_do_dia = datetime.combine(dia, time(), FUSO).astimezone(UTC)
    candidatas = sessao.scalars(
        select(Visita).where(
            Visita.cliente_id == cliente_id,
            Visita.ativo.is_(True),
            Visita.situacao != SituacaoVisita.CANCELADA,
            Visita.inicio >= inicio_do_dia,
            Visita.inicio < inicio_do_dia + timedelta(days=1),
        )
    ).unique()
    validas = [v for v in candidatas if instante(v.inicio) - ANTECEDENCIA <= agora]
    if not validas:
        return None
    return min(
        validas,
        key=lambda v: (v.endereco_id != endereco_id, abs(instante(v.inicio) - agora)),
    )
