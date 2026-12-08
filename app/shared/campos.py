from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from app.shared.documentos import cnpj_valido, so_digitos

UFS = {
    *("AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA"),
    *("PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"),
}


def _telefone(valor: str) -> str:
    """Aceita telefone com DDD, com ou sem pontuação, e guarda só os dígitos."""
    digitos = so_digitos(valor)
    if len(digitos) not in (10, 11) or digitos[0] == "0":
        raise ValueError("informe o telefone com DDD, 10 ou 11 dígitos")
    return digitos


def _cep(valor: str) -> str:
    """Aceita CEP com ou sem hífen e guarda só os 8 dígitos."""
    digitos = so_digitos(valor)
    if len(digitos) != 8:
        raise ValueError("CEP precisa ter 8 dígitos")
    return digitos


def _uf(valor: str) -> str:
    """Aceita só siglas de UF válidas."""
    if valor.upper() not in UFS:
        raise ValueError("UF inválida")
    return valor.upper()


def _cnpj(valor: str) -> str:
    """Aceita CNPJ com ou sem pontuação e guarda só os dígitos, se for válido."""
    digitos = so_digitos(valor)
    if not cnpj_valido(digitos):
        raise ValueError("CNPJ inválido")
    return digitos


def texto(maximo: int, minimo: int = 1) -> type[str]:
    """Texto aparado com tamanho mínimo e máximo."""
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=minimo, max_length=maximo)
    ]


Telefone = Annotated[str, AfterValidator(_telefone)]
Cep = Annotated[str, AfterValidator(_cep)]
Uf = Annotated[str, AfterValidator(_uf)]
Cnpj = Annotated[str, AfterValidator(_cnpj)]
