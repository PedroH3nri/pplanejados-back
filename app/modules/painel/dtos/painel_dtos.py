"""Contratos de saída do painel: números do mês, funil, financeiro, produção, alertas e agenda."""

from datetime import date

from pydantic import BaseModel


class Comparado(BaseModel):
    """Valor do período atual e do período anterior de mesmo tamanho."""

    valor: float | None
    anterior: float | None
    quantidade: int = 0


class MesVendido(BaseModel):
    """Vendas fechadas num mês do ano corrente."""

    mes: int
    valor: float
    quantidade: int


class EtapaFunil(BaseModel):
    """Quantas negociações chegaram a uma etapa do funil."""

    etapa: str
    quantidade: int


class Fatia(BaseModel):
    """Parte do valor vendido, por origem do cliente."""

    origem: str
    valor: float
    percentual: float


class LinhaVendedor(BaseModel):
    """Resultado de um vendedor; margem só para quem vê custos."""

    nome: str
    vendido_mes: float
    em_negociacao: float
    conversao: float | None
    margem: float | None


class Margem(BaseModel):
    """Margem média das vendas de 90 dias e quantas ficaram abaixo da mínima."""

    media: float | None
    minima: float
    abaixo: int


class Comercial(BaseModel):
    """Bloco de vendas, para quem negocia (vendedor vê só a sua carteira)."""

    vendas_mes: Comparado
    ticket_medio: Comparado
    conversao: Comparado
    em_negociacao: Comparado
    tempo_de_venda: Comparado
    margem: Margem | None
    meses: list[MesVendido]
    funil: list[EtapaFunil]
    origens: list[Fatia]
    vendedores: list[LinhaVendedor] | None


class Semana(BaseModel):
    """Parcelas a vencer numa semana (segunda a domingo)."""

    inicio: date
    fim: date
    valor: float


class Financeiro(BaseModel):
    """Recebido no mês, a receber em 30 dias, atraso e previsão por semana."""

    recebido_mes: Comparado
    a_receber_30: Comparado
    atrasado: Comparado
    semanas: list[Semana]


class Producao(BaseModel):
    """Fila da marcenaria, montagens e qualidade da entrega."""

    ordens_abertas: int
    horas_na_fila: float
    montagens_abertas: int | None
    prazo_medio_dias: float | None
    no_prazo: int
    entregues: int
    nota_media: float | None


class Alerta(BaseModel):
    """Item de "Pede atenção", com a tela que resolve."""

    tipo: str
    texto: str
    destino: str


class Compromisso(BaseModel):
    """Compromisso da semana: passo de montagem ou retorno a um cliente."""

    dia: date
    tipo: str
    titulo: str
    detalhe: str
    onde: str
    quem: str
    destino: str


class PainelSaida(BaseModel):
    """Painel do usuário: cada bloco só vem para quem tem a ação correspondente."""

    hoje: date
    comercial: Comercial | None
    financeiro: Financeiro | None
    producao: Producao | None
    atencao: list[Alerta]
    agenda: list[Compromisso]
