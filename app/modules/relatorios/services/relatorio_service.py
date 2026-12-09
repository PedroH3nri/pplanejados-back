"""Lista dos relatórios, quem pode abrir cada um e a montagem do relatório pedido."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.modules.relatorios.dtos import RelatorioDisponivel, RelatorioSaida
from app.modules.relatorios.services import comercial
from app.modules.relatorios.services.base import Filtro
from app.modules.usuarios.models import Usuario
from app.shared.datas import hoje
from app.shared.permissoes import Acao, pode

COMERCIAL = (Acao.NEGOCIAR, Acao.VER_TODAS_CARTEIRAS)


class RelatorioNaoEncontrado(Exception):
    """Relatório inexistente ou fora das ações do usuário."""


@dataclass(frozen=True)
class Definicao:
    """Relatório: nome, grupo do menu, ações exigidas e a função que calcula."""

    titulo: str
    grupo: str
    acoes: tuple[Acao, ...]
    calcular: Callable
    usa_vendedor: bool = True
    retrato: bool = False


RELATORIOS: dict[str, Definicao] = {
    "vendas": Definicao("Vendas", "Comercial", COMERCIAL, comercial.vendas),
    "funil": Definicao("Funil", "Comercial", COMERCIAL, comercial.funil),
    "conversao": Definicao("Conversão de orçamentos", "Comercial", COMERCIAL, comercial.conversao),
    "vendedores": Definicao(
        "Vendedores", "Comercial", COMERCIAL, comercial.vendedores, usa_vendedor=False
    ),
    "origem": Definicao("Origem dos clientes", "Comercial", COMERCIAL, comercial.origem),
    "previsao": Definicao(
        "Previsão de fechamento", "Comercial", COMERCIAL, comercial.previsao, retrato=True
    ),
    "perdas": Definicao("Perdas", "Comercial", COMERCIAL, comercial.perdas),
    "margem": Definicao(
        "Margem e descontos",
        "Inventário e margem",
        (*COMERCIAL, Acao.VER_CUSTOS),
        comercial.margem,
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
    base = comercial.carregar(sessao, usuario, filtro)
    indicadores, blocos, nota = definicao.calcular(sessao, base)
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
