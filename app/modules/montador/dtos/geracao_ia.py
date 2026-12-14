"""Contratos da geração com IA: perguntas e planta na ida; arranjo e móveis na volta."""

import uuid
from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field

from app.modules.montador.dtos.ambientes import Estilo
from app.modules.montador.dtos.base import Contrato
from app.modules.montador.dtos.projeto import (
    ModeloAparelhoComum,
    RespostasComodo,
    TipoComodo,
    Trilho,
)

Texto = Annotated[str, Field(pattern=r"^[^<>\x00-\x08\x0b-\x1f]*$")]
Letra = Annotated[str, Field(pattern=r"^[A-Z]{1,2}$")]
Milimetros = Annotated[int, Field(ge=0, le=1_000_000)]
Faixa = tuple[Milimetros, Milimetros]
Posicao = Annotated[int, Field(ge=0, le=20_000)]
Medida = Annotated[int, Field(ge=1, le=20_000)]
MAX_MOVEIS = 8
MAX_ELEMENTOS = 40
MAX_ITENS_ATENDIDOS = 8


def _tudo_obrigatorio(schema: dict[str, Any]) -> None:
    """Esquema enviado à IA sem campo opcional nem discriminator (limites da saída estruturada).

    A API aceita no máximo 24 parâmetros opcionais por pedido; o padrão continua valendo na
    validação, mas a IA é obrigada a mandar todos os campos.
    """
    schema.pop("discriminator", None)
    if "properties" in schema:
        schema["required"] = list(schema["properties"])
    for valor in schema.get("properties", {}).values():
        if isinstance(valor, dict):
            valor.pop("discriminator", None)
            if isinstance(valor.get("items"), dict):
                valor["items"].pop("discriminator", None)


class _SaidaIa(Contrato):
    """Base do que a IA devolve: todos os campos obrigatórios no esquema enviado à API."""

    model_config = ConfigDict(json_schema_extra=_tudo_obrigatorio)


Coordenada = Annotated[float, Field(ge=-1_000_000, le=1_000_000)]
Unitario = Annotated[float, Field(ge=-1, le=1)]


class AberturaResumo(Contrato):
    """Porta, janela ou vão na parede, medido do canto esquerdo olhando de dentro."""

    tipo: Literal["porta", "correr", "janela", "vao"]
    inicio: Milimetros
    largura: Annotated[int, Field(gt=0, le=100_000)]
    lado: Literal["esq", "dir"] = "esq"
    abre: Literal["dentro", "fora"] = "dentro"


class ParedeResumo(Contrato):
    """Parede do cômodo com o que tem nela e os trechos livres para móvel baixo e alto."""

    letra: Letra
    comprimento: Annotated[int, Field(gt=0, le=1_000_000)]
    diagonal: bool
    aberturas: Annotated[list[AberturaResumo], Field(max_length=20)] = []
    pontos: Annotated[
        list[
            Literal[
                "tomada", "interruptor", "luz", "agua", "quente", "esgoto", "gas", "ar", "quadro"
            ]
        ],
        Field(max_length=9),
    ] = []
    livre_baixo: Annotated[list[Faixa], Field(max_length=20)] = []
    livre_alto: Annotated[list[Faixa], Field(max_length=20)] = []
    origem: tuple[Coordenada, Coordenada] | None = None
    direcao: tuple[Unitario, Unitario] | None = None
    para_dentro: tuple[Unitario, Unitario] | None = None


GEOMETRIA_DA_PAREDE = {"origem", "direcao", "para_dentro"}


class ResumoPlanta(Contrato):
    """Planta resumida que vai para a IA: só medidas, sem nada do cliente."""

    pe_direito: Annotated[int, Field(ge=1000, le=10_000)]
    paredes: Annotated[list[ParedeResumo], Field(min_length=3, max_length=40)]
    colunas: Annotated[int, Field(ge=0, le=50)] = 0


class OrigemComodo(Contrato):
    """Cômodo do orçamento de onde o montador foi aberto (o back busca o pedido do cliente)."""

    orcamento_id: uuid.UUID
    comodo_id: uuid.UUID


