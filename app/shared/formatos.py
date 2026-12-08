def formatar_telefone(telefone: str | None) -> str | None:
    """Formata o telefone completo (ex.: (11) 98765-4471)."""
    if not telefone:
        return None
    return f"({telefone[:2]}) {telefone[2:-4]}-{telefone[-4:]}"


def formatar_documento(documento: str | None) -> str | None:
    """Formata CPF ou CNPJ completo com pontuação."""
    if not documento:
        return None
    d = documento
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def mascarar_documento(documento: str | None) -> str | None:
    """Esconde parte do CPF (***.482.***-07) ou do CNPJ (**.***.***/0001-90)."""
    if not documento:
        return None
    d = documento
    if len(d) == 11:
        return f"***.{d[3:6]}.***-{d[9:]}"
    return f"**.***.***/{d[8:12]}-{d[12:]}"
