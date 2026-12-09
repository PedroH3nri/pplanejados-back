"""Herança do fiscal da categoria para o produto, campo a campo."""

from decimal import Decimal

from app.modules.catalogo.dtos.fiscal_dtos import UNIDADE_TRIBUTAVEL
from app.modules.catalogo.models import CategoriaProduto, Produto

CAMPOS_FISCAIS = (
    "ncm",
    "cest",
    "origem",
    "unidade_tributavel",
    "cfop",
    "icms_cst",
    "icms_aliquota",
    "ipi_cst",
    "ipi_aliquota",
)
FISCAL_SEM_CATEGORIA = {
    "ncm": None,
    "cest": None,
    "origem": "0",
    "unidade_tributavel": None,
    "cfop": "5102",
    "icms_cst": None,
    "icms_aliquota": Decimal("18"),
    "ipi_cst": "53",
    "ipi_aliquota": Decimal("0"),
}


def base_fiscal(categoria: CategoriaProduto, unidade: str) -> dict:
    """Fiscal que o produto herda: o da categoria, se ela tiver NCM, ou o padrão do sistema."""
    if categoria.tem_fiscal:
        base = {campo: getattr(categoria, campo) for campo in CAMPOS_FISCAIS}
    else:
        base = dict(FISCAL_SEM_CATEGORIA)
    base["unidade_tributavel"] = base["unidade_tributavel"] or UNIDADE_TRIBUTAVEL[unidade]
    return base


def _igual(a: object, b: object) -> bool:
    """Compara valores fiscais (Decimal com escalas diferentes conta como igual)."""
    if isinstance(a, Decimal | int | float) and isinstance(b, Decimal | int | float):
        return Decimal(str(a)) == Decimal(str(b))
    return a == b


def marcar_proprios(produto: Produto) -> None:
    """Anota como próprios os campos fiscais do produto diferentes da base da categoria."""
    base = base_fiscal(produto.categoria, produto.unidade)
    produto.campos_proprios = [
        c for c in CAMPOS_FISCAIS if not _igual(getattr(produto, c), base[c])
    ]


def herdar(produto: Produto, preservar: set[str] = frozenset()) -> None:
    """Copia a base da categoria para os campos que o produto herda, menos os preservados."""
    base = base_fiscal(produto.categoria, produto.unidade)
    proprios = produto.campos_proprios or []
    for campo in CAMPOS_FISCAIS:
        if campo not in proprios and campo not in preservar:
            setattr(produto, campo, base[campo])
