"""Regras de compras: pedidos ao fornecedor, situação pelas notas e sugestões de compra."""

import math
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.catalogo.models import Produto, Unidade
from app.modules.compras.dtos.compras_dtos import (
    ComprasDoFornecedor,
    NovaEntrega,
    PedidoCompraCriar,
    ResumoCompras,
    Situacao,
)
from app.modules.compras.models import ItemPedidoCompra, PedidoCompra
from app.modules.estoque.models import ItemNota, NotaEntrada
from app.modules.fornecedores.models import Fornecedor, ProdutoFornecedor
from app.modules.usuarios.models import Usuario
from app.shared.datas import hoje
from app.shared.entidade import agora_utc

CENTAVO = Decimal("0.01")
ABERTAS = (Situacao.AGUARDANDO, Situacao.ATRASADO, Situacao.PARCIAL)


class PedidoNaoEncontrado(Exception):
    """Pedido de compra inexistente."""


class OperacaoInvalida(Exception):
    """Ação que o pedido não aceita na situação atual."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem para a resposta HTTP."""
        super().__init__(mensagem)
        self.mensagem = mensagem


@dataclass
class Recebimento:
    """O que já chegou do pedido pelas notas não estornadas."""

    por_produto: dict[uuid.UUID, Decimal]
    ultima_nota_em: datetime | None


@dataclass
class PedidoComSituacao:
    """Pedido com o recebido por item e a situação calculada."""

    pedido: PedidoCompra
    recebidos: list[Decimal]
    ultima_nota_em: datetime | None
    situacao: Situacao


def recebimento(sessao: Session, pedido: PedidoCompra) -> Recebimento:
    """Soma, por produto, o que as notas ligadas ao pedido trouxeram."""
    linhas = sessao.execute(
        select(ItemNota.produto_id, ItemNota.quantidade, NotaEntrada.criado_em)
        .join(NotaEntrada, NotaEntrada.id == ItemNota.nota_id)
        .where(NotaEntrada.pedido_compra_id == pedido.id, NotaEntrada.estornada_em.is_(None))
    ).all()
    por_produto: dict[uuid.UUID, Decimal] = defaultdict(Decimal)
    for produto_id, quantidade, _ in linhas:
        por_produto[produto_id] += quantidade
    ultima = max((quando for _, _, quando in linhas), default=None)
    return Recebimento(dict(por_produto), ultima)


def recebido_por_item(pedido: PedidoCompra, chegou: Recebimento) -> list[Decimal]:
    """Distribui o que chegou de cada produto pelos itens do pedido, na ordem."""
    sobra = dict(chegou.por_produto)
    recebidos = []
    for item in pedido.itens:
        parte = min(item.quantidade, sobra.get(item.produto_id, Decimal("0")))
        sobra[item.produto_id] = sobra.get(item.produto_id, Decimal("0")) - parte
        recebidos.append(parte)
    return recebidos


def situacao(pedido: PedidoCompra, recebidos: list[Decimal], dia: date) -> Situacao:
    """Cancelado, recebido, atrasado, parcial ou aguardando."""
    algum = any(r > 0 for r in recebidos)
    completo = all(r >= i.quantidade for r, i in zip(recebidos, pedido.itens, strict=True))
    if pedido.encerrado_em:
        return Situacao.RECEBIDO if algum else Situacao.CANCELADO
    if completo:
        return Situacao.RECEBIDO
    if pedido.entrega_prevista < dia:
        return Situacao.ATRASADO
    return Situacao.PARCIAL if algum else Situacao.AGUARDANDO


def com_situacao(sessao: Session, pedido: PedidoCompra) -> PedidoComSituacao:
    """Pedido com o que já chegou e a situação de hoje."""
    chegou = recebimento(sessao, pedido)
    recebidos = recebido_por_item(pedido, chegou)
    return PedidoComSituacao(
        pedido, recebidos, chegou.ultima_nota_em, situacao(pedido, recebidos, hoje())
    )


