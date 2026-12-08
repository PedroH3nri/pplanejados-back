import uuid
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.clientes.dtos.cliente_dtos import (
    ClienteAtualizar,
    ClienteCriar,
    EnderecoCriar,
    conferir_documento,
)
from app.modules.clientes.models import Cliente, Endereco
from app.modules.negociacoes.models import Etapa, Interacao, Negociacao, TipoInteracao
from app.modules.usuarios.models import Usuario
from app.shared.datas import FUSO
from app.shared.entidade import agora_utc
from app.shared.permissoes import Acao, pode

ENCERRADAS = (Etapa.GANHO, Etapa.PERDIDO)


class ClienteNaoEncontrado(Exception):
    """Cliente inexistente ou fora da carteira de quem pediu."""


class DocumentoEmUso(Exception):
    """CPF/CNPJ já cadastrado em outro cliente."""


class VendedorInvalido(Exception):
    """O responsável escolhido não pode atender clientes."""


class DocumentoIncompativel(Exception):
    """O documento não combina com o tipo de pessoa."""


@dataclass
class FiltroClientes:
    """Filtros da lista de clientes."""

    busca: str | None = None
    vendedor_id: uuid.UUID | None = None
    limite: int = 10
    deslocamento: int = 0


@dataclass
class Situacao:
    """Situação comercial do cliente e a data do último contato."""

    texto: str
    ultimo_contato: date | None


def ve_todos(usuario: Usuario) -> bool:
    """Quem tem a ação de ver todas as carteiras vê todos os clientes; o resto só os seus."""
    return pode(usuario.perfil, Acao.VER_TODAS_CARTEIRAS)


def listar(sessao: Session, usuario: Usuario, filtro: FiltroClientes) -> tuple[list[Cliente], int]:
    """Lista clientes ativos da carteira visível ao usuário, com filtros."""
    consulta = visiveis(usuario)
    if filtro.vendedor_id and ve_todos(usuario):
        consulta = consulta.where(Cliente.vendedor_id == filtro.vendedor_id)
    if filtro.busca:
        consulta = consulta.where(condicao_busca(filtro.busca))
    total = sessao.scalar(consulta.with_only_columns(func.count(Cliente.id))) or 0
    pagina = consulta.order_by(Cliente.atualizado_em.desc()).limit(filtro.limite)
    return list(sessao.scalars(pagina.offset(filtro.deslocamento)).unique()), total


def obter(sessao: Session, usuario: Usuario, cliente_id: uuid.UUID) -> Cliente:
    """Busca um cliente da carteira visível ao usuário."""
    cliente = sessao.scalar(visiveis(usuario).where(Cliente.id == cliente_id))
    if cliente is None:
        raise ClienteNaoEncontrado
    return cliente


def novo(sessao: Session, usuario: Usuario, dados: ClienteCriar) -> Cliente:
    """Monta o cliente (sem gravar), com o vendedor permitido e o endereço opcional."""
    cliente = Cliente(
        **dados.model_dump(exclude={"vendedor_id", "consentimento_contato", "endereco"}),
        vendedor_id=vendedor_permitido(sessao, usuario, dados.vendedor_id),
        consentimento_contato_em=agora_utc() if dados.consentimento_contato else None,
        criado_por=usuario.id,
    )
    if dados.endereco:
        cliente.enderecos.append(Endereco(**dados.endereco.model_dump(), criado_por=usuario.id))
    sessao.add(cliente)
    return cliente


def criar(sessao: Session, usuario: Usuario, dados: ClienteCriar, ip: str | None) -> Cliente:
    """Cadastra o cliente."""
    cliente = novo(sessao, usuario, dados)
    salvar(
        sessao, lambda: registrar(sessao, usuario, "cliente", cliente.id, "criar", None, None, ip)
    )
    return cliente


def atualizar(
    sessao: Session,
    usuario: Usuario,
    cliente_id: uuid.UUID,
    dados: ClienteAtualizar,
    ip: str | None,
) -> Cliente:
    """Altera dados do cliente; só quem vê todas as carteiras troca o vendedor."""
    cliente = obter(sessao, usuario, cliente_id)
    mudancas = dados.model_dump(exclude_unset=True, exclude_none=True)
    if "vendedor_id" in mudancas:
        mudancas["vendedor_id"] = vendedor_permitido(sessao, usuario, mudancas["vendedor_id"])
    try:
        conferir_documento(
            mudancas.get("tipo", cliente.tipo), mudancas.get("documento", cliente.documento)
        )
    except ValueError:
        raise DocumentoIncompativel from None
    campos = sorted(mudancas)
    for campo, valor in mudancas.items():
        setattr(cliente, campo, valor)
    salvar(
        sessao,
        lambda: registrar(
            sessao, usuario, "cliente", cliente.id, "alterar", None, {"campos": campos}, ip
        ),
    )
    return cliente


def dados_pessoais(
    sessao: Session, usuario: Usuario, cliente_id: uuid.UUID, ip: str | None
) -> Cliente:
    """Libera CPF/CNPJ e endereço completos e registra quem viu, quando e de onde."""
    cliente = obter(sessao, usuario, cliente_id)
    registrar(sessao, usuario, "cliente", cliente.id, "ver_dados_pessoais", None, None, ip)
    sessao.commit()
    return cliente