class MovelArranjo(_SaidaIa):
    """Móvel do arranjo: parede, trecho, volume, altura do chão, intenção e o que ele atende."""

    nome: Annotated[Texto, Field(min_length=1, max_length=60)]
    parede: Letra
    inicio_mm: Milimetros
    largura_mm: Annotated[int, Field(ge=150, le=20_000)]
    altura_mm: Annotated[int, Field(ge=100, le=10_000)]
    profundidade_mm: Annotated[int, Field(ge=18, le=3_000)]
    altura_do_chao_mm: Annotated[int, Field(ge=0, le=5_000)] = 0
    intencao: Annotated[Texto, Field(min_length=1, max_length=400)]
    porque: Annotated[Texto, Field(max_length=200)] = ""
    atende: Annotated[
        list[Annotated[Texto, Field(max_length=60)]], Field(max_length=MAX_ITENS_ATENDIDOS)
    ] = []
    papel: Literal["focal", "apoio"] = "apoio"


Recurso = Literal[
    "ripado", "led", "metalon", "vidro", "palhinha", "shaker", "contraste", "nicho_escuro",
    "pedra", "espelho",
]  # fmt: skip


class AssinaturaIa(_SaidaIa):
    """Detalhe que se repete nos móveis do cômodo e dá a cara do projeto."""

    recurso: Recurso
    como: Annotated[Texto, Field(min_length=1, max_length=400)]


class ConceitoIa(_SaidaIa):
    """Linguagem do cômodo, antes dos móveis: materiais, linhas, módulo, foco e assinaturas."""

    ideia: Annotated[Texto, Field(min_length=1, max_length=800)]
    material_base: Annotated[Texto, Field(max_length=200)]
    material_destaque: Annotated[Texto, Field(max_length=200)]
    material_apoio: Annotated[Texto, Field(max_length=200)] = ""
    linha_base_mm: Annotated[int, Field(ge=0, le=400)]
    linha_meio_mm: Annotated[int, Field(ge=300, le=1600)]
    linha_topo_mm: Annotated[int, Field(ge=1000, le=10_000)]
    modulo_mm: Annotated[int, Field(ge=300, le=1000)]
    ponto_focal: Annotated[Texto, Field(min_length=1, max_length=200)]
    assinaturas: Annotated[list[AssinaturaIa], Field(min_length=1, max_length=3)]
    evitar: Annotated[list[Annotated[Texto, Field(max_length=300)]], Field(max_length=4)] = []


class ArranjoIa(_SaidaIa):
    """Arranjo do cômodo devolvido pela IA: um resumo e os móveis, ainda sem elementos."""

    resumo: Annotated[Texto, Field(max_length=300)] = ""
    moveis: Annotated[list[MovelArranjo], Field(max_length=MAX_MOVEIS)]


class Contexto(Contrato):
    """O que vai junto em toda chamada: planta, tipo, estilo, respostas e o cômodo de origem."""

    planta: ResumoPlanta
    tipo: TipoComodo
    estilo: Estilo
    respostas: RespostasComodo
    origem: OrigemComodo | None = None


class PedidoArranjo(Contexto):
    """Pedido do arranjo; com 'corrige' é a correção do mesmo pedido (não gasta o limite)."""

    ajuste: Annotated[Texto, Field(max_length=500)] = ""
    anterior: ArranjoIa | None = None
    avisos: Annotated[list[Annotated[Texto, Field(max_length=200)]], Field(max_length=20)] = []
    corrige: Annotated[int, Field(ge=1)] | None = None


class RespostaArranjo(Contrato):
    """Arranjo conferido, o id da geração (para compor os móveis) e o que foi descartado."""

    geracao_id: int
    arranjo: ArranjoIa
    descartados: list[str]
    modelo: str
    restantes_hoje: int
    avisos: list[str] = []
    conceito: ConceitoIa | None = None


ESPESSURA_PORTA = 18
_EIXO_DA_BARRA = {"horizontal": "L", "vertical": "A", "profundidade": "P"}


