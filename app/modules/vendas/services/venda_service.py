"""Fechar a venda do orçamento aprovado, gerar as parcelas, registrar recebimentos e indicações.

A venda nasce da última versão enviada: o valor e a indicação vêm do retrato congelado, nunca do
pedido. A primeira parcela a vencer é a entrada; até ela cair, a venda aparece como aguardando.
"""

import calendar
import csv
import io
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal
from pathlib import Path

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.clientes.models import Cliente
from app.modules.clientes.services import cliente_service
from app.modules.negociacoes.services import negociacao_service
from app.modules.orcamentos.models import Orcamento, SituacaoOrcamento, VersaoOrcamento
from app.modules.orcamentos.services import orcamento_service as orcamentos
from app.modules.usuarios.models import Usuario
from app.modules.vendas.dtos.venda_dtos import FecharVenda
from app.modules.vendas.models import Parcela, Venda
from app.modules.vendas.services import forma_service
from app.shared import arquivos
from app.shared.datas import hoje
from app.shared.entidade import agora_utc

PASTA_COMPROVANTES = "comprovantes"
TENTATIVAS_DE_CODIGO = 5
DIAS_VENCE_LOGO = 7
VENCIMENTO_PASSADO_MAXIMO = 60
VENCIMENTO_FUTURO_MAXIMO = 3 * 366


class OrcamentoNaoEnviado(Exception):
    """Só um orçamento enviado ao cliente vira venda."""


class VendaJaFechada(Exception):
    """O orçamento já virou venda."""


class SomaDiferente(Exception):
    """As formas de pagamento não fecham o valor aprovado."""


class FormaInvalida(Exception):
    """Forma desligada, parcelas acima do limite ou vencimento fora do permitido."""


class ParcelaNaoEncontrada(Exception):
    """Parcela inexistente ou de venda fora da carteira."""


class ParcelaJaRecebida(Exception):
    """A parcela já foi registrada como recebida."""


class DataInvalida(Exception):
    """Data de recebimento no futuro."""


class VendaNaoEncontrada(Exception):
    """Venda inexistente ou fora da carteira."""


class IndicacaoIndisponivel(Exception):
    """Venda sem indicação, já paga ou esperando a entrada."""


@dataclass
class FiltroParcelas:
    """Aba e página da lista de pagamentos."""

    aba: str = "receber"
    busca: str | None = None
    limite: int = 10
    deslocamento: int = 0


def vendas_visiveis(usuario: Usuario) -> Select[tuple[Venda]]:
    """Vendas ativas; vendedor vê só as suas, gerente vê todas."""
    consulta = select(Venda).where(Venda.ativo.is_(True))
    if not cliente_service.ve_todos(usuario):
        consulta = consulta.where(Venda.vendedor_id == usuario.id)
    return consulta


def fechar(
    sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID, dados: FecharVenda, ip: str | None
) -> Venda:
    """Transforma o orçamento enviado em venda, com as parcelas de cada forma."""
    orcamento = orcamentos.obter(sessao, usuario, orcamento_id)
    if sessao.scalar(select(Venda.id).where(Venda.orcamento_id == orcamento.id)):
        raise VendaJaFechada
    if orcamento.situacao != SituacaoOrcamento.ENVIADO:
        raise OrcamentoNaoEnviado
    retrato = _versao_enviada(sessao, orcamento)
    total = Decimal(str(retrato["total"]))
    if sum((linha.valor for linha in dados.linhas), Decimal(0)) != total:
        raise SomaDiferente
    parcelas = _parcelas(sessao, dados)
    for _ in range(TENTATIVAS_DE_CODIGO):
        venda = Venda(
            codigo=proximo_codigo(sessao),
            orcamento_id=orcamento.id,
            cliente_id=orcamento.cliente_id,
            vendedor_id=orcamento.vendedor_id,
            versao=orcamento.versao,
            valor=total,
            indicacao_pct=Decimal(str(retrato.get("indicacao_pct", 0))),
            indicacao=Decimal(str(retrato.get("indicacao", 0))),
            indicador=(dados.indicador or None) if retrato.get("indicacao") else None,
            criado_por=usuario.id,
        )
        sessao.add(venda)
        try:
            sessao.flush()
        except IntegrityError:
            sessao.rollback()
            continue
        break
    else:
        raise RuntimeError("não foi possível gerar o código da venda")
    for parcela in parcelas:
        parcela.venda_id = venda.id
        sessao.add(parcela)
    orcamento.situacao = SituacaoOrcamento.APROVADO
    orcamentos.tocar(orcamento)
    nota = f"Venda {venda.codigo} fechada ({orcamento.codigo} v{orcamento.versao})"
    negociacao = negociacao_service.ganhar_pela_venda(
        sessao, usuario, orcamento.cliente_id, total, nota
    )
    venda.negociacao_id = negociacao.id if negociacao else None
    depois = {"orcamento": orcamento.codigo, "versao": orcamento.versao, "valor": str(total)}
    registrar(sessao, usuario, "venda", venda.id, "fechar", None, depois, ip)
    sessao.commit()
    return venda


