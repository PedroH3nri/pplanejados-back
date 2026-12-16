"""Móveis do montador no orçamento: salvar por cômodo, versões, recalcular e tirar do rascunho.

O retrato de cada versão é do montador (imutável). Aqui ficam as regras do orçamento: só o
rascunho muda, o cômodo tem que ser do orçamento e o item continua no orçamento em que nasceu.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.estoque.services import chapas_montador
from app.modules.montador.dtos.calculo import ParametrosCusto, PedidoCalculo
from app.modules.montador.dtos.orcamento import (
    Diferenca,
    FotoObra,
    PedidoFotoObra,
    PedidoRender,
    PedidoRetrato,
    RenderDoItem,
    Retrato,
)
from app.modules.montador.models.orcamento import MontadorRetrato
from app.modules.montador.services import cadastros, obra, renders
from app.modules.montador.services import orcamento as retratos
from app.modules.orcamentos.dtos.movel_dtos import MovelEntrada
from app.modules.orcamentos.models import Orcamento
from app.modules.orcamentos.services import orcamento_service as orcamentos
from app.modules.usuarios.models import Usuario
from app.shared.entidade import agora_utc
from app.shared.permissoes import Acao, pode


class ItemNaoEncontrado(Exception):
    """Item (ou versão) que não existe neste orçamento ou já saiu dele."""


def salvar(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    entrada: MovelEntrada,
    ip: str | None,
) -> Retrato:
    """Congela o móvel no cômodo do rascunho, como item novo ou versão seguinte."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    comodo = orcamentos.comodo_do(orcamento, comodo_id)
    if entrada.item is not None:
        _ultima(sessao, orcamento, entrada.item)
    parametros = _custos_permitidos(sessao, usuario, entrada)
    estoque = chapas_montador.chapas(sessao)
    pedido = PedidoRetrato(
        projeto=entrada.projeto,
        estoque=estoque,
        usarEstoque=bool(estoque) and entrada.usar_estoque,
        parametros=parametros,
        orcamento=orcamento.codigo,
        item=entrada.item,
        nome=entrada.nome,
        ambiente=orcamentos.nome_do_comodo(comodo)[:80],
        quantidade=entrada.quantidade,
        foto=entrada.foto,
    )
    retrato = retratos.salvar_no_orcamento(
        sessao,
        usuario.perfil,
        usuario.nome[:80],
        pedido,
        comodo_id=comodo.id,
        **cadastros.catalogo(sessao),
    )
    acao = "nova_versao" if entrada.item else "criar"
    depois = {"orcamento": orcamento.codigo, "item": retrato.item, "versao": retrato.versao}
    registrar(sessao, usuario, "movel_orcamento", None, acao, None, depois, ip)
    orcamentos.tocar(orcamento)
    sessao.commit()
    return retrato


def listar(sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID) -> list[Retrato]:
    """Última versão de cada item ainda no orçamento, na ordem dos itens."""
    return itens_de(sessao, orcamentos.obter(sessao, usuario, orcamento_id))


def itens_de(sessao: Session, orcamento: Orcamento) -> list[Retrato]:
    """Última versão de cada item do orçamento que não foi removido."""
    return [retratos.retrato(r) for r in linhas_de(sessao, orcamento)]


def linhas_de(sessao: Session, orcamento: Orcamento) -> list[MontadorRetrato]:
    """Linhas da última versão de cada item ainda no orçamento, na ordem dos itens."""
    ultima = (
        select(MontadorRetrato.item, func.max(MontadorRetrato.versao).label("versao"))
        .where(MontadorRetrato.orcamento == orcamento.codigo)
        .group_by(MontadorRetrato.item)
        .subquery()
    )
    linhas = sessao.scalars(
        select(MontadorRetrato)
        .join(
            ultima,
            (MontadorRetrato.item == ultima.c.item) & (MontadorRetrato.versao == ultima.c.versao),
        )
        .where(MontadorRetrato.orcamento == orcamento.codigo, MontadorRetrato.removido_em.is_(None))
        .order_by(MontadorRetrato.item)
    )
    return list(linhas)


def versoes(sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, item: int) -> list[Retrato]:
    """Todas as versões do item, da primeira à última."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    _ultima(sessao, orcamento, item)
    return retratos.versoes(sessao, orcamento.codigo, item)


def versao(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, retrato_id: int
) -> MontadorRetrato:
    """Versão do item deste orçamento (para reabrir o projeto no montador)."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    linha = sessao.get(MontadorRetrato, retrato_id)
    if linha is None or linha.orcamento != orcamento.codigo or linha.removido_em is not None:
        raise ItemNaoEncontrado
    return linha


def projeto_de(linha: MontadorRetrato) -> PedidoCalculo:
    """Pedido congelado da versão (projeto, estoque e parâmetros)."""
    return PedidoCalculo.model_validate(linha.pedido)


