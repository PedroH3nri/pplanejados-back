"""Ordens de produção: enviar a venda para a marcenaria, reservar, avançar etapas e dar baixa."""

import math
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import and_, func, select, true
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.catalogo.models import Produto
from app.modules.clientes.services.cliente_service import ve_todos
from app.modules.estoque.models import Retalho, SituacaoRetalho, TipoMovimento
from app.modules.estoque.services import chapas_montador
from app.modules.estoque.services.estoque_service import movimentar
from app.modules.montador.dtos.calculo import Calculo, ItemEstoque, PedidoCalculo
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.producao import etapas_producao, pedidos_marmoraria
from app.modules.montagens.services import montagem_service
from app.modules.orcamentos.models import Orcamento
from app.modules.orcamentos.services.movel_service import linhas_de
from app.modules.producao.models import OrdemProducao, PedidoMarmoraria, ReservaOrdem
from app.modules.usuarios.models import Usuario
from app.modules.vendas.models import Venda
from app.modules.vendas.services.venda_service import situacao_venda
from app.shared.datas import hoje
from app.shared.entidade import agora_utc
from app.shared.permissoes import Acao, pode

ETAPA_CORTE = 1
ULTIMA_ETAPA = 6
RETALHO_MAIOR = 300
RETALHO_MENOR = 200


class OrdemNaoEncontrada(LookupError):
    """Ordem ou venda inexistente."""


class OperacaoInvalida(ValueError):
    """Pedido fora da regra da produção, com a mensagem para a tela."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem mostrada ao usuário."""
        super().__init__(mensagem)
        self.mensagem = mensagem


@dataclass
class _Uso:
    """Chapas do estoque, retalhos e chapas novas que um móvel gasta."""

    chapas: Counter
    retalhos: set
    comprar: Counter


def enviar(sessao: Session, usuario: Usuario, venda_id: uuid.UUID, ip: str | None) -> OrdemProducao:
    """Cria a ordem da venda, reserva chapas e retalhos e abre os pedidos da marmoraria."""
    venda = sessao.get(Venda, venda_id)
    if venda is None:
        raise OrdemNaoEncontrada
    if sessao.scalar(select(OrdemProducao.id).where(OrdemProducao.venda_id == venda.id)):
        raise OperacaoInvalida("Esta venda já foi enviada para a marcenaria.")
    if situacao_venda(venda) == "aguardando_entrada":
        raise OperacaoInvalida("A venda libera para a marcenaria quando a entrada for paga.")
    orcamento = sessao.get(Orcamento, venda.orcamento_id)
    linhas = linhas_de(sessao, orcamento)
    if not linhas:
        raise OperacaoInvalida("O orçamento desta venda não tem móveis do montador.")
    ordem = OrdemProducao(
        codigo=_proximo_codigo(sessao, OrdemProducao, "OP", 4),
        venda_id=venda.id,
        entrega_prevista=hoje() + timedelta(days=orcamento.prazo_dias),
        horas=Decimal(0),
        pecas=0,
        moveis=[],
        a_comprar=[],
        pedidos=[],
        criado_por=usuario.id,
    )
    sessao.add(ordem)
    _planejar(sessao, ordem, linhas)
    sessao.flush()
    depois = {"codigo": ordem.codigo, "venda": venda.codigo}
    registrar(sessao, usuario, "ordem_producao", ordem.id, "criar", None, depois, ip)
    sessao.commit()
    return ordem


