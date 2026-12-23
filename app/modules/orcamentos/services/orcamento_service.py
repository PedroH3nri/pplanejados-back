"""Regras do orçamento em rascunho: criar para um endereço, cômodos, medidas, fotos e materiais."""

import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.agenda.models import Visita
from app.modules.agenda.services.vinculo import visita_do_momento
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.clientes.models import Cliente, Endereco
from app.modules.clientes.services import cliente_service
from app.modules.montador.dtos.planta import Planta
from app.modules.montador.models.orcamento import MontadorRetrato
from app.modules.orcamentos.dtos.orcamento_dtos import ComodoAtualizar
from app.modules.orcamentos.models import (
    Comodo,
    FotoComodo,
    MedidaComodo,
    Orcamento,
    SituacaoOrcamento,
)
from app.modules.usuarios.models import Usuario
from app.shared import arquivos
from app.shared.datas import hoje
from app.shared.entidade import agora_utc

PASTA_FOTOS = "orcamentos"
FOTOS_POR_COMODO = 20
TENTATIVAS_DE_CODIGO = 5


class OrcamentoNaoEncontrado(Exception):
    """Orçamento inexistente ou fora da carteira do usuário."""


class ComodoNaoEncontrado(Exception):
    """Cômodo inexistente ou de outro orçamento."""


class FotoNaoEncontrada(Exception):
    """Foto inexistente ou de outro orçamento."""


class VisitaInvalida(Exception):
    """Visita de outro cliente ou inexistente."""


class EnderecoInvalido(Exception):
    """Endereço que não é do cliente ou foi removido."""


class OrcamentoFechado(Exception):
    """Só o rascunho muda; depois de enviado, a mudança vira nova versão."""


class LimiteDeFotos(Exception):
    """Cômodo já tem o máximo de fotos."""


@dataclass
class FiltroOrcamentos:
    """Filtros da lista de orçamentos."""

    busca: str | None = None
    situacao: SituacaoOrcamento | None = None
    vendedor_id: uuid.UUID | None = None
    cliente_id: uuid.UUID | None = None
    limite: int = 10
    deslocamento: int = 0


def visiveis(usuario: Usuario) -> Select[tuple[Orcamento]]:
    """Orçamentos ativos; vendedor vê só os seus, gerente vê todos."""
    consulta = select(Orcamento).where(Orcamento.ativo.is_(True))
    if not cliente_service.ve_todos(usuario):
        consulta = consulta.where(Orcamento.vendedor_id == usuario.id)
    return consulta


def listar(
    sessao: Session, usuario: Usuario, filtro: FiltroOrcamentos
) -> tuple[list[Orcamento], int]:
    """Página de orçamentos, do mais recente ao mais antigo."""
    consulta = visiveis(usuario)
    if filtro.busca:
        termo = f"%{filtro.busca.strip().lower()}%"
        por_nome = select(Cliente.id).where(func.lower(Cliente.nome).like(termo))
        consulta = consulta.where(
            or_(func.lower(Orcamento.codigo).like(termo), Orcamento.cliente_id.in_(por_nome))
        )
    if filtro.situacao:
        consulta = consulta.where(Orcamento.situacao == filtro.situacao)
    if filtro.vendedor_id and cliente_service.ve_todos(usuario):
        consulta = consulta.where(Orcamento.vendedor_id == filtro.vendedor_id)
    if filtro.cliente_id:
        consulta = consulta.where(Orcamento.cliente_id == filtro.cliente_id)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    pagina = consulta.order_by(Orcamento.atualizado_em.desc()).limit(filtro.limite)
    return list(sessao.scalars(pagina.offset(filtro.deslocamento)).unique()), total


def obter(sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID) -> Orcamento:
    """Orçamento visível ao usuário."""
    orcamento = sessao.scalar(visiveis(usuario).where(Orcamento.id == orcamento_id))
    if orcamento is None:
        raise OrcamentoNaoEncontrado
    return orcamento