def recalcular(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, retrato_id: int
) -> Diferenca:
    """Diferença de preço da versão com os preços de hoje; nada é gravado."""
    linha = versao(sessao, usuario, orcamento_id, retrato_id)
    return retratos.recalcular(
        sessao,
        usuario.perfil,
        linha.id,
        precos=cadastros.precos_atuais(sessao),
        **cadastros.catalogo(sessao),
    )


def remover(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, item: int, ip: str | None
) -> None:
    """Tira o item do rascunho (todas as versões ficam guardadas, marcadas como removidas)."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    _ultima(sessao, orcamento, item)
    agora = agora_utc()
    for linha in sessao.scalars(
        select(MontadorRetrato).where(
            MontadorRetrato.orcamento == orcamento.codigo, MontadorRetrato.item == item
        )
    ):
        linha.removido_em = agora
    depois = {"orcamento": orcamento.codigo, "item": item}
    registrar(sessao, usuario, "movel_orcamento", None, "remover", None, depois, ip)
    orcamentos.tocar(orcamento)
    sessao.commit()


def guardar_foto_obra(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    item: int,
    foto: str,
    legenda: str,
    ip: str | None,
) -> FotoObra:
    """Guarda a foto da obra (tirada pela AR) no item; vale em qualquer situação do orçamento."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    _ultima(sessao, orcamento, item)
    pedido = PedidoFotoObra(orcamento=orcamento.codigo, item=item, foto=foto, legenda=legenda)
    salva = obra.salvar_foto_obra(sessao, usuario.perfil, usuario.nome[:80], pedido)
    depois = {"orcamento": orcamento.codigo, "item": item}
    registrar(sessao, usuario, "foto_obra", None, "criar", None, depois, ip)
    sessao.commit()
    return salva


def fotos_obra(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, item: int
) -> list[FotoObra]:
    """Fotos da obra do item, da mais antiga à mais nova."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    _ultima(sessao, orcamento, item)
    return obra.fotos_obra(sessao, usuario.perfil, orcamento.codigo, item)


def guardar_render(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    item: int,
    pedido: dict,
    ip: str | None,
) -> RenderDoItem:
    """Põe a imagem do render na folha da proposta do item; só no rascunho."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    _ultima(sessao, orcamento, item)
    entrada = PedidoRender(orcamento=orcamento.codigo, item=item, **pedido)
    salvo = renders.salvar(sessao, usuario.perfil, usuario.nome[:80], entrada)
    depois = {"orcamento": orcamento.codigo, "item": item, "render": salvo.id}
    registrar(sessao, usuario, "render", None, "criar", None, depois, ip)
    sessao.commit()
    return salvo


def renders_do_orcamento(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, item: int | None = None
) -> list[RenderDoItem]:
    """Imagens de render do orçamento (ou de um item), para o montador e a proposta."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    if item is not None:
        _ultima(sessao, orcamento, item)
    return renders.do_orcamento(sessao, usuario.perfil, orcamento.codigo, item)


def remover_render(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    item: int,
    render_id: int,
    ip: str | None,
) -> None:
    """Tira a imagem da proposta do item; só no rascunho."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    renders.remover(sessao, usuario.perfil, orcamento.codigo, item, render_id)
    antes = {"orcamento": orcamento.codigo, "item": item, "render": render_id}
    registrar(sessao, usuario, "render", None, "remover", antes, None, ip)
    sessao.commit()


def _custos_permitidos(sessao: Session, usuario: Usuario, entrada: MovelEntrada) -> ParametrosCusto:
    """Parâmetros de custo que valem no preço; só quem edita custos muda os padrões.

    O estoque do plano de corte sempre vem do banco (chapas livres), nunca do pedido.
    A margem mínima é sempre a da empresa, e indicação só entra na proposta. Sem isso, quem
    não vê custos poderia baixar o custo ou a margem mínima pelo pedido e fugir da aprovação.
    """
    empresa = cadastros.parametros(sessao, entrada.parametros.fita)
    if not pode(usuario.perfil, Acao.EDITAR_CUSTOS):
        return empresa
    ajustes = {"minima": empresa.minima, "indicacao": 0}
    return entrada.parametros.model_copy(update=ajustes)


def _ultima(sessao: Session, orcamento: Orcamento, item: int) -> MontadorRetrato:
    """Última versão do item no orçamento; erro se não existe ou já foi removido."""
    linha = sessao.scalar(
        select(MontadorRetrato)
        .where(MontadorRetrato.orcamento == orcamento.codigo, MontadorRetrato.item == item)
        .order_by(MontadorRetrato.versao.desc())
        .limit(1)
    )
    if linha is None or linha.removido_em is not None:
        raise ItemNaoEncontrado
    return linha
