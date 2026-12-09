"""Regras dos fornecedores: CNPJ único, categorias que vende e produtos vinculados."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.auditoria.services import auditoria_service as auditoria
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.catalogo.models import CategoriaProduto, Produto
from app.modules.fornecedores.dtos.fornecedor_dtos import (
    FornecedorAtualizar,
    FornecedorCriar,
    FornecedorRapido,
    VinculoEntrada,
)
from app.modules.fornecedores.models import Fornecedor, ProdutoFornecedor
from app.modules.usuarios.models import Usuario

OBRIGATORIOS = {"razao_social", "nome_fantasia", "cnpj", "categorias", "servico", "ativo"}


class FornecedorNaoEncontrado(Exception):
    """Fornecedor inexistente."""


class CnpjEmUso(Exception):
    """Já existe fornecedor com este CNPJ."""


class ProdutoInvalido(Exception):
    """Produto inexistente para vincular."""


class VinculoNaoEncontrado(Exception):
    """O produto não está vinculado a este fornecedor."""


class CategoriaInvalida(Exception):
    """Alguma categoria informada não existe."""


class SemCategorias(Exception):
    """Fornecedor de produtos ficaria sem nenhuma categoria."""


def listar(
    sessao: Session,
    busca: str | None,
    categoria: str | None,
    produto_id: uuid.UUID | None,
    inativos: bool,
) -> list[Fornecedor]:
    """Fornecedores por nome, com busca, filtro pela categoria que vendem ou por produto."""
    consulta = select(Fornecedor).order_by(Fornecedor.nome_fantasia)
    if not inativos:
        consulta = consulta.where(Fornecedor.ativo.is_(True))
    if busca:
        termo = f"%{busca.strip()}%"
        consulta = consulta.where(
            or_(
                Fornecedor.nome_fantasia.ilike(termo),
                Fornecedor.razao_social.ilike(termo),
                Fornecedor.cnpj.like(termo),
            )
        )
    if produto_id:
        vendem = select(ProdutoFornecedor.fornecedor_id).where(
            ProdutoFornecedor.produto_id == produto_id
        )
        consulta = consulta.where(Fornecedor.id.in_(vendem))
    fornecedores = list(sessao.scalars(consulta))
    if categoria:
        fornecedores = [f for f in fornecedores if categoria in f.categorias]
    return fornecedores


def vincular_se_preciso(sessao: Session, fornecedor_id: uuid.UUID, produto_id: uuid.UUID) -> None:
    """Liga o produto ao fornecedor quando uma nota traz um produto ainda sem vínculo."""
    existe = sessao.scalar(
        select(ProdutoFornecedor.id).where(
            ProdutoFornecedor.fornecedor_id == fornecedor_id,
            ProdutoFornecedor.produto_id == produto_id,
        )
    )
    if existe is None:
        sessao.add(ProdutoFornecedor(fornecedor_id=fornecedor_id, produto_id=produto_id))


def obter(sessao: Session, fornecedor_id: uuid.UUID) -> Fornecedor:
    """Busca um fornecedor pelo id."""
    fornecedor = sessao.get(Fornecedor, fornecedor_id)
    if fornecedor is None:
        raise FornecedorNaoEncontrado
    return fornecedor


def historico(sessao: Session, fornecedor_id: uuid.UUID) -> list[RegistroAuditoria]:
    """Registros de auditoria do fornecedor, do mais novo para o mais antigo."""
    obter(sessao, fornecedor_id)
    return auditoria.historico(sessao, [fornecedor_id])


def criar(sessao: Session, autor: Usuario, dados: FornecedorCriar, ip: str | None) -> Fornecedor:
    """Cadastra o fornecedor com CNPJ único."""
    _garantir_cnpj_livre(sessao, dados.cnpj, None)
    _conferir_categorias(sessao, dados.categorias)
    fornecedor = Fornecedor(**dados.model_dump(), criado_por=autor.id)
    sessao.add(fornecedor)
    sessao.flush()
    registrar(sessao, autor, "fornecedor", fornecedor.id, "criar", None, dados.model_dump(), ip)
    sessao.commit()
    return fornecedor


def criar_rapido(
    sessao: Session, autor: Usuario, dados: FornecedorRapido, ip: str | None
) -> Fornecedor:
    """Cadastro rápido: sem categorias o fornecedor fica como cadastro incompleto."""
    _garantir_cnpj_livre(sessao, dados.cnpj, None)
    campos = dados.model_dump()
    campos["razao_social"] = campos["razao_social"] or dados.nome_fantasia
    fornecedor = Fornecedor(**campos, categorias=[], criado_por=autor.id)
    sessao.add(fornecedor)
    sessao.flush()
    registrar(
        sessao, autor, "fornecedor", fornecedor.id, "criar", None, {**campos, "rapido": True}, ip
    )
    sessao.commit()
    return fornecedor


def atualizar(
    sessao: Session,
    autor: Usuario,
    fornecedor_id: uuid.UUID,
    dados: FornecedorAtualizar,
    ip: str | None,
) -> Fornecedor:
    """Altera o fornecedor e registra o antes e depois."""
    fornecedor = obter(sessao, fornecedor_id)
    enviados = dados.model_dump(exclude_unset=True)
    mudancas = {c: v for c, v in enviados.items() if v is not None or c not in OBRIGATORIOS}
    if "cnpj" in mudancas:
        _garantir_cnpj_livre(sessao, mudancas["cnpj"], fornecedor.id)
    if "categorias" in mudancas:
        _conferir_categorias(sessao, mudancas["categorias"])
    servico = mudancas.get("servico", fornecedor.servico)
    if not servico and not mudancas.get("categorias", fornecedor.categorias):
        raise SemCategorias
    antes = {c: getattr(fornecedor, c) for c in mudancas}
    for campo, valor in mudancas.items():
        setattr(fornecedor, campo, valor)
    registrar(sessao, autor, "fornecedor", fornecedor.id, "alterar", antes, mudancas, ip)
    sessao.commit()
    return fornecedor


def vincular(
    sessao: Session,
    autor: Usuario,
    fornecedor_id: uuid.UUID,
    dados: VinculoEntrada,
    ip: str | None,
) -> Fornecedor:
    """Vincula um produto ao fornecedor, ou atualiza o código se já estiver vinculado."""
    fornecedor = obter(sessao, fornecedor_id)
    produto = sessao.get(Produto, dados.produto_id)
    if produto is None or not produto.ativo:
        raise ProdutoInvalido
    vinculo = next((v for v in fornecedor.produtos if v.produto_id == produto.id), None)
    if vinculo is None:
        fornecedor.produtos.append(ProdutoFornecedor(produto_id=produto.id, codigo=dados.codigo))
    else:
        vinculo.codigo = dados.codigo
    registrar(
        sessao, autor, "fornecedor", fornecedor.id, "vincular_produto", None, dados.model_dump(), ip
    )
    sessao.commit()
    sessao.refresh(fornecedor)
    return fornecedor


def desvincular(
    sessao: Session,
    autor: Usuario,
    fornecedor_id: uuid.UUID,
    produto_id: uuid.UUID,
    ip: str | None,
) -> Fornecedor:
    """Tira o produto da lista do fornecedor (as notas antigas continuam)."""
    fornecedor = obter(sessao, fornecedor_id)
    vinculo = next((v for v in fornecedor.produtos if v.produto_id == produto_id), None)
    if vinculo is None:
        raise VinculoNaoEncontrado
    fornecedor.produtos.remove(vinculo)
    dados = {"produto_id": produto_id}
    registrar(sessao, autor, "fornecedor", fornecedor.id, "desvincular_produto", dados, None, ip)
    sessao.commit()
    return fornecedor


def _garantir_cnpj_livre(sessao: Session, cnpj: str, ignorar: uuid.UUID | None) -> None:
    """Impede dois fornecedores com o mesmo CNPJ."""
    consulta = select(Fornecedor.id).where(Fornecedor.cnpj == cnpj)
    if ignorar:
        consulta = consulta.where(Fornecedor.id != ignorar)
    if sessao.scalar(consulta):
        raise CnpjEmUso


def _conferir_categorias(sessao: Session, chaves: list[str]) -> None:
    """Todas as categorias informadas precisam existir."""
    existentes = set(
        sessao.scalars(select(CategoriaProduto.chave).where(CategoriaProduto.chave.in_(chaves)))
    )
    if set(chaves) - existentes:
        raise CategoriaInvalida
