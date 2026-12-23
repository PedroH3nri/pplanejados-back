"""Lista dos relatórios, quem pode abrir cada um e a montagem do relatório pedido."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.modules.relatorios.dtos import RelatorioDisponivel, RelatorioSaida
from app.modules.relatorios.services import comercial, operacao
from app.modules.relatorios.services.base import Filtro
from app.modules.usuarios.models import Usuario
from app.shared.datas import hoje
from app.shared.permissoes import Acao, pode

COMERCIAL = (Acao.NEGOCIAR, Acao.VER_TODAS_CARTEIRAS)


class RelatorioNaoEncontrado(Exception):
    """Relatório inexistente ou fora das ações do usuário."""


@dataclass(frozen=True)
class Definicao:
    """Relatório: nome, grupo do menu, ações exigidas e a função (sessão, usuário, filtro)."""

    titulo: str
    grupo: str
    acoes: tuple[Acao, ...]
    calcular: Callable
    usa_vendedor: bool = True
    retrato: bool = False


def _comercial(calcular: Callable) -> Callable:
    """Adapta um relatório comercial, que lê a base comercial já carregada."""

    def com_base(sessao: Session, usuario: Usuario, filtro: Filtro):
        """Carrega vendas e negociações do filtro e calcula o relatório."""
        return calcular(sessao, comercial.carregar(sessao, usuario, filtro))

    return com_base


RELATORIOS: dict[str, Definicao] = {
    "vendas": Definicao("Vendas", "Comercial", COMERCIAL, _comercial(comercial.vendas)),
    "funil": Definicao("Funil", "Comercial", COMERCIAL, _comercial(comercial.funil)),
    "conversao": Definicao(
        "Conversão de orçamentos", "Comercial", COMERCIAL, _comercial(comercial.conversao)
    ),
    "vendedores": Definicao(
        "Vendedores", "Comercial", COMERCIAL, _comercial(comercial.vendedores), usa_vendedor=False
    ),
    "origem": Definicao(
        "Origem dos clientes", "Comercial", COMERCIAL, _comercial(comercial.origem)
    ),
    "previsao": Definicao(
        "Previsão de fechamento",
        "Comercial",
        COMERCIAL,
        _comercial(comercial.previsao),
        retrato=True,
    ),
    "perdas": Definicao("Perdas", "Comercial", COMERCIAL, _comercial(comercial.perdas)),
    "mapa": Definicao(
        "Mapa de montagens", "Montagens", (*COMERCIAL, Acao.VER_MONTAGENS), operacao.mapa
    ),
    "obras": Definicao(
        "Prazos e notas", "Montagens", (Acao.VER_MONTAGENS,), operacao.prazos, usa_vendedor=False
    ),
    "marcenaria": Definicao(
        "Marcenaria", "Produção", (Acao.EDITAR_PRODUCAO,), operacao.marcenaria, usa_vendedor=False
    ),
    "aproveitamento": Definicao(
        "Aproveitamento",
        "Produção",
        (Acao.EDITAR_PRODUCAO,),
        operacao.aproveitamento,
        usa_vendedor=False,
    ),
    "estoque": Definicao(
        "Estoque e giro",
        "Inventário e margem",
        (Acao.EDITAR_INVENTARIO,),
        operacao.estoque,
        usa_vendedor=False,
    ),
    "compras": Definicao(
        "Compras e fornecedores",
        "Inventário e margem",
        (Acao.EDITAR_INVENTARIO,),
        operacao.compras,
        usa_vendedor=False,
    ),
    "margem": Definicao(
        "Margem e descontos",
        "Inventário e margem",
        (*COMERCIAL, Acao.VER_CUSTOS),
        _comercial(comercial.margem),
    ),
}


def _liberado(usuario: Usuario, definicao: Definicao) -> bool:
    """Usuário tem todas as ações do relatório."""
    return all(pode(usuario.perfil, a) for a in definicao.acoes)


def disponiveis(usuario: Usuario) -> list[RelatorioDisponivel]:
    """Relatórios que o usuário pode abrir, na ordem do menu."""
    return [
        RelatorioDisponivel(chave=chave, titulo=d.titulo, grupo=d.grupo)
        for chave, d in RELATORIOS.items()
        if _liberado(usuario, d)
    ]


def montar(
    sessao: Session,
    usuario: Usuario,
    chave: str,
    periodo: str,
    vendedor_id: uuid.UUID | None,
) -> RelatorioSaida:
    """Calcula o relatório pedido para o período e o vendedor escolhidos."""
    definicao = RELATORIOS.get(chave)
    if definicao is None or not _liberado(usuario, definicao):
        raise RelatorioNaoEncontrado
    filtro = Filtro(hoje(), periodo, vendedor_id if definicao.usa_vendedor else None)
    indicadores, blocos, nota = definicao.calcular(sessao, usuario, filtro)
    return RelatorioSaida(
        chave=chave,
        titulo=definicao.titulo,
        grupo=definicao.grupo,
        periodo="retrato de hoje" if definicao.retrato else filtro.texto(),
        usa_vendedor=definicao.usa_vendedor,
        indicadores=indicadores,
        blocos=blocos,
        nota=nota,
    )
