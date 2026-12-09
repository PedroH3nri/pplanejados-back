"""Regras do estoque: saldo só por movimento, notas com custo médio e ajustes."""

import uuid
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.catalogo.models import Produto
from app.modules.compras.models import PedidoCompra
from app.modules.estoque.dtos.estoque_dtos import (
    AjusteEntrada,
    ItemNotaEntrada,
    NotaCriar,
    ResumoEstoque,
)
from app.modules.estoque.models import (
    ItemNota,
    MovimentoEstoque,
    NotaEntrada,
    Retalho,
    SituacaoRetalho,
    TipoMovimento,
)
from app.modules.fornecedores.models import Fornecedor
from app.modules.fornecedores.services.fornecedor_service import vincular_se_preciso
from app.modules.usuarios.models import Usuario
from app.shared.entidade import agora_utc

CENTAVO = Decimal("0.01")
CUSTO = Decimal("0.0001")


class ProdutoInvalido(Exception):
    """Produto inexistente ou inativo."""


class SaldoInvalido(Exception):
    """O movimento deixaria o saldo negativo."""


class NotaInvalida(Exception):
    """Nota que não pode ser lançada ou estornada como pedido."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem para a resposta HTTP."""
        super().__init__(mensagem)
        self.mensagem = mensagem


class NotaDuplicada(Exception):
    """Mesma nota (fornecedor, número e série, ou chave) já lançada."""


class NotaNaoEncontrada(Exception):
    """Nota inexistente."""


def movimentar(
    sessao: Session,
    usuario: Usuario,
    produto_id: uuid.UUID,
    tipo: TipoMovimento,
    quantidade: Decimal,
    referencia: str | None = None,
    nota_id: uuid.UUID | None = None,
) -> MovimentoEstoque:
    """Soma a quantidade (negativa na saída) ao saldo, travando a linha do produto."""
    produto = _produto_travado(sessao, produto_id, aceitar_inativo=quantidade < 0)
    if produto.saldo + quantidade < 0:
        raise SaldoInvalido
    produto.saldo = produto.saldo + quantidade
    movimento = MovimentoEstoque(
        produto_id=produto.id,
        tipo=tipo,
        quantidade=quantidade,
        saldo_depois=produto.saldo,
        referencia=referencia,
        nota_id=nota_id,
        criado_por=usuario.id,
    )
    sessao.add(movimento)
    return movimento


def ajustar(
    sessao: Session, usuario: Usuario, dados: AjusteEntrada, ip: str | None
) -> MovimentoEstoque:
    """Ajuste de inventário (contagem, perda, avaria), sempre com motivo."""
    movimento = movimentar(
        sessao, usuario, dados.produto_id, TipoMovimento.AJUSTE, dados.quantidade, dados.motivo
    )
    sessao.flush()
    depois = {"quantidade": dados.quantidade, "saldo": movimento.saldo_depois}
    registrar(sessao, usuario, "produto", dados.produto_id, "ajustar_estoque", None, depois, ip)
    sessao.commit()
    sessao.refresh(movimento)
    return movimento


def listar_movimentos(
    sessao: Session,
    produto_id: uuid.UUID | None,
    tipo: TipoMovimento | None,
    busca: str | None,
    limite: int,
    deslocamento: int,
) -> tuple[list[MovimentoEstoque], int]:
    """Movimentos do mais novo para o mais antigo, por produto, tipo, nome ou código."""
    consulta = select(MovimentoEstoque).order_by(MovimentoEstoque.criado_em.desc())
    if produto_id:
        consulta = consulta.where(MovimentoEstoque.produto_id == produto_id)
    if tipo:
        consulta = consulta.where(MovimentoEstoque.tipo == tipo)
    if busca:
        termo = f"%{busca.strip()}%"
        nomes = select(Produto.id).where(
            or_(Produto.nome.ilike(termo), Produto.codigo.ilike(termo))
        )
        consulta = consulta.where(MovimentoEstoque.produto_id.in_(nomes))
    return _pagina(sessao, consulta, limite, deslocamento)


def listar_retalhos(
    sessao: Session, situacao: SituacaoRetalho | None, limite: int, deslocamento: int
) -> tuple[list[Retalho], int]:
    """Retalhos do estoque por situação, em ordem de código."""
    consulta = select(Retalho).where(Retalho.ativo.is_(True)).order_by(Retalho.codigo)
    if situacao:
        consulta = consulta.where(Retalho.situacao == situacao)
    return _pagina(sessao, consulta, limite, deslocamento)


