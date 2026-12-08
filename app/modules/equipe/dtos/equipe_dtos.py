import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.equipe.models import Funcao
from app.modules.usuarios.dtos.usuario_dtos import Nome, Senha
from app.modules.usuarios.models import Perfil
from app.shared.campos import Telefone, texto


class AcessoEntrada(BaseModel):
    """Login de quem usa o sistema; a senha inicial só vale até o convite por e-mail (M16)."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    perfil: Perfil
    senha_inicial: Senha | None = None


class FuncionarioCriar(BaseModel):
    """Cadastro de funcionário; acesso ao sistema é opcional."""

    model_config = ConfigDict(extra="forbid")

    nome: Nome
    funcao: Funcao
    telefone: Telefone | None = None
    equipe_id: uuid.UUID | None = None
    acesso: AcessoEntrada | None = None


class FuncionarioAtualizar(BaseModel):
    """Alteração parcial; `acesso` nulo tira o login, ausente não mexe."""

    model_config = ConfigDict(extra="forbid")

    nome: Nome | None = None
    funcao: Funcao | None = None
    telefone: Telefone | None = None
    equipe_id: uuid.UUID | None = None
    acesso: AcessoEntrada | None = None
    ativo: bool | None = None

    @field_validator("nome", "funcao", "ativo")
    @classmethod
    def _sem_nulo(cls, valor: object) -> object:
        """Nome, função e situação não podem ser apagados."""
        if valor is None:
            raise ValueError("não pode ser vazio")
        return valor


class EquipeResumo(BaseModel):
    """Equipe como aparece ao lado de uma pessoa ou de uma obra."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str


class AcessoSaida(BaseModel):
    """Login da pessoa no sistema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    perfil: Perfil
    ativo: bool
    tem_foto: bool


class FuncionarioResumo(BaseModel):
    """Pessoa numa equipe, numa obra ou no "Quem fez"."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str = Field(validation_alias="nome_atual")
    funcao: Funcao
    ativo: bool


class FuncionarioSaida(FuncionarioResumo):
    """Funcionário na lista e na ficha."""

    telefone: str | None = Field(validation_alias="telefone_atual")
    equipe: EquipeResumo | None
    acesso: AcessoSaida | None = Field(validation_alias="usuario")
    de_montagem: bool
    criado_em: datetime


class EquipeEntrada(BaseModel):
    """Cadastro ou alteração de equipe: nome, pessoas e líder."""

    model_config = ConfigDict(extra="forbid")

    nome: texto(40, 2)
    membros: list[uuid.UUID] = Field(min_length=1, max_length=30)
    lider_id: uuid.UUID | None = None


class EquipeSaida(EquipeResumo):
    """Equipe com as pessoas ativas dela."""

    lider: FuncionarioResumo | None
    membros: list[FuncionarioResumo]
    ativo: bool


class PessoaDeMontagem(FuncionarioResumo):
    """Quem pode ir para uma obra, com a equipe em que está."""

    equipe: EquipeResumo | None
