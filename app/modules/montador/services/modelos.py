"""Modelos de móvel da empresa: guardar, listar e tirar da lista (o registro fica)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.modelos import ModeloMovel, PedidoModeloMovel
from app.modules.montador.models.orcamento import MontadorModeloMovel

LIMITE_LISTA = 200


def salvar_modelo(sessao: Session, autor: str, pedido: PedidoModeloMovel) -> ModeloMovel:
    """Guarda o modelo com os elementos já validados pelo contrato."""
    dados = pedido.model_dump(mode="json", by_alias=True, exclude_none=True)
    linha = MontadorModeloMovel(
        nome=pedido.nome,
        largura=pedido.largura,
        altura=pedido.altura,
        profundidade=pedido.profundidade,
        dados={"elementos": dados["elementos"], "ov": dados["ov"]},
        autor=autor,
    )
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return _modelo(linha)


def listar_modelos(sessao: Session) -> list[ModeloMovel]:
    """Modelos ativos em ordem de nome."""
    consulta = select(MontadorModeloMovel).where(MontadorModeloMovel.ativo)
    consulta = consulta.order_by(MontadorModeloMovel.nome, MontadorModeloMovel.id)
    return [_modelo(m) for m in sessao.scalars(consulta.limit(LIMITE_LISTA))]


def apagar_modelo(sessao: Session, modelo_id: int) -> bool:
    """Tira o modelo da lista; False se não existe ou já saiu."""
    linha = sessao.get(MontadorModeloMovel, modelo_id)
    if linha is None or not linha.ativo:
        return False
    linha.ativo = False
    return True


def _modelo(linha: MontadorModeloMovel) -> ModeloMovel:
    """Linha do banco como DTO (os elementos passam de novo pelo contrato atual)."""
    return ModeloMovel.model_validate(
        {
            "id": linha.id,
            "nome": linha.nome,
            "L": float(linha.largura),
            "A": float(linha.altura),
            "P": float(linha.profundidade),
            "autor": linha.autor,
            "criado_em": linha.criado_em,
            **linha.dados,
        }
    )
