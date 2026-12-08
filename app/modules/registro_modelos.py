"""Importa os modelos de todos os módulos para o metadata ficar completo (Alembic e testes)."""

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.clientes.models import Cliente, Endereco
from app.modules.equipe.models import Equipe, Funcionario
from app.modules.negociacoes.models import Interacao, Negociacao
from app.modules.usuarios.models import SessaoUsuario, Usuario

__all__ = [
    "Cliente",
    "Endereco",
    "Equipe",
    "Funcionario",
    "Interacao",
    "Negociacao",
    "RegistroAuditoria",
    "SessaoUsuario",
    "Usuario",
]