def proximo_codigo(sessao: Session) -> str:
    """VEN-AAAA-NNN com o próximo número do ano."""
    prefixo = f"VEN-{hoje().year}-"
    codigos = sessao.scalars(select(Venda.codigo).where(Venda.codigo.like(f"{prefixo}%")))
    maior = max((int(c.removeprefix(prefixo)) for c in codigos), default=0)
    return f"{prefixo}{maior + 1:03d}"


def da_venda(sessao: Session, usuario: Usuario, orcamento_id: uuid.UUID) -> Venda | None:
    """Venda nascida do orçamento, se houver e for visível."""
    return sessao.scalar(vendas_visiveis(usuario).where(Venda.orcamento_id == orcamento_id))


def listar_parcelas(
    sessao: Session, usuario: Usuario, filtro: FiltroParcelas
) -> tuple[list[Parcela], int]:
    """A receber (do vencimento mais antigo) ou recebidas (da mais recente)."""
    consulta = _parcelas_visiveis(usuario, filtro.busca)
    if filtro.aba == "recebidos":
        consulta = consulta.where(Parcela.recebida_em.is_not(None))
        ordem = (Parcela.recebida_em.desc(), Parcela.vencimento.desc())
    else:
        consulta = consulta.where(Parcela.recebida_em.is_(None))
        ordem = (Parcela.vencimento, Parcela.ordem)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    pagina = consulta.order_by(*ordem).limit(filtro.limite).offset(filtro.deslocamento)
    return list(sessao.scalars(pagina).unique()), total


def listar_vendas(
    sessao: Session,
    usuario: Usuario,
    so_indicacoes: bool,
    limite: int,
    deslocamento: int,
) -> tuple[list[Venda], int]:
    """Vendas da mais recente à mais antiga (ou só as que têm indicação)."""
    consulta = vendas_visiveis(usuario)
    if so_indicacoes:
        consulta = consulta.where(Venda.indicacao > 0)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    pagina = consulta.order_by(Venda.criado_em.desc()).limit(limite).offset(deslocamento)
    return list(sessao.scalars(pagina).unique()), total


def resumo(sessao: Session, usuario: Usuario) -> dict:
    """Totais do mês corrente, atrasos e entradas que ainda não caíram."""
    dia = hoje()
    inicio = dia.replace(day=1)
    fim = dia.replace(day=calendar.monthrange(dia.year, dia.month)[1])
    abertas = _parcelas_visiveis(usuario).where(Parcela.recebida_em.is_(None))
    do_mes = list(sessao.scalars(abertas.where(Parcela.vencimento.between(inicio, fim))).unique())
    atrasadas = list(sessao.scalars(abertas.where(Parcela.vencimento < dia)).unique())
    recebidas = _parcelas_visiveis(usuario).where(Parcela.recebida_em.between(inicio, fim))
    sem_entrada = vendas_visiveis(usuario).where(
        ~Venda.id.in_(select(Parcela.venda_id).where(Parcela.recebida_em.is_not(None)))
    )
    return {
        "a_receber_mes": float(sum((p.valor for p in do_mes), Decimal(0))),
        "a_receber_mes_qtd": len(do_mes),
        "recebido_mes": float(
            sum((p.valor for p in sessao.scalars(recebidas).unique()), Decimal(0))
        ),
        "atrasado": float(sum((p.valor for p in atrasadas), Decimal(0))),
        "atrasado_qtd": len(atrasadas),
        "entradas_aguardando": sessao.scalar(
            select(func.count()).select_from(sem_entrada.subquery())
        )
        or 0,
    }


