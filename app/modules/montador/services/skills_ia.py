"""Skills da IA do montador: o que vale para cada estilo e para cada tipo de cômodo.

Os textos ficam em arquivos .md versionados em app/modules/montador/skills/, revisados por PR.
São lidos uma vez, na importação, só da pasta das skills: o nome vindo do pedido serve apenas
de chave do dicionário e nunca vira caminho de arquivo.
"""

from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "skills"


def _ler(subpasta: str) -> dict[str, str]:
    """Textos das skills de uma subpasta, pelo nome do arquivo sem a extensão."""
    return {
        arquivo.stem: arquivo.read_text(encoding="utf-8").strip()
        for arquivo in sorted((PASTA / subpasta).glob("*.md"))
    }


ESTILOS = _ler("estilos")
COMODOS = _ler("comodos")


def skill_do_estilo(estilo_id: str) -> str:
    """Skill do estilo (vazia para estilo criado na empresa sem skill própria)."""
    return ESTILOS.get(estilo_id, "")


def skill_do_comodo(tipo: str) -> str:
    """Skill do tipo de cômodo: para que serve, o essencial e as regras."""
    return COMODOS[tipo]
