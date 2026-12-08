"""Quem pode o quê no montador (matriz do plano); as rotas usam isto com a autenticação."""

from typing import Literal

Papel = Literal["gerente", "marceneiro", "vendas"]
Acao = Literal[
    "usar_montador", "editar_cadastros", "editar_custos", "ver_custos", "salvar_orcamento"
]

_MATRIZ: dict[Acao, frozenset[Papel]] = {
    "usar_montador": frozenset({"gerente", "marceneiro", "vendas"}),
    "editar_cadastros": frozenset({"gerente", "marceneiro"}),
    "editar_custos": frozenset({"gerente"}),
    "ver_custos": frozenset({"gerente", "marceneiro"}),
    "salvar_orcamento": frozenset({"gerente", "vendas"}),
}


def pode(papel: str, acao: Acao) -> bool:
    """Diz se o papel pode fazer a ação; papel desconhecido nunca pode."""
    return papel in _MATRIZ[acao]
