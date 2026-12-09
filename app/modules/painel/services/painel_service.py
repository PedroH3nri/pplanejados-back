"""Números do painel, calculados na hora a partir das vendas, negociações, parcelas e obras."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.avaliacoes.services import avaliacao_service
from app.modules.catalogo.models import Produto
from app.modules.clientes.services.cliente_service import ve_todos
from app.modules.montador.services import cadastros
from app.modules.montagens.models import ENTREGUE, PASSOS_MONTAGEM, Montagem
from app.modules.montagens.services import montagem_service
from app.modules.negociacoes.models import ORDEM_FUNIL, Etapa, Negociacao
from app.modules.negociacoes.services import negociacao_service
from app.modules.orcamentos.models import VersaoOrcamento
from app.modules.painel.dtos.painel_dtos import (
    Alerta,
    Comercial,
    Comparado,
    Compromisso,
    EtapaFunil,
    Fatia,
    Financeiro,
    LinhaVendedor,
    Margem,
    MesVendido,
    PainelSaida,
    Producao,
    Semana,
)
from app.modules.producao.models import OrdemProducao
from app.modules.producao.services import ordem_service
from app.modules.usuarios.models import Usuario
from app.modules.vendas.models import Parcela, Venda
from app.modules.vendas.services.venda_service import vendas_visiveis
from app.shared.datas import FUSO, hoje
from app.shared.permissoes import Acao, pode

JANELA = 90
DIAS_PARADA = 7
DIAS_AGENDA = 7
ABERTAS = (Etapa.GANHO, Etapa.PERDIDO)
ETAPAS_FUNIL = sorted(ORDEM_FUNIL, key=ORDEM_FUNIL.get)
PROPOSTA = ORDEM_FUNIL[Etapa.PROPOSTA_ENVIADA]
GANHO = ORDEM_FUNIL[Etapa.GANHO]


@dataclass(frozen=True)
class Periodos:
    """Mês corrente, mesmo trecho do mês anterior e as duas janelas de 90 dias."""

    hoje: date

    @property
    def mes(self) -> tuple[date, date]:
        """Do dia 1 até hoje."""
        return self.hoje.replace(day=1), self.hoje

    @property
    def mes_anterior(self) -> tuple[date, date]:
        """Mesmos dias do mês anterior (1 até o mesmo dia, ou o último dia do mês)."""
        fim_do_anterior = self.hoje.replace(day=1) - timedelta(days=1)
        inicio = fim_do_anterior.replace(day=1)
        return inicio, inicio.replace(day=min(self.hoje.day, fim_do_anterior.day))

    @property
    def janela(self) -> tuple[date, date]:
        """Últimos 90 dias, contando hoje."""
        return self.hoje - timedelta(days=JANELA - 1), self.hoje

    @property
    def janela_anterior(self) -> tuple[date, date]:
        """Os 90 dias antes da janela atual."""
        inicio = self.janela[0]
        return inicio - timedelta(days=JANELA), inicio - timedelta(days=1)

    @property
    def mais_antigo(self) -> date:
        """Primeiro dia que algum bloco consulta."""
        return min(self.hoje.replace(month=1, day=1), self.janela_anterior[0], self.mes_anterior[0])


def montar(sessao: Session, usuario: Usuario) -> PainelSaida:
    """Painel do usuário com os blocos que as ações dele liberam."""
    per = Periodos(hoje())
    perfil = usuario.perfil
    return PainelSaida(
        hoje=per.hoje,
        comercial=_comercial(sessao, usuario, per) if pode(perfil, Acao.NEGOCIAR) else None,
        financeiro=_financeiro(sessao, usuario, per) if pode(perfil, Acao.VER_PAGAMENTOS) else None,
        producao=_producao(sessao, usuario, per) if pode(perfil, Acao.VER_PRODUCAO) else None,
        atencao=_atencao(sessao, usuario, per),
        agenda=_agenda(sessao, usuario, per),
    )


def dia_de(instante: datetime) -> date:
    """Dia em Brasília de um instante gravado (o SQLite devolve sem fuso: é UTC)."""
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=UTC)
    return instante.astimezone(FUSO).date()


def _inicio(dia: date) -> datetime:
    """Meia-noite de Brasília do dia, para filtrar instantes no banco."""
    return datetime.combine(dia, time(), FUSO)


def _dentro(dia: date, periodo: tuple[date, date]) -> bool:
    """Dia dentro do período (inclusive nas pontas)."""
    return periodo[0] <= dia <= periodo[1]


def _media(valores: list[float]) -> float | None:
    """Média simples; None sem valores."""
    return round(sum(valores) / len(valores), 2) if valores else None


def _taxa(parte: int, todo: int) -> float | None:
    """Fração de 0 a 1; None quando não há base."""
    return round(parte / todo, 4) if todo else None


def _primeiro_nome(usuario: Usuario | None) -> str:
    """Primeiro nome de quem aparece no painel."""
    return usuario.nome.split()[0] if usuario else ""


def _comercial(sessao: Session, usuario: Usuario, per: Periodos) -> Comercial:
    """Vendas do mês, ticket, conversão, funil, origens e vendedores."""
    vendas = _vendas(sessao, usuario, per)
    negociacoes = _negociacoes(sessao, usuario)
    ve_custos = pode(usuario.perfil, Acao.VER_CUSTOS)
    margens = _margens(sessao, vendas) if ve_custos else {}
    return Comercial(
        vendas_mes=_somar_vendas(vendas, per.mes, per.mes_anterior),
        ticket_medio=_ticket(vendas, per),
        conversao=_conversao(negociacoes, per),
        em_negociacao=_em_negociacao(negociacoes),
        tempo_de_venda=_tempo_de_venda(sessao, vendas, per),
        margem=_margem(sessao, vendas, margens, per) if ve_custos else None,
        meses=_meses(vendas, per),
        funil=_funil(negociacoes, per),
        origens=_origens(vendas, per),
        vendedores=_vendedores(vendas, negociacoes, margens, per, ve_custos)
        if ve_todos(usuario)
        else None,
    )


def _vendas(sessao: Session, usuario: Usuario, per: Periodos) -> list[tuple[Venda, date]]:
    """Vendas visíveis desde o dia mais antigo usado, com o dia de cada uma."""
    consulta = vendas_visiveis(usuario).where(Venda.criado_em >= _inicio(per.mais_antigo))
    return [(v, dia_de(v.criado_em)) for v in sessao.scalars(consulta).unique()]


def _negociacoes(sessao: Session, usuario: Usuario) -> list[Negociacao]:
    """Negociações visíveis ao usuário (a carteira dele, ou todas para o gerente)."""
    return list(sessao.scalars(negociacao_service.visiveis(usuario)).unique())


def _no_periodo(vendas: list[tuple[Venda, date]], periodo: tuple[date, date]) -> list[Venda]:
    """Vendas fechadas dentro do período."""
    return [v for v, dia in vendas if _dentro(dia, periodo)]


def _somar_vendas(vendas, atual, anterior) -> Comparado:
    """Valor vendido no período atual e no anterior."""
    agora = _no_periodo(vendas, atual)
    antes = _no_periodo(vendas, anterior)
    return Comparado(
        valor=float(sum(v.valor for v in agora)),
        anterior=float(sum(v.valor for v in antes)),
        quantidade=len(agora),
    )


def _ticket(vendas, per: Periodos) -> Comparado:
    """Valor médio por venda em 90 dias, contra os 90 dias anteriores."""
    agora = [float(v.valor) for v in _no_periodo(vendas, per.janela)]
    antes = [float(v.valor) for v in _no_periodo(vendas, per.janela_anterior)]
    return Comparado(valor=_media(agora), anterior=_media(antes), quantidade=len(agora))


def _criadas(negociacoes: list[Negociacao], periodo: tuple[date, date]) -> list[Negociacao]:
    """Negociações abertas dentro do período."""
    return [n for n in negociacoes if _dentro(dia_de(n.criado_em), periodo)]


def _taxa_de_fechamento(negociacoes: list[Negociacao]) -> tuple[float | None, int]:
    """Das que chegaram à proposta, quantas viraram venda."""
    propostas = [n for n in negociacoes if n.etapa_maxima >= PROPOSTA]
    ganhas = sum(n.etapa_maxima >= GANHO for n in propostas)
    return _taxa(ganhas, len(propostas)), ganhas


def _conversao(negociacoes: list[Negociacao], per: Periodos) -> Comparado:
    """Propostas que viraram venda, nas negociações abertas em 90 dias."""
    agora, ganhas = _taxa_de_fechamento(_criadas(negociacoes, per.janela))
    antes, _ = _taxa_de_fechamento(_criadas(negociacoes, per.janela_anterior))
    return Comparado(valor=agora, anterior=antes, quantidade=ganhas)


def _em_negociacao(negociacoes: list[Negociacao]) -> Comparado:
    """Valor estimado das negociações em andamento."""
    abertas = [n for n in negociacoes if n.etapa not in ABERTAS]
    total = sum((n.valor_estimado or Decimal(0)) for n in abertas)
    return Comparado(valor=float(total), anterior=None, quantidade=len(abertas))


def _tempo_de_venda(sessao: Session, vendas, per: Periodos) -> Comparado:
    """Dias do primeiro contato (abertura da negociação) ao fechamento."""
    ids = {v.negociacao_id for v, _ in vendas if v.negociacao_id}
    inicio = {
        n.id: dia_de(n.criado_em)
        for n in sessao.scalars(select(Negociacao).where(Negociacao.id.in_(ids))).unique()
    }

    def dias(periodo):
        return [
            (dia - inicio[v.negociacao_id]).days
            for v, dia in vendas
            if _dentro(dia, periodo) and v.negociacao_id in inicio
        ]

    agora = dias(per.janela)
    return Comparado(
        valor=_media(agora), anterior=_media(dias(per.janela_anterior)), quantidade=len(agora)
    )


def _margens(sessao: Session, vendas) -> dict:
    """Margem congelada na versão enviada de cada venda (parte interna da proposta)."""
    orcamentos = {v.orcamento_id: v for v, _ in vendas}
    versoes = sessao.scalars(
        select(VersaoOrcamento).where(VersaoOrcamento.orcamento_id.in_(orcamentos))
    )
    margens = {}
    for versao in versoes:
        venda = orcamentos[versao.orcamento_id]
        interno = (versao.dados or {}).get("interno") or {}
        if versao.numero == venda.versao and "margem" in interno:
            margens[venda.id] = float(interno["margem"])
    return margens


def _margem(sessao: Session, vendas, margens: dict, per: Periodos) -> Margem:
    """Margem média das vendas de 90 dias e quantas ficaram abaixo da mínima."""
    minima = float(cadastros.valores(sessao).margem_minima)
    lista = [margens[v.id] for v in _no_periodo(vendas, per.janela) if v.id in margens]
    return Margem(media=_media(lista), minima=minima, abaixo=sum(m < minima for m in lista))


def _meses(vendas, per: Periodos) -> list[MesVendido]:
    """Vendas de cada mês do ano corrente, até o mês atual."""
    soma, qtd = defaultdict(Decimal), defaultdict(int)
    for venda, dia in vendas:
        if dia.year == per.hoje.year:
            soma[dia.month] += venda.valor
            qtd[dia.month] += 1
    return [
        MesVendido(mes=m, valor=float(soma[m]), quantidade=qtd[m])
        for m in range(1, per.hoje.month + 1)
    ]


def _funil(negociacoes: list[Negociacao], per: Periodos) -> list[EtapaFunil]:
    """Das negociações abertas em 90 dias, quantas chegaram a cada etapa."""
    criadas = _criadas(negociacoes, per.janela)
    return [
        EtapaFunil(etapa=etapa.value, quantidade=sum(n.etapa_maxima >= pos for n in criadas))
        for etapa, pos in ((e, ORDEM_FUNIL[e]) for e in ETAPAS_FUNIL)
    ]


def _origens(vendas, per: Periodos) -> list[Fatia]:
    """Valor vendido em 90 dias por origem do cliente, do maior para o menor."""
    soma = defaultdict(Decimal)
    for venda in _no_periodo(vendas, per.janela):
        soma[venda.cliente.origem.value] += venda.valor
    total = sum(soma.values())
    fatias = [
        Fatia(origem=o, valor=float(v), percentual=round(float(v / total), 4))
        for o, v in soma.items()
        if total
    ]
    return sorted(fatias, key=lambda f: -f.valor)


def _vendedores(vendas, negociacoes, margens, per: Periodos, ve_custos: bool) -> list:
    """Uma linha por vendedor com venda ou negociação, do que mais vendeu no mês."""
    pessoas = {v.vendedor_id: v.vendedor for v, _ in vendas}
    pessoas |= {n.vendedor_id: n.vendedor for n in negociacoes}
    linhas = []
    for vid, pessoa in pessoas.items():
        dele = [(v, d) for v, d in vendas if v.vendedor_id == vid]
        negs = [n for n in negociacoes if n.vendedor_id == vid]
        lista = [margens[v.id] for v in _no_periodo(dele, per.janela) if v.id in margens]
        linhas.append(
            LinhaVendedor(
                nome=pessoa.nome,
                vendido_mes=_somar_vendas(dele, per.mes, per.mes).valor,
                em_negociacao=_em_negociacao(negs).valor,
                conversao=_taxa_de_fechamento(_criadas(negs, per.janela))[0],
                margem=_media(lista) if ve_custos else None,
            )
        )
    return sorted(linhas, key=lambda x: (-x.vendido_mes, -x.em_negociacao, x.nome))


def _parcelas(sessao: Session, usuario: Usuario) -> list[Parcela]:
    """Parcelas das vendas visíveis ao usuário."""
    vendas = vendas_visiveis(usuario).with_only_columns(Venda.id)
    return list(sessao.scalars(select(Parcela).where(Parcela.venda_id.in_(vendas))).unique())


def _financeiro(sessao: Session, usuario: Usuario, per: Periodos) -> Financeiro:
    """Recebido no mês, a receber em 30 dias, em atraso e as próximas 4 semanas."""
    parcelas = _parcelas(sessao, usuario)
    pagas = [p for p in parcelas if p.recebida_em]
    abertas = [p for p in parcelas if not p.recebida_em]
    limite = per.hoje + timedelta(days=30)
    proximas = [p for p in abertas if per.hoje <= p.vencimento <= limite]
    atrasadas = [p for p in abertas if p.vencimento < per.hoje]
    return Financeiro(
        recebido_mes=Comparado(
            valor=_soma(p for p in pagas if _dentro(p.recebida_em, per.mes)),
            anterior=_soma(p for p in pagas if _dentro(p.recebida_em, per.mes_anterior)),
        ),
        a_receber_30=Comparado(valor=_soma(proximas), anterior=None, quantidade=len(proximas)),
        atrasado=Comparado(valor=_soma(atrasadas), anterior=None, quantidade=len(atrasadas)),
        semanas=_semanas(abertas, per.hoje),
    )


def _soma(parcelas) -> float:
    """Soma dos valores das parcelas."""
    return float(sum((p.valor for p in parcelas), Decimal(0)))


def _semanas(abertas: list[Parcela], dia: date) -> list[Semana]:
    """Parcelas a vencer em cada uma das 4 semanas a partir desta (segunda a domingo)."""
    segunda = dia - timedelta(days=dia.weekday())
    semanas = []
    for i in range(4):
        inicio = max(segunda + timedelta(weeks=i), dia)
        fim = segunda + timedelta(weeks=i, days=6)
        valor = _soma(p for p in abertas if inicio <= p.vencimento <= fim)
        semanas.append(Semana(inicio=inicio, fim=fim, valor=valor))
    return semanas


def _producao(sessao: Session, usuario: Usuario, per: Periodos) -> Producao:
    """Fila da marcenaria, montagens abertas e entregas dos últimos 90 dias."""
    filtro_ordem = ordem_service.visiveis(usuario)
    abertas = list(
        sessao.scalars(
            select(OrdemProducao).where(
                OrdemProducao.ativo.is_(True), OrdemProducao.concluida_em.is_(None), filtro_ordem
            )
        ).unique()
    )
    ve_montagens = pode(usuario.perfil, Acao.VER_MONTAGENS)
    entregues = _entregues(sessao, usuario, per) if ve_montagens else []
    prazos = [(dia - dia_de(m.venda.criado_em)).days for m, dia in entregues]
    return Producao(
        ordens_abertas=len(abertas),
        horas_na_fila=float(sum((o.horas for o in abertas), Decimal(0))),
        montagens_abertas=_montagens_abertas(sessao, usuario) if ve_montagens else None,
        prazo_medio_dias=_media(prazos),
        no_prazo=sum(dia <= m.ordem.entrega_prevista for m, dia in entregues),
        entregues=len(entregues),
        nota_media=avaliacao_service.resumo(sessao)["nota_media"],
    )


def _montagens(sessao: Session, usuario: Usuario):
    """Consulta das montagens ativas visíveis ao usuário."""
    return select(Montagem).where(Montagem.ativo.is_(True), montagem_service.visiveis(usuario))


def _montagens_abertas(sessao: Session, usuario: Usuario) -> int:
    """Montagens que ainda não foram entregues."""
    consulta = _montagens(sessao, usuario).where(Montagem.etapa < ENTREGUE)
    return len(list(sessao.scalars(consulta).unique()))


def _entregues(sessao: Session, usuario: Usuario, per: Periodos) -> list[tuple[Montagem, date]]:
    """Montagens entregues nos últimos 90 dias, com o dia da entrega."""
    consulta = _montagens(sessao, usuario).where(Montagem.concluida_em >= _inicio(per.janela[0]))
    return [(m, dia_de(m.concluida_em)) for m in sessao.scalars(consulta).unique()]


def _atencao(sessao: Session, usuario: Usuario, per: Periodos) -> list[Alerta]:
    """O que precisa de alguém agora, conforme o que o usuário pode resolver."""
    fontes = (
        (Acao.VER_PAGAMENTOS, lambda: _parcelas_atrasadas(sessao, usuario, per.hoje)),
        (Acao.NEGOCIAR, lambda: _propostas_paradas(sessao, usuario, per.hoje)),
        (Acao.VER_INVENTARIO, lambda: _estoque_baixo(sessao)),
        (Acao.VER_MONTAGENS, lambda: _montagens_atrasadas(sessao, usuario)),
        (Acao.VER_SITE, lambda: _avaliacoes_para_aprovar(sessao)),
    )
    return [a for acao, fonte in fontes if pode(usuario.perfil, acao) for a in fonte()]


def brl(valor: Decimal | float) -> str:
    """Valor em reais no formato brasileiro: R$ 4.800,00."""
    texto = f"{float(valor):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


def _e_mais(texto: str, quantos: int, singular: str, plural: str) -> str:
    """Acrescenta "e mais N ..." quando há outros itens além do citado."""
    if quantos <= 1:
        return texto
    resto = quantos - 1
    return f"{texto} E mais {resto} {singular if resto == 1 else plural}."


def _parcelas_atrasadas(sessao: Session, usuario: Usuario, dia: date) -> list[Alerta]:
    """A parcela vencida mais antiga e quantas mais estão em atraso."""
    atrasadas = sorted(
        (p for p in _parcelas(sessao, usuario) if not p.recebida_em and p.vencimento < dia),
        key=lambda p: p.vencimento,
    )
    if not atrasadas:
        return []
    p = atrasadas[0]
    texto = f"Parcela de {p.venda.cliente.nome} venceu em {p.vencimento:%d/%m} ({brl(p.valor)})."
    texto = _e_mais(texto, len(atrasadas), "parcela atrasada", "parcelas atrasadas")
    return [Alerta(tipo="atraso", texto=texto, destino="/pagamentos")]


def _propostas_paradas(sessao: Session, usuario: Usuario, dia: date) -> list[Alerta]:
    """Proposta enviada sem andar há mais de uma semana."""
    limite = _inicio(dia - timedelta(days=DIAS_PARADA))
    consulta = negociacao_service.visiveis(usuario).where(
        Negociacao.etapa == Etapa.PROPOSTA_ENVIADA, Negociacao.etapa_desde < limite
    )
    paradas = sorted(sessao.scalars(consulta).unique(), key=lambda n: n.etapa_desde)
    if not paradas:
        return []
    n = paradas[0]
    dias = (dia - dia_de(n.etapa_desde)).days
    texto = f"Proposta de {n.cliente.nome} sem resposta há {dias} dias."
    texto = _e_mais(texto, len(paradas), "proposta parada", "propostas paradas")
    return [Alerta(tipo="parada", texto=texto, destino="/negociacoes")]


def _estoque_baixo(sessao: Session) -> list[Alerta]:
    """Produtos com saldo livre abaixo do mínimo."""
    produtos = sessao.scalars(
        select(Produto).where(Produto.ativo.is_(True), Produto.estoque_minimo > 0)
    )
    baixos = sorted((p for p in produtos if p.abaixo_minimo), key=lambda p: p.nome)
    if not baixos:
        return []
    quantos = len(baixos)
    texto = (
        f"{baixos[0].nome} está abaixo do mínimo."
        if quantos == 1
        else f"{quantos} itens abaixo do mínimo, entre eles {baixos[0].nome}."
    )
    return [Alerta(tipo="estoque", texto=texto, destino="/estoque")]


def _montagens_atrasadas(sessao: Session, usuario: Usuario) -> list[Alerta]:
    """Montagens com o próximo compromisso numa data que já passou."""
    consulta = _montagens(sessao, usuario).where(Montagem.etapa < ENTREGUE)
    quantas = sum(montagem_service.atrasada(m) for m in sessao.scalars(consulta).unique())
    if not quantas:
        return []
    texto = (
        "1 montagem com compromisso vencido."
        if quantas == 1
        else f"{quantas} montagens com compromisso vencido."
    )
    return [Alerta(tipo="montagem", texto=texto, destino="/montagens")]


def _avaliacoes_para_aprovar(sessao: Session) -> list[Alerta]:
    """Avaliações respondidas esperando a aprovação da equipe."""
    quantas = avaliacao_service.resumo(sessao)["aprovar"]
    if not quantas:
        return []
    texto = (
        "1 avaliação esperando aprovação para o site."
        if quantas == 1
        else f"{quantas} avaliações esperando aprovação para o site."
    )
    return [Alerta(tipo="avaliacao", texto=texto, destino="/avaliacoes")]


def _agenda(sessao: Session, usuario: Usuario, per: Periodos) -> list[Compromisso]:
    """Compromissos de hoje até 6 dias à frente: passos de montagem e retornos a clientes."""
    fim = per.hoje + timedelta(days=DIAS_AGENDA - 1)
    itens = []
    if pode(usuario.perfil, Acao.VER_MONTAGENS):
        itens += _agenda_montagens(sessao, usuario, per.hoje, fim)
    if pode(usuario.perfil, Acao.NEGOCIAR):
        itens += _agenda_retornos(sessao, usuario, per.hoje, fim)
    return sorted(itens, key=lambda c: (c.dia, c.tipo, c.titulo))


def _agenda_montagens(sessao: Session, usuario: Usuario, inicio: date, fim: date) -> list:
    """Próximo passo marcado de cada montagem dentro da semana."""
    consulta = _montagens(sessao, usuario).where(
        Montagem.etapa < ENTREGUE, Montagem.proximo_em >= inicio, Montagem.proximo_em <= fim
    )
    itens = []
    for m in sessao.scalars(consulta).unique():
        membros = m.equipe.membros if m.equipe else []
        itens.append(
            Compromisso(
                dia=m.proximo_em,
                tipo="montagem",
                titulo=f"{PASSOS_MONTAGEM[m.etapa]} · {m.venda.cliente.nome}",
                detalhe=m.proximo_nota or montagem_service.ambientes(m),
                onde=montagem_service.bairro(sessao, m),
                quem=" e ".join(_primeiro_nome(p) for p in membros) or "Sem equipe",
                destino="/montagens",
            )
        )
    return itens


def _agenda_retornos(sessao: Session, usuario: Usuario, inicio: date, fim: date) -> list:
    """Retornos combinados com clientes em negociação dentro da semana."""
    abertas = {
        n.id: n
        for n in sessao.scalars(
            negociacao_service.visiveis(usuario).where(Negociacao.etapa.not_in(ABERTAS))
        ).unique()
    }
    retornos = negociacao_service.proximos_retornos(sessao, list(abertas))
    return [
        Compromisso(
            dia=dia,
            tipo="retorno",
            titulo=f"Retorno · {abertas[nid].cliente.nome}",
            detalhe=abertas[nid].ambientes,
            onde="",
            quem=_primeiro_nome(abertas[nid].vendedor),
            destino="/negociacoes",
        )
        for nid, dia in retornos.items()
        if dia and inicio <= dia <= fim
    ]
