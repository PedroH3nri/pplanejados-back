import re

_NAO_DIGITO = re.compile(r"\D")


def so_digitos(valor: str) -> str:
    """Remove tudo que não for dígito."""
    return _NAO_DIGITO.sub("", valor)


def cpf_valido(cpf: str) -> bool:
    """Confere tamanho e dígitos verificadores de um CPF só com dígitos."""
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    return cpf[9:] == _digitos_verificadores(cpf[:9], [10, 9, 8, 7, 6, 5, 4, 3, 2])


def cnpj_valido(cnpj: str) -> bool:
    """Confere tamanho e dígitos verificadores de um CNPJ só com dígitos."""
    if len(cnpj) != 14 or cnpj == cnpj[0] * 14:
        return False
    return cnpj[12:] == _digitos_verificadores(cnpj[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])


def _digitos_verificadores(base: str, pesos: list[int]) -> str:
    """Calcula os dois dígitos verificadores pelo módulo 11."""
    for _ in range(2):
        soma = sum(int(d) * p for d, p in zip(base, pesos, strict=False))
        resto = soma % 11
        base += "0" if resto < 2 else str(11 - resto)
        pesos = [pesos[0] + 1, *pesos]
    return base[-2:]
