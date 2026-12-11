"""Importa os modelos de todos os módulos para o metadata ficar completo (Alembic e testes)."""

from app.modules.agenda.models import Visita
from app.modules.auditoria.models import RegistroAuditoria
from app.modules.avaliacoes.models import Avaliacao
from app.modules.catalogo.models import CategoriaProduto, Produto
from app.modules.clientes.models import Cliente, Endereco
from app.modules.compras.models import ItemPedidoCompra, PedidoCompra
from app.modules.empresa.models import ConfiguracaoEmpresa, ConfiguracaoIa
from app.modules.equipe.models import Equipe, Funcionario
from app.modules.estoque.models import ItemNota, MovimentoEstoque, NotaEntrada, Retalho
from app.modules.fornecedores.models import Fornecedor, ProdutoFornecedor
from app.modules.montador.models.catalogo import (
    MontadorModeloPuxador,
    MontadorPedra,
    MontadorTextura,
    MontadorValor,
)
from app.modules.montador.models.geracao_ia import MontadorGeracaoIa, MontadorLicaoEstilo
from app.modules.montador.models.orcamento import (
    MontadorAmbiente,
    MontadorEstilo,
    MontadorFotoObra,
    MontadorModeloMovel,
    MontadorMovelSalvo,
    MontadorRetrato,
)
from app.modules.montagens.models import FotoMontagem, Montagem
from app.modules.negociacoes.models import Interacao, Negociacao
from app.modules.orcamentos.models import (
    Comodo,
    FotoComodo,
    MedidaComodo,
    Orcamento,
    PagamentoOrcamento,
    VersaoOrcamento,
)
from app.modules.portfolio.models import ProjetoPortfolio
from app.modules.producao.models import OrdemProducao, PedidoMarmoraria, ReservaOrdem
from app.modules.usuarios.models import SessaoUsuario, Usuario
from app.modules.vendas.models import FormaPagamento, Parcela, Venda

__all__ = [
    "MontadorGeracaoIa",
    "MontadorLicaoEstilo",
    "Avaliacao",
    "FotoMontagem",
    "Montagem",
    "ProjetoPortfolio",
    "CategoriaProduto",
    "ConfiguracaoEmpresa",
    "ConfiguracaoIa",
    "Fornecedor",
    "Produto",
    "ProdutoFornecedor",
    "Cliente",
    "Comodo",
    "Endereco",
    "Equipe",
    "FormaPagamento",
    "FotoComodo",
    "Funcionario",
    "Interacao",
    "ItemNota",
    "ItemPedidoCompra",
    "MedidaComodo",
    "MovimentoEstoque",
    "MontadorAmbiente",
    "MontadorEstilo",
    "MontadorFotoObra",
    "MontadorModeloPuxador",
    "MontadorModeloMovel",
    "MontadorMovelSalvo",
    "MontadorRetrato",
    "MontadorPedra",
    "MontadorTextura",
    "MontadorValor",
    "Negociacao",
    "NotaEntrada",
    "OrdemProducao",
    "Orcamento",
    "PagamentoOrcamento",
    "Parcela",
    "PedidoCompra",
    "PedidoMarmoraria",
    "RegistroAuditoria",
    "ReservaOrdem",
    "Retalho",
    "SessaoUsuario",
    "Usuario",
    "Venda",
    "VersaoOrcamento",
    "Visita",
]
