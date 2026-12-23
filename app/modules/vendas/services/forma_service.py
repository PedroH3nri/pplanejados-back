"""Cadastro das formas de pagamento: listar, criar, alterar e remover (uma fica sempre ativa)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.usuarios.models import Usuario
from app.modules.vendas.dtos.forma_dtos import FormaAtualizar, FormaCriar
from app.modules.vendas.models import FormaPagamento


class FormaNaoEncontrada(Exception):
    """Forma de pagamento inexistente."""


class FormaDuplicada(Exception):
    """Já existe uma forma com esse nome."""


class UltimaFormaAtiva(Exception):
    """A empresa precisa aceitar pelo menos uma forma de pagamento."""


def listar(sessao: Session, so_ativas: bool = False) -> list[FormaPagamento]:
    """Formas na ordem do cadastro; só as ativas quando pedido."""
    consulta = select(FormaPagamento).where(FormaPagamento.ativo.is_(True))
    if so_ativas:
        consulta = consulta.where(FormaPagamento.ativa.is_(True))
    return list(sessao.scalars(consulta.order_by(FormaPagamento.ordem, FormaPagamento.nome)))


def obter(sessao: Session, forma_id: uuid.UUID) -> FormaPagamento:
    """Forma cadastrada pelo id."""
    forma = sessao.get(FormaPagamento, forma_id)
    if forma is None or not forma.ativo:
        raise FormaNaoEncontrada
    return forma


def criar(sessao: Session, usuario: Usuario, dados: FormaCriar, ip: str | None) -> FormaPagamento:
    """Cadastra a forma no fim da lista; com o nome de uma removida, ela volta com dados novos."""
    removida = _com_nome(sessao, dados.nome, ativo=False)
    if removida is None:
        _nome_livre(sessao, dados.nome, None)
    ordem = (sessao.scalar(select(func.max(FormaPagamento.ordem))) or 0) + 1
    campos = {**dados.model_dump(), "frase": f"por {dados.nome.lower()}", "ordem": ordem}
    forma = removida or FormaPagamento(criado_por=usuario.id)
    for campo, valor in {**campos, "ativo": True}.items():
        setattr(forma, campo, valor)
    sessao.add(forma)
    sessao.flush()
    acao = "restaurar" if removida else "criar"
    registrar(sessao, usuario, "forma_pagamento", forma.id, acao, None, _valores(forma), ip)
    sessao.commit()
    return forma


def atualizar(
    sessao: Session,
    usuario: Usuario,
    forma_id: uuid.UUID,
    dados: FormaAtualizar,
    ip: str | None,
) -> FormaPagamento:
    """Grava os campos mudados; não deixa desligar a última forma ativa."""
    forma = obter(sessao, forma_id)
    mudancas = dados.model_dump(exclude_unset=True, exclude_none=True)
    if "nome" in mudancas:
        _nome_livre(sessao, mudancas["nome"], forma.id)
    if mudancas.get("ativa") is False and forma.ativa and len(listar(sessao, True)) == 1:
        raise UltimaFormaAtiva
    antes = _valores(forma)
    for campo, valor in mudancas.items():
        setattr(forma, campo, valor)
    registrar(sessao, usuario, "forma_pagamento", forma.id, "alterar", antes, _valores(forma), ip)
    sessao.commit()
    return forma


def remover(sessao: Session, usuario: Usuario, forma_id: uuid.UUID, ip: str | None) -> None:
    """Tira a forma do cadastro (exclusão lógica: vendas antigas seguem apontando para ela)."""
    forma = obter(sessao, forma_id)
    if forma.ativa and len(listar(sessao, True)) == 1:
        raise UltimaFormaAtiva
    antes = _valores(forma)
    forma.ativo = False
    registrar(sessao, usuario, "forma_pagamento", forma.id, "remover", antes, None, ip)
    sessao.commit()


def _com_nome(sessao: Session, nome: str, ativo: bool) -> FormaPagamento | None:
    """Forma com esse nome (sem diferenciar maiúsculas), cadastrada ou removida."""
    return sessao.scalar(
        select(FormaPagamento).where(
            func.lower(FormaPagamento.nome) == nome.lower(), FormaPagamento.ativo.is_(ativo)
        )
    )


def _nome_livre(sessao: Session, nome: str, forma_id: uuid.UUID | None) -> None:
    """Erro se outra forma já usa o nome (sem diferenciar maiúsculas)."""
    outra = sessao.scalar(
        select(FormaPagamento.id).where(func.lower(FormaPagamento.nome) == nome.lower())
    )
    if outra is not None and outra != forma_id:
        raise FormaDuplicada


def _valores(forma: FormaPagamento) -> dict:
    """Campos da forma para a auditoria."""
    return {
        "nome": forma.nome,
        "ativa": forma.ativa,
        "parcelas_max": forma.parcelas_max,
        "taxa": str(forma.taxa),
        "dias": forma.dias,
    }
