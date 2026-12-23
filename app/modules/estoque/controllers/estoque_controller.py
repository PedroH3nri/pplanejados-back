"""Rotas do estoque (Inventário > Estoque): saldo, movimentos, ajustes e notas."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.estoque.dtos.estoque_dtos import (
    AjusteEntrada,
    EstornoEntrada,
    FornecedorDoProduto,
    MovimentoSaida,
    NotaCriar,
    NotaSaida,
    ResumoEstoque,
    RetalhoSaida,
)
from app.modules.estoque.models import SituacaoRetalho, TipoMovimento
from app.modules.estoque.services import chapas_montador, fornecedores_do_produto
from app.modules.estoque.services import estoque_service as servico
from app.modules.montador.dtos.calculo import ItemEstoque
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/estoque", tags=["estoque"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_INVENTARIO))]
Gestao = Annotated[Usuario, Depends(exigir(Acao.EDITAR_INVENTARIO))]
Limite = Annotated[int, Query(ge=1, le=100)]
Deslocamento = Annotated[int, Query(ge=0)]
Busca = Annotated[str | None, Query(max_length=100)]


@router.get("/resumo")
def resumo(_: Leitor, sessao: SessaoBanco) -> ResumoEstoque:
    """Produtos com saldo, abaixo do mínimo, com reserva e valor em estoque."""
    return servico.resumo(sessao)


@router.get("/chapas")
def chapas(_: Leitor, sessao: SessaoBanco) -> list[ItemEstoque]:
    """Chapas livres no formato do plano de corte do montador."""
    return chapas_montador.chapas(sessao)


@router.get("/retalhos")
def listar_retalhos(
    _: Leitor,
    sessao: SessaoBanco,
    situacao: SituacaoRetalho | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[RetalhoSaida]:
    """Retalhos guardados pelos cortes (livres, reservados por uma ordem ou usados)."""
    itens, total = servico.listar_retalhos(sessao, situacao, limite, deslocamento)
    return Pagina(itens=[RetalhoSaida.model_validate(r) for r in itens], total=total)


@router.get("/movimentos")
def listar_movimentos(
    _: Leitor,
    sessao: SessaoBanco,
    produto_id: uuid.UUID | None = None,
    tipo: TipoMovimento | None = None,
    busca: Busca = None,
    limite: Limite = 10,
    deslocamento: Deslocamento = 0,
) -> Pagina[MovimentoSaida]:
    """Histórico de estoque, de um produto ou de todos."""
    itens, total = servico.listar_movimentos(sessao, produto_id, tipo, busca, limite, deslocamento)
    return Pagina(itens=[MovimentoSaida.model_validate(m) for m in itens], total=total)


@router.get("/produtos/{produto_id}/fornecedores")
def listar_fornecedores_do_produto(
    produto_id: uuid.UUID, _: Leitor, sessao: SessaoBanco
) -> list[FornecedorDoProduto]:
    """Fornecedores do produto com o último custo de cada um e o menor custo marcado."""
    return fornecedores_do_produto.listar(sessao, produto_id)


@router.post("/ajustes", status_code=status.HTTP_201_CREATED)
def ajustar(
    dados: AjusteEntrada, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> MovimentoSaida:
    """Ajuste de inventário com motivo; o saldo nunca fica negativo."""
    with _erros(sessao):
        movimento = servico.ajustar(sessao, gestor, dados, ip_cliente(request))
    return MovimentoSaida.model_validate(movimento)


@router.get("/notas")
def listar_notas(
    _: Leitor,
    sessao: SessaoBanco,
    fornecedor_id: uuid.UUID | None = None,
    produto_id: uuid.UUID | None = None,
    busca: Busca = None,
    limite: Limite = 10,
    deslocamento: Deslocamento = 0,
) -> Pagina[NotaSaida]:
    """Notas de compra lançadas, por fornecedor, produto, número ou nome do fornecedor."""
    itens, total = servico.listar_notas(
        sessao, fornecedor_id, produto_id, busca, limite, deslocamento
    )
    return Pagina(itens=[NotaSaida.model_validate(n) for n in itens], total=total)


@router.get("/notas/{nota_id}")
def obter_nota(nota_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> NotaSaida:
    """Uma nota com os itens e o custo efetivo de cada um."""
    with _erros(sessao):
        return NotaSaida.model_validate(servico.obter_nota(sessao, nota_id))


@router.post("/notas", status_code=status.HTTP_201_CREATED)
def lancar_nota(
    dados: NotaCriar, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> NotaSaida:
    """Registra a entrada por nota fiscal: saldo, custo médio e frete rateado."""
    with _erros(sessao):
        nota = servico.lancar_nota(sessao, gestor, dados, ip_cliente(request))
    return NotaSaida.model_validate(nota)


@router.post("/notas/{nota_id}/estorno")
def estornar_nota(
    nota_id: uuid.UUID,
    dados: EstornoEntrada,
    gestor: Gestao,
    sessao: SessaoBanco,
    request: Request,
) -> NotaSaida:
    """Estorna a nota inteira; nota lançada não se edita."""
    with _erros(sessao):
        nota = servico.estornar_nota(sessao, gestor, nota_id, dados.motivo, ip_cliente(request))
    return NotaSaida.model_validate(nota)


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros do estoque em respostas HTTP."""
    try:
        yield
    except servico.ProdutoInvalido:
        sessao.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado.") from None
    except servico.NotaNaoEncontrada:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota não encontrada.") from None
    except servico.SaldoInvalido:
        sessao.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "O movimento deixaria o saldo negativo."
        ) from None
    except (servico.NotaDuplicada, IntegrityError):
        sessao.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta nota já foi lançada.") from None
    except servico.NotaInvalida as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
