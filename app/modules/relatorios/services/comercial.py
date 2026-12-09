"""Relatórios comerciais: vendas, funil, conversão, vendedores, origem, previsão, perdas, margem."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.clientes.services.cliente_service import ve_todos
from app.modules.empresa.services import empresa_service
from app.modules.montador.services import cadastros
from app.modules.negociacoes.models import ORDEM_FUNIL, Etapa, Negociacao
from app.modules.negociacoes.services import negociacao_service
from app.modules.orcamentos.models import Orcamento, VersaoOrcamento
from app.modules.relatorios.dtos import Bloco, Indicador, Linha
from app.modules.relatorios.services.base import (
    MESES,
    MESES_LONGOS,
    Filtro,
    barras,
    brl,
    dia_de,
    inicio_de,
    media,
    mil,
    numero,
    pct,
    quantos,
    tabela,
    taxa,
    variacao,
)
from app.modules.usuarios.models import Usuario
from app.modules.vendas.models import Venda
from app.modules.vendas.services.venda_service import vendas_visiveis

ROTULO_ETAPA = {
    Etapa.POSSIVEL_CLIENTE: "Possível cliente",
    Etapa.MEDICAO: "Medição",
    Etapa.PROJETO_3D: "Projeto 3D",
    Etapa.PROPOSTA_ENVIADA: "Proposta enviada",
    Etapa.GANHO: "Fechado",
}
ETAPAS = sorted(ROTULO_ETAPA, key=ORDEM_FUNIL.get)
CHANCE = {
    Etapa.POSSIVEL_CLIENTE: 0.05,
    Etapa.MEDICAO: 0.15,
    Etapa.PROJETO_3D: 0.35,
    Etapa.PROPOSTA_ENVIADA: 0.5,
}
ROTULO_ORIGEM = {
    "configurador": "Configurador 3D do site",
    "indicacao": "Indicação",
    "instagram": "Instagram",
    "google": "Google",
    "whatsapp": "WhatsApp direto",
    "loja": "Loja",
    "outro": "Outro",
}
ROTULO_MOTIVO = {
    "preco": "Preço",
    "concorrente": "Fechou com outra empresa",
    "prazo": "Prazo de entrega",
    "desistiu": "Desistiu da obra",
    "sem_resposta": "Sem resposta",
}
FAIXAS = (
    ("Até R$ 10 mil", 0, 10_000),
    ("R$ 10 a 30 mil", 10_000, 30_000),
    ("R$ 30 a 60 mil", 30_000, 60_000),
    ("Acima de R$ 60 mil", 60_000, float("inf")),
)
MESES_GRAFICO = 6


@dataclass
class Base:
    """Vendas, versões enviadas e negociações que os relatórios comerciais leem."""

    filtro: Filtro
    vendas: list[tuple[Venda, date]]
    negociacoes: list[Negociacao]
    versoes: dict = field(default_factory=dict)
    enviados: dict = field(default_factory=dict)

    def vendas_no_periodo(self) -> list[Venda]:
        """Vendas fechadas dentro do período."""
        return [v for v, dia in self.vendas if self.filtro.dentro(dia)]

    def vendas_no_anterior(self) -> list[Venda]:
        """Vendas fechadas no período anterior."""
        return [v for v, dia in self.vendas if self.filtro.no_anterior(dia)]

    def criadas(self) -> list[Negociacao]:
        """Negociações abertas no período."""
        return [n for n in self.negociacoes if self.filtro.dentro(dia_de(n.criado_em))]

    def versao_da_venda(self, venda: Venda) -> dict:
        """Retrato da versão que virou venda."""
        return self.versoes.get((venda.orcamento_id, venda.versao), {})


def carregar(sessao: Session, usuario: Usuario, filtro: Filtro) -> Base:
    """Lê do banco o que os relatórios comerciais usam, já com o filtro de vendedor."""
    mais_antigo = min(filtro.anterior[0], _inicio_do_grafico(filtro.hoje))
    consulta = vendas_visiveis(usuario).where(Venda.criado_em >= inicio_de(mais_antigo))
    negs = negociacao_service.visiveis(usuario)
    if filtro.vendedor_id:
        consulta = consulta.where(Venda.vendedor_id == filtro.vendedor_id)
        negs = negs.where(Negociacao.vendedor_id == filtro.vendedor_id)
    vendas = [(v, dia_de(v.criado_em)) for v in sessao.scalars(consulta).unique()]
    base = Base(filtro, vendas, list(sessao.scalars(negs).unique()))
    _versoes(sessao, usuario, base)
    return base


def _inicio_do_grafico(hoje: date) -> date:
    """Dia 1 do mês mais antigo do gráfico de meses."""
    total = hoje.year * 12 + hoje.month - MESES_GRAFICO
    return date(total // 12, total % 12 + 1, 1)


def _versoes(sessao: Session, usuario: Usuario, base: Base) -> None:
    """Retratos enviados dos orçamentos visíveis, com o primeiro envio de cada orçamento."""
    orcamentos = select(Orcamento.id).where(Orcamento.ativo.is_(True))
    if base.filtro.vendedor_id:
        orcamentos = orcamentos.where(Orcamento.vendedor_id == base.filtro.vendedor_id)
    elif not ve_todos(usuario):
        orcamentos = orcamentos.where(Orcamento.vendedor_id == usuario.id)
    versoes = sessao.scalars(
        select(VersaoOrcamento).where(VersaoOrcamento.orcamento_id.in_(orcamentos))
    )
    for v in versoes:
        base.versoes[(v.orcamento_id, v.numero)] = v.dados or {}
        enviado = _utc(v.enviado_em)
        primeiro, ultimo, ultima = base.enviados.get(v.orcamento_id, (enviado, 0, {}))
        if v.numero >= ultimo:
            ultimo, ultima = v.numero, v.dados or {}
        base.enviados[v.orcamento_id] = (min(primeiro, enviado), ultimo, ultima)


def _ambientes(retrato: dict) -> list[str]:
    """Ambientes (cômodos) da versão, sem repetir, na ordem dos itens."""
    return list(dict.fromkeys(i.get("comodo") or "Sem cômodo" for i in retrato.get("itens", [])))


def _desconto(retrato: dict) -> float | None:
    """Desconto da versão, em %."""
    valor = retrato.get("desconto_pct")
    return float(valor) if valor is not None else None


def _margem(retrato: dict) -> float | None:
    """Margem congelada na versão (parte interna), em %."""
    interno = retrato.get("interno") or {}
    return float(interno["margem"]) if "margem" in interno else None


def vendas(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Fechado no período, por mês, por vendedor e a lista das vendas."""
    agora, antes = base.vendas_no_periodo(), base.vendas_no_anterior()
    total, total_antes = sum(v.valor for v in agora), sum(v.valor for v in antes)
    tickets = [float(v.valor) for v in agora]
    ticket_antes = media([float(v.valor) for v in antes])
    descontos = [d for v in agora if (d := _desconto(base.versao_da_venda(v))) is not None]
    limite = cadastros.valores(sessao).desconto_maximo
    acima = sum(d > limite for d in descontos)
    indicadores = [
        Indicador(rotulo="Fechado", valor=brl(total), detalhe=variacao(float(total), total_antes)),
        Indicador(
            rotulo="Vendas fechadas",
            valor=numero(len(agora)),
            detalhe=f"maior: {brl(max(tickets))}" if tickets else "nenhuma no período",
        ),
        Indicador(
            rotulo="Ticket médio",
            valor=brl(media(tickets) or 0),
            detalhe=variacao(media(tickets), ticket_antes),
        ),
        Indicador(
            rotulo="Desconto médio",
            valor=pct((media(descontos) or 0) / 100, 1),
            detalhe=f"{quantos(acima, 'venda', 'vendas')} acima de {numero(limite)}%",
            alerta=acima > 0,
        ),
    ]
    blocos = [_por_mes(base)]
    if not base.filtro.vendedor_id:
        blocos.append(_por_vendedor(agora))
    blocos.append(_lista_de_vendas(base, agora))
    return indicadores, blocos, ""


