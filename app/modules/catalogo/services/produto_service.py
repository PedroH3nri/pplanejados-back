"""Regras dos produtos: código e nome únicos, chapa com tamanho, fiscal herdado e foto."""

import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.catalogo.dtos.catalogo_dtos import ProdutoAtualizar, ProdutoCriar, ProdutoRapido
from app.modules.catalogo.models import CategoriaProduto, Produto, Unidade
from app.modules.catalogo.services import categoria_service
from app.modules.catalogo.services.heranca import CAMPOS_FISCAIS, herdar, marcar_proprios
from app.modules.montador.models.catalogo import MontadorTextura
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO
from app.modules.usuarios.models import Usuario
from app.shared import arquivos

PASTA_FOTOS = "produtos"
ANULAVEIS = {
    *("compra_por", "chapa_largura", "chapa_altura", "espessura", "uso_montador"),
    *("material_chapa", "textura_id"),
    *("ncm", "cest", "icms_cst", "unidade_tributavel"),
}


class ProdutoNaoEncontrado(Exception):
    """Produto inexistente."""


class NomeOuCodigoEmUso(Exception):
    """Já existe produto com este nome ou código."""


class TexturaInvalida(Exception):
    """A textura informada não existe nos cadastros do montador."""


class ChapaSemTamanho(Exception):
    """Produto por chapa ficaria sem largura ou altura."""


@dataclass
class FiltroProdutos:
    """Busca, categoria, só abaixo do mínimo e paginação da lista de produtos."""

    busca: str | None = None
    categoria_id: uuid.UUID | None = None
    abaixo_minimo: bool = False
    inativos: bool = False
    limite: int = 10
    deslocamento: int = 0


def listar(sessao: Session, filtro: FiltroProdutos) -> tuple[list[Produto], int]:
    """Produtos por categoria e nome, com o total para a paginação."""
    consulta = _consulta(filtro)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    pagina = consulta.order_by(CategoriaProduto.nome, Produto.nome)
    return list(sessao.scalars(pagina.limit(filtro.limite).offset(filtro.deslocamento))), total


def obter(sessao: Session, produto_id: uuid.UUID) -> Produto:
    """Um produto pelo id."""
    produto = sessao.get(Produto, produto_id)
    if produto is None:
        raise ProdutoNaoEncontrado
    return produto


def criar(sessao: Session, dados: ProdutoCriar, autor: Usuario, ip: str | None) -> Produto:
    """Cadastra o produto; perda e fiscal não enviados vêm da categoria."""
    _garantir_livres(sessao, dados.nome, dados.codigo, None)
    _conferir_textura(sessao, dados.textura_id)
    categoria = categoria_service.obter(sessao, dados.categoria_id)
    campos = dados.model_dump()
    if campos["perda_percentual"] is None:
        campos["perda_percentual"] = categoria.perda_percentual
    produto = Produto(**campos, criado_por=autor.id)
    produto.categoria = categoria
    enviados = {c for c in dados.model_fields_set if c in CAMPOS_FISCAIS}
    enviados -= {"unidade_tributavel"} if produto.unidade_tributavel is None else set()
    herdar(produto, preservar=enviados)
    marcar_proprios(produto)
    return _gravar_novo(sessao, produto, autor, ip, dados.model_dump())


def criar_rapido(sessao: Session, dados: ProdutoRapido, autor: Usuario, ip: str | None) -> Produto:
    """Cadastro rápido: unidade, perda e fiscal vêm da categoria; fica incompleto.

    Chapa nasce sem tamanho até alguém completar o cadastro.
    """
    _garantir_livres(sessao, dados.nome, dados.codigo, None)
    categoria = categoria_service.obter(sessao, dados.categoria_id)
    produto = Produto(
        codigo=dados.codigo,
        nome=dados.nome,
        unidade=categoria.unidade,
        perda_percentual=categoria.perda_percentual,
        campos_proprios=[],
        cadastro_incompleto=True,
        criado_por=autor.id,
    )
    produto.categoria = categoria
    herdar(produto)
    return _gravar_novo(sessao, produto, autor, ip, {**dados.model_dump(), "rapido": True})


