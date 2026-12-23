"""Pedidos de tampo à marmoraria parceira: projeto, gabarito, produção e instalação."""

import uuid

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.producao.models import ETAPAS_MARMORARIA, PedidoMarmoraria
from app.modules.producao.services.ordem_service import (
    OperacaoInvalida,
    OrdemNaoEncontrada,
    visiveis,
)
from app.modules.usuarios.models import Usuario
from app.shared.entidade import agora_utc

INSTALADO = len(ETAPAS_MARMORARIA) - 1


def listar(
    sessao: Session, usuario: Usuario, abertos: bool, limite: int, deslocamento: int
) -> tuple[list[PedidoMarmoraria], int]:
    """Pedidos ainda não instalados (ou os instalados), mais antigos primeiro."""
    etapa = PedidoMarmoraria.etapa < INSTALADO if abertos else PedidoMarmoraria.etapa == INSTALADO
    filtro = and_(etapa, PedidoMarmoraria.ordem.has(visiveis(usuario)))
    total = sessao.scalar(select(func.count()).select_from(PedidoMarmoraria).where(filtro))
    itens = sessao.scalars(
        select(PedidoMarmoraria)
        .where(filtro)
        .order_by(PedidoMarmoraria.codigo)
        .limit(limite)
        .offset(deslocamento)
    )
    return list(itens), total or 0


def avancar(
    sessao: Session, usuario: Usuario, pedido_id: uuid.UUID, ip: str | None
) -> PedidoMarmoraria:
    """Passa o tampo para a etapa seguinte (gabarito, produção, instalação, instalado)."""
    pedido = sessao.scalar(
        select(PedidoMarmoraria)
        .where(PedidoMarmoraria.id == pedido_id)
        .with_for_update(of=PedidoMarmoraria)
    )
    if pedido is None:
        raise OrdemNaoEncontrada
    if pedido.etapa >= INSTALADO:
        raise OperacaoInvalida("O tampo já foi instalado.")
    antes = {"etapa": pedido.etapa}
    pedido.etapa += 1
    if pedido.etapa == INSTALADO:
        pedido.instalado_em = agora_utc()
    depois = {"etapa": pedido.etapa}
    registrar(sessao, usuario, "pedido_marmoraria", pedido.id, "avancar", antes, depois, ip)
    sessao.commit()
    return pedido
