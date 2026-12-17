"""Salvar no orçamento: retrato congelado com versões e "Recalcular com preços atuais".

O retrato guarda o pedido e o cálculo do dia em que foi salvo. Nada aqui altera um retrato já
gravado: editar o móvel cria a versão seguinte e recalcular só mostra a diferença.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.calculo import Calculo, PedidoCalculo
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.dtos.orcamento import (
    Diferenca,
    GrupoMateriais,
    ItemMaterial,
    LinhaDiferenca,
    PedidoRetrato,
    Retrato,
)
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.models.orcamento import MontadorRetrato
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO, com_molduras
from app.modules.montador.services.custo import GRUPOS
from app.modules.montador.services.geometria import pecas_no_ambiente
from app.modules.montador.services.producao import fmt
from app.shared.permissoes import pode


class SemPermissaoError(PermissionError):
    """O papel do usuário não pode salvar no orçamento."""


class RetratoNaoEncontradoError(LookupError):
    """Não existe retrato com esse id."""


FORA_DA_MEDIDA = frozenset({"puxador", "cooktop", "queimador", "cuba", "rodabanca", "recorte"})


def medidas_totais(projeto: Projeto) -> str:
    """Largura × altura × profundidade do móvel pelas peças, sem puxadores nem acessórios, em mm."""
    els = [e for e in projeto.elementos if e.tipo != "aparelho"]
    if not els:
        return "sem elementos"
    pecas = [p for e in els for p in pecas_no_ambiente(e) if p.g not in FORA_DA_MEDIDA]
    if not pecas:
        return "a conferir"
    lx = max(p.x1 for p in pecas) - min(p.x0 for p in pecas)
    ly = max(p.y1 for p in pecas) - min(p.y0 for p in pecas)
    lz = max(p.z1 for p in pecas) - min(p.z0 for p in pecas)
    return f"{fmt(lx)} × {fmt(ly)} × {fmt(lz)} mm"


def materiais(calc: Calculo, quantidade: int) -> list[GrupoMateriais]:
    """Lista de materiais por grupo do custo, multiplicada pela quantidade do item."""
    saida = []
    for g in GRUPOS:
        itens = [
            ItemMaterial(nome=linha.nome, qtd=linha.qtd * quantidade, un=linha.un)
            for linha in calc.linhas
            if linha.grupo == g
        ]
        if itens:
            saida.append(GrupoMateriais(nome=g, itens=itens))
    return saida


def salvar_no_orcamento(
    sessao: Session,
    papel: str,
    autor: str,
    pedido: PedidoRetrato,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
    comodo_id: uuid.UUID | None = None,
    pedras: dict[str, tuple[str, float, float]] | None = None,
    molduras: dict[str, ModeloMoldura] | None = None,
) -> Retrato:
    """Congela o móvel no orçamento como item novo ou como a versão seguinte do item."""
    if not pode(papel, "salvar_orcamento"):
        raise SemPermissaoError("só vendas e gerente salvam no orçamento")
    pedido = pedido.model_copy(update={"projeto": com_molduras(pedido.projeto, molduras)})
    calc = calcular(pedido, puxadores, texturas, pedras, molduras)
    item = pedido.item or _proximo(sessao, MontadorRetrato.item, pedido.orcamento)
    versao = _proximo(sessao, MontadorRetrato.versao, pedido.orcamento, item)
    linha = MontadorRetrato(
        orcamento=pedido.orcamento,
        item=item,
        versao=versao,
        nome=pedido.nome,
        ambiente=pedido.ambiente,
        comodo_id=comodo_id,
        quantidade=pedido.quantidade,
        medidas=medidas_totais(pedido.projeto),
        pedido=_pedido_calculo(pedido).model_dump(mode="json", by_alias=True),
        calculo=calc.model_dump(mode="json", by_alias=True),
        preco_unitario=round(calc.preco.preco, 2),
        custo_unitario=round(calc.preco.custo, 2),
        margem_final=round(calc.preco.margem_final, 2),
        foto=pedido.foto,
        autor=autor,
    )
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return retrato(linha)


def versoes(sessao: Session, orcamento: str, item: int) -> list[Retrato]:
    """Todas as versões de um item do orçamento, da primeira à última."""
    linhas = sessao.scalars(
        select(MontadorRetrato)
        .where(MontadorRetrato.orcamento == orcamento, MontadorRetrato.item == item)
        .order_by(MontadorRetrato.versao)
    )
    return [retrato(r) for r in linhas]


def recalcular(
    sessao: Session,
    papel: str,
    retrato_id: int,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
    pedras: dict[str, tuple[str, float, float]] | None = None,
    precos: dict | None = None,
    molduras: dict[str, ModeloMoldura] | None = None,
) -> Diferenca:
    """Recalcula com os preços de hoje (catálogo e valores) e devolve a diferença; nada muda."""
    if not pode(papel, "salvar_orcamento"):
        raise SemPermissaoError("só vendas e gerente recalculam o orçamento")
    linha = sessao.get(MontadorRetrato, retrato_id)
    if linha is None:
        raise RetratoNaoEncontradoError(retrato_id)
    antes = Calculo.model_validate(linha.calculo)
    pedido = PedidoCalculo.model_validate(linha.pedido)
    if precos:
        parametros = pedido.parametros.model_copy(update=precos)
        pedido = pedido.model_copy(update={"parametros": parametros})
    agora = calcular(pedido, puxadores, texturas, pedras, molduras)
    qtd = linha.quantidade
    congelado = float(linha.preco_unitario) * qtd
    atual = round(agora.preco.preco, 2) * qtd
    return Diferenca(
        retrato=linha.id,
        versao=linha.versao,
        preco_congelado=congelado,
        preco_atual=atual,
        diferenca=round(atual - congelado, 2),
        linhas=_linhas_mudadas(antes, agora),
    )


def retrato(linha: MontadorRetrato) -> Retrato:
    """Retrato do banco como DTO, com totais pela quantidade."""
    calc = Calculo.model_validate(linha.calculo)
    preco, custo, qtd = float(linha.preco_unitario), float(linha.custo_unitario), linha.quantidade
    return Retrato(
        id=linha.id,
        orcamento=linha.orcamento,
        item=linha.item,
        versao=linha.versao,
        nome=linha.nome,
        ambiente=linha.ambiente,
        quantidade=qtd,
        medidas=linha.medidas,
        preco_unitario=preco,
        preco_total=round(preco * qtd, 2),
        custo_total=round(custo * qtd, 2),
        margem_final=float(linha.margem_final),
        abaixo_minima=calc.preco.abaixo_minima,
        materiais=materiais(calc, qtd),
        foto=linha.foto,
        autor=linha.autor,
        criado_em=linha.criado_em,
    )


def _pedido_calculo(pedido: PedidoRetrato) -> PedidoCalculo:
    """Só a parte do pedido que refaz o cálculo (projeto, estoque e parâmetros)."""
    return PedidoCalculo(
        projeto=pedido.projeto,
        estoque=pedido.estoque,
        usarEstoque=pedido.usar_estoque,
        parametros=pedido.parametros,
    )


def _proximo(sessao: Session, coluna, orcamento: str, item: int | None = None) -> int:
    """Próximo número (item do orçamento ou versão do item)."""
    consulta = select(func.max(coluna)).where(MontadorRetrato.orcamento == orcamento)
    if item is not None:
        consulta = consulta.where(MontadorRetrato.item == item)
    return (sessao.scalar(consulta) or 0) + 1


def _linhas_mudadas(antes: Calculo, agora: Calculo) -> list[LinhaDiferenca]:
    """Linhas do custo cujo total mudou, entrou ou saiu."""
    chave = lambda linha: (linha.grupo, linha.nome)  # noqa: E731
    a = {chave(linha): linha.total for linha in antes.linhas}
    b = {chave(linha): linha.total for linha in agora.linhas}
    return [
        LinhaDiferenca(grupo=g, nome=n, antes=a.get((g, n), 0), agora=b.get((g, n), 0))
        for g, n in dict.fromkeys([*a, *b])
        if round(a.get((g, n), 0), 2) != round(b.get((g, n), 0), 2)
    ]
