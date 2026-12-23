"""Saída para a marcenaria e a marmoraria: ordem de produção, etiquetas, tampo e montagem."""

from app.modules.montador.dtos.projeto import Contrato


class EtapaProducao(Contrato):
    """Etapa da ordem de produção com o que fazer e as horas estimadas."""

    nome: str
    info: str
    horas: float


class Etiqueta(Contrato):
    """Etiqueta 100 × 50 mm da peça: código, medidas, material, chapa de origem, fita e usinagem."""

    n: int
    cod: str
    id: str
    el: str
    nome: str
    el_nome: str
    medidas: str
    material: str
    chapa: str
    fita: str
    lados_fita: list[str]
    usinagem: str


class Recorte(Contrato):
    """Recorte de cooktop ou cuba no tampo, com o centro medido da esquerda e da parede."""

    tipo: str
    w: float
    d: float
    cx: float
    cz: float


class PedidoPedra(Contrato):
    """Pedido de tampo para a marmoraria parceira: medidas, borda, rodabanca, recortes e notas."""

    el: str
    titulo: str
    largura: float
    profundidade: float
    espessura: float
    borda: str
    rodabanca: float
    ponta_esquerda_na_parede: bool
    ponta_direita_na_parede: bool
    recortes: list[Recorte]
    linhas: list[tuple[str, str]]
    notas: list[str]


class PecaPasso(Contrato):
    """Peça em chapa usada num passo da montagem (código da etiqueta e medidas)."""

    n: int
    cod: str
    id: str
    nome: str
    medidas: str


class PassoMontagem(Contrato):
    """Passo do plano de montagem: peças, dica, ferragens e ferramentas."""

    k: str
    titulo: str
    el: str
    el_nome: str
    ids: list[str]
    pecas: list[PecaPasso]
    dica: str
    ferragens: list[str]
    ferramentas: str


class Producao(Contrato):
    """Tudo o que sai para a produção a partir do cálculo do projeto."""

    etapas: list[EtapaProducao]
    horas: float
    etiquetas: list[Etiqueta]
    marmoraria: list[PedidoPedra]
    montagem: list[PassoMontagem]