def listar(
    sessao: Session,
    fornecedor_id: uuid.UUID | None,
    filtro: Situacao | None,
    busca: str | None,
) -> list[PedidoComSituacao]:
    """Pedidos do mais recente para o mais antigo, com a situação de cada um."""
    consulta = select(PedidoCompra).order_by(PedidoCompra.pedido_em.desc(), PedidoCompra.codigo)
    if fornecedor_id:
        consulta = consulta.where(PedidoCompra.fornecedor_id == fornecedor_id)
    pedidos = [com_situacao(sessao, p) for p in sessao.scalars(consulta).unique()]
    if filtro:
        pedidos = [p for p in pedidos if p.situacao == filtro]
    if busca and busca.strip():
        termo = busca.strip().lower()
        pedidos = [p for p in pedidos if termo in _texto_de_busca(p.pedido)]
    return pedidos


def obter(sessao: Session, pedido_id: uuid.UUID) -> PedidoCompra:
    """Busca um pedido de compra pelo id."""
    pedido = sessao.get(PedidoCompra, pedido_id)
    if pedido is None:
        raise PedidoNaoEncontrado
    return pedido


def criar(
    sessao: Session, autor: Usuario, dados: PedidoCompraCriar, ip: str | None
) -> PedidoCompra:
    """Registra o pedido feito ao fornecedor com o próximo código do ano."""
    fornecedor = sessao.get(Fornecedor, dados.fornecedor_id)
    if fornecedor is None or not fornecedor.ativo:
        raise OperacaoInvalida("Fornecedor não encontrado ou inativo.")
    if len({i.produto_id for i in dados.itens}) != len(dados.itens):
        raise OperacaoInvalida("O mesmo produto aparece duas vezes no pedido.")
    for item in dados.itens:
        produto = sessao.get(Produto, item.produto_id)
        if produto is None or not produto.ativo:
            raise OperacaoInvalida("Produto não encontrado ou inativo.")
    pedido = PedidoCompra(
        **dados.model_dump(exclude={"itens"}),
        codigo=proximo_codigo(sessao),
        criado_por=autor.id,
    )
    pedido.itens = [
        ItemPedidoCompra(ordem=n, **i.model_dump()) for n, i in enumerate(dados.itens, 1)
    ]
    sessao.add(pedido)
    _gravar(sessao, autor, pedido, "criar", {"itens": len(dados.itens)}, ip)
    return pedido


def proximo_codigo(sessao: Session) -> str:
    """PC-AAAA-NNN com o próximo número do ano."""
    prefixo = f"PC-{hoje().year}-"
    codigos = sessao.scalars(
        select(PedidoCompra.codigo).where(PedidoCompra.codigo.like(f"{prefixo}%"))
    )
    maior = max((int(c.removeprefix(prefixo)) for c in codigos), default=0)
    return f"{prefixo}{maior + 1:03d}"


def mudar_entrega(
    sessao: Session, autor: Usuario, pedido_id: uuid.UUID, dados: NovaEntrega, ip: str | None
) -> PedidoCompra:
    """Muda a entrega prevista, sempre com motivo."""
    pedido = _aberto(sessao, pedido_id)
    if dados.entrega_prevista < pedido.pedido_em:
        raise OperacaoInvalida("A entrega prevista não pode ser antes do pedido.")
    antes = {"entrega_prevista": pedido.entrega_prevista}
    pedido.entrega_prevista = dados.entrega_prevista
    depois = {"entrega_prevista": dados.entrega_prevista, "motivo": dados.motivo}
    registrar(sessao, autor, "pedido_compra", pedido.id, "mudar_entrega", antes, depois, ip)
    sessao.commit()
    return pedido


def encerrar(
    sessao: Session, autor: Usuario, pedido_id: uuid.UUID, motivo: str, ip: str | None
) -> PedidoCompra:
    """Cancela o pedido, ou o que falta dele se uma parte já chegou."""
    pedido = _aberto(sessao, pedido_id)
    pedido.encerrado_em = agora_utc()
    pedido.motivo_encerramento = motivo
    _gravar(sessao, autor, pedido, "encerrar", {"motivo": motivo}, ip)
    return pedido


def a_caminho(sessao: Session) -> dict[uuid.UUID, tuple[Decimal, list[str]]]:
    """O que falta chegar dos pedidos em aberto, por produto, com os códigos dos pedidos."""
    abertos = sessao.scalars(select(PedidoCompra).where(PedidoCompra.encerrado_em.is_(None)))
    total: dict[uuid.UUID, tuple[Decimal, list[str]]] = {}
    for pedido in abertos.unique():
        recebidos = recebido_por_item(pedido, recebimento(sessao, pedido))
        for item, recebido in zip(pedido.itens, recebidos, strict=True):
            falta = item.quantidade - recebido
            if falta > 0:
                quantidade, codigos = total.get(item.produto_id, (Decimal("0"), []))
                total[item.produto_id] = (quantidade + falta, [*codigos, pedido.codigo])
    return total


