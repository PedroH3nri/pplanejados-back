"""Chave, modelo e limite da IA: o que o gerente cadastra nos Ajustes vale antes do servidor."""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from anthropic import Anthropic, APIError, AuthenticationError, PermissionDeniedError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.cifra import CifraIndisponivel, chave_mestra, cifrar, decifrar
from app.core.config import settings
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.empresa.models import ConfiguracaoIa
from app.modules.montador.models.geracao_ia import MontadorGeracaoIa
from app.modules.usuarios.models import Usuario
from app.shared.entidade import agora_utc

CONTEXTO = "configuracao_ia.chave"
FUSO = ZoneInfo("America/Sao_Paulo")
MODELOS_CONHECIDOS = [
    ("claude-sonnet-5-5", "Claude Sonnet 5.5"),
    ("claude-opus-5-5", "Claude Opus 5.5"),
    ("claude-haiku-5-5", "Claude Haiku 5.5"),
]
log = logging.getLogger(__name__)


class ChaveRecusada(Exception):
    """A Anthropic recusou a chave (inválida, revogada ou sem permissão)."""


class AnthropicForaDoAr(Exception):
    """Não deu para falar com a Anthropic agora (rede, tempo ou erro do lado deles)."""


def obter(sessao: Session) -> ConfiguracaoIa:
    """Configuração da IA; cria a linha vazia (tudo no padrão do servidor) na primeira leitura."""
    configuracao = sessao.scalar(select(ConfiguracaoIa).limit(1))
    if configuracao is None:
        configuracao = ConfiguracaoIa()
        sessao.add(configuracao)
        sessao.flush()
    return configuracao


def chave_do_servidor() -> str | None:
    """Chave do ambiente ou do arquivo do Docker secret; nunca vem do código."""
    if settings.ia_chave is not None:
        return settings.ia_chave.get_secret_value().strip() or None
    if settings.ia_chave_arquivo:
        arquivo = Path(settings.ia_chave_arquivo)
        if arquivo.is_file():
            return arquivo.read_text(encoding="utf-8").strip() or None
    return None


def chave_do_app(configuracao: ConfiguracaoIa) -> str | None:
    """Chave cadastrada nos Ajustes, aberta com a chave mestra; None se não houver ou não abrir."""
    if not configuracao.chave_cifrada:
        return None
    try:
        return decifrar(configuracao.chave_cifrada, CONTEXTO)
    except CifraIndisponivel:
        log.warning("Chave da IA cadastrada no app não abre com a chave mestra atual.")
        return None


def chave_efetiva(sessao: Session) -> tuple[str | None, str]:
    """Chave em uso e a origem: app, servidor ou nenhuma (nessa ordem)."""
    do_app = chave_do_app(obter(sessao))
    if do_app:
        return do_app, "app"
    do_servidor = chave_do_servidor()
    if do_servidor:
        return do_servidor, "servidor"
    return None, "nenhuma"


def modelo_efetivo(sessao: Session) -> str:
    """Modelo escolhido nos Ajustes ou o padrão do servidor."""
    return obter(sessao).modelo or settings.ia_modelo


TEMPO_DO_TESTE = 20.0


def limite_efetivo(sessao: Session) -> int:
    """Limite de gerações por pessoa por dia dos Ajustes ou o padrão do servidor."""
    return obter(sessao).limite_dia or settings.ia_limite_dia


def cliente_anthropic(chave: str) -> Anthropic:
    """Cliente do Claude: espera até o tempo limite e tenta de novo em falha passageira."""
    return Anthropic(api_key=chave, timeout=float(settings.ia_timeout), max_retries=2)


def modelos_da_conta(chave: str) -> list[tuple[str, str]]:
    """Modelos que a chave pode usar, pela própria Anthropic; testa a chave de graça."""
    try:
        rapido = cliente_anthropic(chave).with_options(timeout=TEMPO_DO_TESTE, max_retries=0)
        pagina = rapido.models.list(limit=100)
        return [(m.id, getattr(m, "display_name", None) or m.id) for m in pagina.data]
    except (AuthenticationError, PermissionDeniedError) as erro:
        raise ChaveRecusada("A Anthropic recusou essa chave. Nada foi salvo.") from erro
    except APIError as erro:
        raise AnthropicForaDoAr("Não consegui falar com a Anthropic agora.") from erro