def _planejar(sessao: Session, ordem: OrdemProducao, linhas: list) -> None:
    """Calcula cada móvel com o estoque livre de agora, reserva o que usa e soma horas e peças."""
    livres = chapas_montador.chapas(sessao)
    comprar: Counter = Counter()
    horas, pecas, moveis, pedidos = 0.0, 0, [], []
    for linha in linhas:
        base = PedidoCalculo.model_validate(linha.pedido)
        pedido = base.model_copy(update={"estoque": livres, "usar_estoque": True})
        calc = calcular(pedido)
        uso = _uso(calc)
        qtd = linha.quantidade
        livres = _reservar(sessao, ordem, uso, qtd, livres, comprar)
        comprar.update({k: v * qtd for k, v in uso.comprar.items()})
        h = sum(e.horas for e in etapas_producao(base.projeto, calc)) * qtd
        horas += h
        pecas += len(calc.pecas) * qtd
        moveis.append(
            {"item": linha.item, "nome": linha.nome, "ambiente": linha.ambiente,
             "quantidade": qtd, "pecas": len(calc.pecas), "horas": round(h, 1)}
        )  # fmt: skip
        pedidos.append({"quantidade": qtd, "pedido": pedido.model_dump(mode="json", by_alias=True)})
        _marmoraria(sessao, ordem, linha.nome, base, qtd)
    ordem.horas = Decimal(str(round(horas, 1)))
    ordem.pecas = pecas
    ordem.moveis = moveis
    ordem.pedidos = pedidos
    ordem.a_comprar = [{"descricao": k, "quantidade": v} for k, v in sorted(comprar.items())]


def _uso(calc: Calculo) -> _Uso:
    """Conta por origem as chapas que o plano de corte de um móvel usa."""
    uso = _Uso(Counter(), set(), Counter())
    for grupo in calc.plano:
        tex = "" if grupo.tex == "padrao" else f" {grupo.tex}"
        for chapa in grupo.chapas:
            if chapa.origem == "chapa":
                uso.chapas[chapa.sid] += 1
            elif chapa.origem == "retalho":
                uso.retalhos.add(chapa.sid)
            else:
                medida = f"{chapa.largura:g} × {chapa.altura:g} mm"
                uso.comprar[f"{grupo.mat.upper()} {grupo.esp:g} mm{tex} ({medida})"] += 1
    return uso


def _reservar(
    sessao: Session,
    ordem: OrdemProducao,
    uso: _Uso,
    qtd: int,
    livres: list[ItemEstoque],
    comprar: Counter,
) -> list[ItemEstoque]:
    """Reserva chapas e retalhos usados pelo móvel e devolve o estoque livre que sobra."""
    restante = {i.id: i for i in livres}
    for sid, n in uso.chapas.items():
        item = restante[sid]
        pedido = n * qtd
        reservar = min(pedido, item.qtd)
        produto = _produto_travado(sessao, uuid.UUID(hex=sid[1:]))
        produto.reservado += reservar
        ordem.reservas.append(ReservaOrdem(produto_id=produto.id, quantidade=reservar))
        if pedido > reservar:
            comprar[f"{produto.nome} (faltou no estoque)"] += pedido - reservar
        sobra = item.qtd - reservar
        restante[sid] = item.model_copy(update={"qtd": sobra})  # com zero, segue dando a medida
    for sid in uso.retalhos:
        retalho = sessao.get(Retalho, uuid.UUID(hex=sid[1:]), with_for_update=True)
        retalho.situacao = SituacaoRetalho.RESERVADO
        retalho.ordem_id = ordem.id
        ordem.reservas.append(ReservaOrdem(retalho_id=retalho.id, quantidade=Decimal(1)))
        restante[sid] = None
        if qtd > 1:
            comprar[f"Chapa {retalho.material.upper()} {retalho.espessura:g} mm (cópias)"] += 1
    return [i for i in restante.values() if i is not None]


def _marmoraria(sessao: Session, ordem: OrdemProducao, nome: str, base, qtd: int) -> None:
    """Abre um pedido para a marmoraria parceira por tampo de pedra do móvel."""
    for pedra in pedidos_marmoraria(base.projeto):
        pedido = PedidoMarmoraria(
            codigo=_proximo_codigo(sessao, PedidoMarmoraria, "MAR", 3),
            titulo=f"{nome} · {pedra.titulo}"[:200],
            quantidade=qtd,
            pedido=pedra.model_dump(mode="json", by_alias=True),
            criado_por=ordem.criado_por,
        )
        ordem.marmoraria.append(pedido)
        sessao.flush()