def _por_mes(base: Base) -> Bloco:
    """Colunas dos últimos 6 meses (o atual é parcial)."""
    soma = defaultdict(Decimal)
    for venda, dia in base.vendas:
        soma[(dia.year, dia.month)] += venda.valor
    hoje = base.filtro.hoje
    linhas = []
    for k in range(MESES_GRAFICO - 1, -1, -1):
        total = hoje.year * 12 + hoje.month - 1 - k
        ano, mes = total // 12, total % 12 + 1
        valor = float(soma[(ano, mes)])
        atual = k == 0
        texto = numero(valor / 1000) + (" parcial" if atual else "")
        linhas.append(Linha(rotulo=MESES[mes - 1], valor=valor, texto=texto, destaque=atual))
    return Bloco(tipo="colunas", titulo="Fechado por mês", dica="em mil reais", linhas=linhas)


def _por_vendedor(agora: list[Venda]) -> Bloco:
    """Barras do valor fechado por vendedor."""
    soma = defaultdict(Decimal)
    for v in agora:
        soma[v.vendedor.nome.split()[0]] += v.valor
    pares = sorted(soma.items(), key=lambda x: -x[1])
    return barras("Por vendedor", [(n, float(v), mil(v)) for n, v in pares])


def _lista_de_vendas(base: Base, agora: list[Venda]) -> Bloco:
    """Tabela das vendas do período, da mais nova para a mais antiga."""
    celulas = []
    for v in sorted(agora, key=lambda x: x.criado_em, reverse=True):
        retrato = base.versao_da_venda(v)
        desconto = _desconto(retrato)
        celulas.append(
            [
                v.codigo,
                v.cliente.nome,
                v.vendedor.nome.split()[0],
                ", ".join(_ambientes(retrato)) or "–",
                pct(desconto / 100, 1) if desconto is not None else "–",
                brl(v.valor),
                f"{dia_de(v.criado_em):%d/%m}",
            ]
        )
    cabecalho = ["Venda", "Cliente", "Vendedor", "Ambientes", "Desconto", "Valor", "Fechado em"]
    return tabela("Vendas do período", cabecalho, celulas)


