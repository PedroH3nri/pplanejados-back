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
    NEGOCIAR = "negociar"
    VER_TODAS_CARTEIRAS = "ver_todas_carteiras"
    VER_ORCAMENTOS = "ver_orcamentos"
    USAR_MONTADOR = "usar_montador"
    EDITAR_CADASTROS = "editar_cadastros"
    APAGAR_AMBIENTES = "apagar_ambientes"
    VER_CUSTOS = "ver_custos"
    EDITAR_CUSTOS = "editar_custos"
    SALVAR_ORCAMENTO = "salvar_orcamento"
    APROVAR_ORCAMENTO = "aprovar_orcamento"
    EDITAR_FORMAS_PAGAMENTO = "editar_formas_pagamento"
    FECHAR_VENDA = "fechar_venda"
    VER_PAGAMENTOS = "ver_pagamentos"
    RECEBER_PAGAMENTO = "receber_pagamento"
    PAGAR_INDICACAO = "pagar_indicacao"
    VER_INVENTARIO = "ver_inventario"
    EDITAR_INVENTARIO = "editar_inventario"
    EDITAR_DADOS_FISCAIS = "editar_dados_fiscais"
    VER_PRODUCAO = "ver_producao"
    EDITAR_PRODUCAO = "editar_producao"
    VER_MONTAGENS = "ver_montagens"
    EDITAR_MONTAGENS = "editar_montagens"
    PEDIR_AVALIACAO = "pedir_avaliacao"
    VER_SITE = "ver_site"
    GERIR_SITE = "gerir_site"
    VER_AGENDA = "ver_agenda"
    AGENDAR = "agendar"
    VER_RELATORIOS = "ver_relatorios"
    EDITAR_AJUSTES = "editar_ajustes"
    CONFIGURAR_IA = "configurar_ia"


MATRIZ: dict[Acao, frozenset[Perfil]] = {
    Acao.GERIR_EQUIPE: frozenset({G}),
    Acao.VER_EQUIPE: frozenset({G}),
    Acao.MONTAR_EQUIPES: frozenset({G, M}),
    Acao.LISTAR_USUARIOS: frozenset({G, M, V}),
    Acao.REDEFINIR_SENHA: frozenset({G}),
    Acao.VER_AUDITORIA: frozenset({G}),
    Acao.VER_CLIENTES: frozenset({G, V}),
    Acao.EDITAR_CLIENTES: frozenset({G, V}),
    Acao.NEGOCIAR: frozenset({G, V}),
    Acao.VER_TODAS_CARTEIRAS: frozenset({G}),
    Acao.VER_ORCAMENTOS: frozenset({G, V}),
    Acao.USAR_MONTADOR: frozenset({G, M, V}),
    Acao.EDITAR_CADASTROS: frozenset({G, M}),
    Acao.APAGAR_AMBIENTES: frozenset({G}),
    Acao.VER_CUSTOS: frozenset({G, M}),
    Acao.EDITAR_CUSTOS: frozenset({G}),
    Acao.SALVAR_ORCAMENTO: frozenset({G, V}),
    Acao.APROVAR_ORCAMENTO: frozenset({G}),
    Acao.EDITAR_FORMAS_PAGAMENTO: frozenset({G}),
    Acao.FECHAR_VENDA: frozenset({G, V}),
    Acao.VER_PAGAMENTOS: frozenset({G, V}),
    Acao.RECEBER_PAGAMENTO: frozenset({G}),
    Acao.PAGAR_INDICACAO: frozenset({G}),
    Acao.VER_INVENTARIO: frozenset({G, M, V}),
    Acao.EDITAR_INVENTARIO: frozenset({G, M}),
    Acao.EDITAR_DADOS_FISCAIS: frozenset({G}),
    Acao.VER_PRODUCAO: frozenset({G, M, V}),
    Acao.EDITAR_PRODUCAO: frozenset({G, M}),
    Acao.VER_MONTAGENS: frozenset({G, M, V}),
    Acao.EDITAR_MONTAGENS: frozenset({G, M}),
    Acao.PEDIR_AVALIACAO: frozenset({G, V}),
    Acao.VER_SITE: frozenset({G, M, V}),
    Acao.GERIR_SITE: frozenset({G, V}),
    Acao.VER_AGENDA: frozenset({G, M, V}),
    Acao.AGENDAR: frozenset({G, V}),
    Acao.VER_RELATORIOS: frozenset({G, M}),
    Acao.EDITAR_AJUSTES: frozenset({G}),
    Acao.CONFIGURAR_IA: frozenset({G}),
}


def pode(perfil: Perfil | str, acao: Acao) -> bool:
    """Diz se o perfil pode fazer a ação; perfil ou ação desconhecidos nunca podem."""
    return perfil in MATRIZ.get(acao, frozenset())


def acoes_do_perfil(perfil: Perfil) -> list[str]:
    """Lista as ações liberadas para o perfil (o front usa para montar o menu)."""
    return sorted(acao.value for acao, perfis in MATRIZ.items() if perfil in perfis)
