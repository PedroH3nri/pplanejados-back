"""Rotas dos móveis do montador no orçamento: salvar por cômodo, versões, recalcular e remover."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.modules.montador.dtos.orcamento import FotoObra, RenderDoItem, Retrato
from app.modules.montador.models.orcamento import MontadorRetrato
from app.modules.montador.services import renders
from app.modules.orcamentos.dtos.movel_dtos import (
    DiferencaMovel,
    FotoObraEntrada,
    MovelEntrada,
    MovelSaida,
    ProjetoMovel,
    RenderEntrada,
)
from app.modules.orcamentos.services import movel_service as servico
from app.modules.orcamentos.services import orcamento_service as orcamentos
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao, pode

router = APIRouter(prefix="/orcamentos", tags=["orcamentos"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_ORCAMENTOS))]
Editor = Annotated[Usuario, Depends(exigir(Acao.SALVAR_ORCAMENTO))]


@router.get("/{orcamento_id}/moveis")
def listar(orcamento_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> list[MovelSaida]:
    """Móveis do orçamento (última versão de cada item)."""
    with _erros():
        itens = servico.listar(sessao, usuario, orcamento_id)
    return [_saida(sessao, usuario, r) for r in itens]


@router.post("/{orcamento_id}/comodos/{comodo_id}/moveis", status_code=status.HTTP_201_CREATED)
def salvar(
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    entrada: MovelEntrada,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> MovelSaida:
    """Salva o móvel do montador no cômodo (item novo ou versão seguinte)."""
    with _erros():
        retrato = servico.salvar(
            sessao, usuario, orcamento_id, comodo_id, entrada, ip_cliente(request)
        )
    return _saida(sessao, usuario, retrato)


@router.get("/{orcamento_id}/moveis/{item}/versoes")
def versoes(
    orcamento_id: uuid.UUID, item: int, usuario: Leitor, sessao: SessaoBanco
) -> list[MovelSaida]:
    """Versões do item, da primeira à última."""
    with _erros():
        lista = servico.versoes(sessao, usuario, orcamento_id, item)
    return [_saida(sessao, usuario, r) for r in lista]


@router.get("/{orcamento_id}/versoes/{retrato_id}/projeto")
def projeto(
    orcamento_id: uuid.UUID, retrato_id: int, usuario: Editor, sessao: SessaoBanco
) -> ProjetoMovel:
    """Projeto congelado da versão, para editar no montador (salvar cria a versão seguinte)."""
    with _erros():
        linha = servico.versao(sessao, usuario, orcamento_id, retrato_id)
    return ProjetoMovel(
        item=linha.item,
        versao=linha.versao,
        comodo_id=linha.comodo_id,
        nome=linha.nome,
        quantidade=linha.quantidade,
        projeto=servico.projeto_de(linha).projeto,
    )


@router.post("/{orcamento_id}/versoes/{retrato_id}/recalcular")
def recalcular(
    orcamento_id: uuid.UUID, retrato_id: int, usuario: Editor, sessao: SessaoBanco
) -> DiferencaMovel:
    """Quanto a versão custaria hoje; as linhas do custo só para quem vê custos."""
    with _erros():
        dif = servico.recalcular(sessao, usuario, orcamento_id, retrato_id)
    linhas = dif.linhas if pode(usuario.perfil, Acao.VER_CUSTOS) else None
    return DiferencaMovel(
        versao=dif.versao,
        preco_congelado=dif.preco_congelado,
        preco_atual=dif.preco_atual,
        diferenca=dif.diferenca,
        linhas=linhas,
    )


@router.delete("/{orcamento_id}/moveis/{item}", status_code=status.HTTP_204_NO_CONTENT)
def remover(
    orcamento_id: uuid.UUID, item: int, usuario: Editor, sessao: SessaoBanco, request: Request
) -> None:
    """Tira o item do rascunho."""
    with _erros():
        servico.remover(sessao, usuario, orcamento_id, item, ip_cliente(request))


@router.post("/{orcamento_id}/moveis/{item}/fotos-obra", status_code=status.HTTP_201_CREATED)
def guardar_foto_obra(
    orcamento_id: uuid.UUID,
    item: int,
    entrada: FotoObraEntrada,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> FotoObra:
    """Guarda a foto da obra no item."""
    with _erros():
        return servico.guardar_foto_obra(
            sessao, usuario, orcamento_id, item, entrada.foto, entrada.legenda, ip_cliente(request)
        )


@router.get("/{orcamento_id}/moveis/{item}/fotos-obra")
def fotos_obra(
    orcamento_id: uuid.UUID, item: int, usuario: Leitor, sessao: SessaoBanco
) -> list[FotoObra]:
    """Fotos da obra do item."""
    with _erros():
        return servico.fotos_obra(sessao, usuario, orcamento_id, item)


@router.post("/{orcamento_id}/moveis/{item}/renders", status_code=status.HTTP_201_CREATED)
def guardar_render(
    orcamento_id: uuid.UUID,
    item: int,
    entrada: RenderEntrada,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> RenderDoItem:
    """Põe a imagem do render na folha da proposta do item."""
    with _erros():
        return servico.guardar_render(
            sessao, usuario, orcamento_id, item, entrada.model_dump(), ip_cliente(request)
        )


@router.get("/{orcamento_id}/moveis/{item}/renders")
def renders_do_item(
    orcamento_id: uuid.UUID, item: int, usuario: Leitor, sessao: SessaoBanco
) -> list[RenderDoItem]:
    """Imagens de render do item."""
    with _erros():
        return servico.renders_do_orcamento(sessao, usuario, orcamento_id, item)


@router.get("/{orcamento_id}/renders")
def renders_do_orcamento(
    orcamento_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco
) -> list[RenderDoItem]:
    """Imagens de render de todos os itens, para a folha da proposta."""
    with _erros():
        return servico.renders_do_orcamento(sessao, usuario, orcamento_id)


@router.delete(
    "/{orcamento_id}/moveis/{item}/renders/{render_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remover_render(
    orcamento_id: uuid.UUID,
    item: int,
    render_id: int,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Tira a imagem da proposta do item."""
    with _erros():
        servico.remover_render(sessao, usuario, orcamento_id, item, render_id, ip_cliente(request))