def funil(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Quantas negociações chegaram a cada etapa e quanto tempo ficaram nela."""
    criadas = base.criadas()
    chegaram = {e: sum(n.etapa_maxima >= ORDEM_FUNIL[e] for n in criadas) for e in ETAPAS}
    total = len(criadas)
    pares = [
        (ROTULO_ETAPA[e], chegaram[e], f"{numero(chegaram[e])} · {pct(taxa(chegaram[e], total))}")
        for e in ETAPAS
    ]
    dica = f"de {quantos(total, 'negociação aberta', 'negociações abertas')} no período"
    tempos = _tempo_nas_etapas(sessao, criadas)
    celulas = []
    for atual, seguinte in zip(ETAPAS, ETAPAS[1:], strict=False):
        dias = media(tempos[atual])
        celulas.append(
            [
                ROTULO_ETAPA[atual],
                numero(chegaram[atual]),
                numero(chegaram[seguinte]),
                pct(taxa(chegaram[seguinte], chegaram[atual])),
                "–" if dias is None else quantos(round(dias), "dia", "dias"),
            ]
        )
    cabecalho = ["Etapa", "Entraram", "Avançaram", "Conversão", "Tempo médio na etapa"]
    nota = (
        "Conta a etapa mais adiantada a que cada negociação chegou, mesmo que depois tenha "
        "sido perdida. Tempo na etapa vai da entrada até a próxima mudança de etapa."
    )
    blocos = [
        barras("Conversão por etapa", pares, dica),
        tabela("Tempo em cada etapa", cabecalho, celulas),
    ]
    return [], blocos, nota


def _tempo_nas_etapas(sessao: Session, negociacoes: list[Negociacao]) -> dict:
    """Dias que cada negociação ficou em cada etapa, pelas mudanças registradas na auditoria."""
    tempos = defaultdict(list)
    if not negociacoes:
        return tempos
    por_id = {n.id: n for n in negociacoes}
    mudancas = defaultdict(list)
    registros = sessao.scalars(
        select(RegistroAuditoria).where(
            RegistroAuditoria.entidade == "negociacao",
            RegistroAuditoria.acao == "mudar_etapa",
            RegistroAuditoria.entidade_id.in_(por_id),
        )
    )
    for r in registros:
        mudancas[r.entidade_id].append((r.criado_em, (r.depois or {}).get("etapa")))
    for nid, neg in por_id.items():
        etapa, desde = Etapa.POSSIVEL_CLIENTE.value, neg.criado_em
        for quando, nova in sorted(mudancas[nid], key=lambda x: _utc(x[0])):
            if etapa in CHANCE:
                tempos[Etapa(etapa)].append(_dias(desde, quando))
            etapa, desde = nova, quando
    return tempos


def _utc(instante: datetime) -> datetime:
    """Instante com fuso, para comparar (o SQLite devolve sem fuso: é UTC)."""
    return instante if instante.tzinfo else instante.replace(tzinfo=UTC)


def _dias(de: datetime, ate: datetime) -> float:
    """Dias entre dois instantes gravados."""
    return (dia_de(ate) - dia_de(de)).days


def conversao(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Orçamentos enviados no período e quantos viraram venda, por ambiente e por faixa."""
    vendidos = {v.orcamento_id: v for v, _ in base.vendas}
    enviados = {
        oid: dados for oid, dados in base.enviados.items() if base.filtro.dentro(dia_de(dados[0]))
    }
    aprovados = [oid for oid in enviados if oid in vendidos]
    ate_aprovar = [
        (dia_de(vendidos[oid].criado_em) - dia_de(enviados[oid][0])).days for oid in aprovados
    ]
    versoes = [ultimo for _, ultimo, _ in enviados.values()]
    indicadores = [
        Indicador(
            rotulo="Orçamentos enviados",
            valor=numero(len(enviados)),
            detalhe="primeiro envio no período",
        ),
        Indicador(
            rotulo="Aprovados",
            valor=numero(len(aprovados)),
            detalhe=f"{pct(taxa(len(aprovados), len(enviados)))} dos enviados",
        ),
        Indicador(
            rotulo="Tempo até aprovar",
            valor="–" if not ate_aprovar else quantos(round(media(ate_aprovar)), "dia", "dias"),
            detalhe="do primeiro envio à venda",
        ),
        Indicador(
            rotulo="Versões por orçamento",
            valor=numero(media(versoes) or 0, 1),
            detalhe="versões enviadas",
        ),
    ]
    por_ambiente, por_faixa = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for oid, (_, _, retrato) in enviados.items():
        ganhou = oid in vendidos
        for amb in _ambientes(retrato):
            por_ambiente[amb][0] += 1
            por_ambiente[amb][1] += ganhou
        faixa = _faixa(float(retrato.get("total") or 0))
        por_faixa[faixa][0] += 1
        por_faixa[faixa][1] += ganhou
    amb = sorted(por_ambiente.items(), key=lambda x: (-x[1][0], x[0]))[:8]
    blocos = [
        barras("Conversão por ambiente", _pares_de_taxa(amb), "aprovados sobre enviados", 100),
        barras(
            "Por faixa de valor",
            _pares_de_taxa([(f[0], por_faixa[f[0]]) for f in FAIXAS if por_faixa[f[0]][0]]),
            "total da última versão enviada",
            100,
        ),
    ]
    return indicadores, blocos, ""


def _faixa(total: float) -> str:
    """Faixa de valor do orçamento."""
    return next(rotulo for rotulo, de, ate in FAIXAS if de <= total < ate)


def _pares_de_taxa(itens) -> list[tuple[str, float, str]]:
    """Barras de taxa (0 a 100) com o texto "38% · 3 de 8"."""
    pares = []
    for rotulo, (enviados, ganhos) in itens:
        t = taxa(ganhos, enviados) or 0
        pares.append((rotulo, t * 100, f"{pct(t)} · {ganhos} de {enviados}"))
    return pares


def vendedores(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Uma linha por vendedor: negociações, orçamentos, fechado, conversão, ticket e desconto."""
    agora = base.vendas_no_periodo()
    criadas = base.criadas()
    pessoas = {n.vendedor_id: n.vendedor for n in criadas}
    pessoas |= {v.vendedor_id: v.vendedor for v in agora}
    orcamentos = _orcamentos_enviados_por_vendedor(sessao, base)
    linhas = []
    for vid, pessoa in pessoas.items():
        dele = [v for v in agora if v.vendedor_id == vid]
        negs = [n for n in criadas if n.vendedor_id == vid]
        propostas = [n for n in negs if n.etapa_maxima >= ORDEM_FUNIL[Etapa.PROPOSTA_ENVIADA]]
        ganhas = sum(n.etapa_maxima >= ORDEM_FUNIL[Etapa.GANHO] for n in propostas)
        descontos = [d for v in dele if (d := _desconto(base.versao_da_venda(v))) is not None]
        fechado = sum(v.valor for v in dele)
        linhas.append(
            (
                fechado,
                [
                    pessoa.nome.split()[0],
                    numero(len(negs)),
                    numero(orcamentos.get(vid, 0)),
                    brl(fechado),
                    pct(taxa(ganhas, len(propostas))),
                    brl(media([float(v.valor) for v in dele]) or 0),
                    pct((media(descontos) or 0) / 100, 1),
                ],
            )
        )
    celulas = [c for _, c in sorted(linhas, key=lambda x: (-x[0], x[1][0]))]
    cabecalho = [
        "Vendedor",
        "Negociações",
        "Orçamentos",
        "Fechado",
        "Conversão",
        "Ticket médio",
        "Desconto médio",
    ]
    nota = (
        "Conversão: das negociações abertas no período que chegaram à proposta, quantas fecharam."
    )
    return [], [tabela("Vendedores no período", cabecalho, celulas)], nota


def _orcamentos_enviados_por_vendedor(sessao: Session, base: Base) -> dict:
    """Orçamentos com primeiro envio no período, contados por vendedor."""
    ids = [oid for oid, d in base.enviados.items() if base.filtro.dentro(dia_de(d[0]))]
    contagem = defaultdict(int)
    if ids:
        for vid in sessao.scalars(select(Orcamento.vendedor_id).where(Orcamento.id.in_(ids))):
            contagem[vid] += 1
    return contagem


def origem(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Possíveis clientes e valor fechado por origem do cliente."""
    contatos = defaultdict(int)
    for n in base.criadas():
        contatos[n.cliente.origem.value] += 1
    fechado = defaultdict(Decimal)
    for v in base.vendas_no_periodo():
        fechado[v.cliente.origem.value] += v.valor
    blocos = [
        barras(
            "Negociações abertas por origem",
            [
                (ROTULO_ORIGEM[o], n, numero(n))
                for o, n in sorted(contatos.items(), key=lambda x: -x[1])
            ],
        ),
        barras(
            "Fechado por origem",
            [
                (ROTULO_ORIGEM[o], float(v), mil(v))
                for o, v in sorted(fechado.items(), key=lambda x: -x[1])
            ],
        ),
    ]
    return [], blocos, "Origem é a que foi marcada no cadastro do cliente."


def _falta_para(meta, previsto: float) -> str:
    """Quanto falta para a meta, ou a soma que explica o previsto quando não há meta."""
    if not meta:
        return "fechado no mês + ponderado"
    falta = float(meta) - previsto
    return f"faltam {brl(falta)} para a meta" if falta > 0 else "passa da meta"


def previsao(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Retrato de hoje: fechado no mês e quanto as negociações abertas devem trazer."""
    hoje = base.filtro.hoje
    do_mes = sum(
        v.valor for v, dia in base.vendas if dia.year == hoje.year and dia.month == hoje.month
    )
    abertas = [n for n in base.negociacoes if n.etapa in CHANCE]
    ponderado = sum(float(n.valor_estimado or 0) * CHANCE[n.etapa] for n in abertas)
    sem_valor = sum(n.valor_estimado is None for n in abertas)
    meta = empresa_service.obter(sessao).meta_mensal
    previsto = float(do_mes) + ponderado
    indicadores = [
        Indicador(
            rotulo="Já fechado no mês",
            valor=brl(do_mes),
            detalhe=f"{MESES[hoje.month - 1]}/{hoje.year}"
            if not meta
            else f"{pct(taxa(float(do_mes), float(meta)))} da meta",
        ),
        Indicador(
            rotulo="Previsão ponderada", valor=brl(ponderado), detalhe="pela chance de cada etapa"
        ),
        Indicador(
            rotulo="Fechamento previsto",
            valor=brl(previsto),
            detalhe=_falta_para(meta, previsto),
            alerta=bool(meta) and previsto < float(meta),
        ),
    ]
    indicadores.insert(
        0,
        Indicador(
            rotulo=f"Meta de {MESES_LONGOS[hoje.month - 1]}",
            valor=brl(meta),
            detalhe="definida em Ajustes",
        )
        if meta
        else Indicador(
            rotulo="Em negociação",
            valor=brl(sum(float(n.valor_estimado or 0) for n in abertas)),
            detalhe=quantos(len(abertas), "negociação aberta", "negociações abertas"),
        ),
    )
    ordenadas = sorted(abertas, key=lambda n: -float(n.valor_estimado or 0) * CHANCE[n.etapa])
    celulas = [
        [
            n.cliente.nome,
            ROTULO_ETAPA[n.etapa],
            brl(n.valor_estimado) if n.valor_estimado is not None else "sem valor",
            pct(CHANCE[n.etapa]),
            brl(float(n.valor_estimado or 0) * CHANCE[n.etapa]),
        ]
        for n in ordenadas[:50]
    ]
    nota = (
        "Chance por etapa: possível cliente 5%, medição 15%, projeto 3D 35%, proposta enviada 50%."
        + (
            f" {quantos(sem_valor, 'negociação', 'negociações')} sem valor estimado."
            if sem_valor
            else ""
        )
    )
    blocos = [
        tabela(
            "Negociações abertas",
            ["Cliente", "Etapa", "Valor", "Chance", "Ponderado"],
            celulas,
            "retrato de hoje, sem período",
        )
    ]
    return indicadores, blocos, nota


def perdas(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Motivos das negociações perdidas no período."""
    perdidas = [
        n
        for n in base.negociacoes
        if n.etapa == Etapa.PERDIDO and n.etapa_desde and base.filtro.dentro(dia_de(n.etapa_desde))
    ]
    contagem = defaultdict(int)
    for n in perdidas:
        contagem[n.motivo_perda.value if n.motivo_perda else "sem_resposta"] += 1
    valor = sum(float(n.valor_estimado or 0) for n in perdidas)
    dica = f"{quantos(len(perdidas), 'negociação perdida', 'negociações perdidas')} · {mil(valor)}"
    pares = [
        (ROTULO_MOTIVO[m], n, quantos(n, "negociação", "negociações"))
        for m, n in sorted(contagem.items(), key=lambda x: -x[1])
    ]
    celulas = [
        [
            n.cliente.nome,
            ROTULO_MOTIVO[n.motivo_perda.value] if n.motivo_perda else "–",
            ROTULO_ETAPA[_etapa_alcancada(n)],
            brl(n.valor_estimado) if n.valor_estimado is not None else "–",
            f"{dia_de(n.etapa_desde):%d/%m}",
        ]
        for n in sorted(perdidas, key=lambda x: _utc(x.etapa_desde), reverse=True)
    ]
    blocos = [
        barras("Motivos de perda", pares, dica),
        tabela(
            "Negociações perdidas",
            ["Cliente", "Motivo", "Chegou até", "Valor", "Perdida em"],
            celulas,
        ),
    ]
    return [], blocos, ""


def _etapa_alcancada(n: Negociacao) -> Etapa:
    """Etapa mais adiantada a que a negociação chegou."""
    return next(e for e in reversed(ETAPAS) if n.etapa_maxima >= ORDEM_FUNIL[e])


def margem(sessao: Session, base: Base) -> tuple[list[Indicador], list[Bloco], str]:
    """Margem das vendas do período, descontos e indicações pagas."""
    agora = base.vendas_no_periodo()
    valores = cadastros.valores(sessao)
    margens = {v.id: m for v in agora if (m := _margem(base.versao_da_venda(v))) is not None}
    abaixo = [v for v in agora if v.id in margens and margens[v.id] < valores.margem_minima]
    descontos = [d for v in agora if (d := _desconto(base.versao_da_venda(v))) is not None]
    acima = sum(d > valores.desconto_maximo for d in descontos)
    limite = numero(valores.desconto_maximo)
    pagas = [
        v for v, _ in base.vendas if v.indicacao_paga_em and base.filtro.dentro(v.indicacao_paga_em)
    ]
    indicadores = [
        Indicador(
            rotulo="Margem média",
            valor=pct((media(list(margens.values())) or 0) / 100, 1),
            detalhe=f"mínima {numero(valores.margem_minima)}% por orçamento",
        ),
        Indicador(
            rotulo="Abaixo da mínima",
            valor=quantos(len(abaixo), "venda", "vendas"),
            detalhe="aprovadas pelo gerente",
            alerta=bool(abaixo),
        ),
        Indicador(
            rotulo="Desconto médio",
            valor=pct((media(descontos) or 0) / 100, 1),
            detalhe=f"{quantos(acima, 'venda', 'vendas')} acima de {limite}%",
            alerta=acima > 0,
        ),
        Indicador(
            rotulo="Indicações pagas",
            valor=brl(sum(v.indicacao for v in pagas)),
            detalhe="saíram do lucro",
        ),
    ]
    por_ambiente = defaultdict(list)
    for v in agora:
        if v.id in margens:
            for amb in _ambientes(base.versao_da_venda(v)):
                por_ambiente[amb].append(margens[v.id])
    pares = sorted(((a, media(m)) for a, m in por_ambiente.items()), key=lambda x: -x[1])
    blocos = [
        barras(
            "Margem por ambiente",
            [(a, m, pct(m / 100, 1)) for a, m in pares[:8]],
            "margem da venda em que o ambiente entrou",
            50,
        ),
        tabela(
            "Vendas abaixo da mínima",
            ["Venda", "Cliente", "Margem", "Desconto", "Vendedor"],
            [
                [
                    v.codigo,
                    v.cliente.nome,
                    pct(margens[v.id] / 100, 1),
                    pct((_desconto(base.versao_da_venda(v)) or 0) / 100, 1),
                    v.vendedor.nome.split()[0],
                ]
                for v in abaixo
            ],
        ),
    ]
    return indicadores, blocos, ""
