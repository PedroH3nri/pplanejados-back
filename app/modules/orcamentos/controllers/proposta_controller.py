"""Rotas da proposta: resumo, desconto, indicação, pagamento, aprovação, envio e versões."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.modules.orcamentos.dtos.proposta_dtos import (
    PagamentoSaida,
    PropostaAtualizar,
    PropostaSaida,
    VersaoDetalhe,
    VersaoResumo,
)
from app.modules.orcamentos.models import Orcamento
from app.modules.orcamentos.services import orcamento_service as orcamentos
from app.modules.orcamentos.services import proposta_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao, pode

router = APIRouter(prefix="/orcamentos/{orcamento_id}", tags=["orcamentos"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_ORCAMENTOS))]
Editor = Annotated[Usuario, Depends(exigir(Acao.SALVAR_ORCAMENTO))]
Aprovador = Annotated[Usuario, Depends(exigir(Acao.APROVAR_ORCAMENTO))]


@router.get("/proposta")
def ver(orcamento_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> PropostaSaida:
    """Resumo da proposta com pendências para enviar."""
    with _erros():
        return _proposta(sessao, usuario, orcamentos.obter(sessao, usuario, orcamento_id))


@router.patch("/proposta")
def atualizar(
    orcamento_id: uuid.UUID,
    dados: PropostaAtualizar,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> PropostaSaida:
    """Grava desconto, indicação, prazo, validade e formas de pagamento do rascunho."""
    with _erros():
        orcamento = servico.atualizar(sessao, usuario, orcamento_id, dados, ip_cliente(request))
    return _proposta(sessao, usuario, orcamento)


@router.post("/proposta/pedir-aprovacao")
def pedir_aprovacao(
    orcamento_id: uuid.UUID, usuario: Editor, sessao: SessaoBanco, request: Request
) -> PropostaSaida:
    """Pede ao gerente a aprovação do desconto ou da margem."""
    with _erros():
        orcamento = servico.pedir_aprovacao(sessao, usuario, orcamento_id, ip_cliente(request))
    return _proposta(sessao, usuario, orcamento)


@router.post("/proposta/aprovar")
def aprovar(
    orcamento_id: uuid.UUID, usuario: Aprovador, sessao: SessaoBanco, request: Request
) -> PropostaSaida:
    """Gerente aprova o desconto e a margem como estão."""
    with _erros():
        orcamento = servico.aprovar(sessao, usuario, orcamento_id, ip_cliente(request))
    return _proposta(sessao, usuario, orcamento)


@router.post("/enviar")
def enviar(
    orcamento_id: uuid.UUID, usuario: Editor, sessao: SessaoBanco, request: Request
) -> PropostaSaida:
    """Congela a versão e marca o orçamento como enviado ao cliente."""
    with _erros():
        orcamento = servico.enviar(sessao, usuario, orcamento_id, ip_cliente(request))
    return _proposta(sessao, usuario, orcamento)


@router.post("/nova-versao")
def nova_versao(
    orcamento_id: uuid.UUID, usuario: Editor, sessao: SessaoBanco, request: Request
) -> PropostaSaida:
    """Reabre o orçamento enviado como rascunho da próxima versão."""
    with _erros():
        orcamento = servico.nova_versao(sessao, usuario, orcamento_id, ip_cliente(request))
    return _proposta(sessao, usuario, orcamento)


@router.get("/versoes/{numero}")
def ver_versao(
    orcamento_id: uuid.UUID, numero: int, usuario: Leitor, sessao: SessaoBanco
) -> VersaoDetalhe:
    """Proposta como foi enviada naquela versão."""
    with _erros():
        versao = servico.versao(sessao, usuario, orcamento_id, numero)
    dados = dict(versao.dados)
    if not pode(usuario.perfil, Acao.VER_CUSTOS):
        dados.pop("interno", None)
    return VersaoDetalhe(numero=versao.numero, enviado_em=versao.enviado_em, dados=dados)


def _proposta(sessao: SessaoBanco, usuario: Usuario, orcamento: Orcamento) -> PropostaSaida:
    """Resumo calculado agora; valores internos só para quem vê custos."""
    sessao.refresh(orcamento)
    resumo = servico.calcular(sessao, orcamento)
    interno = pode(usuario.perfil, Acao.VER_CUSTOS)
    return PropostaSaida(
        versao=orcamento.versao,
        situacao=orcamento.situacao,
        itens=len(resumo.itens),
        desconto_pct=float(orcamento.desconto_pct),
        indicacao_pct=float(orcamento.indicacao_pct),
        prazo_dias=orcamento.prazo_dias,
        validade_dias=orcamento.validade_dias,
        validade_ate=servico.validade_ate(orcamento),
        subtotal=float(resumo.subtotal),
        desconto=float(resumo.desconto),
        total=float(resumo.total),
        indicacao=float(resumo.indicacao),
        custo=float(resumo.custo) if interno else None,
        taxas=float(resumo.taxas) if interno else None,
        lucro=float(resumo.lucro) if interno else None,
        margem=float(resumo.margem) if interno else None,
        margem_minima=float(servico.MARGEM_MINIMA),
        desconto_maximo=float(servico.DESCONTO_MAXIMO),
        pagamentos=[
            PagamentoSaida(
                forma_id=p.forma_id,
                forma=p.forma.nome,
                frase=p.forma.frase,
                valor=float(p.valor),
                parcelas=p.parcelas,
                taxa_pct=float(p.forma.taxa),
                taxa=float(servico.reais(p.valor * p.forma.taxa / 100)),
                dias=p.forma.dias,
            )
            for p in orcamento.pagamentos
        ],
        soma_pagamentos=float(resumo.soma_pagamentos),
        falta=float(resumo.falta),
        desconto_alto=resumo.desconto_alto,
        margem_baixa=resumo.margem_baixa,
        precisa_aprovacao=resumo.precisa_aprovacao,
        aprovado=servico.aprovado(orcamento, resumo),
        aprovacao_pedida_em=orcamento.aprovacao_pedida_em,
        aprovado_por=_aprovador(sessao, orcamento),
        pendencias=servico.pendencias(orcamento, resumo, usuario),
        enviado_em=orcamento.enviado_em,
        versoes=[
            VersaoResumo(numero=v.numero, enviado_em=v.enviado_em, total=v.dados["total"])
            for v in servico.versoes(sessao, orcamento)
        ],
    )


def _aprovador(sessao: SessaoBanco, orcamento: Orcamento) -> str | None:
    """Nome de quem aprovou os valores, se ainda houver aprovação gravada."""
    if orcamento.aprovado_por_id is None:
        return None
    gerente = sessao.get(Usuario, orcamento.aprovado_por_id)
    return gerente.nome if gerente else None


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros da proposta em respostas HTTP."""
    erros = {
        orcamentos.OrcamentoNaoEncontrado: (404, "Orçamento não encontrado."),
        orcamentos.OrcamentoFechado: (
            409,
            "Orçamento já enviado: crie uma nova versão para mudar.",
        ),
        servico.FormaDesligada: (
            422,
            "Escolha uma forma de pagamento ativa e parcelas permitidas.",
        ),
        servico.SemNecessidadeDeAprovacao: (409, "Desconto e margem já estão dentro do permitido."),
        servico.OrcamentoNaoEnviado: (409, "Só um orçamento enviado ganha nova versão."),
        servico.VersaoNaoEncontrada: (404, "Versão não encontrada."),
    }
    try:
        yield
    except servico.PropostaIncompleta as erro:
        raise HTTPException(422, " ".join(erro.pendencias)) from None
    except tuple(erros) as erro:
        codigo, mensagem = erros[type(erro)]
        raise HTTPException(codigo, mensagem) from None