def modelos(sessao: Session) -> list[tuple[str, str]]:
    """Modelos da conta da chave em uso; sem chave ou fora do ar, a lista conhecida."""
    chave, _ = chave_efetiva(sessao)
    if chave is None:
        return MODELOS_CONHECIDOS
    try:
        return modelos_da_conta(chave) or MODELOS_CONHECIDOS
    except (ChaveRecusada, AnthropicForaDoAr):
        return MODELOS_CONHECIDOS


def salvar_chave(sessao: Session, autor: Usuario, chave: str, ip: str | None) -> ConfiguracaoIa:
    """Testa a chave na Anthropic, guarda cifrada e registra só o final na auditoria."""
    if chave_mestra() is None:
        raise CifraIndisponivel("A chave mestra de cifra não está configurada no servidor.")
    modelos_da_conta(chave)
    configuracao = obter(sessao)
    antes = {"final": configuracao.chave_final}
    configuracao.chave_cifrada = cifrar(chave, CONTEXTO)
    configuracao.chave_final = chave[-4:]
    configuracao.chave_por = autor.id
    configuracao.chave_em = agora_utc()
    registrar(
        sessao, autor, "ia", configuracao.id, "trocar_chave", antes, {"final": chave[-4:]}, ip
    )
    sessao.commit()
    return configuracao


def remover_chave(sessao: Session, autor: Usuario, ip: str | None) -> ConfiguracaoIa:
    """Apaga a chave do app; a IA volta para a chave do servidor ou desliga."""
    configuracao = obter(sessao)
    if configuracao.chave_cifrada:
        antes = {"final": configuracao.chave_final}
        configuracao.chave_cifrada = configuracao.chave_final = None
        configuracao.chave_por = configuracao.chave_em = None
        registrar(sessao, autor, "ia", configuracao.id, "remover_chave", antes, None, ip)
    sessao.commit()
    return configuracao


def salvar_parametros(
    sessao: Session, autor: Usuario, modelo: str | None, limite_dia: int | None, ip: str | None
) -> ConfiguracaoIa:
    """Grava modelo e limite (None volta ao padrão do servidor) e registra o que mudou."""
    configuracao = obter(sessao)
    novos = {"modelo": modelo, "limite_dia": limite_dia}
    mudou = {c: v for c, v in novos.items() if getattr(configuracao, c) != v}
    antes = {c: getattr(configuracao, c) for c in mudou}
    for campo, valor in mudou.items():
        setattr(configuracao, campo, valor)
    if mudou:
        registrar(sessao, autor, "ia", configuracao.id, "alterar", antes, mudou, ip)
    sessao.commit()
    return configuracao


def situacao(sessao: Session) -> dict[str, Any]:
    """Tudo o que o cartão mostra, sem a chave: origem, final, quem cadastrou, uso de hoje."""
    configuracao = obter(sessao)
    chave, origem = chave_efetiva(sessao)
    autor = sessao.get(Usuario, configuracao.chave_por) if configuracao.chave_por else None
    usadas = sessao.scalar(
        select(func.count())
        .select_from(MontadorGeracaoIa)
        .where(MontadorGeracaoIa.dia == datetime.now(FUSO).date())
        .where(MontadorGeracaoIa.resultado != "sem_resposta")
    )
    ultima = sessao.scalar(select(func.max(MontadorGeracaoIa.criado_em)))
    return {
        "origem": origem,
        "final": (chave or "")[-4:] if origem != "nenhuma" else None,
        "cadastrada_por": autor.nome if autor and origem == "app" else None,
        "cadastrada_em": configuracao.chave_em if origem == "app" else None,
        "chave_ilegivel": bool(configuracao.chave_cifrada) and origem != "app",
        "cifra_pronta": chave_mestra() is not None,
        "modelo": configuracao.modelo,
        "modelo_padrao": settings.ia_modelo,
        "limite_dia": configuracao.limite_dia,
        "limite_padrao": settings.ia_limite_dia,
        "usadas_hoje": usadas or 0,
        "ultima_geracao": ultima,
    }
