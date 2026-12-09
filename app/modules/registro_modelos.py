"""Importa os modelos de todos os módulos para o metadata ficar completo (Alembic e testes)."""

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.clientes.models import Cliente, Endereco
from app.modules.equipe.models import Equipe, Funcionario
from app.modules.montador.models.catalogo import MontadorModeloPuxador, MontadorTextura
from app.modules.montador.models.orcamento import (
    MontadorFotoObra,
    MontadorMovelSalvo,
    MontadorRetrato,
)
from app.modules.negociacoes.models import Interacao, Negociacao
from app.modules.orcamentos.models import (
    Comodo,
    FotoComodo,
    MedidaComodo,
    Orcamento,
    PagamentoOrcamento,
    VersaoOrcamento,
)
from app.modules.usuarios.models import SessaoUsuario, Usuario
from app.modules.vendas.models import FormaPagamento, Parcela, Venda

__all__ = [
    "Cliente",
    "Comodo",
    "Endereco",
    "Equipe",
    "FormaPagamento",
    "FotoComodo",
    "Funcionario",
    "Interacao",
    "MedidaComodo",
    "MontadorFotoObra",
    "MontadorModeloPuxador",
    "MontadorMovelSalvo",
    "MontadorRetrato",
    "MontadorTextura",
    "Negociacao",
    "Orcamento",
    "PagamentoOrcamento",
    "Parcela",
    "RegistroAuditoria",
    "SessaoUsuario",
    "Usuario",
    "Venda",
    "VersaoOrcamento",
]
