import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.clientes.dtos.cliente_dtos import PessoaResumo
from app.modules.clientes.models import Origem
from app.modules.negociacoes.models import Etapa, MotivoPerda, TipoInteracao
from app.shared.campos import Telefone, texto
from app.shared.datas import hoje

Valor = Annotated[Decimal, Field(ge=0, le=Decimal("99999999.99"), decimal_places=2)]


class ClienteNovo(BaseModel):
    """Dados mínimos para cadastrar o cliente junto com a negociação."""

    model_config = ConfigDict(extra="forbid")

    nome: texto(200, 2)
    telefone: Telefone
    origem: Origem


class NegociacaoCriar(BaseModel):
    """Novo possível cliente: cliente já cadastrado ou um novo, e o que ele quer."""

    model_config = ConfigDict(extra="forbid")

    cliente_id: uuid.UUID | None = None
    cliente: ClienteNovo | None = None
    ambientes: texto(200)
    valor_estimado: Valor | None = None
    vendedor_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _um_cliente(self) -> Self:
        """Exige exatamente um: o cliente existente ou os dados do novo."""
        if (self.cliente_id is None) == (self.cliente is None):
            raise ValueError("Escolha um cliente cadastrado ou informe nome e telefone.")
        return self


class NegociacaoAtualizar(BaseModel):
    """Alteração de ambientes, valor ou vendedor."""

    model_config = ConfigDict(extra="forbid")

    ambientes: texto(200) | None = None
    valor_estimado: Valor | None = None
    vendedor_id: uuid.UUID | None = None


class MensagemConfigurador(BaseModel):
    """Mensagem do WhatsApp gerada pelo configurador 3D do site."""

    model_config = ConfigDict(extra="forbid")

    mensagem: texto(2000, 10)


class LeituraConfigurador(BaseModel):
    """O que foi lido da mensagem do configurador."""

    codigo: str
    movel: str | None
    itens: list[str]
    negociacao_id: uuid.UUID | None


class PedidoConfigurador(MensagemConfigurador):
    """Cria cliente e negociação a partir da mensagem do configurador."""

    nome: texto(200, 2)
    telefone: Telefone
    vendedor_id: uuid.UUID | None = None


class MudancaEtapa(BaseModel):
    """Mover a negociação no funil; perdido pede o motivo."""

    model_config = ConfigDict(extra="forbid")

    etapa: Etapa
    motivo: MotivoPerda | None = None
    detalhe: texto(500) | None = None

    @model_validator(mode="after")
    def _motivo_da_perda(self) -> Self:
        """Perdido exige o motivo para o relatório de perdas."""
        if self.etapa == Etapa.PERDIDO and self.motivo is None:
            raise ValueError("Escolha o motivo da perda.")
        return self


class InteracaoEntrada(BaseModel):
    """Contato feito com o cliente."""

    model_config = ConfigDict(extra="forbid")

    tipo: Literal[
        TipoInteracao.WHATSAPP, TipoInteracao.LIGACAO, TipoInteracao.VISITA, TipoInteracao.EMAIL
    ]
    nota: texto(1000)
    proximo_retorno: date | None = None

    @model_validator(mode="after")
    def _retorno_no_futuro(self) -> Self:
        """O próximo retorno não fica no passado."""
        if self.proximo_retorno and self.proximo_retorno < hoje():
            raise ValueError("O próximo retorno não pode ser no passado.")
        return self


class InteracaoSaida(BaseModel):
    """Contato ou mudança de etapa na linha do tempo."""

    id: uuid.UUID
    tipo: TipoInteracao
    nota: str
    proximo_retorno: date | None
    criado_em: datetime
    usuario_nome: str


class CartaoFunil(BaseModel):
    """Card do quadro de negociação."""

    id: uuid.UUID
    cliente_id: uuid.UUID
    cliente_nome: str
    etapa: Etapa
    ambientes: str
    valor: Decimal | None
    origem: Origem
    vendedor: PessoaResumo
    proximo_retorno: date | None
    etiqueta: Literal["retorno_atrasado", "retorno_hoje"] | None
    motivo_perda: MotivoPerda | None
    atualizado_em: datetime
    etapa_desde: datetime | None = None


class NegociacaoDetalhe(CartaoFunil):
    """Ficha lateral da negociação: contato, pedido do configurador e histórico."""

    telefone: str | None
    codigo_configurador: str | None
    pedido_configurador: str | None
    detalhe_perda: str | None
    interacoes: list[InteracaoSaida]
