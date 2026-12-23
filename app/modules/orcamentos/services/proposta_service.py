"""Proposta do orçamento: desconto, indicação, pagamento, aprovação, envio e versões.

Margem e desconto valem para o orçamento inteiro. A indicação e as taxas de cartão saem do lucro.
Desconto acima de 8% ou margem abaixo de 25% só seguem com aprovação do gerente, que vale
enquanto os valores aprovados não mudarem (assinatura dos valores).
"""

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.montador.services import cadastros
from app.modules.orcamentos.dtos.proposta_dtos import PropostaAtualizar
from app.modules.orcamentos.models import (
    Orcamento,
    PagamentoOrcamento,
    SituacaoOrcamento,
    VersaoOrcamento,
)
from app.modules.orcamentos.services import movel_service
from app.modules.orcamentos.services import orcamento_service as orcamentos
from app.modules.usuarios.models import Usuario
from app.modules.vendas.services import forma_service
from app.shared.datas import FUSO, hoje
from app.shared.entidade import agora_utc
from app.shared.permissoes import Acao, pode

CENTAVO = Decimal("0.01")


class PropostaIncompleta(Exception):
    """A proposta ainda tem pendências e não pode ser enviada."""

    def __init__(self, pendencias: list[str]) -> None:
        """Guarda as pendências para mostrar ao usuário."""
        super().__init__("; ".join(pendencias))
        self.pendencias = pendencias


class FormaDesligada(Exception):
    """Forma de pagamento desligada ou com parcelas acima do permitido."""


class SemNecessidadeDeAprovacao(Exception):
    """Desconto e margem estão dentro do permitido."""


class OrcamentoNaoEnviado(Exception):
    """Nova versão só nasce de um orçamento enviado."""


class VersaoNaoEncontrada(Exception):
    """Versão que não foi enviada neste orçamento."""


@dataclass
class Resumo:
    """Valores da proposta calculados dos itens congelados e da condição de pagamento."""

    itens: list = field(default_factory=list)
    subtotal: Decimal = Decimal(0)
    desconto: Decimal = Decimal(0)
    total: Decimal = Decimal(0)
    indicacao: Decimal = Decimal(0)
    custo: Decimal = Decimal(0)
    taxas: Decimal = Decimal(0)
    lucro: Decimal = Decimal(0)
    margem: Decimal = Decimal(0)
    soma_pagamentos: Decimal = Decimal(0)
    desconto_alto: bool = False
    margem_baixa: bool = False
    margem_minima: Decimal = Decimal(25)
    desconto_maximo: Decimal = Decimal(8)
    assinatura: str = ""

    @property
    def falta(self) -> Decimal:
        """Quanto ainda falta distribuir nas formas (negativo quando passou)."""
        return self.total - self.soma_pagamentos

    @property
    def precisa_aprovacao(self) -> bool:
        """Desconto alto ou margem baixa pedem aprovação do gerente."""
        return self.desconto_alto or self.margem_baixa


def calcular(sessao: Session, orcamento: Orcamento) -> Resumo:
    """Subtotal dos móveis, desconto, total, indicação, taxas, lucro e margem do orçamento."""
    itens = movel_service.itens_de(sessao, orcamento)
    subtotal = reais(sum((Decimal(str(i.preco_total)) for i in itens), Decimal(0)))
    custo = reais(sum((Decimal(str(i.custo_total)) for i in itens), Decimal(0)))
    desconto = reais(subtotal * orcamento.desconto_pct / 100)
    total = subtotal - desconto
    indicacao = reais(total * orcamento.indicacao_pct / 100)
    taxas = reais(sum((p.valor * p.forma.taxa / 100 for p in orcamento.pagamentos), Decimal(0)))
    lucro = total - custo - indicacao - taxas
    margem = (lucro / total * 100).quantize(Decimal("0.1")) if total else Decimal(0)
    limites = cadastros.valores(sessao)
    minima = Decimal(str(limites.margem_minima))
    maximo = Decimal(str(limites.desconto_maximo))
    resumo = Resumo(
        itens=itens,
        subtotal=subtotal,
        desconto=desconto,
        total=total,
        indicacao=indicacao,
        custo=custo,
        taxas=taxas,
        lucro=lucro,
        margem=margem,
        soma_pagamentos=sum((p.valor for p in orcamento.pagamentos), Decimal(0)),
        desconto_alto=orcamento.desconto_pct > maximo,
        margem_baixa=bool(itens) and margem < minima,
        margem_minima=minima,
        desconto_maximo=maximo,
    )
    resumo.assinatura = _assinatura(orcamento, resumo)
    return resumo