def avancar(
    sessao: Session, usuario: Usuario, ordem_id: uuid.UUID, ip: str | None
) -> OrdemProducao:
    """Conclui a etapa atual; ao concluir o corte dá baixa no estoque e guarda os retalhos."""
    ordem = obter(sessao, ordem_id, travar=True)
    if ordem.etapa >= ULTIMA_ETAPA:
        raise OperacaoInvalida("A ordem já está pronta para entrega.")
    if ordem.etapa == ETAPA_CORTE:
        _baixar(sessao, usuario, ordem)
        _guardar_retalhos(sessao, ordem)
    antes = {"etapa": ordem.etapa}
    ordem.etapa += 1
    if ordem.etapa == ULTIMA_ETAPA:
        ordem.concluida_em = agora_utc()
        montagem_service.abrir(sessao, ordem)
    depois = {"etapa": ordem.etapa}
    registrar(sessao, usuario, "ordem_producao", ordem.id, "avancar", antes, depois, ip)
    sessao.commit()
    return ordem


def _baixar(sessao: Session, usuario: Usuario, ordem: OrdemProducao) -> None:
    """Tira do saldo e da reserva as chapas cortadas e marca os retalhos como usados."""
    agora = agora_utc()
    for reserva in ordem.reservas:
        if reserva.baixada_em:
            continue
        if reserva.produto_id:
            produto = _produto_travado(sessao, reserva.produto_id)
            produto.reservado -= reserva.quantidade
            movimentar(
                sessao, usuario, produto.id, TipoMovimento.BAIXA, -reserva.quantidade, ordem.codigo
            )
        else:
            reserva.retalho.situacao = SituacaoRetalho.USADO
        reserva.baixada_em = agora


def _guardar_retalhos(sessao: Session, ordem: OrdemProducao) -> None:
    """Sobras de 300 × 200 mm ou mais viram retalho livre no estoque."""
    for dados in ordem.pedidos:
        calc = calcular(PedidoCalculo.model_validate(dados["pedido"]))
        for grupo, largura, altura in _sobras(calc) * dados["quantidade"]:
            sessao.add(
                Retalho(
                    codigo=_proximo_retalho(sessao),
                    material=grupo.mat,
                    espessura=Decimal(str(grupo.esp)),
                    textura_id=grupo.tex,
                    largura=math.floor(largura),
                    altura=math.floor(altura),
                    origem=ordem.codigo,
                    criado_por=ordem.criado_por,
                )
            )
            sessao.flush()


def _sobras(calc: Calculo) -> list[tuple]:
    """Sobras do plano grandes o bastante para guardar como retalho."""
    return [
        (grupo, largura, altura)
        for grupo in calc.plano
        for chapa in grupo.chapas
        for largura, altura in chapa.sobras
        if max(largura, altura) >= RETALHO_MAIOR and min(largura, altura) >= RETALHO_MENOR
    ]


def obter(
    sessao: Session, ordem_id: uuid.UUID, travar: bool = False, usuario: Usuario | None = None
) -> OrdemProducao:
    """Ordem pelo id (só se o usuário pode vê-la); erro se não existe."""
    consulta = select(OrdemProducao).where(OrdemProducao.id == ordem_id)
    if usuario is not None:
        consulta = consulta.where(visiveis(usuario))
    ordem = sessao.scalar(consulta.with_for_update(of=OrdemProducao) if travar else consulta)
    if ordem is None:
        raise OrdemNaoEncontrada
    return ordem


def visiveis(usuario: Usuario):
    """Filtro das ordens: a fábrica e o gerente veem todas; o vendedor só as das suas vendas."""
    if ve_todos(usuario) or pode(usuario.perfil, Acao.EDITAR_PRODUCAO):
        return true()
    return OrdemProducao.venda.has(Venda.vendedor_id == usuario.id)