def adicionar_endereco(
    sessao: Session, usuario: Usuario, cliente_id: uuid.UUID, dados: EnderecoCriar, ip: str | None
) -> Endereco:
    """Inclui um endereço de obra no cliente."""
    cliente = obter(sessao, usuario, cliente_id)
    endereco = Endereco(**dados.model_dump(), cliente_id=cliente.id, criado_por=usuario.id)
    sessao.add(endereco)
    sessao.flush()
    registrar(
        sessao, usuario, "endereco", endereco.id, "criar", None, {"cliente_id": cliente.id}, ip
    )
    sessao.commit()
    return endereco


def situacoes(sessao: Session, clientes: list[Cliente]) -> dict[uuid.UUID, Situacao]:
    """Situação comercial e último contato de cada cliente, com duas consultas para todos."""
    ids = [c.id for c in clientes]
    if not ids:
        return {}
    etapas: dict[uuid.UUID, set[Etapa]] = {}
    for cliente_id, etapa in sessao.execute(
        select(Negociacao.cliente_id, Negociacao.etapa).where(
            Negociacao.cliente_id.in_(ids), Negociacao.ativo.is_(True)
        )
    ):
        etapas.setdefault(cliente_id, set()).add(etapa)
    contatos = dict(
        sessao.execute(
            select(Negociacao.cliente_id, func.max(Interacao.criado_em))
            .join(Interacao, Interacao.negociacao_id == Negociacao.id)
            .where(
                Negociacao.cliente_id.in_(ids),
                Interacao.tipo.not_in((TipoInteracao.ETAPA, TipoInteracao.SISTEMA)),
            )
            .group_by(Negociacao.cliente_id)
        ).all()
    )
    return {i: Situacao(_texto_situacao(etapas.get(i, set())), _dia(contatos.get(i))) for i in ids}


def historico(sessao: Session, usuario: Usuario, cliente_id: uuid.UUID) -> list[tuple]:
    """Contatos e mudanças de etapa de todas as negociações do cliente, mais o cadastro."""
    cliente = obter(sessao, usuario, cliente_id)
    interacoes = sessao.scalars(
        select(Interacao)
        .join(Negociacao, Interacao.negociacao_id == Negociacao.id)
        .where(Negociacao.cliente_id == cliente.id, Interacao.ativo.is_(True))
        .order_by(Interacao.criado_em.desc())
        .limit(100)
    )
    eventos = [(i.nota, i.criado_em, i.usuario.nome) for i in interacoes]
    eventos.append(("Cliente cadastrado", cliente.criado_em, None))
    return eventos


def visiveis(usuario: Usuario) -> Select[tuple[Cliente]]:
    """Consulta base: clientes ativos da carteira do usuário ou de negociações dele."""
    consulta = (
        select(Cliente)
        .options(joinedload(Cliente.vendedor).load_only(Usuario.id, Usuario.nome))
        .where(Cliente.ativo.is_(True))
    )
    if not ve_todos(usuario):
        com_negociacao = select(Negociacao.cliente_id).where(Negociacao.vendedor_id == usuario.id)
        consulta = consulta.where(
            or_(Cliente.vendedor_id == usuario.id, Cliente.id.in_(com_negociacao))
        )
    return consulta


def condicao_busca(busca: str):
    """Busca por nome, telefone ou bairro do endereço."""
    termo = f"%{busca.strip().lower()}%"
    digitos = "".join(c for c in busca if c.isdigit())
    por_local = select(Endereco.cliente_id).where(
        or_(func.lower(Endereco.bairro).like(termo), func.lower(Endereco.cidade).like(termo))
    )
    condicoes = [func.lower(Cliente.nome).like(termo), Cliente.id.in_(por_local)]
    if len(digitos) >= 4:
        condicoes.append(Cliente.telefone.like(f"%{digitos}%"))
    return or_(*condicoes)


def por_telefone(sessao: Session, usuario: Usuario, telefone: str) -> Cliente | None:
    """Cliente visível ao usuário com este telefone, se houver."""
    return sessao.scalar(visiveis(usuario).where(Cliente.telefone == telefone).limit(1))


def vendedor_permitido(
    sessao: Session, usuario: Usuario, vendedor_id: uuid.UUID | None
) -> uuid.UUID:
    """Vendedor fica com o próprio cliente; quem vê todas as carteiras escolhe outro atendente."""
    if not ve_todos(usuario) or vendedor_id is None or vendedor_id == usuario.id:
        return usuario.id
    vendedor = sessao.get(Usuario, vendedor_id)
    if vendedor is None or not vendedor.ativo or not pode(vendedor.perfil, Acao.NEGOCIAR):
        raise VendedorInvalido
    return vendedor.id


def salvar(sessao: Session, auditar) -> None:
    """Grava as mudanças e a auditoria, traduzindo documento duplicado."""
    try:
        sessao.flush()
        auditar()
        sessao.commit()
    except IntegrityError:
        sessao.rollback()
        raise DocumentoEmUso from None


def _texto_situacao(etapas: set[Etapa]) -> str:
    """Resume as etapas das negociações do cliente numa situação legível."""
    if Etapa.GANHO in etapas:
        return "Venda fechada"
    if etapas - set(ENCERRADAS):
        return "Em negociação"
    if etapas:
        return "Negociação perdida"
    return "Sem negociação"


def _dia(instante: datetime | None) -> date | None:
    """Dia (horário de Brasília) de um instante."""
    return instante.astimezone(FUSO).date() if instante else None