def atualizar(
    sessao: Session, produto_id: uuid.UUID, dados: ProdutoAtualizar, autor: Usuario, ip: str | None
) -> Produto:
    """Altera o produto; trocar a categoria traz o fiscal dela para os campos herdados."""
    produto = obter(sessao, produto_id)
    enviados = dados.model_dump(exclude_unset=True)
    mudancas = {c: v for c, v in enviados.items() if v is not None or c in ANULAVEIS}
    if "nome" in mudancas or "codigo" in mudancas:
        nome = mudancas.get("nome", produto.nome)
        _garantir_livres(sessao, nome, mudancas.get("codigo", produto.codigo), produto.id)
    _conferir_textura(sessao, mudancas.get("textura_id"))
    antes = {campo: getattr(produto, campo) for campo in mudancas}
    for campo, valor in mudancas.items():
        setattr(produto, campo, valor)
    if produto.unidade == Unidade.CHAPA and not (produto.chapa_largura and produto.chapa_altura):
        raise ChapaSemTamanho
    if "categoria_id" in mudancas:
        produto.categoria = categoria_service.obter(sessao, mudancas["categoria_id"])
        herdar(produto, preservar={c for c in CAMPOS_FISCAIS if c in mudancas})
    marcar_proprios(produto)
    produto.cadastro_incompleto = False
    registrar(sessao, autor, "produto", produto.id, "alterar", antes, mudancas, ip)
    sessao.commit()
    return produto


def trocar_foto(
    sessao: Session, produto_id: uuid.UUID, conteudo: bytes, autor: Usuario, ip: str | None
) -> Produto:
    """Grava a foto nova do produto e apaga a anterior."""
    produto = obter(sessao, produto_id)
    nome = arquivos.salvar_imagem(conteudo, PASTA_FOTOS)
    anterior, produto.foto = produto.foto, nome
    registrar(sessao, autor, "produto", produto.id, "trocar_foto", None, None, ip)
    sessao.commit()
    arquivos.remover(anterior, PASTA_FOTOS)
    return produto


def caminho_da_foto(sessao: Session, produto_id: uuid.UUID) -> Path:
    """Arquivo da foto do produto."""
    produto = obter(sessao, produto_id)
    if not produto.foto:
        raise ProdutoNaoEncontrado
    return arquivos.pasta(PASTA_FOTOS) / produto.foto


def _consulta(filtro: FiltroProdutos) -> Select[tuple[Produto]]:
    """Consulta dos produtos com os filtros da tela."""
    consulta = select(Produto).join(CategoriaProduto, Produto.categoria_id == CategoriaProduto.id)
    if not filtro.inativos:
        consulta = consulta.where(Produto.ativo.is_(True))
    if filtro.categoria_id:
        consulta = consulta.where(Produto.categoria_id == filtro.categoria_id)
    if filtro.abaixo_minimo:
        consulta = consulta.where(Produto.saldo - Produto.reservado < Produto.estoque_minimo)
    if filtro.busca and filtro.busca.strip():
        termo = f"%{filtro.busca.strip().lower()}%"
        consulta = consulta.where(
            or_(func.lower(Produto.nome).like(termo), func.lower(Produto.codigo).like(termo))
        )
    return consulta


def _gravar_novo(
    sessao: Session, produto: Produto, autor: Usuario, ip: str | None, depois: dict
) -> Produto:
    """Grava o produto novo com o registro de auditoria."""
    sessao.add(produto)
    sessao.flush()
    registrar(sessao, autor, "produto", produto.id, "criar", None, depois, ip)
    sessao.commit()
    return produto


def _garantir_livres(sessao: Session, nome: str, codigo: str, ignorar: uuid.UUID | None) -> None:
    """Impede dois produtos com o mesmo nome ou o mesmo código."""
    consulta = select(Produto.id).where(
        or_(func.lower(Produto.nome) == nome.lower(), Produto.codigo == codigo)
    )
    if ignorar:
        consulta = consulta.where(Produto.id != ignorar)
    if sessao.scalar(consulta):
        raise NomeOuCodigoEmUso


def _conferir_textura(sessao: Session, textura_id: str | None) -> None:
    """Textura do plano de corte precisa existir nos cadastros do montador (ou no padrão)."""
    padrao = {t.id for t in TEXTURAS_PADRAO}
    if textura_id and textura_id not in padrao and sessao.get(MontadorTextura, textura_id) is None:
        raise TexturaInvalida