def aprovado(orcamento: Orcamento, resumo: Resumo) -> bool:
    """A aprovação do gerente vale para os valores de agora."""
    return orcamento.aprovacao_assinatura == resumo.assinatura


def pendencias(orcamento: Orcamento, resumo: Resumo, usuario: Usuario) -> list[str]:
    """O que ainda impede o envio da proposta."""
    faltas = []
    if not resumo.itens:
        faltas.append("Inclua pelo menos um móvel do montador.")
    if not orcamento.pagamentos:
        faltas.append("Escolha a forma de pagamento.")
    elif resumo.falta != 0:
        faltas.append("A soma das formas de pagamento precisa fechar o total.")
    if any(not p.forma.ativa or not p.forma.ativo for p in orcamento.pagamentos):
        faltas.append("Há uma forma de pagamento desligada na proposta.")
    sem_aprovacao = resumo.precisa_aprovacao and not aprovado(orcamento, resumo)
    if sem_aprovacao and not pode(usuario.perfil, Acao.APROVAR_ORCAMENTO):
        faltas.append("Desconto ou margem precisam de aprovação do gerente.")
    return faltas


def validade_ate(orcamento: Orcamento) -> date:
    """Último dia da proposta: conta do envio, ou de hoje enquanto é rascunho."""
    inicio = orcamento.enviado_em.astimezone(FUSO).date() if orcamento.enviado_em else hoje()
    return inicio + timedelta(days=orcamento.validade_dias)


def atualizar(
    sessao: Session,
    usuario: Usuario,
    orcamento_id: uuid.UUID,
    dados: PropostaAtualizar,
    ip: str | None,
) -> Orcamento:
    """Grava desconto, indicação, prazo, validade e as linhas de pagamento do rascunho."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    mudancas = dados.model_dump(exclude_unset=True, exclude_none=True, exclude={"pagamentos"})
    for campo, valor in mudancas.items():
        setattr(orcamento, campo, valor)
    if dados.pagamentos is not None:
        orcamento.pagamentos = [_linha(sessao, i, p) for i, p in enumerate(dados.pagamentos)]
    sessao.flush()
    sessao.refresh(orcamento)
    if not aprovado(orcamento, calcular(sessao, orcamento)):
        orcamento.aprovacao_pedida_em = None
    campos = sorted({*mudancas, *(["pagamentos"] if dados.pagamentos is not None else [])})
    registrar(sessao, usuario, "proposta", orcamento.id, "alterar", None, {"campos": campos}, ip)
    orcamentos.tocar(orcamento)
    sessao.commit()
    return orcamento


def pedir_aprovacao(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, ip: str | None
) -> Orcamento:
    """Avisa que o desconto ou a margem do rascunho esperam o gerente."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    resumo = calcular(sessao, orcamento)
    if not resumo.precisa_aprovacao or aprovado(orcamento, resumo):
        raise SemNecessidadeDeAprovacao
    orcamento.aprovacao_pedida_em = agora_utc()
    registrar(sessao, usuario, "proposta", orcamento.id, "pedir_aprovacao", None, None, ip)
    sessao.commit()
    return orcamento


def aprovar(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, ip: str | None
) -> Orcamento:
    """Gerente aprova o desconto e a margem como estão agora."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    resumo = calcular(sessao, orcamento)
    if not resumo.precisa_aprovacao:
        raise SemNecessidadeDeAprovacao
    _registrar_aprovacao(sessao, usuario, orcamento, resumo, ip)
    sessao.commit()
    return orcamento


def enviar(sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, ip: str | None) -> Orcamento:
    """Congela a versão atual da proposta e marca o orçamento como enviado."""
    orcamento = orcamentos.rascunho(sessao, usuario, orcamento_id)
    resumo = calcular(sessao, orcamento)
    faltas = pendencias(orcamento, resumo, usuario)
    if faltas:
        raise PropostaIncompleta(faltas)
    if resumo.precisa_aprovacao and not aprovado(orcamento, resumo):
        _registrar_aprovacao(sessao, usuario, orcamento, resumo, ip)
    agora = agora_utc()
    orcamento.situacao = SituacaoOrcamento.ENVIADO
    orcamento.enviado_em = agora
    sessao.add(
        VersaoOrcamento(
            orcamento_id=orcamento.id,
            numero=orcamento.versao,
            dados=_retrato(orcamento, resumo),
            enviado_em=agora,
            enviado_por=usuario.id,
        )
    )
    depois = {"versao": orcamento.versao, "total": str(resumo.total)}
    registrar(sessao, usuario, "proposta", orcamento.id, "enviar", None, depois, ip)
    orcamentos.tocar(orcamento)
    sessao.commit()
    return orcamento


def nova_versao(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, ip: str | None
) -> Orcamento:
    """Reabre o orçamento enviado como rascunho da versão seguinte."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    if orcamento.situacao != SituacaoOrcamento.ENVIADO:
        raise OrcamentoNaoEnviado
    orcamento.situacao = SituacaoOrcamento.RASCUNHO
    orcamento.versao += 1
    orcamento.enviado_em = None
    orcamento.aprovacao_pedida_em = None
    depois = {"versao": orcamento.versao}
    registrar(sessao, usuario, "proposta", orcamento.id, "nova_versao", None, depois, ip)
    orcamentos.tocar(orcamento)
    sessao.commit()
    return orcamento