def criar(
    sessao: Session,
    usuario: Usuario,
    cliente_id: uuid.UUID,
    endereco_id: uuid.UUID,
    ip: str | None,
    visita_id: uuid.UUID | None = None,
) -> Orcamento:
    """Abre um rascunho para o endereço do cliente, ligado à visita em que foi feito."""
    cliente = cliente_service.obter(sessao, usuario, cliente_id)
    endereco = sessao.get(Endereco, endereco_id)
    if endereco is None or endereco.cliente_id != cliente.id or not endereco.ativo:
        raise EnderecoInvalido
    visita = _visita(sessao, cliente.id, endereco.id, visita_id)
    vendedor_id = cliente.vendedor_id if cliente_service.ve_todos(usuario) else usuario.id
    for _ in range(TENTATIVAS_DE_CODIGO):
        orcamento = Orcamento(
            codigo=proximo_codigo(sessao),
            cliente_id=cliente.id,
            endereco_id=endereco.id,
            vendedor_id=vendedor_id,
            visita_id=visita.id if visita else None,
            criado_por=usuario.id,
        )
        sessao.add(orcamento)
        try:
            sessao.flush()
        except IntegrityError:
            sessao.rollback()
            continue
        registrar(sessao, usuario, "orcamento", orcamento.id, "criar", None, None, ip)
        sessao.commit()
        return orcamento
    raise RuntimeError("não foi possível gerar o código do orçamento")


def _visita(
    sessao: Session, cliente_id: uuid.UUID, endereco_id: uuid.UUID, visita_id: uuid.UUID | None
) -> Visita | None:
    """Visita escolhida (do mesmo cliente) ou a visita do cliente que está acontecendo agora."""
    if visita_id is None:
        return visita_do_momento(sessao, cliente_id, endereco_id)
    visita = sessao.get(Visita, visita_id)
    if visita is None or visita.cliente_id != cliente_id or not visita.ativo:
        raise VisitaInvalida
    return visita


def proximo_codigo(sessao: Session) -> str:
    """ORC-AAAA-NNN com o próximo número do ano (três dígitos no mínimo)."""
    prefixo = f"ORC-{hoje().year}-"
    codigos = sessao.scalars(select(Orcamento.codigo).where(Orcamento.codigo.like(f"{prefixo}%")))
    maior = max((int(c.removeprefix(prefixo)) for c in codigos), default=0)
    return f"{prefixo}{maior + 1:03d}"


def adicionar_comodo(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, ip: str | None
) -> Comodo:
    """Inclui um cômodo vazio no fim do rascunho."""
    orcamento = rascunho(sessao, usuario, orcamento_id)
    ordem = max((c.ordem for c in orcamento.comodos), default=-1) + 1
    comodo = Comodo(orcamento_id=orcamento.id, ordem=ordem, criado_por=usuario.id)
    sessao.add(comodo)
    sessao.flush()
    registrar(
        sessao, usuario, "comodo", comodo.id, "criar", None, {"orcamento": orcamento.codigo}, ip
    )
    tocar(orcamento)
    sessao.commit()
    return comodo


def atualizar_comodo(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    dados: ComodoAtualizar,
    ip: str | None,
) -> Comodo:
    """Grava os campos mudados do cômodo; medidas enviadas substituem as anteriores."""
    orcamento = rascunho(sessao, usuario, orcamento_id)
    comodo = comodo_do(orcamento, comodo_id)
    mudancas = dados.model_dump(exclude_unset=True)
    for campo in ("tipo", "identificacao", "pedido", "combinacao"):
        if campo in mudancas:
            setattr(comodo, campo, mudancas[campo] or None)
    for parte, valor in (mudancas.get("materiais") or {}).items():
        setattr(comodo, f"material_{parte}", valor or None)
    if dados.medidas is not None:
        comodo.medidas = [
            MedidaComodo(ordem=i, **m.model_dump()) for i, m in enumerate(dados.medidas)
        ]
    registrar(
        sessao, usuario, "comodo", comodo.id, "alterar", None, {"campos": sorted(mudancas)}, ip
    )
    tocar(orcamento)
    sessao.commit()
    return comodo


def salvar_planta(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    planta: Planta,
    ip: str | None,
) -> Comodo:
    """Troca a planta do cômodo pela enviada (já validada) e registra quantas paredes ela tem."""
    orcamento = rascunho(sessao, usuario, orcamento_id)
    comodo = comodo_do(orcamento, comodo_id)
    comodo.planta = planta.model_dump(mode="json")
    resumo = {"paredes": len(planta.cantos), "pontos": len(planta.pontos)}
    registrar(sessao, usuario, "comodo", comodo.id, "planta", None, resumo, ip)
    tocar(orcamento)
    sessao.commit()
    return comodo


