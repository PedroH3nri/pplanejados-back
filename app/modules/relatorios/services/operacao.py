"""Relatórios da operação: montagens, marcenaria, retalhos, estoque e compras."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.avaliacoes.models import Avaliacao
from app.modules.catalogo.models import Produto
from app.modules.compras.dtos.compras_dtos import Situacao
from app.modules.compras.models import PedidoCompra
from app.modules.compras.services import compras_service
from app.modules.estoque.models import MovimentoEstoque, NotaEntrada, Retalho, TipoMovimento
from app.modules.montagens.models import ENTREGUE, Montagem
from app.modules.montagens.services import montagem_service
from app.modules.producao.models import ETAPAS_ORDEM, OrdemProducao
from app.modules.producao.services import ordem_service
from app.modules.relatorios.dtos import Bloco, Indicador
from app.modules.relatorios.services.base import (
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
)
from app.modules.usuarios.models import Usuario

Resultado = tuple[list[Indicador], list[Bloco], str]
DIAS_PARADO = 90


def _montagens(sessao: Session, usuario: Usuario) -> list[Montagem]:
    """Montagens visíveis ao usuário."""
    consulta = select(Montagem).where(Montagem.ativo.is_(True), montagem_service.visiveis(usuario))
    return list(sessao.scalars(consulta).unique())


def _notas(sessao: Session, montagens: list[Montagem]) -> dict:
    """Nota dada pelo cliente em cada montagem (só as respondidas)."""
    ids = [m.id for m in montagens]
    if not ids:
        return {}
    consulta = select(Avaliacao).where(Avaliacao.montagem_id.in_(ids), Avaliacao.nota.is_not(None))
    return {a.montagem_id: a.nota for a in sessao.scalars(consulta)}


def _do_periodo(montagens: list[Montagem], filtro: Filtro) -> list[Montagem]:
    """Montagens do vendedor escolhido entregues no período ou ainda em andamento."""
    return [
        m
        for m in montagens
        if (not filtro.vendedor_id or m.venda.vendedor_id == filtro.vendedor_id)
        and (m.etapa < ENTREGUE or (m.concluida_em and filtro.dentro(dia_de(m.concluida_em))))
    ]


def mapa(sessao: Session, usuario: Usuario, filtro: Filtro) -> Resultado:
    """Montagens por bairro: quantas, quanto vendido e a nota média."""
    montagens = _do_periodo(_montagens(sessao, usuario), filtro)
    notas = _notas(sessao, montagens)
    por_bairro = defaultdict(lambda: {"n": 0, "valor": Decimal(0), "notas": []})
    for m in montagens:
        b = por_bairro[montagem_service.bairro(sessao, m) or "Sem bairro"]
        b["n"] += 1
        b["valor"] += m.venda.valor
        if m.id in notas:
            b["notas"].append(notas[m.id])
    ordem = sorted(por_bairro.items(), key=lambda x: (-x[1]["n"], -x[1]["valor"], x[0]))
    mais = ordem[0] if ordem else None
    maior = max(ordem, key=lambda x: x[1]["valor"]) if ordem else None
    nota = media([n for _, b in ordem for n in b["notas"]])
    indicadores = [
        Indicador(
            rotulo="Montagens",
            valor=numero(len(montagens)),
            detalhe="entregues no período e em andamento",
        ),
        Indicador(
            rotulo="Bairro com mais montagens",
            valor=mais[0] if mais else "–",
            detalhe=quantos(mais[1]["n"], "montagem", "montagens") if mais else "",
        ),
        Indicador(
            rotulo="Maior valor vendido",
            valor=maior[0] if maior else "–",
            detalhe=mil(maior[1]["valor"]) if maior else "",
        ),
        Indicador(
            rotulo="Nota média",
            valor="–" if nota is None else numero(nota, 1),
            detalhe="das avaliações respondidas",
        ),
    ]
    blocos = [
        barras(
            "Montagens por bairro",
            [(b, d["n"], quantos(d["n"], "montagem", "montagens")) for b, d in ordem[:10]],
        ),
        barras(
            "Vendido por bairro",
            [(b, float(d["valor"]), mil(d["valor"])) for b, d in ordem[:10]],
        ),
        tabela(
            "Por bairro",
            ["Bairro", "Montagens", "Vendido", "Nota média"],
            [
                [
                    b,
                    numero(d["n"]),
                    brl(d["valor"]),
                    "–" if not d["notas"] else numero(media(d["notas"]), 1),
                ]
                for b, d in ordem
            ],
        ),
    ]
    return indicadores, blocos, "Bairro do endereço do orçamento que virou a venda."


def prazos(sessao: Session, usuario: Usuario, filtro: Filtro) -> Resultado:
    """Montagens entregues no período: no prazo, atraso e nota do cliente."""
    todas = _montagens(sessao, usuario)
    entregues = [m for m in todas if m.concluida_em and filtro.dentro(dia_de(m.concluida_em))]
    andamento = sum(m.etapa < ENTREGUE for m in todas)
    notas = _notas(sessao, entregues)
    atrasos = {m.id: (dia_de(m.concluida_em) - m.ordem.entrega_prevista).days for m in entregues}
    atrasadas = [d for d in atrasos.values() if d > 0]
    lista_notas = [notas[m.id] for m in entregues if m.id in notas]
    indicadores = [
        Indicador(
            rotulo="Entregues",
            valor=numero(len(entregues)),
            detalhe=f"{numero(andamento)} em andamento",
        ),
        Indicador(
            rotulo="No prazo",
            valor=pct(taxa(len(entregues) - len(atrasadas), len(entregues))),
            detalhe=f"{len(entregues) - len(atrasadas)} de {len(entregues)}",
        ),
        Indicador(
            rotulo="Atraso médio",
            valor="–" if not atrasadas else quantos(round(media(atrasadas)), "dia", "dias"),
            detalhe="nas entregas atrasadas",
            alerta=bool(atrasadas),
        ),
        Indicador(
            rotulo="Nota média",
            valor="–" if not lista_notas else numero(media(lista_notas), 1),
            detalhe=quantos(len(lista_notas), "avaliação", "avaliações"),
        ),
    ]
    celulas = []
    for m in sorted(entregues, key=lambda x: dia_de(x.concluida_em), reverse=True):
        atraso = atrasos[m.id]
        celulas.append(
            [
                m.codigo,
                m.venda.cliente.nome,
                f"{m.ordem.entrega_prevista:%d/%m}",
                f"{dia_de(m.concluida_em):%d/%m}",
                "–" if atraso <= 0 else f"Atrasou {quantos(atraso, 'dia', 'dias')}",
                str(notas[m.id]) if m.id in notas else "–",
            ]
        )
    blocos = [
        tabela(
            "Montagens entregues",
            ["Montagem", "Cliente", "Previsto", "Entregue", "Atraso", "Nota"],
            celulas,
        )
    ]
    nota = "Atraso conta da entrega prevista na ordem de produção até a última etapa da montagem."
    return indicadores, blocos, nota


def marcenaria(sessao: Session, usuario: Usuario, filtro: Filtro) -> Resultado:
    """Ordens concluídas no período, horas previstas pelo montador e a fila de hoje."""
    consulta = select(OrdemProducao).where(
        OrdemProducao.ativo.is_(True), ordem_service.visiveis(usuario)
    )
    ordens = list(sessao.scalars(consulta).unique())
    ultima = len(ETAPAS_ORDEM) - 1
    feitas = [o for o in ordens if o.concluida_em and filtro.dentro(dia_de(o.concluida_em))]
    fila = [o for o in ordens if o.etapa < ultima]
    no_prazo = sum(dia_de(o.concluida_em) <= o.entrega_prevista for o in feitas)
    horas = sum(float(o.horas) for o in feitas)
    moveis = sum(len(o.moveis or []) for o in feitas)
    indicadores = [
        Indicador(
            rotulo="Ordens concluídas",
            valor=numero(len(feitas)),
            detalhe=f"{no_prazo} antes da entrega prevista",
        ),
        Indicador(
            rotulo="Horas produzidas",
            valor=f"{numero(horas)} h",
            detalhe="previstas pelo montador",
        ),
        Indicador(
            rotulo="Horas por móvel",
            valor="–" if not moveis else f"{numero(horas / moveis, 1)} h",
            detalhe=quantos(moveis, "móvel", "móveis"),
        ),
        Indicador(
            rotulo="Na fila agora",
            valor=quantos(len(fila), "ordem", "ordens"),
            detalhe=f"{numero(sum(float(o.horas) for o in fila))} h previstas",
        ),
    ]
    por_etapa = defaultdict(int)
    for o in fila:
        por_etapa[o.etapa] += 1
    blocos = [
        barras(
            "Fila por etapa",
            [
                (ETAPAS_ORDEM[e], por_etapa[e], quantos(por_etapa[e], "ordem", "ordens"))
                for e in range(ultima)
            ],
            "ordens abertas hoje",
        ),
        tabela(
            "Ordens concluídas",
            ["Ordem", "Cliente", "Móveis", "Peças", "Horas", "Entrega prevista", "Concluída"],
            [
                [
                    o.codigo,
                    o.venda.cliente.nome,
                    numero(len(o.moveis or [])),
                    numero(o.pecas),
                    f"{numero(o.horas)} h",
                    f"{o.entrega_prevista:%d/%m}",
                    f"{dia_de(o.concluida_em):%d/%m}",
                ]
                for o in sorted(feitas, key=lambda x: dia_de(x.concluida_em), reverse=True)
            ],
        ),
    ]
    nota = (
        "Horas reais por etapa ainda não são apontadas: os números usam o previsto pelo montador."
    )
    return indicadores, blocos, nota


def _chave_chapa(material, espessura, textura) -> tuple:
    """Material, espessura e textura, para juntar chapa e retalho."""
    return (material, float(espessura or 0), textura or "padrao")


def aproveitamento(sessao: Session, usuario: Usuario, filtro: Filtro) -> Resultado:
    """Chapas baixadas, retalhos gerados e reaproveitados, por material."""
    chapas = {
        p.id: p for p in sessao.scalars(select(Produto).where(Produto.material_chapa.is_not(None)))
    }
    baixas = defaultdict(Decimal)
    if chapas:
        movimentos = sessao.scalars(
            select(MovimentoEstoque).where(
                MovimentoEstoque.tipo == TipoMovimento.BAIXA,
                MovimentoEstoque.produto_id.in_(chapas),
                MovimentoEstoque.criado_em >= inicio_de(filtro.de),
            )
        )
        for mov in movimentos:
            baixas[mov.produto_id] += abs(mov.quantidade)
    retalhos = [
        r
        for r in sessao.scalars(select(Retalho).where(Retalho.ativo.is_(True)))
        if filtro.dentro(dia_de(r.criado_em))
    ]
    usados = [r for r in retalhos if r.situacao != "livre"]
    por_chave = defaultdict(lambda: [0, 0])
    for r in retalhos:
        par = por_chave[_chave_chapa(r.material, r.espessura, r.textura_id)]
        par[0] += 1
        par[1] += r.situacao != "livre"
    total_baixado = sum(baixas.values())
    indicadores = [
        Indicador(
            rotulo="Chapas baixadas",
            valor=numero(total_baixado),
            detalhe="pelas ordens de produção",
        ),
        Indicador(
            rotulo="Retalhos gerados", valor=numero(len(retalhos)), detalhe="sobras do corte"
        ),
        Indicador(
            rotulo="Reaproveitados",
            valor=numero(len(usados)),
            detalhe=f"{pct(taxa(len(usados), len(retalhos)))} dos gerados no período",
        ),
        Indicador(
            rotulo="Retalhos livres",
            valor=numero(len(retalhos) - len(usados)),
            detalhe="esperando um plano de corte",
        ),
    ]
    celulas = []
    for pid, qtd in sorted(baixas.items(), key=lambda x: -x[1]):
        p = chapas[pid]
        gerados, reaproveitados = por_chave.get(
            _chave_chapa(p.material_chapa, p.espessura, p.textura_id), (0, 0)
        )
        celulas.append([p.nome, numero(qtd), numero(gerados), numero(reaproveitados)])
    blocos = [
        tabela(
            "Por chapa",
            ["Chapa", "Baixadas", "Retalhos gerados", "Reaproveitados"],
            celulas,
        )
    ]
    nota = "Retalho é sobra de pelo menos 300 × 200 mm; madeirado não gira no corte (veio)."
    return indicadores, blocos, nota


def estoque(sessao: Session, usuario: Usuario, filtro: Filtro) -> Resultado:
    """Valor em estoque, giro, parados e abaixo do mínimo, e o consumo do período."""
    produtos = list(sessao.scalars(select(Produto).where(Produto.ativo.is_(True))))
    valor = sum(p.saldo * p.custo_medio for p in produtos)
    desde = min(filtro.de, filtro.hoje - timedelta(days=DIAS_PARADO - 1))
    movimentos = sessao.scalars(
        select(MovimentoEstoque).where(
            MovimentoEstoque.tipo == TipoMovimento.BAIXA,
            MovimentoEstoque.criado_em >= inicio_de(desde),
        )
    )
    consumo, ultima_baixa = defaultdict(Decimal), {}
    for mov in movimentos:
        dia = dia_de(mov.criado_em)
        if filtro.dentro(dia):
            consumo[mov.produto_id] += abs(mov.quantidade)
        ultima_baixa[mov.produto_id] = max(dia, ultima_baixa.get(mov.produto_id, dia))
    por_id = {p.id: p for p in produtos}
    dias = (filtro.hoje - filtro.de).days + 1
    consumido = sum(q * por_id[pid].custo_medio for pid, q in consumo.items() if pid in por_id)
    giro = float(consumido) * 365 / dias / float(valor) if valor else None
    limite = filtro.hoje - timedelta(days=DIAS_PARADO)
    parados = [p for p in produtos if p.saldo > 0 and ultima_baixa.get(p.id, limite) <= limite]
    baixos = [p for p in produtos if p.estoque_minimo and p.saldo < p.estoque_minimo]
    indicadores = [
        Indicador(rotulo="Valor em estoque", valor=brl(valor), detalhe="pelo custo médio"),
        Indicador(
            rotulo="Giro",
            valor="–" if giro is None else f"{numero(giro, 1)} vezes/ano",
            detalhe="consumo do período no ritmo de um ano",
        ),
        Indicador(
            rotulo=f"Parados há {DIAS_PARADO} dias",
            valor=quantos(len(parados), "produto", "produtos"),
            detalhe=parados[0].nome if parados else "nenhum",
        ),
        Indicador(
            rotulo="Abaixo do mínimo",
            valor=quantos(len(baixos), "produto", "produtos"),
            detalhe="veja Sugestões de compra" if baixos else "tudo acima do mínimo",
            alerta=bool(baixos),
        ),
    ]
    mais = sorted(consumo.items(), key=lambda x: -x[1])[:8]
    blocos = [
        barras(
            "Consumo por produto",
            [
                (por_id[pid].nome, float(q), f"{numero(q)} {por_id[pid].unidade.value}")
                for pid, q in mais
                if pid in por_id
            ],
            "baixado pelas ordens de produção",
        ),
        barras(
            "Valor parado por produto",
            [
                (p.nome, float(p.saldo * p.custo_medio), brl(p.saldo * p.custo_medio))
                for p in sorted(parados, key=lambda x: -(x.saldo * x.custo_medio))[:8]
            ],
            f"sem baixa há {DIAS_PARADO} dias",
        ),
        tabela(
            "Abaixo do mínimo",
            ["Produto", "Saldo", "Mínimo", "Unidade"],
            [
                [p.nome, numero(p.saldo, 2), numero(p.estoque_minimo, 2), p.unidade.value]
                for p in sorted(baixos, key=lambda x: x.nome)
            ],
        ),
    ]
    return indicadores, blocos, ""


def compras(sessao: Session, usuario: Usuario, filtro: Filtro) -> Resultado:
    """Comprado no período por fornecedor e prazo prometido contra o real."""
    notas = [
        n
        for n in sessao.scalars(
            select(NotaEntrada).where(NotaEntrada.estornada_em.is_(None))
        ).unique()
        if filtro.dentro(n.emissao)
    ]
    por_fornecedor = defaultdict(Decimal)
    for n in notas:
        por_fornecedor[n.fornecedor.nome_fantasia] += n.total
    pedidos = [
        compras_service.com_situacao(sessao, p)
        for p in sessao.scalars(select(PedidoCompra).where(PedidoCompra.ativo.is_(True))).unique()
    ]
    do_periodo = [p for p in pedidos if filtro.dentro(p.pedido.pedido_em)]
    atrasados = [p for p in pedidos if p.situacao == Situacao.ATRASADO]
    prazos = defaultdict(lambda: {"n": 0, "prometido": [], "real": []})
    for p in do_periodo:
        linha = prazos[p.pedido.fornecedor.nome_fantasia]
        linha["n"] += 1
        linha["prometido"].append((p.pedido.entrega_prevista - p.pedido.pedido_em).days)
        if p.ultima_nota_em:
            linha["real"].append((dia_de(p.ultima_nota_em) - p.pedido.pedido_em).days)
    indicadores = [
        Indicador(
            rotulo="Comprado",
            valor=brl(sum(n.total for n in notas)),
            detalhe=quantos(len(notas), "nota", "notas"),
        ),
        Indicador(
            rotulo="Pedidos de compra",
            valor=numero(len(do_periodo)),
            detalhe="feitos no período",
        ),
        Indicador(
            rotulo="Atrasados agora",
            valor=quantos(len(atrasados), "pedido", "pedidos"),
            detalhe="passaram da entrega prevista",
            alerta=bool(atrasados),
        ),
        Indicador(
            rotulo="Fornecedores",
            valor=numero(len(por_fornecedor)),
            detalhe="com nota no período",
        ),
    ]
    blocos = [
        barras(
            "Por fornecedor",
            [(f, float(v), mil(v)) for f, v in sorted(por_fornecedor.items(), key=lambda x: -x[1])],
        ),
        tabela(
            "Prazo de entrega",
            ["Fornecedor", "Pedidos", "Prometido", "Real médio"],
            [
                [
                    f,
                    numero(d["n"]),
                    quantos(round(media(d["prometido"])), "dia", "dias"),
                    "–" if not d["real"] else f"{numero(media(d['real']), 1)} dias",
                ]
                for f, d in sorted(prazos.items())
            ],
            "do pedido até a última nota",
        ),
    ]
    return indicadores, blocos, ""
