"""Leitura e gravação dos dados fiscais da empresa e o que o regime define."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.empresa.dtos.empresa_dtos import AjustesEntrada, DadosFiscaisEntrada
from app.modules.empresa.models import ConfiguracaoEmpresa, RegimeTributario
from app.modules.usuarios.models import Usuario

PIS_COFINS = {
    RegimeTributario.SIMPLES: (None, None),
    RegimeTributario.SIMPLES_EXCESSO: (None, None),
    RegimeTributario.PRESUMIDO: (Decimal("0.65"), Decimal("3.00")),
    RegimeTributario.REAL: (Decimal("1.65"), Decimal("7.60")),
}


def obter(sessao: Session) -> ConfiguracaoEmpresa:
    """Configuração da empresa; cria a linha com os padrões na primeira leitura."""
    configuracao = sessao.scalar(select(ConfiguracaoEmpresa).limit(1))
    if configuracao is None:
        configuracao = ConfiguracaoEmpresa()
        sessao.add(configuracao)
        sessao.flush()
    return configuracao


def usa_csosn(regime: RegimeTributario) -> bool:
    """No Simples (CRT 1) o ICMS usa CSOSN; nos outros regimes, CST."""
    return regime == RegimeTributario.SIMPLES


def pis_cofins(regime: RegimeTributario) -> tuple[Decimal | None, Decimal | None]:
    """PIS e COFINS do regime; no Simples vão no DAS (sem alíquota destacada)."""
    return PIS_COFINS[regime]


def salvar(
    sessao: Session, autor: Usuario, dados: DadosFiscaisEntrada | AjustesEntrada, ip: str | None
) -> ConfiguracaoEmpresa:
    """Grava os dados fiscais ou os ajustes e registra o que mudou na auditoria."""
    configuracao = obter(sessao)
    novos = dados.model_dump()
    mudou = {c: v for c, v in novos.items() if getattr(configuracao, c) != v}
    antes = {c: getattr(configuracao, c) for c in mudou}
    for campo, valor in mudou.items():
        setattr(configuracao, campo, valor)
    if mudou:
        registrar(sessao, autor, "empresa", configuracao.id, "alterar", antes, mudou, ip)
    sessao.commit()
    return configuracao
