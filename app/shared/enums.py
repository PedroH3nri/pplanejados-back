import enum

from sqlalchemy import Enum


def _valores(e: type[enum.Enum]) -> list[str]:
    """Grava no banco o valor do enum, não o nome."""
    return [m.value for m in e]


def enum_texto(e: type[enum.Enum], tamanho: int) -> Enum:
    """Enum guardado como texto, portátil entre bancos."""
    return Enum(e, native_enum=False, length=tamanho, values_callable=_valores)