def versoes(sessao: Session, orcamento: Orcamento) -> list[VersaoOrcamento]:
    """Versões já enviadas, da primeira à última."""
    return list(
        sessao.scalars(
            select(VersaoOrcamento)
            .where(VersaoOrcamento.orcamento_id == orcamento.id)
            .order_by(VersaoOrcamento.numero)
        )
    )


def versao(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, numero: int
) -> VersaoOrcamento:
    """Versão enviada do orçamento visível ao usuário."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    encontrada = next((v for v in versoes(sessao, orcamento) if v.numero == numero), None)
    if encontrada is None:
        raise VersaoNaoEncontrada
    return encontrada


def _linha(sessao: Session, ordem: int, entrada) -> PagamentoOrcamento:
    """Linha de pagamento com forma ativa e parcelas dentro do limite da forma."""
    try:
        forma = forma_service.obter(sessao, entrada.forma_id)
    except forma_service.FormaNaoEncontrada:
        raise FormaDesligada from None
    if not forma.ativa or entrada.parcelas > forma.parcelas_max:
        raise FormaDesligada
    return PagamentoOrcamento(
        ordem=ordem, forma_id=forma.id, forma=forma, valor=entrada.valor, parcelas=entrada.parcelas
    )


def _registrar_aprovacao(
    sessao: Session, usuario: Usuario, orcamento: Orcamento, resumo: Resumo, ip: str | None
) -> None:
    """Grava quem aprovou e a assinatura dos valores aprovados."""
    orcamento.aprovado_por_id = usuario.id
    orcamento.aprovado_em = agora_utc()
    orcamento.aprovacao_assinatura = resumo.assinatura
    orcamento.aprovacao_pedida_em = None
    depois = {
        "desconto_pct": str(orcamento.desconto_pct),
        "margem": str(resumo.margem),
        "total": str(resumo.total),
    }
    registrar(sessao, usuario, "proposta", orcamento.id, "aprovar", None, depois, ip)


def _retrato(orcamento: Orcamento, resumo: Resumo) -> dict:
    """Proposta como foi enviada; a parte interna (custo e margem) só sai para quem vê custos."""
    return {
        "itens": [
            {
                "item": i.item,
                "versao": i.versao,
                "nome": i.nome,
                "comodo": i.ambiente,
                "quantidade": i.quantidade,
                "medidas": i.medidas,
                "preco_total": i.preco_total,
            }
            for i in resumo.itens
        ],
        "subtotal": float(resumo.subtotal),
        "desconto_pct": float(orcamento.desconto_pct),
        "desconto": float(resumo.desconto),
        "total": float(resumo.total),
        "indicacao_pct": float(orcamento.indicacao_pct),
        "indicacao": float(resumo.indicacao),
        "prazo_dias": orcamento.prazo_dias,
        "validade_ate": validade_ate(orcamento).isoformat(),
        "pagamentos": [
            {
                "forma": p.forma.nome,
                "frase": p.forma.frase,
                "valor": float(p.valor),
                "parcelas": p.parcelas,
            }
            for p in orcamento.pagamentos
        ],
        "interno": {
            "custo": float(resumo.custo),
            "taxas": float(resumo.taxas),
            "lucro": float(resumo.lucro),
            "margem": float(resumo.margem),
        },
    }


def _assinatura(orcamento: Orcamento, resumo: Resumo) -> str:
    """Impressão digital dos valores que o gerente aprova."""
    partes = (
        orcamento.desconto_pct,
        orcamento.indicacao_pct,
        resumo.total,
        resumo.custo,
        resumo.taxas,
    )
    texto = "|".join(str(Decimal(p).quantize(CENTAVO)) for p in partes)
    return hashlib.sha256(texto.encode()).hexdigest()


def reais(valor: Decimal) -> Decimal:
    """Arredonda para centavos."""
    return Decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)