def listar(
    sessao: Session, usuario: Usuario, abertas: bool, limite: int, deslocamento: int
) -> tuple[list[OrdemProducao], int]:
    """Ordens abertas (entrega mais próxima primeiro) ou prontas (mais recentes primeiro)."""
    etapa = OrdemProducao.etapa < ULTIMA_ETAPA if abertas else OrdemProducao.etapa == ULTIMA_ETAPA
    filtro = and_(etapa, visiveis(usuario))
    ordem = (
        (OrdemProducao.entrega_prevista, OrdemProducao.codigo)
        if abertas
        else (OrdemProducao.concluida_em.desc(),)
    )
    total = sessao.scalar(select(func.count()).select_from(OrdemProducao).where(filtro))
    itens = sessao.scalars(
        select(OrdemProducao).where(filtro).order_by(*ordem).limit(limite).offset(deslocamento)
    ).unique()
    return list(itens), total or 0


def resumo(sessao: Session, usuario: Usuario) -> dict:
    """Horas na fila, chapas e retalhos reservados, chapas a comprar e peças das ordens abertas."""
    consulta = select(OrdemProducao).where(OrdemProducao.etapa < ULTIMA_ETAPA, visiveis(usuario))
    abertas = list(sessao.scalars(consulta).unique())
    reservas = [r for o in abertas for r in o.reservas if not r.baixada_em]
    return {
        "ordens_abertas": len(abertas),
        "horas_na_fila": round(sum(_horas_restantes(o) for o in abertas), 1),
        "chapas_reservadas": int(sum(r.quantidade for r in reservas if r.produto_id)),
        "retalhos_reservados": sum(1 for r in reservas if r.retalho_id),
        "chapas_a_comprar": sum(
            c["quantidade"] for o in abertas if o.etapa <= ETAPA_CORTE for c in o.a_comprar
        ),
        "pecas": sum(o.pecas for o in abertas),
    }


def _horas_restantes(ordem: OrdemProducao) -> float:
    """Horas que faltam, proporcionais às etapas ainda não concluídas."""
    return float(ordem.horas) * (ULTIMA_ETAPA - ordem.etapa) / ULTIMA_ETAPA


def liberadas(sessao: Session) -> list[Venda]:
    """Vendas com entrada paga que ainda não foram para a marcenaria."""
    enviadas = select(OrdemProducao.venda_id)
    vendas = sessao.scalars(
        select(Venda).where(Venda.id.not_in(enviadas)).order_by(Venda.criado_em)
    ).unique()
    return [v for v in vendas if situacao_venda(v) != "aguardando_entrada"]


def calculos(ordem: OrdemProducao) -> list[tuple[dict, PedidoCalculo, Calculo]]:
    """Cálculo de cada móvel com o estoque guardado no envio (o plano não muda depois)."""
    saida = []
    for movel, dados in zip(ordem.moveis, ordem.pedidos, strict=True):
        pedido = PedidoCalculo.model_validate(dados["pedido"])
        saida.append((movel, pedido, calcular(pedido)))
    return saida


def _produto_travado(sessao: Session, produto_id: uuid.UUID) -> Produto:
    """Produto com a linha travada até o fim da transação."""
    consulta = select(Produto).where(Produto.id == produto_id).with_for_update(of=Produto)
    return sessao.scalar(consulta)


def _proximo_codigo(sessao: Session, modelo, sigla: str, digitos: int) -> str:
    """Próximo código do ano: OP-2026-0001, MAR-2026-001."""
    prefixo = f"{sigla}-{hoje().year}-"
    codigos = sessao.scalars(select(modelo.codigo).where(modelo.codigo.like(f"{prefixo}%")))
    maior = max((int(c.removeprefix(prefixo)) for c in codigos), default=0)
    return f"{prefixo}{maior + 1:0{digitos}d}"


def _proximo_retalho(sessao: Session) -> str:
    """Próximo código de retalho: R-0001."""
    codigos = sessao.scalars(select(Retalho.codigo))
    maior = max((int(c.removeprefix("R-")) for c in codigos), default=0)
    return f"R-{maior + 1:04d}"