def remover_comodo(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, comodo_id: uuid.UUID, ip: str | None
) -> None:
    """Tira o cômodo do rascunho (o registro fica guardado)."""
    orcamento = rascunho(sessao, usuario, orcamento_id)
    comodo = comodo_do(orcamento, comodo_id)
    comodo.ativo = False
    agora = agora_utc()
    for movel in sessao.scalars(
        select(MontadorRetrato).where(
            MontadorRetrato.comodo_id == comodo.id, MontadorRetrato.removido_em.is_(None)
        )
    ):
        movel.removido_em = agora
    registrar(sessao, usuario, "comodo", comodo.id, "remover", None, None, ip)
    tocar(orcamento)
    sessao.commit()


def adicionar_foto(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    conteudo: bytes,
    ip: str | None,
) -> FotoComodo:
    """Guarda a foto do cômodo (JPEG, PNG ou WebP) com nome aleatório."""
    orcamento = rascunho(sessao, usuario, orcamento_id)
    comodo = comodo_do(orcamento, comodo_id)
    if len(comodo.fotos) >= FOTOS_POR_COMODO:
        raise LimiteDeFotos
    nome = arquivos.salvar_imagem(conteudo, PASTA_FOTOS)
    foto = FotoComodo(comodo_id=comodo.id, arquivo=nome, criado_por=usuario.id)
    sessao.add(foto)
    sessao.flush()
    registrar(sessao, usuario, "foto_comodo", foto.id, "criar", None, {"comodo_id": comodo.id}, ip)
    tocar(orcamento)
    sessao.commit()
    return foto


def remover_foto(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, foto_id: uuid.UUID, ip: str | None
) -> None:
    """Tira a foto do cômodo (o arquivo continua guardado com o registro)."""
    orcamento = rascunho(sessao, usuario, orcamento_id)
    foto = _foto(sessao, orcamento, foto_id)
    foto.ativo = False
    registrar(sessao, usuario, "foto_comodo", foto.id, "remover", None, None, ip)
    tocar(orcamento)
    sessao.commit()


def caminho_da_foto(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, foto_id: uuid.UUID
) -> Path:
    """Caminho do arquivo de uma foto ativa do orçamento visível ao usuário."""
    foto = _foto(sessao, obter(sessao, usuario, orcamento_id), foto_id)
    return arquivos.pasta(PASTA_FOTOS) / Path(foto.arquivo).name


def nome_do_comodo(comodo: Comodo) -> str:
    """Nome para exibir: tipo e identificação, ou só a identificação quando é Outro."""
    if not comodo.tipo:
        return "Novo cômodo"
    if comodo.tipo == "Outro":
        return comodo.identificacao or "Outro"
    return f"{comodo.tipo} {comodo.identificacao}" if comodo.identificacao else comodo.tipo


def rascunho(sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID) -> Orcamento:
    """Orçamento visível que ainda está em rascunho."""
    orcamento = obter(sessao, usuario, orcamento_id)
    if orcamento.situacao != SituacaoOrcamento.RASCUNHO:
        raise OrcamentoFechado
    return orcamento


def comodo_do(orcamento: Orcamento, comodo_id: uuid.UUID) -> Comodo:
    """Cômodo ativo do orçamento."""
    comodo = next((c for c in orcamento.comodos if c.id == comodo_id), None)
    if comodo is None:
        raise ComodoNaoEncontrado
    return comodo


def _foto(sessao: Session, orcamento: Orcamento, foto_id: uuid.UUID) -> FotoComodo:
    """Foto ativa de um cômodo ativo do orçamento."""
    foto = sessao.get(FotoComodo, foto_id)
    comodos = {c.id for c in orcamento.comodos}
    if foto is None or not foto.ativo or foto.comodo_id not in comodos:
        raise FotoNaoEncontrada
    return foto


def tocar(orcamento: Orcamento) -> None:
    """Marca o orçamento como alterado agora (sobe na lista)."""
    orcamento.atualizado_em = agora_utc()
