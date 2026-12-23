"""Contratos dos estilos (cadastro) e dos ambientes salvos do montador."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.base import Contrato, Identificador
from app.modules.montador.dtos.orcamento import CodigoOrcamento, Nome
from app.modules.montador.dtos.projeto import Projeto, TipoComodo

Descricao = Annotated[str, Field(max_length=120, pattern=r"^[^<>\x00-\x1f]*$")]
Contexto = Annotated[str, Field(max_length=1500, pattern=r"^[^<>\x00-\x09\x0b\x0c\x0e-\x1f]*$")]


FamiliaDoMotor = Literal[
    "claro", "industrial", "americano", "japandi", "organico", "midcentury", "rustico"
]
"""Família do gerador sem IA cujo arranjo e acabamento o estilo segue."""


class Estilo(Contrato):
    """Estilo do cadastro: texturas, puxador, base, pedra, personalidade e o contexto para a IA."""

    id: Identificador
    nome: Nome
    descricao: Descricao = ""
    frente: Identificador
    interno: Identificador
    tampo: Identificador
    puxador: Identificador
    base: Literal["pes", "rodape", "suspenso"] = "pes"
    personalidade: Literal["vidro", "nicho", "metalon", "palhinha", "ripado"] = "vidro"
    metalon: bool = False
    familia: FamiliaDoMotor | None = None
    contexto: Contexto = ""
    ativo: bool = True


class PedidoAmbiente(Contrato):
    """Salvar o ambiente: nome, tipo, estilo, de onde veio e o projeto com planta e móveis."""

    nome: Nome
    tipo: TipoComodo
    estilo: Identificador
    orcamento: CodigoOrcamento | None = None
    comodo: Nome | None = None
    projeto: Projeto


class AmbienteSalvo(Contrato):
    """Ambiente da lista de Ambientes salvos."""

    id: int
    nome: str
    tipo: TipoComodo
    estilo: str
    orcamento: str | None
    comodo: str | None
    versao: int
    moveis: int
    autor: str
    atualizado_em: datetime


class AmbienteAberto(Contrato):
    """Ambiente salvo com o projeto, para abrir no montador."""

    ambiente: AmbienteSalvo
    projeto: Projeto