def _saida(sessao: SessaoBanco, usuario: Usuario, retrato: Retrato) -> MovelSaida:
    """Item para a tela; custo e margem só para quem vê custos."""
    ve_custos = pode(usuario.perfil, Acao.VER_CUSTOS)
    linha = sessao.get(MontadorRetrato, retrato.id)
    return MovelSaida(
        id=retrato.id,
        item=retrato.item,
        versao=retrato.versao,
        comodo_id=linha.comodo_id if linha else None,
        nome=retrato.nome,
        quantidade=retrato.quantidade,
        medidas=retrato.medidas,
        preco_unitario=retrato.preco_unitario,
        preco_total=retrato.preco_total,
        custo_total=retrato.custo_total if ve_custos else None,
        margem_final=retrato.margem_final if ve_custos else None,
        abaixo_minima=retrato.abaixo_minima,
        materiais=retrato.materiais,
        foto=retrato.foto,
        autor=retrato.autor,
        criado_em=retrato.criado_em,
    )


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros dos serviços em respostas HTTP."""
    erros = {
        orcamentos.OrcamentoNaoEncontrado: (404, "Orçamento não encontrado."),
        orcamentos.ComodoNaoEncontrado: (404, "Cômodo não encontrado."),
        servico.ItemNaoEncontrado: (404, "Móvel não encontrado neste orçamento."),
        orcamentos.OrcamentoFechado: (409, "Orçamento já enviado: não muda mais."),
        renders.LimiteDeRendersError: (422, "Este móvel já tem 6 imagens na proposta."),
        renders.RenderNaoEncontradoError: (404, "Imagem não encontrada neste móvel."),
        renders.SemPermissaoError: (403, "Seu perfil não usa o montador."),
    }
    try:
        yield
    except tuple(erros) as erro:
        codigo, mensagem = erros[type(erro)]
        raise HTTPException(codigo, mensagem) from None
