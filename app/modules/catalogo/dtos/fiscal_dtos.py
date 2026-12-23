"""Campos fiscais do produto e da categoria (NF-e): NCM, CEST, origem, CFOP, ICMS e IPI."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.shared.documentos import so_digitos

CSOSN = {"101", "102", "103", "201", "202", "500", "900"}
CST_ICMS = {"00", "10", "20", "40", "41", "60", "90"}
Origem = Literal["0", "1", "2", "3", "5", "8"]
UnidadeTributavel = Literal["UN", "M", "M2", "CX", "PAR", "PC"]
Cfop = Literal["5101", "5102", "5405"]
CstIpi = Literal["50", "53", "99"]
UNIDADE_TRIBUTAVEL = {"ch": "UN", "m": "M", "m2": "M2", "un": "UN", "par": "PAR"}


def _digitos(quantidade: int, nome: str):
    """Valida um código numérico de tamanho fixo e guarda só os dígitos."""

    def validar(valor: str) -> str:
        """Aceita o código com ou sem pontuação."""
        digitos = so_digitos(valor)
        if len(digitos) != quantidade:
            raise ValueError(f"O {nome} tem {quantidade} dígitos.")
        return digitos

    return validar


def _icms(valor: str) -> str:
    """Aceita CSOSN (Simples) ou CST do ICMS (regime normal)."""
    if valor not in CSOSN | CST_ICMS:
        raise ValueError("Código de ICMS inválido.")
    return valor


Ncm = Annotated[str, Field(max_length=10), AfterValidator(_digitos(8, "NCM"))]
Cest = Annotated[str, Field(max_length=9), AfterValidator(_digitos(7, "CEST"))]
CodigoIcms = Annotated[str, Field(max_length=3), AfterValidator(_icms)]


def aliquota(maxima: int) -> type[Decimal]:
    """Percentual de imposto de 0 até o máximo informado."""
    return Annotated[Decimal, Field(ge=0, le=maxima, max_digits=5, decimal_places=2)]


class Fiscal(BaseModel):
    """Fiscal completo; o NCM pode ficar para depois."""

    ncm: Ncm | None = None
    cest: Cest | None = None
    origem: Origem = "0"
    unidade_tributavel: UnidadeTributavel | None = None
    cfop: Cfop = "5102"
    icms_cst: CodigoIcms | None = None
    icms_aliquota: aliquota(30) = Decimal("18.00")
    ipi_cst: CstIpi = "53"
    ipi_aliquota: aliquota(50) = Decimal("0.00")


class FiscalAtualizar(BaseModel):
    """Alteração parcial do fiscal; NCM, CEST, unidade tributável e ICMS aceitam null."""

    ncm: Ncm | None = None
    cest: Cest | None = None
    origem: Origem | None = None
    unidade_tributavel: UnidadeTributavel | None = None
    cfop: Cfop | None = None
    icms_cst: CodigoIcms | None = None
    icms_aliquota: aliquota(30) | None = None
    ipi_cst: CstIpi | None = None
    ipi_aliquota: aliquota(50) | None = None
