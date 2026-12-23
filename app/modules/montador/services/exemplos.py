"""Projetos de exemplo do montador: as cozinhas e a sala integrada aprovadas no protótipo."""

import json
from functools import cache
from pathlib import Path

from app.modules.montador.dtos.projeto import Projeto

ARQUIVO = Path(__file__).resolve().parent.parent / "dados" / "exemplos.json"
NOMES = {
    "referencia": "Cozinha completa",
    "ilha": "Cozinha com ilha",
    "industrial": "Cozinha industrial",
    "sala": "Sala e cozinha integradas",
}


@cache
def exemplos() -> dict[str, Projeto]:
    """Exemplos validados pelo contrato do projeto, pela chave (referencia, ilha...)."""
    brutos = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    return {k: Projeto.model_validate(v) for k, v in brutos.items()}
