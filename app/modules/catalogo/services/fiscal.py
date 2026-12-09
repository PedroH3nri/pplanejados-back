"""Fiscal do produto conferido contra o regime atual da empresa."""

from app.modules.catalogo.dtos.fiscal_dtos import CSOSN, CST_ICMS
from app.modules.catalogo.models import Produto
from app.modules.empresa.models import ConfiguracaoEmpresa
from app.modules.empresa.services.empresa_service import usa_csosn


def fiscal_completo(produto: Produto, configuracao: ConfiguracaoEmpresa) -> bool:
    """Tem NCM e o código de ICMS combina com o regime (CSOSN no Simples, CST nos outros)."""
    codigos = CSOSN if usa_csosn(configuracao.regime_tributario) else CST_ICMS
    return bool(produto.ncm) and produto.icms_cst in codigos
