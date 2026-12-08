"""Leitura e escrita dos cadastros do montador, com checagem de permissão."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.models.catalogo import MontadorModeloPuxador, MontadorTextura
from app.modules.montador.services.catalogo import PUXADORES_PADRAO, TEXTURAS_PADRAO
from app.modules.montador.services.permissoes import pode

_MEDIDAS_PUXADOR = (
    "comprimento",
    "altura",
    "projecao",
    "entre_furos",
    "profundidade",
    "recuo",
    "preco",
)


class SemPermissaoError(PermissionError):
    """O papel do usuário não pode alterar os cadastros do montador."""


def listar_puxadores(sessao: Session) -> list[ModeloPuxador]:
    """Modelos de puxador ativos, como DTO."""
    linhas = sessao.scalars(select(MontadorModeloPuxador).where(MontadorModeloPuxador.ativo))
    return [ModeloPuxador.model_validate(_dados_puxador(m)) for m in linhas]


def salvar_puxador(sessao: Session, papel: str, modelo: ModeloPuxador) -> None:
    """Cria ou atualiza um modelo de puxador; só gerente e marceneiro."""
    if not pode(papel, "editar_cadastros"):
        raise SemPermissaoError("só gerente e marceneiro alteram os cadastros do montador")
    sessao.merge(MontadorModeloPuxador(**modelo.model_dump(by_alias=False)))


def listar_texturas(sessao: Session) -> list[Textura]:
    """Texturas ativas, como DTO."""
    linhas = sessao.scalars(select(MontadorTextura).where(MontadorTextura.ativo))
    return [Textura.model_validate(_dados(t, Textura)) for t in linhas]


def salvar_textura(sessao: Session, papel: str, textura: Textura) -> None:
    """Cria ou atualiza uma textura; só gerente e marceneiro."""
    if not pode(papel, "editar_cadastros"):
        raise SemPermissaoError("só gerente e marceneiro alteram os cadastros do montador")
    sessao.merge(MontadorTextura(**textura.model_dump()))


def semear(sessao: Session) -> None:
    """Grava o catálogo inicial do protótipo quando as tabelas estão vazias."""
    if sessao.scalar(select(MontadorModeloPuxador.id).limit(1)) is None:
        sessao.add_all(MontadorModeloPuxador(**m.model_dump()) for m in PUXADORES_PADRAO)
    if sessao.scalar(select(MontadorTextura.id).limit(1)) is None:
        sessao.add_all(MontadorTextura(**t.model_dump()) for t in TEXTURAS_PADRAO)


def _dados(linha: object, dto: type) -> dict:
    """Campos da linha do banco que o DTO conhece."""
    return {k: getattr(linha, k) for k in dto.model_fields}


def _dados_puxador(m: MontadorModeloPuxador) -> dict:
    """Campos do modelo de puxador, com as medidas em float."""
    dados = _dados(m, ModeloPuxador)
    for campo in _MEDIDAS_PUXADOR:
        dados[campo] = float(dados[campo])
    return dados
