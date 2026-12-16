"""Imagens do modo render: feitas no navegador de quem usa e guardadas no item do orçamento."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.orcamento import PedidoRender, RenderDoItem
from app.modules.montador.models.orcamento import MontadorRender
from app.shared.permissoes import pode

MAXIMO_POR_ITEM = 6


class SemPermissaoError(PermissionError):
    """O papel do usuário não usa o montador."""


class LimiteDeRendersError(ValueError):
    """O item já tem o máximo de imagens na proposta."""


class RenderNaoEncontradoError(LookupError):
    """Imagem que não existe neste item do orçamento."""


def salvar(sessao: Session, papel: str, autor: str, pedido: PedidoRender) -> RenderDoItem:
    """Guarda a imagem no item, até o limite por item."""
    _checar(papel)
    total = sessao.scalar(
        select(func.count(MontadorRender.id)).where(
            MontadorRender.orcamento == pedido.orcamento, MontadorRender.item == pedido.item
        )
    )
    if total >= MAXIMO_POR_ITEM:
        raise LimiteDeRendersError(MAXIMO_POR_ITEM)
    linha = MontadorRender(**pedido.model_dump(), autor=autor)
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return _saida(linha)


def do_orcamento(
    sessao: Session, papel: str, orcamento: str, item: int | None = None
) -> list[RenderDoItem]:
    """Imagens do orçamento (ou só do item), por item e da mais antiga à mais nova."""
    _checar(papel)
    filtro = [MontadorRender.orcamento == orcamento]
    if item is not None:
        filtro.append(MontadorRender.item == item)
    linhas = sessao.scalars(
        select(MontadorRender).where(*filtro).order_by(MontadorRender.item, MontadorRender.id)
    )
    return [_saida(r) for r in linhas]


def remover(sessao: Session, papel: str, orcamento: str, item: int, render_id: int) -> None:
    """Tira a imagem do item."""
    _checar(papel)
    linha = sessao.get(MontadorRender, render_id)
    if linha is None or linha.orcamento != orcamento or linha.item != item:
        raise RenderNaoEncontradoError(render_id)
    sessao.delete(linha)
    sessao.flush()


def _checar(papel: str) -> None:
    """Barra quem não usa o montador."""
    if not pode(papel, "usar_montador"):
        raise SemPermissaoError("só vendas, gerente e marceneiro usam o montador")


def _saida(linha: MontadorRender) -> RenderDoItem:
    """Linha do banco como DTO."""
    return RenderDoItem(
        id=linha.id,
        orcamento=linha.orcamento,
        item=linha.item,
        imagem=linha.imagem,
        luz=linha.luz,
        legenda=linha.legenda,
        autor=linha.autor,
        criado_em=linha.criado_em,
    )
