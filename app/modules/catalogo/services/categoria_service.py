"""Regras das categorias: nome único, chave estável e fiscal passado aos produtos."""

import re
import unicodedata
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.catalogo.dtos.catalogo_dtos import CategoriaAtualizar, CategoriaCriar
from app.modules.catalogo.models import CategoriaProduto, Produto
from app.modules.catalogo.services.heranca import CAMPOS_FISCAIS, herdar, marcar_proprios
from app.modules.usuarios.models import Usuario

ANULAVEIS = {"margem_padrao", "descricao", "ncm", "cest", "icms_cst", "unidade_tributavel"}


class CategoriaNaoEncontrada(Exception):
    """Categoria inexistente."""


class NomeDeCategoriaEmUso(Exception):
    """Já existe categoria com este nome."""


@dataclass
class Contagem:
    """Números da categoria para a tela: produtos, fiscal próprio, abaixo do mínimo e valor."""

    produtos: int = 0
    com_fiscal_proprio: int = 0
    abaixo_minimo: int = 0
    valor_estoque: Decimal = Decimal("0")


def listar(sessao: Session, incluir_inativas: bool) -> list[tuple[CategoriaProduto, Contagem]]:
    """Categorias por nome, com a contagem dos produtos ativos de cada uma."""
    consulta = select(CategoriaProduto).order_by(CategoriaProduto.nome)
    if not incluir_inativas:
        consulta = consulta.where(CategoriaProduto.ativo.is_(True))
    categorias = list(sessao.scalars(consulta))
    contagem = contar(sessao)
    return [(c, contagem.get(c.id, Contagem())) for c in categorias]


def obter(sessao: Session, categoria_id: uuid.UUID) -> CategoriaProduto:
    """Uma categoria pelo id."""
    categoria = sessao.get(CategoriaProduto, categoria_id)
    if categoria is None:
        raise CategoriaNaoEncontrada
    return categoria


def criar(
    sessao: Session, dados: CategoriaCriar, autor: Usuario, ip: str | None
) -> CategoriaProduto:
    """Cadastra uma categoria com nome único e chave tirada do nome."""
    _garantir_nome_livre(sessao, dados.nome, None)
    categoria = CategoriaProduto(
        **dados.model_dump(), chave=_chave_livre(sessao, dados.nome), criado_por=autor.id
    )
    sessao.add(categoria)
    sessao.flush()
    registrar(sessao, autor, "categoria", categoria.id, "criar", None, dados.model_dump(), ip)
    sessao.commit()
    return categoria


def atualizar(
    sessao: Session,
    categoria_id: uuid.UUID,
    dados: CategoriaAtualizar,
    autor: Usuario,
    ip: str | None,
) -> tuple[CategoriaProduto, int, int]:
    """Altera a categoria e passa o fiscal novo aos produtos que herdam dela."""
    categoria = obter(sessao, categoria_id)
    enviados = dados.model_dump(exclude_unset=True)
    mudancas = {c: v for c, v in enviados.items() if v is not None or c in ANULAVEIS}
    if "nome" in mudancas:
        _garantir_nome_livre(sessao, mudancas["nome"], categoria.id)
    antes = {campo: getattr(categoria, campo) for campo in mudancas}
    for campo, valor in mudancas.items():
        setattr(categoria, campo, valor)
    atualizados, mantidos = _propagar(sessao, categoria)
    registrar(sessao, autor, "categoria", categoria.id, "alterar", antes, mudancas, ip)
    sessao.commit()
    return categoria, atualizados, mantidos


def contar(sessao: Session) -> dict[uuid.UUID, Contagem]:
    """Contagem dos produtos ativos por categoria."""
    produtos = sessao.scalars(select(Produto).where(Produto.ativo.is_(True)))
    contagem: dict[uuid.UUID, Contagem] = {}
    for produto in produtos:
        c = contagem.setdefault(produto.categoria_id, Contagem())
        c.produtos += 1
        c.com_fiscal_proprio += bool(produto.campos_proprios)
        c.abaixo_minimo += produto.abaixo_minimo
        c.valor_estoque += produto.saldo * produto.custo_medio
    return contagem


def _propagar(sessao: Session, categoria: CategoriaProduto) -> tuple[int, int]:
    """Atualiza os produtos que herdam; os com campo próprio mantêm esse campo."""
    produtos = sessao.scalars(select(Produto).where(Produto.categoria_id == categoria.id))
    atualizados = mantidos = 0
    for produto in produtos:
        antes = {c: getattr(produto, c) for c in CAMPOS_FISCAIS}
        herdar(produto)
        marcar_proprios(produto)
        atualizados += any(getattr(produto, c) != antes[c] for c in CAMPOS_FISCAIS)
        mantidos += bool(produto.campos_proprios)
    return atualizados, mantidos


def _chave_livre(sessao: Session, nome: str) -> str:
    """Chave estável sem acento nem espaço, com sufixo se já existir."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "_", sem_acento.lower()).strip("_")[:34] or "categoria"
    chave, n = base, 2
    while sessao.scalar(select(CategoriaProduto.id).where(CategoriaProduto.chave == chave)):
        chave, n = f"{base}_{n}", n + 1
    return chave


def _garantir_nome_livre(sessao: Session, nome: str, ignorar: uuid.UUID | None) -> None:
    """Impede duas categorias com o mesmo nome, sem diferenciar maiúsculas."""
    consulta = select(CategoriaProduto.id).where(func.lower(CategoriaProduto.nome) == nome.lower())
    if ignorar:
        consulta = consulta.where(CategoriaProduto.id != ignorar)
    if sessao.scalar(consulta):
        raise NomeDeCategoriaEmUso