def listar_notas(
    sessao: Session,
    fornecedor_id: uuid.UUID | None,
    produto_id: uuid.UUID | None,
    busca: str | None,
    limite: int,
    deslocamento: int,
) -> tuple[list[NotaEntrada], int]:
    """Notas da mais recente para a mais antiga, por fornecedor, produto ou número."""
    consulta = select(NotaEntrada).order_by(
        NotaEntrada.emissao.desc(), NotaEntrada.criado_em.desc()
    )
    if fornecedor_id:
        consulta = consulta.where(NotaEntrada.fornecedor_id == fornecedor_id)
    if produto_id:
        com_produto = select(ItemNota.nota_id).where(ItemNota.produto_id == produto_id)
        consulta = consulta.where(NotaEntrada.id.in_(com_produto))
    if busca:
        termo = busca.strip()
        nomes = select(Fornecedor.id).where(Fornecedor.nome_fantasia.ilike(f"%{termo}%"))
        condicoes = [NotaEntrada.fornecedor_id.in_(nomes)]
        if termo.isdigit():
            condicoes.append(NotaEntrada.numero == int(termo))
        consulta = consulta.where(or_(*condicoes))
    return _pagina(sessao, consulta, limite, deslocamento)


def resumo(sessao: Session) -> ResumoEstoque:
    """Produtos com saldo, abaixo do mínimo, com reserva e o valor em estoque pelo custo médio."""
    produtos = list(sessao.scalars(select(Produto).where(Produto.ativo.is_(True))))
    valor = sum((p.saldo * p.custo_medio for p in produtos), Decimal("0"))
    return ResumoEstoque(
        produtos_com_saldo=sum(p.saldo > 0 for p in produtos),
        abaixo_do_minimo=sum(p.abaixo_minimo for p in produtos),
        com_reserva=sum(p.reservado > 0 for p in produtos),
        valor_em_estoque=valor.quantize(CENTAVO),
    )


def _pagina(sessao: Session, consulta, limite: int, deslocamento: int) -> tuple[list, int]:
    """Uma página da consulta e o total de linhas."""
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    itens = sessao.scalars(consulta.limit(limite).offset(deslocamento)).unique()
    return list(itens), total


def obter_nota(sessao: Session, nota_id: uuid.UUID) -> NotaEntrada:
    """Busca uma nota pelo id."""
    nota = sessao.get(NotaEntrada, nota_id)
    if nota is None:
        raise NotaNaoEncontrada
    return nota


def lancar_nota(sessao: Session, autor: Usuario, dados: NotaCriar, ip: str | None) -> NotaEntrada:
    """Lança a nota: rateia o frete, recalcula o custo médio e dá entrada no saldo."""
    _conferir_fornecedor(sessao, dados.fornecedor_id)
    _conferir_duplicada(sessao, dados)
    _conferir_pedido(sessao, dados)
    total_produtos = sum((_valor(i) for i in dados.itens), Decimal("0")).quantize(CENTAVO)
    nota = NotaEntrada(
        id=uuid.uuid4(),
        **dados.model_dump(exclude={"itens"}),
        total_produtos=total_produtos,
        total=total_produtos + dados.frete,
        criado_por=autor.id,
    )
    sessao.add(nota)
    fretes = ratear_frete(dados.frete, dados.itens)
    for ordem, (item, frete) in enumerate(zip(dados.itens, fretes, strict=True), 1):
        nota.itens.append(_entrar_item(sessao, autor, nota, item, frete, ordem))
    _gravar_nota(sessao, autor, nota, "lancar_nota", {"numero": nota.numero}, ip)
    return nota


def estornar_nota(
    sessao: Session, autor: Usuario, nota_id: uuid.UUID, motivo: str, ip: str | None
) -> NotaEntrada:
    """Desfaz a entrada da nota: tira o saldo e devolve o custo médio de antes."""
    nota = obter_nota(sessao, nota_id)
    if nota.estornada_em:
        raise NotaInvalida("Esta nota já foi estornada.")
    for item in nota.itens:
        produto = _produto_travado(sessao, item.produto_id, aceitar_inativo=True)
        if produto.saldo - produto.reservado < item.quantidade:
            raise NotaInvalida(f"Parte de {produto.nome} já saiu ou está reservada; ajuste antes.")
        produto.custo_medio = custo_sem_entrada(produto.saldo, produto.custo_medio, item)
        movimentar(
            sessao,
            autor,
            item.produto_id,
            TipoMovimento.ESTORNO,
            -item.quantidade,
            f"Estorno NF {nota.numero}: {motivo}",
            nota.id,
        )
    nota.estornada_em = agora_utc()
    nota.motivo_estorno = motivo
    _gravar_nota(sessao, autor, nota, "estornar_nota", {"motivo": motivo}, ip)
    return nota


def ratear_frete(frete: Decimal, itens: list[ItemNotaEntrada]) -> list[Decimal]:
    """Divide o frete pelo valor de cada item (ou pela quantidade, se a nota for zerada)."""
    pesos = [_valor(i) for i in itens]
    if sum(pesos) == 0:
        pesos = [i.quantidade for i in itens]
    total = sum(pesos)
    partes = [(frete * p / total).quantize(CENTAVO, ROUND_HALF_UP) for p in pesos]
    partes[-1] += frete - sum(partes)
    return partes


