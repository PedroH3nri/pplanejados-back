"""Rotas das formas de pagamento: todos que fazem orçamento leem, só o gerente altera e remove."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.modules.usuarios.models import Usuario
from app.modules.vendas.dtos.forma_dtos import FormaAtualizar, FormaCriar, FormaSaida
from app.modules.vendas.services import forma_service as servico
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/formas-pagamento", tags=["vendas"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_ORCAMENTOS))]
Editor = Annotated[Usuario, Depends(exigir(Acao.EDITAR_FORMAS_PAGAMENTO))]


@router.get("")
def listar(usuario: Leitor, sessao: SessaoBanco, todas: bool = False) -> list[FormaSaida]:
    """Formas ativas (com todas=true, também as desligadas)."""
    return [FormaSaida.model_validate(f) for f in servico.listar(sessao, so_ativas=not todas)]


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(dados: FormaCriar, usuario: Editor, sessao: SessaoBanco, request: Request) -> FormaSaida:
    """Cadastra uma nova forma de pagamento."""
    with _erros():
        forma = servico.criar(sessao, usuario, dados, ip_cliente(request))
    return FormaSaida.model_validate(forma)


@router.patch("/{forma_id}")
def atualizar(
    forma_id: uuid.UUID,
    dados: FormaAtualizar,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> FormaSaida:
    """Muda nome, situação, parcelas, taxa ou prazo da forma."""
    with _erros():
        forma = servico.atualizar(sessao, usuario, forma_id, dados, ip_cliente(request))
    return FormaSaida.model_validate(forma)


@router.delete("/{forma_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover(forma_id: uuid.UUID, usuario: Editor, sessao: SessaoBanco, request: Request) -> None:
    """Remove a forma; vendas e orçamentos antigos continuam com ela."""
    with _erros():
        servico.remover(sessao, usuario, forma_id, ip_cliente(request))


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros do cadastro de formas em respostas HTTP."""
    erros = {
        servico.FormaNaoEncontrada: (404, "Forma de pagamento não encontrada."),
        servico.FormaDuplicada: (409, "Já existe uma forma com esse nome."),
        servico.UltimaFormaAtiva: (422, "Deixe pelo menos uma forma ativa."),
    }
    try:
        yield
    except tuple(erros) as erro:
        codigo, mensagem = erros[type(erro)]
        raise HTTPException(codigo, mensagem) from None
