"""Contratos da Fábrica: ordens de produção, plano por móvel, marmoraria e retalhos."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from app.modules.montador.dtos.calculo import GrupoCorte, ItemFerragem, PecaCorte
from app.modules.montador.dtos.producao import EtapaProducao, Etiqueta, PassoMontagem, PedidoPedra
from app.modules.montador.dtos.projeto import Projeto


class MovelOrdem(BaseModel):
    """Móvel da ordem com quantidade, peças e horas."""

    item: int
    nome: str
    ambiente: str
    quantidade: int
    pecas: int
    horas: float


class ChapaComprar(BaseModel):
    """Chapa que falta no estoque para a ordem."""

    descricao: str
    quantidade: int


class OrdemSaida(BaseModel):
    """Cartão da ordem de produção na tela da Fábrica."""

    id: uuid.UUID
    codigo: str
    venda_id: uuid.UUID
    venda: str
    cliente: str
    vendedor: str
    etapa: int
    etapa_nome: str
    proxima_etapa: str | None
    horas: Decimal
    pecas: int
    entrega_prevista: date
    atrasada: bool
    chapas_reservadas: int
    retalhos_reservados: int
    moveis: list[MovelOrdem]
    a_comprar: list[ChapaComprar]
    marmoraria: int
    criado_em: datetime
    concluida_em: datetime | None


class ResumoProducao(BaseModel):
    """Indicadores da Fábrica."""

    ordens_abertas: int
    horas_na_fila: float
    chapas_reservadas: int
    retalhos_reservados: int
    chapas_a_comprar: int
    pecas: int


class VendaLiberada(BaseModel):
    """Venda com entrada paga esperando ir para a marcenaria."""

    id: uuid.UUID
    codigo: str
    cliente: str
    valor: Decimal
    criado_em: datetime


class PlanoMovel(BaseModel):
    """Tudo que a marcenaria precisa de um móvel: corte, ferragens, etiquetas e montagem."""

    item: int
    nome: str
    ambiente: str
    quantidade: int
    projeto: Projeto
    pecas: list[PecaCorte]
    plano: list[GrupoCorte]
    ferragens: list[ItemFerragem]
    etapas: list[EtapaProducao]
    etiquetas: list[Etiqueta]
    montagem: list[PassoMontagem]


class PlanoOrdem(BaseModel):
    """Planos dos móveis da ordem (sem custo nem preço)."""

    codigo: str
    moveis: list[PlanoMovel]


class MarmorariaSaida(BaseModel):
    """Pedido de tampo à marmoraria parceira."""

    id: uuid.UUID
    codigo: str
    ordem: str
    cliente: str
    titulo: str
    quantidade: int
    etapa: int
    etapa_nome: str
    proxima_etapa: str | None
    pedido: PedidoPedra
    criado_em: datetime
    instalado_em: datetime | None