def custo_com_entrada(
    saldo: Decimal, custo: Decimal, quantidade: Decimal, novo: Decimal
) -> Decimal:
    """Custo médio ponderado depois de uma entrada; sem saldo, vale o custo da nota."""
    if saldo <= 0:
        return novo.quantize(CUSTO, ROUND_HALF_UP)
    media = (saldo * custo + quantidade * novo) / (saldo + quantidade)
    return media.quantize(CUSTO, ROUND_HALF_UP)


def custo_sem_entrada(saldo: Decimal, custo: Decimal, item: ItemNota) -> Decimal:
    """Custo médio como se a entrada não tivesse acontecido."""
    restante = saldo - item.quantidade
    if restante <= 0:
        return custo
    media = (saldo * custo - item.quantidade * item.custo_efetivo) / restante
    return max(media, Decimal("0")).quantize(CUSTO, ROUND_HALF_UP)


def _entrar_item(
    sessao: Session,
    autor: Usuario,
    nota: NotaEntrada,
    item: ItemNotaEntrada,
    frete: Decimal,
    ordem: int,
) -> ItemNota:
    """Atualiza o custo médio do produto e registra a entrada do item."""
    produto = _produto_travado(sessao, item.produto_id)
    efetivo = (item.custo_unitario + frete / item.quantidade).quantize(CUSTO, ROUND_HALF_UP)
    produto.custo_medio = custo_com_entrada(
        produto.saldo, produto.custo_medio, item.quantidade, efetivo
    )
    vincular_se_preciso(sessao, nota.fornecedor_id, produto.id)
    referencia = f"NF {nota.numero}"
    movimentar(
        sessao, autor, produto.id, TipoMovimento.ENTRADA, item.quantidade, referencia, nota.id
    )
    return ItemNota(
        ordem=ordem,
        produto_id=produto.id,
        quantidade=item.quantidade,
        custo_unitario=item.custo_unitario,
        frete_rateado=frete,
        custo_efetivo=efetivo,
    )


def _produto_travado(
    sessao: Session, produto_id: uuid.UUID, aceitar_inativo: bool = False
) -> Produto:
    """Produto com a linha travada até o fim da transação."""
    produto = sessao.scalar(
        select(Produto).where(Produto.id == produto_id).with_for_update(of=Produto)
    )
    if produto is None or not (produto.ativo or aceitar_inativo):
        raise ProdutoInvalido
    return produto


def _valor(item: ItemNotaEntrada) -> Decimal:
    """Valor do item na nota."""
    return item.quantidade * item.custo_unitario


def _conferir_fornecedor(sessao: Session, fornecedor_id: uuid.UUID) -> None:
    """A nota precisa ser de um fornecedor ativo."""
    fornecedor = sessao.get(Fornecedor, fornecedor_id)
    if fornecedor is None or not fornecedor.ativo:
        raise NotaInvalida("Fornecedor não encontrado ou inativo.")


def _conferir_duplicada(sessao: Session, dados: NotaCriar) -> None:
    """Bloqueia a mesma nota lançada duas vezes."""
    mesma = (
        (NotaEntrada.fornecedor_id == dados.fornecedor_id)
        & (NotaEntrada.numero == dados.numero)
        & (NotaEntrada.serie == dados.serie)
    )
    if dados.chave:
        mesma = mesma | (NotaEntrada.chave == dados.chave)
    if sessao.scalar(select(NotaEntrada.id).where(mesma)):
        raise NotaDuplicada


def _conferir_pedido(sessao: Session, dados: NotaCriar) -> None:
    """O pedido de compra ligado precisa ser do mesmo fornecedor e estar em aberto."""
    if dados.pedido_compra_id is None:
        return
    pedido = sessao.get(PedidoCompra, dados.pedido_compra_id)
    if pedido is None or pedido.fornecedor_id != dados.fornecedor_id:
        raise NotaInvalida("O pedido de compra não é deste fornecedor.")
    if pedido.encerrado_em:
        raise NotaInvalida("Este pedido de compra já foi encerrado.")


def _gravar_nota(
    sessao: Session, autor: Usuario, nota: NotaEntrada, acao: str, dados: dict, ip: str | None
) -> None:
    """Grava a nota e a auditoria; nota repetida ao mesmo tempo vira erro claro."""
    try:
        sessao.flush()
        registrar(sessao, autor, "nota_entrada", nota.id, acao, None, dados, ip)
        sessao.commit()
    except IntegrityError:
        sessao.rollback()
        raise NotaDuplicada from None
    sessao.refresh(nota)