def receber(
    sessao: Session,
    usuario: Usuario,
    parcela_id: uuid.UUID,
    recebida_em: date,
    comprovante: bytes | None,
    ip: str | None,
) -> Parcela:
    """Registra o recebimento da parcela, com o comprovante opcional (imagem ou PDF)."""
    parcela = _parcela(sessao, usuario, parcela_id)
    if parcela.recebida_em is not None:
        raise ParcelaJaRecebida
    if recebida_em > hoje() or recebida_em < hoje() - timedelta(days=366):
        raise DataInvalida
    if comprovante:
        parcela.comprovante = arquivos.salvar_comprovante(comprovante, PASTA_COMPROVANTES)
    parcela.recebida_em = recebida_em
    parcela.registrada_por = usuario.id
    parcela.registrada_em = agora_utc()
    depois = {"venda": parcela.venda.codigo, "ordem": parcela.ordem, "valor": str(parcela.valor)}
    registrar(sessao, usuario, "parcela", parcela.id, "receber", None, depois, ip)
    sessao.commit()
    return parcela


def caminho_do_comprovante(sessao: Session, usuario: Usuario, parcela_id: uuid.UUID) -> Path:
    """Arquivo do comprovante da parcela visível ao usuário."""
    parcela = _parcela(sessao, usuario, parcela_id)
    if not parcela.comprovante:
        raise ParcelaNaoEncontrada
    return arquivos.pasta(PASTA_COMPROVANTES) / Path(parcela.comprovante).name


def pagar_indicacao(
    sessao: Session, usuario: Usuario, venda_id: uuid.UUID, ip: str | None
) -> Venda:
    """Marca a indicação como paga; só depois que a entrada da venda caiu."""
    venda = sessao.scalar(vendas_visiveis(usuario).where(Venda.id == venda_id))
    if venda is None:
        raise VendaNaoEncontrada
    if situacao_indicacao(venda) != "liberada":
        raise IndicacaoIndisponivel
    venda.indicacao_paga_em = hoje()
    venda.indicacao_paga_por = usuario.id
    depois = {"venda": venda.codigo, "valor": str(venda.indicacao)}
    registrar(sessao, usuario, "venda", venda.id, "pagar_indicacao", None, depois, ip)
    sessao.commit()
    return venda


def situacao_parcela(parcela: Parcela, dia: date | None = None) -> str:
    """Recebida, atrasada, vence hoje, vence nos próximos dias ou a vencer."""
    dia = dia or hoje()
    if parcela.recebida_em:
        return "recebida"
    if parcela.vencimento < dia:
        return "atrasada"
    if parcela.vencimento == dia:
        return "vence_hoje"
    if parcela.vencimento <= dia + timedelta(days=DIAS_VENCE_LOGO):
        return "vence_logo"
    return "a_vencer"


def situacao_venda(venda: Venda) -> str:
    """Aguardando entrada, em dia, com parcela atrasada ou quitada."""
    abertas = [p for p in venda.parcelas if not p.recebida_em]
    if not abertas:
        return "quitada"
    if len(abertas) == len(venda.parcelas):
        return "aguardando_entrada"
    if any(situacao_parcela(p) == "atrasada" for p in abertas):
        return "atrasada"
    return "em_dia"


def situacao_indicacao(venda: Venda) -> str:
    """Sem indicação, esperando a entrada, liberada para pagar ou paga."""
    if not venda.indicacao:
        return "sem"
    if venda.indicacao_paga_em:
        return "paga"
    if not any(p.recebida_em for p in venda.parcelas):
        return "espera_entrada"
    return "liberada"


def descricao(parcela: Parcela) -> str:
    """Pix · à vista, ou Cartão de crédito · 2 de 10."""
    if parcela.de == 1:
        return f"{parcela.forma.nome} · à vista"
    return f"{parcela.forma.nome} · {parcela.numero} de {parcela.de}"


def condicao(venda: Venda) -> str:
    """Resumo das formas da venda: R$ 10.000,00 no Pix + 10x no cartão de crédito."""
    grupos: dict[tuple, Decimal] = {}
    for p in venda.parcelas:
        chave = (p.forma.frase, p.de, p.ordem - p.numero)
        grupos[chave] = grupos.get(chave, Decimal(0)) + p.valor
    partes = []
    for (frase, de, _), valor in grupos.items():
        reais = f"R$ {valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
        partes.append(f"{reais} em {de}x {frase}" if de > 1 else f"{reais} {frase}")
    return " + ".join(partes)


