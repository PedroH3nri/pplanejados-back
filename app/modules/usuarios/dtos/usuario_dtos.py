import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
)

from app.modules.usuarios.models import Perfil
from app.shared.campos import Telefone
from app.shared.permissoes import acoes_do_perfil

Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


def _letras_e_numeros(senha: str) -> str:
    """Exige pelo menos uma letra e um número na senha."""
    if not any(c.isalpha() for c in senha) or not any(c.isdigit() for c in senha):
        raise ValueError("A senha precisa ter letras e números.")
    return senha


Senha = Annotated[
    str, StringConstraints(min_length=10, max_length=128), AfterValidator(_letras_e_numeros)
]
NomePerfil = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]


class LoginEntrada(BaseModel):
    """Credenciais do login."""

    email: EmailStr
    senha: str = Field(min_length=1, max_length=128)


class UsuarioSaida(BaseModel):
    """Dados públicos de um usuário."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    email: str
    perfil: Perfil
    ativo: bool
    tem_foto: bool = False
    deve_trocar_senha: bool = False

    @computed_field
    @property
    def acoes(self) -> list[str]:
        """Ações que o perfil pode fazer, para o front montar o menu."""
        return acoes_do_perfil(self.perfil)


class PerfilSaida(UsuarioSaida):
    """Dados que o próprio usuário vê em Meu perfil."""

    telefone: str | None
    criado_em: datetime


class PerfilAtualizar(BaseModel):
    """O que o próprio usuário muda no perfil (e-mail e perfil de acesso ficam com o gerente)."""

    model_config = ConfigDict(extra="forbid")

    nome: NomePerfil | None = None
    telefone: Telefone | None = None

    @field_validator("nome")
    @classmethod
    def _nao_apagar(cls, valor: object) -> object:
        """O nome pode ficar de fora do pedido, mas não ser apagado."""
        if valor is None:
            raise ValueError("não pode ficar vazio")
        return valor


class SessaoSaida(BaseModel):
    """Aparelho com a conta aberta."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    aparelho: str
    criada_em: datetime
    usada_em: datetime
    atual: bool = False


class TokenSaida(BaseModel):
    """Token de acesso entregue após login ou refresh."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (tipo do token OAuth2, não é senha)
    expira_em: datetime
    usuario: UsuarioSaida


class UsuarioCriar(BaseModel):
    """Login novo, criado junto com o funcionário (Equipe › Funcionários)."""

    model_config = ConfigDict(extra="forbid")

    nome: Nome
    email: EmailStr
    perfil: Perfil
    senha_inicial: Senha


class TrocarSenhaEntrada(BaseModel):
    """Troca de senha pelo próprio usuário."""

    senha_atual: str = Field(min_length=1, max_length=128)
    nova_senha: Senha


class RedefinirSenhaEntrada(BaseModel):
    """Senha nova definida pelo gerente para quem esqueceu a sua."""

    model_config = ConfigDict(extra="forbid")

    nova_senha: Senha
