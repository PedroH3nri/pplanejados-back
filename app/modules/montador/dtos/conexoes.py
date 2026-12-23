"""Resultado da conferência do ambiente: como os móveis se apoiam, se unem e se afastam."""

from typing import Literal

from app.modules.montador.dtos.projeto import Contrato


class Correcao(Contrato):
    """Ajuste sugerido: mover um móvel inteiro dx, dy, dz milímetros."""

    texto: str
    movel: str
    dx: float = 0
    dy: float = 0
    dz: float = 0


class Conexao(Contrato):
    """Um ponto da conferência: ok, aviso ou erro, com os elementos envolvidos."""

    tipo: Literal["ok", "aviso", "erro"]
    ids: list[str]
    titulo: str
    detalhe: str
    correcao: Correcao | None = None


class Conferencia(Contrato):
    """Lista de conexões e o resumo ("Tudo encaixado" ou "N pontos para conferir")."""

    resumo: str
    pontos_para_conferir: int
    conexoes: list[Conexao]