def csv_parcelas(parcelas: list[Parcela]) -> str:
    """CSV (separado por ponto e vírgula, para o Excel) sem fórmulas vindas dos dados."""
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow(["Vencimento", "Venda", "Cliente", "Parcela", "Valor", "Recebida em"])
    for p in parcelas:
        valor = f"{p.valor:.2f}".replace(".", ",")
        recebida = p.recebida_em.strftime("%d/%m/%Y") if p.recebida_em else ""
        linha = [p.vencimento.strftime("%d/%m/%Y"), p.venda.codigo, p.venda.cliente.nome]
        escritor.writerow([_seguro(c) for c in [*linha, descricao(p), valor, recebida]])
    return "﻿" + saida.getvalue()


def _seguro(celula: str) -> str:
    """Evita que o Excel trate texto do usuário como fórmula (=, +, -, @)."""
    return f"'{celula}" if celula[:1] in ("=", "+", "-", "@", "\t", "\r") else celula


def _versao_enviada(sessao: Session, orcamento: Orcamento) -> dict:
    """Retrato da versão que o cliente recebeu."""
    versao = sessao.scalar(
        select(VersaoOrcamento).where(
            VersaoOrcamento.orcamento_id == orcamento.id,
            VersaoOrcamento.numero == orcamento.versao,
        )
    )
    if versao is None:
        raise OrcamentoNaoEnviado
    return versao.dados


def _parcelas(sessao: Session, dados: FecharVenda) -> list[Parcela]:
    """Parcelas de todas as formas, mês a mês a partir do primeiro vencimento."""
    dia = hoje()
    parcelas = []
    for linha in dados.linhas:
        try:
            forma = forma_service.obter(sessao, linha.forma_id)
        except forma_service.FormaNaoEncontrada:
            raise FormaInvalida from None
        passado = linha.vencimento < dia - timedelta(days=VENCIMENTO_PASSADO_MAXIMO)
        futuro = linha.vencimento > dia + timedelta(days=VENCIMENTO_FUTURO_MAXIMO)
        if not forma.ativa or linha.parcelas > forma.parcelas_max or passado or futuro:
            raise FormaInvalida
        base = (linha.valor / linha.parcelas).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        for n in range(1, linha.parcelas + 1):
            ultima = n == linha.parcelas
            valor = linha.valor - base * (linha.parcelas - 1) if ultima else base
            parcelas.append(
                Parcela(
                    forma_id=forma.id,
                    forma=forma,
                    numero=n,
                    de=linha.parcelas,
                    vencimento=_somar_meses(linha.vencimento, n - 1),
                    valor=valor,
                )
            )
    for ordem, parcela in enumerate(parcelas, start=1):
        parcela.ordem = ordem
    return parcelas


def _somar_meses(dia: date, meses: int) -> date:
    """Mesmo dia nos meses seguintes (31 vira o último dia de meses mais curtos)."""
    mes = dia.month - 1 + meses
    ano, mes = dia.year + mes // 12, mes % 12 + 1
    return dia.replace(year=ano, month=mes, day=min(dia.day, calendar.monthrange(ano, mes)[1]))


def _parcelas_visiveis(usuario: Usuario, busca: str | None = None) -> Select[tuple[Parcela]]:
    """Parcelas de vendas visíveis ao usuário, com busca por cliente ou código."""
    vendas = vendas_visiveis(usuario).with_only_columns(Venda.id)
    if busca:
        termo = f"%{busca.strip().lower()}%"
        por_nome = select(Cliente.id).where(func.lower(Cliente.nome).like(termo))
        vendas = vendas.where(func.lower(Venda.codigo).like(termo) | Venda.cliente_id.in_(por_nome))
    return select(Parcela).where(Parcela.venda_id.in_(vendas))


def _parcela(sessao: Session, usuario: Usuario, parcela_id: uuid.UUID) -> Parcela:
    """Parcela de venda visível ao usuário."""
    parcela = sessao.scalar(_parcelas_visiveis(usuario).where(Parcela.id == parcela_id))
    if parcela is None:
        raise ParcelaNaoEncontrada
    return parcela