def sugestoes(sessao: Session) -> list[dict]:
    """Produtos com livre abaixo do mínimo, agrupados pelo fornecedor de costume.

    Sugerido = 2 × mínimo − livre − o que já está a caminho, arredondado para cima.
    """
    vindo = a_caminho(sessao)
    produtos = sessao.scalars(
        select(Produto).where(Produto.ativo.is_(True), Produto.estoque_minimo > 0)
    )
    grupos: dict[uuid.UUID | None, list[dict]] = defaultdict(list)
    for produto in produtos:
        if not produto.abaixo_minimo:
            continue
        caminho, pedidos = vindo.get(produto.id, (Decimal("0"), []))
        sugerido = arredondar(produto, 2 * produto.estoque_minimo - produto.livre - caminho)
        fornecedor = fornecedor_de_costume(sessao, produto.id)
        grupos[fornecedor.id if fornecedor else None].append(
            _item_sugestao(produto, caminho, pedidos, sugerido) | {"_fornecedor": fornecedor}
        )
    return [_grupo(itens) for itens in grupos.values()]


def arredondar(produto: Produto, falta: Decimal) -> Decimal:
    """Nada se a falta for zero ou menos; senão sobe para o inteiro (metro com 1 casa)."""
    if falta <= 0:
        return Decimal("0")
    if produto.unidade in (Unidade.METRO, Unidade.M2):
        return Decimal(math.ceil(falta * 10)) / 10
    return Decimal(math.ceil(falta))


def fornecedor_de_costume(sessao: Session, produto_id: uuid.UUID) -> Fornecedor | None:
    """Fornecedor ativo da última nota do produto, ou o primeiro vinculado a ele."""
    ultimo = sessao.scalar(
        select(NotaEntrada.fornecedor_id)
        .join(ItemNota, ItemNota.nota_id == NotaEntrada.id)
        .join(Fornecedor, Fornecedor.id == NotaEntrada.fornecedor_id)
        .where(
            ItemNota.produto_id == produto_id,
            NotaEntrada.estornada_em.is_(None),
            Fornecedor.ativo.is_(True),
        )
        .order_by(NotaEntrada.emissao.desc(), NotaEntrada.criado_em.desc())
        .limit(1)
    )
    if ultimo is None:
        ultimo = sessao.scalar(
            select(ProdutoFornecedor.fornecedor_id)
            .join(Fornecedor, Fornecedor.id == ProdutoFornecedor.fornecedor_id)
            .where(ProdutoFornecedor.produto_id == produto_id, Fornecedor.ativo.is_(True))
            .order_by(Fornecedor.nome_fantasia)
            .limit(1)
        )
    return sessao.get(Fornecedor, ultimo) if ultimo else None


def resumo(sessao: Session) -> ResumoCompras:
    """A caminho, próxima entrega, atrasados e recebidos no mês."""
    pedidos = listar(sessao, None, None, None)
    abertos = [p for p in pedidos if p.situacao in ABERTAS]
    proximo = min(abertos, key=lambda p: p.pedido.entrega_prevista, default=None)
    dia = hoje()
    no_mes = [
        p
        for p in pedidos
        if p.situacao == Situacao.RECEBIDO
        and p.ultima_nota_em
        and (p.ultima_nota_em.year, p.ultima_nota_em.month) == (dia.year, dia.month)
    ]
    nomes = sorted({p.pedido.fornecedor.nome_fantasia for p in abertos})
    return ResumoCompras(
        a_caminho=len(abertos),
        fornecedores_a_caminho=nomes,
        proxima_entrega=proximo.pedido.entrega_prevista if proximo else None,
        proxima_entrega_pedido=proximo.pedido.codigo if proximo else None,
        atrasados=sum(p.situacao == Situacao.ATRASADO for p in pedidos),
        recebidos_no_mes=len(no_mes),
    )


