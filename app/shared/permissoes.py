"""Matriz única de quem pode o quê no app interno; as rotas pedem a ação, nunca o perfil."""

import enum

from app.modules.usuarios.models import Perfil

G, M, V = Perfil.GERENTE, Perfil.MARCENEIRO, Perfil.VENDAS


class Acao(enum.StrEnum):
    """Ações protegidas do app interno."""

    GERIR_EQUIPE = "gerir_equipe"
    VER_EQUIPE = "ver_equipe"
    MONTAR_EQUIPES = "montar_equipes"
    LISTAR_USUARIOS = "listar_usuarios"
    REDEFINIR_SENHA = "redefinir_senha"
    VER_AUDITORIA = "ver_auditoria"
    VER_CLIENTES = "ver_clientes"
    EDITAR_CLIENTES = "editar_clientes"
    VER_DOCUMENTO_CLIENTE = "ver_documento_cliente"
    NEGOCIAR = "negociar"
    VER_TODAS_CARTEIRAS = "ver_todas_carteiras"


MATRIZ: dict[Acao, frozenset[Perfil]] = {
    Acao.GERIR_EQUIPE: frozenset({G}),
    Acao.VER_EQUIPE: frozenset({G}),
    Acao.MONTAR_EQUIPES: frozenset({G, M}),
    Acao.LISTAR_USUARIOS: frozenset({G, M, V}),
    Acao.REDEFINIR_SENHA: frozenset({G}),
    Acao.VER_AUDITORIA: frozenset({G}),
    Acao.VER_CLIENTES: frozenset({G, V}),
    Acao.EDITAR_CLIENTES: frozenset({G, V}),
    Acao.VER_DOCUMENTO_CLIENTE: frozenset({G, V}),
    Acao.NEGOCIAR: frozenset({G, V}),
    Acao.VER_TODAS_CARTEIRAS: frozenset({G}),
}


def pode(perfil: Perfil | str, acao: Acao) -> bool:
    """Diz se o perfil pode fazer a ação; perfil desconhecido nunca pode."""
    return perfil in MATRIZ[acao]


def acoes_do_perfil(perfil: Perfil) -> list[str]:
    """Lista as ações liberadas para o perfil (o front usa para montar o menu)."""
    return sorted(acao.value for acao, perfis in MATRIZ.items() if perfil in perfis)