class _Bloco(_SaidaIa):
    """Caixa envolvente do elemento dentro do móvel: x da esquerda, y de baixo, z da parede."""

    x: Posicao = 0
    y: Posicao = 0
    z: Posicao = 0
    L: Medida
    A: Medida
    P: Medida


class CaixaIa(_Bloco):
    """Caixa em chapa: divisórias, prateleiras, rodapé, portas e frente."""

    tipo: Literal["caixa"]
    divisorias: Annotated[int, Field(ge=0, le=10)] = 0
    prateleiras: Annotated[int, Field(ge=0, le=20)] = 0
    rodape: Annotated[int, Field(ge=0, le=300)] = 0
    portas: Annotated[int, Field(ge=0, le=8)] = 0
    abertura: Literal["giro", "correr"] = "giro"
    abre_para_cima: bool = False
    folha: Literal["chapa", "vidro", "espelho"] = "chapa"
    frente: Literal["lisa", "shaker"] = "lisa"
    miolo: Literal["chapa", "palhinha", "vidro", "perfurado"] = "chapa"
    led: bool = False
    personalidade: bool = False
    interno: Annotated[str, Field(max_length=200)] = ""


class NichoIa(_Bloco):
    """Caixa aberta, sem portas."""

    tipo: Literal["nicho"]
    divisorias: Annotated[int, Field(ge=0, le=10)] = 0
    prateleiras: Annotated[int, Field(ge=0, le=20)] = 0
    fundo_escuro: bool = False
    led: bool = False
    personalidade: bool = False


class GaveteiroIa(_Bloco):
    """Caixa com gavetas."""

    tipo: Literal["gaveteiro"]
    gavetas: Annotated[int, Field(ge=1, le=8)]
    rodape: Annotated[int, Field(ge=0, le=300)] = 0
    frente: Literal["lisa", "shaker"] = "lisa"
    trilho: Trilho = "telescopico"


class GavetasIa(_Bloco):
    """Gavetas dentro do vão de um nicho já montado (o bloco é o vão por dentro das chapas)."""

    tipo: Literal["gavetas"]
    gavetas: Annotated[int, Field(ge=1, le=8)]
    frente: Literal["lisa", "shaker"] = "lisa"
    trilho: Trilho = "telescopico"


class PortaIa(_SaidaIa):
    """Porta avulsa na frente do vão de um nicho já montado; 18 mm de espessura."""

    tipo: Literal["porta"]
    x: Posicao = 0
    y: Posicao = 0
    z: Posicao = 0
    L: Medida
    A: Medida
    lado: Literal["esquerda", "direita", "cima"] = "direita"
    folha: Literal["chapa", "vidro", "espelho"] = "chapa"
    frente: Literal["lisa", "shaker"] = "lisa"
    miolo: Literal["chapa", "palhinha", "vidro", "perfurado"] = "chapa"
    personalidade: bool = False

    @property
    def P(self) -> int:  # noqa: N802
        """Espessura da porta, no eixo da profundidade."""
        return ESPESSURA_PORTA


class PainelIa(_Bloco):
    """Chapa: lateral (espessura em L), deitada (em A) ou de frente (em P); ripada ou de pedra."""

    tipo: Literal["painel"]
    orient: Literal["lateral", "horizontal", "vertical"]
    cor: Literal["frente", "interno", "contraste"] = "interno"
    ripado: bool = False
    pedra: bool = False
    personalidade: bool = False
    cuba: Literal["nenhum", "simples", "dupla"] = "nenhum"
    cooktop: Literal[0, 4, 5] = 0


class MetalonIa(_Bloco):
    """Estrutura de tubo de metalon com prateleiras, de piso ou suspensa."""

    tipo: Literal["metalon"]
    prateleiras: Annotated[int, Field(ge=1, le=10)] = 3
    prateleira_de_vidro: bool = False
    suspenso: bool = False
    portas: Annotated[int, Field(ge=0, le=4)] = 0