def compras_por_fornecedor(sessao: Session) -> list[ComprasDoFornecedor]:
    """Por fornecedor: comprado no ano, última nota e pedidos em aberto."""
    ano = hoje().year
    notas = sessao.execute(
        select(
            NotaEntrada.fornecedor_id, NotaEntrada.total, NotaEntrada.emissao, NotaEntrada.numero
        )
        .where(NotaEntrada.estornada_em.is_(None))
        .order_by(NotaEntrada.emissao, NotaEntrada.criado_em)
    ).all()
    dados: dict[uuid.UUID, dict] = {}
    for fornecedor_id, total, emissao, numero in notas:
        atual = dados.setdefault(fornecedor_id, {"ano": Decimal("0")})
        if emissao.year == ano:
            atual["ano"] += total
        atual.update(data=emissao, numero=numero)
    abertos = sessao.execute(
        select(PedidoCompra.fornecedor_id, func.count())
        .where(PedidoCompra.encerrado_em.is_(None))
        .group_by(PedidoCompra.fornecedor_id)
    ).all()
    contagem = {fid: n for fid, n in abertos}
    ids = set(dados) | set(contagem)
    return [
        ComprasDoFornecedor(
            fornecedor_id=fid,
            comprado_no_ano=dados.get(fid, {}).get("ano", Decimal("0")),
            ultima_compra=dados.get(fid, {}).get("data"),
            ultima_nota=dados.get(fid, {}).get("numero"),
            pedidos_abertos=contagem.get(fid, 0),
        )
        for fid in ids
    ]


def _item_sugestao(
    produto: Produto, caminho: Decimal, pedidos: list[str], sugerido: Decimal
) -> dict:
    """Linha da sugestão com o custo estimado pelo custo médio."""
    return {
        "produto": produto,
        "categoria": produto.categoria.nome,
        "tem_foto": bool(produto.foto),
        "saldo": produto.saldo,
        "reservado": produto.reservado,
        "livre": produto.livre,
        "estoque_minimo": produto.estoque_minimo,
        "a_caminho": caminho,
        "pedidos_a_caminho": pedidos,
        "sugerido": sugerido,
        "custo_medio": produto.custo_medio,
        "estimado": (sugerido * produto.custo_medio).quantize(CENTAVO),
    }


def _grupo(itens: list[dict]) -> dict:
    """Grupo de um fornecedor com o total estimado e quanto falta para o pedido mínimo."""
    fornecedor = itens[0]["_fornecedor"]
    total = sum((i["estimado"] for i in itens), Decimal("0"))
    minimo = fornecedor.pedido_minimo if fornecedor else None
    return {
        "fornecedor": fornecedor,
        "prazo_entrega_dias": fornecedor.prazo_entrega_dias if fornecedor else None,
        "pagamento": fornecedor.pagamento if fornecedor else None,
        "pedido_minimo": minimo,
        "total_estimado": total,
        "falta_para_minimo": max((minimo or Decimal("0")) - total, Decimal("0")).quantize(CENTAVO),
        "itens": sorted(itens, key=lambda i: (i["categoria"], i["produto"].nome)),
    }


def _texto_de_busca(pedido: PedidoCompra) -> str:
    """Código, fornecedor e produtos do pedido, para a busca da tela."""
    produtos = " ".join(f"{i.produto.codigo} {i.produto.nome}" for i in pedido.itens)
    return f"{pedido.codigo} {pedido.fornecedor.nome_fantasia} {produtos}".lower()


def _aberto(sessao: Session, pedido_id: uuid.UUID) -> PedidoCompra:
    """Pedido que ainda aceita mudanças."""
    pedido = obter(sessao, pedido_id)
    if pedido.encerrado_em:
        raise OperacaoInvalida("Este pedido já foi encerrado.")
    if com_situacao(sessao, pedido).situacao == Situacao.RECEBIDO:
        raise OperacaoInvalida("Este pedido já foi recebido.")
    return pedido


def _gravar(
    sessao: Session, autor: Usuario, pedido: PedidoCompra, acao: str, dados: dict, ip: str | None
) -> None:
    """Grava o pedido e a auditoria; código repetido (corrida rara) vira erro claro."""
    try:
        sessao.flush()
        registrar(sessao, autor, "pedido_compra", pedido.id, acao, None, dados, ip)
        sessao.commit()
    except IntegrityError:
        sessao.rollback()
        raise OperacaoInvalida("Outro pedido foi salvo ao mesmo tempo. Tente de novo.") from None
