import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, model_validator

from app.modules.clientes.models import Origem, TipoPessoa
from app.modules.negociacoes.models import Etapa
from app.shared.campos import Cep, Telefone, Uf, texto
from app.shared.documentos import cnpj_valido, cpf_valido, so_digitos


def _documento(valor: str | None) -> str | None:
    """Guarda só os dígitos do CPF/CNPJ; vazio vira nulo."""
    if valor is None:
        return None
    return so_digitos(valor) or None


Documento = Annotated[str | None, AfterValidator(_documento)]


def conferir_documento(tipo: TipoPessoa | None, documento: str | None) -> None:
    """Confere CPF para pessoa física e CNPJ para empresa."""
    if documento is None or tipo is None:
        return
    valido = cpf_valido(documento) if tipo == TipoPessoa.PF else cnpj_valido(documento)
    if not valido:
        raise ValueError("CPF inválido" if tipo == TipoPessoa.PF else "CNPJ inválido")


class EnderecoCriar(BaseModel):
    """Endereço de obra."""

    model_config = ConfigDict(extra="forbid")

    apelido: texto(60) | None = None
    cep: Cep
    logradouro: texto(200)
    numero: texto(20)
    complemento: texto(100) | None = None
    bairro: texto(100)
    cidade: texto(100)
    uf: Uf


class EnderecoAtualizar(BaseModel):
    """Alteração parcial de um endereço de obra."""

    model_config = ConfigDict(extra="forbid")

    apelido: texto(60) | None = None
    cep: Cep | None = None
    logradouro: texto(200) | None = None
    numero: texto(20) | None = None
    complemento: texto(100) | None = None
    bairro: texto(100) | None = None
    cidade: texto(100) | None = None
    uf: Uf | None = None


class EnderecoSaida(BaseModel):
    """Endereço de obra completo."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    apelido: str | None
    cep: str
    logradouro: str
    numero: str
    complemento: str | None
    bairro: str
    cidade: str
    uf: str


class ClienteCriar(BaseModel):
    """Cadastro de cliente."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoPessoa = TipoPessoa.PF
    nome: texto(200, 2)
    documento: Documento = None
    telefone: Telefone
    email: EmailStr | None = None
    origem: Origem
    vendedor_id: uuid.UUID | None = None
    consentimento_contato: bool = False
    endereco: EnderecoCriar | None = None

    @model_validator(mode="after")
    def _checar_documento(self) -> Self:
        """Valida o documento conforme o tipo de pessoa."""
        conferir_documento(self.tipo, self.documento)
        return self


class ClienteAtualizar(BaseModel):
    """Alteração parcial de cliente."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoPessoa | None = None
    nome: texto(200, 2) | None = None
    documento: Documento = None
    telefone: Telefone | None = None
    email: EmailStr | None = None
    origem: Origem | None = None
    vendedor_id: uuid.UUID | None = None
    consentimento_contato: bool | None = None


class SituacaoCliente(enum.StrEnum):
    """Filtro da lista pela situação comercial do cliente."""

    SEM_NEGOCIACAO = "sem_negociacao"
    EM_NEGOCIACAO = "em_negociacao"
    VENDA_FECHADA = "venda_fechada"
    NEGOCIACAO_PERDIDA = "negociacao_perdida"


class PessoaResumo(BaseModel):
    """Nome e id de quem atende."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str


class ClienteResumo(BaseModel):
    """Linha da lista de clientes (sem documento nem endereço completo)."""

    id: uuid.UUID
    tipo: TipoPessoa
    nome: str
    telefone: str | None
    bairro: str | None
    cidade: str | None
    origem: Origem
    situacao: str
    ultimo_contato: date | None
    vendedor: PessoaResumo
    atualizado_em: datetime


class NegociacaoDoCliente(BaseModel):
    """Negociação resumida na ficha do cliente."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ambientes: str
    codigo_configurador: str | None
    valor_estimado: Decimal | None
    etapa: Etapa


class ClienteDetalhe(ClienteResumo):
    """Ficha do cliente, com documento, endereços e negociações."""

    documento: str | None
    email: str | None
    consentimento_contato_em: datetime | None
    criado_em: datetime
    enderecos: list[EnderecoSaida]
    negociacoes: list[NegociacaoDoCliente]


class EventoCliente(BaseModel):
    """Item do histórico do cliente."""

    texto: str
    quando: datetime
    usuario_nome: str | None