class BarraIa(_SaidaIa):
    """Tubo de metalon solto: comprimento na orientação e seção quadrada do tubo."""

    tipo: Literal["barra"]
    x: Posicao = 0
    y: Posicao = 0
    z: Posicao = 0
    comprimento: Medida
    orient: Literal["horizontal", "vertical", "profundidade"] = "horizontal"
    tubo: Literal[20, 25, 30, 40] = 30

    def _medida(self, eixo: str) -> int:
        """Medida no eixo: o comprimento no da orientação, o tubo nos outros."""
        return self.comprimento if _EIXO_DA_BARRA[self.orient] == eixo else self.tubo

    @property
    def L(self) -> int:  # noqa: N802
        """Largura ocupada."""
        return self._medida("L")

    @property
    def A(self) -> int:  # noqa: N802
        """Altura ocupada."""
        return self._medida("A")

    @property
    def P(self) -> int:  # noqa: N802
        """Profundidade ocupada."""
        return self._medida("P")


class PesIa(_Bloco):
    """Quatro pés palito embaixo de um módulo."""

    tipo: Literal["pes"]


class AparelhoIa(_Bloco):
    """Eletrodoméstico ou objeto da casa, só como volume de referência."""

    tipo: Literal["aparelho"]
    ap: ModeloAparelhoComum
    chaise: Literal["nenhuma", "esquerda", "direita"] = "nenhuma"


ElementoIa = Annotated[
    CaixaIa
    | NichoIa
    | GaveteiroIa
    | GavetasIa
    | PortaIa
    | PainelIa
    | MetalonIa
    | BarraIa
    | PesIa
    | AparelhoIa,
    Field(discriminator="tipo"),
]


class ComposicaoIa(_SaidaIa):
    """Composição de um móvel devolvida pela IA: os elementos e uma observação curta."""

    elementos: Annotated[list[ElementoIa], Field(max_length=MAX_ELEMENTOS)]
    observacao: Annotated[Texto, Field(max_length=200)] = ""


TipoElemento = Literal[
    "caixa",
    "nicho",
    "gaveteiro",
    "gavetas",
    "porta",
    "painel",
    "metalon",
    "barra",
    "pes",
    "aparelho",
]


class ElementoCompactoIa(_SaidaIa):
    """Elemento como a IA escreve: tipo, caixa envolvente e só as opções que fogem do padrão.

    Um tipo só, sem união, mantém a gramática da saída estruturada pequena; o sistema expande
    cada um no elemento completo (ElementoIa) e descarta o que não validar.
    """

    tipo: TipoElemento
    x: Posicao
    y: Posicao
    z: Posicao
    L: Medida
    A: Medida
    P: Medida
    opcoes: Annotated[Texto, Field(max_length=300)] = ""


class ComposicaoCompactaIa(_SaidaIa):
    """Composição de um móvel no formato compacto que a IA devolve."""

    elementos: Annotated[list[ElementoCompactoIa], Field(max_length=MAX_ELEMENTOS)]
    observacao: Annotated[Texto, Field(max_length=200)] = ""


class PedidoComposicao(Contexto):
    """Pedido da composição de um móvel do arranjo guardado; com a tentativa anterior e avisos."""

    anterior: ComposicaoIa | None = None
    avisos: Annotated[list[Annotated[Texto, Field(max_length=200)]], Field(max_length=20)] = []


class RespostaComposicao(Contrato):
    """Elementos conferidos (no formato do projeto, posição dentro do móvel) e os problemas."""

    elementos: list[dict]
    problemas: list[str]
    observacao: str
    composicao: ComposicaoIa
    avisos: list[str] = []


class CriticaIa(_SaidaIa):
    """Leitura do marceneiro do estilo sobre uma geração: o que reforça e o que é novo."""

    resumo: Annotated[Texto, Field(max_length=2000)]
    reforca: Annotated[list[Annotated[int, Field(ge=1)]], Field(max_length=3)]
    novas: Annotated[
        list[Annotated[Texto, Field(min_length=10, max_length=600)]], Field(max_length=3)
    ]


class LicaoEstilo(Contrato):
    """Lição do caderno do marceneiro, como a tela mostra."""

    id: int
    estilo_id: str
    texto: str
    estado: Literal["candidata", "ativa", "recusada", "arquivada"]
    vezes: int
