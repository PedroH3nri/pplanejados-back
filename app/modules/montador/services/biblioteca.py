"""Biblioteca de móveis salvos: guardar um móvel e usá-lo como ponto de partida."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.orcamento import MovelSalvo, PedidoMovelSalvo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.models.orcamento import MontadorMovelSalvo
from app.modules.montador.services.permissoes import pode

LIMITE_LISTA = 200


class SemPermissaoError(PermissionError):
    """O papel do usuário não usa o montador."""


def salvar_movel(sessao: Session, papel: str, autor: str, pedido: PedidoMovelSalvo) -> MovelSalvo:
    """Guarda o móvel na biblioteca (cópia; editar depois não muda o salvo)."""
    _checar(papel)
    linha = MontadorMovelSalvo(
        nome=pedido.nome,
        orcamento=pedido.orcamento,
        dados=pedido.projeto.model_dump(mode="json", by_alias=True, exclude_none=True),
        elementos=len(pedido.projeto.elementos),
        foto=pedido.foto,
        autor=autor,
    )
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return _movel(linha)


def listar_moveis(sessao: Session, papel: str, busca: str = "") -> list[MovelSalvo]:
    """Móveis salvos, mais novos primeiro; a busca olha o nome e o orçamento."""
    _checar(papel)
    consulta = select(MontadorMovelSalvo).order_by(MontadorMovelSalvo.id.desc())
    termo = busca.strip()[:80]
    if termo:
        padrao = f"%{termo}%"
        consulta = consulta.where(
            MontadorMovelSalvo.nome.ilike(padrao) | MontadorMovelSalvo.orcamento.ilike(padrao)
        )
    return [_movel(m) for m in sessao.scalars(consulta.limit(LIMITE_LISTA))]


def abrir_movel(sessao: Session, papel: str, movel_id: int) -> Projeto | None:
    """Projeto do móvel salvo, validado de novo pelo contrato atual."""
    _checar(papel)
    linha = sessao.get(MontadorMovelSalvo, movel_id)
    return Projeto.model_validate(linha.dados) if linha else None


def _checar(papel: str) -> None:
    """Barra quem não usa o montador."""
    if not pode(papel, "usar_montador"):
        raise SemPermissaoError("só vendas, gerente e marceneiro usam o montador")


def _movel(linha: MontadorMovelSalvo) -> MovelSalvo:
    """Linha do banco como DTO."""
    return MovelSalvo(
        id=linha.id,
        nome=linha.nome,
        orcamento=linha.orcamento,
        elementos=linha.elementos,
        autor=linha.autor,
        criado_em=linha.criado_em,
    )
