"""Leitura da mensagem que o configurador 3D do site monta para o WhatsApp."""

import re
from dataclasses import dataclass

CODIGO = re.compile(r"\bCFG-([A-Z0-9]{4})\b", re.IGNORECASE)
LINHA_CAMPO = re.compile(r"^\s*([^:\n]{2,30}):\s*(.+?)\s*$")
CAMPOS_IGNORADOS = {"código", "codigo"}
CAMPO_MOVEL = {"móvel", "movel"}


class MensagemSemCodigo(Exception):
    """A mensagem não tem o código CFG-XXXX do configurador."""


@dataclass
class Leitura:
    """Código, móvel e itens escolhidos no configurador."""

    codigo: str
    movel: str | None
    itens: list[str]


def ler(mensagem: str) -> Leitura:
    """Extrai o código CFG-XXXX, o móvel e as escolhas de uma mensagem colada."""
    achado = CODIGO.search(mensagem)
    if achado is None:
        raise MensagemSemCodigo
    movel = None
    itens: list[str] = []
    for linha in mensagem.splitlines():
        for campo, valor in _campos(linha):
            if campo.lower() in CAMPOS_IGNORADOS:
                continue
            if campo.lower() in CAMPO_MOVEL and movel is None:
                movel = valor
            itens.append(f"{campo}: {valor}")
    return Leitura(f"CFG-{achado.group(1).upper()}", movel, itens[:20])


def _campos(linha: str) -> list[tuple[str, str]]:
    """Separa 'Corpo: Freijó · Portas: Off-white' em pares; trecho sem rótulo fica no anterior."""
    pares: list[tuple[str, str]] = []
    for trecho in linha.split("·"):
        casou = LINHA_CAMPO.match(trecho)
        if casou:
            pares.append((casou.group(1).strip(), casou.group(2)[:80]))
        elif pares and trecho.strip():
            campo, valor = pares[-1]
            pares[-1] = (campo, f"{valor} · {trecho.strip()}"[:80])
    return pares
