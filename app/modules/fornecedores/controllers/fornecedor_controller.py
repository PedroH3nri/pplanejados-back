"""Rotas de fornecedores (Inventário > Fornecedores e a página de cada um)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.modules.auditoria.dtos.auditoria_dtos import ItemHistorico
from app.modules.auditoria.services.auditoria_service import nomes_dos_autores
from app.modules.fornecedores.dtos.fornecedor_dtos import (
    FornecedorAtualizar,
    FornecedorCriar,
    FornecedorRapido,
    FornecedorSaida,
    VinculoEntrada,
)
from app.modules.fornecedores.services import fornecedor_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/fornecedores", tags=["fornecedores"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_INVENTARIO))]
Gestao = Annotated[Usuario, Depends(exigir(Acao.EDITAR_INVENTARIO))]


@router.get("")
def listar(
    _: Leitor,
    sessao: SessaoBanco,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    categoria: Annotated[str | None, Query(max_length=40)] = None,
    produto_id: uuid.UUID | None = None,
    inativos: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[FornecedorSaida]:
    """Fornecedores com busca por nome ou CNPJ e filtro pela categoria ou pelo produto."""
    itens = servico.listar(sessao, busca, categoria, produto_id, inativos)
    pagina = itens[deslocamento : deslocamento + limite]
    return Pagina(itens=[FornecedorSaida.model_validate(f) for f in pagina], total=len(itens))


@router.get("/{fornecedor_id}")
def obter(fornecedor_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> FornecedorSaida:
    """Ficha do fornecedor com os produtos vinculados."""
    with _erros():
        return FornecedorSaida.model_validate(servico.obter(sessao, fornecedor_id))


@router.get("/{fornecedor_id}/historico")
def historico(fornecedor_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> list[ItemHistorico]:
    """Linha do tempo do fornecedor: cadastro, alterações e produtos vinculados."""
    with _erros():
        registros = servico.historico(sessao, fornecedor_id)
    nomes = nomes_dos_autores(sessao, registros)
    return [
        ItemHistorico.model_validate(r).model_copy(update={"usuario_nome": nomes.get(r.usuario_id)})
        for r in registros
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(
    dados: FornecedorCriar, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> FornecedorSaida:
    """Cadastra um fornecedor (gerente e marceneiro)."""
    with _erros():
        fornecedor = servico.criar(sessao, gestor, dados, ip_cliente(request))
    return FornecedorSaida.model_validate(fornecedor)


@router.post("/rapido", status_code=status.HTTP_201_CREATED)
def criar_rapido(
    dados: FornecedorRapido, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> FornecedorSaida:
    """Cadastro rápido dentro do pedido ou da nota; fica como cadastro incompleto."""
    with _erros():
        fornecedor = servico.criar_rapido(sessao, gestor, dados, ip_cliente(request))
    return FornecedorSaida.model_validate(fornecedor)


@router.patch("/{fornecedor_id}")
def atualizar(
    fornecedor_id: uuid.UUID,
    dados: FornecedorAtualizar,
    gestor: Gestao,
    sessao: SessaoBanco,
    request: Request,
) -> FornecedorSaida:
    """Altera dados do fornecedor ou a situação (ativo/inativo)."""
    with _erros():
        fornecedor = servico.atualizar(sessao, gestor, fornecedor_id, dados, ip_cliente(request))
    return FornecedorSaida.model_validate(fornecedor)


@router.post("/{fornecedor_id}/produtos")
def vincular(
    fornecedor_id: uuid.UUID,
    dados: VinculoEntrada,
    gestor: Gestao,
    sessao: SessaoBanco,
    request: Request,
) -> FornecedorSaida:
    """Vincula um produto ao fornecedor com o código dele."""
    with _erros():
        fornecedor = servico.vincular(sessao, gestor, fornecedor_id, dados, ip_cliente(request))
    return FornecedorSaida.model_validate(fornecedor)


@router.delete("/{fornecedor_id}/produtos/{produto_id}")
def desvincular(
    fornecedor_id: uuid.UUID,
    produto_id: uuid.UUID,
    gestor: Gestao,
    sessao: SessaoBanco,
    request: Request,
) -> FornecedorSaida:
    """Tira um produto da lista do fornecedor."""
    with _erros():
        fornecedor = servico.desvincular(
            sessao, gestor, fornecedor_id, produto_id, ip_cliente(request)
        )
    return FornecedorSaida.model_validate(fornecedor)


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros do serviço de fornecedores em respostas HTTP."""
    try:
        yield
    except servico.FornecedorNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fornecedor não encontrado.") from None
    except servico.CnpjEmUso:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Já existe fornecedor com este CNPJ."
        ) from None
    except servico.SemCategorias:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Escolha pelo menos uma categoria que o fornecedor vende.",
        ) from None
    except servico.CategoriaInvalida:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Categoria não encontrada."
        ) from None
    except servico.ProdutoInvalido:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado.") from None
    except servico.VinculoNaoEncontrado:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Este produto não está vinculado ao fornecedor."
        ) from None
