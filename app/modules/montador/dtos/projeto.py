"""Contrato do projeto do montador: ambiente, móveis e elementos, no formato salvo em JSONB."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.modules.montador.dtos.base import Contrato, Identificador
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.dtos.planta import Planta

VERSAO_ESQUEMA = 1
MEDIDA_MAXIMA = 20_000
POSICAO_MAXIMA = 50_000

Medida = Annotated[float, Field(gt=0, le=MEDIDA_MAXIMA)]
Posicao = Annotated[float, Field(ge=-POSICAO_MAXIMA, le=POSICAO_MAXIMA)]
Altura = Annotated[float, Field(ge=0, le=POSICAO_MAXIMA)]
Espessura = Annotated[float, Field(gt=0, le=100)]
Raio = Annotated[float, Field(ge=0, le=1500)]
NomeCurto = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^<>\x00-\x1f]*$")]


class ElementoBase(Contrato):
    """Campos comuns a todo elemento: identificação, móvel, medidas, posição e giro."""

    id: Identificador
    movel: Identificador | None = None
    largura: Medida = Field(alias="L")
    altura: Medida = Field(alias="A")
    profundidade: Medida = Field(alias="P")
    x: Posicao = 0
    y: Altura = 0
    z: Posicao = 0
    rot: Literal[0, 90, 180, 270] = 0
    componente: Identificador | None = Field(None, alias="comp")
    bloco: Identificador | None = None
    grupo: Identificador | None = None
    nome: NomeCurto | None = None
    # peça da bicama: sentido em que ela sai (1 ou -1 no eixo do móvel) e se está puxada
    bicama: Literal[-1, 1] | None = None
    aberta: bool = False
    # peça fechada (cama, bicama, criado atrás da cabeceira): o mapa dos vãos não monta nela
    sem_vao: bool = Field(False, alias="semVao")


class FormaL(Contrato):
    """Perna da chapa em L: no começo ou no fim, largura w, da frente até a profundidade p."""

    lado: Literal["ini", "fim"]
    largura: Medida = Field(alias="w")
    profundidade: Medida = Field(alias="p")


class Painel(ElementoBase):
    """Chapa avulsa (lateral, deitada, de frente ou inclinada), lisa ou ripada."""

    tipo: Literal["painel"]
    orient: Literal["lateral", "horizontal", "vertical", "inclinada"]
    # graus da chapa inclinada: positivo sobe para a direita; nela, L é o comprimento da chapa
    ang: Annotated[float, Field(ge=-85, le=85)] = 45
    espessura: Espessura = Field(alias="e")
    mat: Literal["mdf", "mdp", "compensado", "hdf", "pedra"] = "mdf"
    papel: (
        Literal["divisoria", "prateleira", "fundo", "porta", "lateral", "base", "tampo", "rodape"]
        | None
    ) = None
    raio: Raio = 0
    cantos: Literal["todos", "frente", "cima"] = "todos"
    solta: bool = False
    # uma das duas chapas cruzadas do nicho em X (encaixe a meia madeira)
    xis: bool = False
    espaco_minimo: Annotated[float, Field(ge=60, le=3000)] | None = Field(None, alias="espMin")
    ripado: bool = False
    ripa_largura: Annotated[float, Field(gt=0, le=300)] = Field(40, alias="ripaL")
    ripa_vao: Annotated[float, Field(ge=0, le=300)] = Field(20, alias="ripaV")
    ripa_profundidade: Annotated[float, Field(gt=0, le=100)] = Field(25, alias="ripaP")
    pedra: Identificador | None = None
    borda: Literal["reta", "boleada", "saia"] = "reta"
    rodabanca: Literal[0, 70, 80, 100] = 0
    cooktop: Literal[0, 4, 5] = 0
    cooktop_x: Posicao | None = Field(None, alias="cooktopX")
    cooktop_z: Posicao | None = Field(None, alias="cooktopZ")
    inducao: bool = False
    cuba: Literal["nenhum", "simples", "dupla", "banho", "tanque", "tanquep"] = "nenhum"
    cuba_x: Posicao | None = Field(None, alias="cubaX")
    cuba_z: Posicao | None = Field(None, alias="cubaZ")
    cuba_largura: Annotated[float, Field(ge=100, le=1500)] | None = Field(None, alias="cubaW")
    cuba_fundo: Annotated[float, Field(ge=100, le=800)] | None = Field(None, alias="cubaD")
    forma_l: FormaL | None = Field(None, alias="formaL")

    @model_validator(mode="after")
    def checar_pedra(self) -> Self:
        """Pedra só no tampo deitado, com a pedra escolhida; recortes só em tampo deitado."""
        if self.mat == "pedra" and (self.orient != "horizontal" or not self.pedra):
            raise ValueError("pedra só em tampo deitado e com a pedra escolhida")
        if (self.cooktop or self.cuba != "nenhum") and self.orient != "horizontal":
            raise ValueError("recorte de cooktop ou cuba só em tampo deitado")
        if self.solta and (self.orient != "horizontal" or self.papel != "prateleira"):
            raise ValueError("só prateleira deitada pode ser solta (conteúdo do módulo)")
        if self.forma_l and self.orient != "horizontal":
            raise ValueError("chapa em L só deitada")
        if self.inducao and not self.cooktop:
            raise ValueError("indução só em tampo com cooktop")
        return self


class ItemInterno(Contrato):
    """Interno de uma coluna da caixa: cabideiros, gaveteiro interno, prateleiras ou sapateira."""

    tipo: Literal[
        "cabideiro_longo",
        "cabideiro_curto",
        "cabideiro_duplo",
        "cabideiro_gaveteiro",
        "prateleiras",
        "sapateira",
    ]
    n: Annotated[int, Field(ge=0, le=20)] = 0
    gavetas: Annotated[int, Field(ge=1, le=4)] = 3


class CaixaBase(ElementoBase):
    """Corpo em chapa com laterais, base, tampo, divisórias, prateleiras, rodapé e fundo."""

    espessura: Espessura = Field(alias="e")
    divisorias: Annotated[int, Field(ge=0, le=10)] = Field(0, alias="D")
    prateleiras: Annotated[int, Field(ge=0, le=20)] = Field(0, alias="N")
    rodape: Annotated[float, Field(ge=0, le=300)] = Field(0, alias="R")
    fundo: bool = True
    raio: Raio = 0
    led: Literal["nenhum", "prateleiras", "laterais", "embaixo"] | None = None
    led_cor: Literal["quente", "neutra"] = Field("quente", alias="ledCor")
    led_acionamento: Literal["interruptor", "sensor", "toque"] = Field(
        "interruptor", alias="ledAcion"
    )
    mat_caixa: Literal["mdf", "mdp", "compensado"] = Field("mdf", alias="matCaixa")
    travessas: bool = False
    interno: Annotated[list[ItemInterno], Field(max_length=11)] | None = None
    medida_total: bool = Field(False, alias="medidaTotal")

    @model_validator(mode="after")
    def checar_minimo_fisico(self) -> Self:
        """Exige espaço para as chapas: largura e altura maiores que as espessuras somadas."""
        if self.largura <= (2 + self.divisorias) * self.espessura:
            raise ValueError("largura menor que as laterais e divisórias somadas")
        if self.altura <= self.rodape + (2 + self.prateleiras) * self.espessura:
            raise ValueError("altura menor que base, tampo, prateleiras e rodapé somados")
        if self.interno and len(self.interno) > self.divisorias + 1:
            raise ValueError("interno com mais itens que colunas")
        return self


class ConfigPorta(Contrato):
    """Como uma porta abre: lado, dobradiças de caneco, folha e pistão do basculante."""

    lado: Literal["esquerda", "direita", "cima"] | None = None
    dobradicas: Annotated[int, Field(ge=0, le=8)] | None = Field(None, alias="dob")
    tipo_dobradica: Literal["reta", "curva", "supercurva"] = Field("reta", alias="tipoDob")
    angulo: Literal[110, 165] = 110
    amortecedor: bool = Field(True, alias="amort")
    folha: Literal["chapa", "vidro", "espelho"] = "chapa"
    pistao: bool = True
    # altura de cada dobradiça, da base da porta: só quando a distribuição padrão cairia numa chapa
    alturas_dobradicas: (
        Annotated[list[Annotated[float, Field(ge=0, le=6000)]], Field(max_length=8)] | None
    ) = Field(None, alias="alturasDob")


Modelo = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
Trilho = Literal["telescopico", "oculto"]


class Acabamento(Contrato):
    """Frente lisa ou com moldura (modelo do cadastro ou shaker antigo) e o puxador."""

    frente: Literal["lisa", "shaker"] = "lisa"
    moldura_modelo: Identificador | None = Field(None, alias="molModelo")
    modelo_moldura: ModeloMoldura | None = Field(None, alias="modeloMoldura")
    moldura_largura: Literal[50, 65, 80] = Field(65, alias="molLarg")
    moldura_rebaixo: Literal[3, 4, 6] = Field(4, alias="molProf")
    moldura_perfil: Literal["reto", "chanfrado", "boleado"] = Field("reto", alias="molPerfil")
    miolo: Literal["chapa", "palhinha", "vidro", "perfurado"] = Field("chapa", alias="molMiolo")
    furo: Annotated[float, Field(ge=3, le=10)] | None = Field(None, alias="furoD")
    passo_furo: Annotated[float, Field(ge=5, le=30)] | None = Field(None, alias="furoPasso")
    puxador: Modelo | None = Field(None, alias="puxModelo")


class Frentes(Acabamento):
    """Campos das portas: material e acabamento."""

    mat_portas: Literal["mdf", "mdp", "compensado"] = Field("mdf", alias="matPortas")


class Caixa(CaixaBase, Frentes):
    """Caixa em chapa com portas de giro (dobradiças) ou de correr (2 a 4)."""

    tipo: Literal["caixa"]
    portas: Annotated[int, Field(ge=0, le=8)] = Field(0, alias="n")
    abertura: Literal["giro", "correr"] = "giro"
    config_portas: Annotated[list[ConfigPorta], Field(max_length=8)] = Field([], alias="cfgPortas")
    folhas_correr: Annotated[list[Literal["mdf", "vidro"]], Field(max_length=4)] = Field(
        [], alias="folhasCorrer"
    )
    # lava-louças de embutir: sem corpo de MDF, só a frente presa na porta da máquina e o rodapé
    embutido: Literal["lavalouca"] | None = None

    @model_validator(mode="after")
    def checar_portas(self) -> Self:
        """Porta de correr vai de 2 a 4 folhas; a configuração não passa do número de portas."""
        if self.abertura == "correr" and not 2 <= self.portas <= 4:
            raise ValueError("porta de correr precisa de 2 a 4 folhas")
        if len(self.config_portas) > max(self.portas, 0):
            raise ValueError("há mais configurações de porta que portas")
        return self

    @model_validator(mode="after")
    def checar_embutido(self) -> Self:
        """A lava-louças embutida tem uma frente só, vão de 440 a 640 mm e nada por dentro."""
        if not self.embutido:
            return self
        if self.portas != 1 or self.abertura != "giro" or self.raio:
            raise ValueError("lava-louças embutida leva uma frente reta só")
        if self.divisorias or self.prateleiras or self.interno:
            raise ValueError("lava-louças embutida não tem divisória, prateleira nem interno")
        if not 440 <= self.largura <= 640 or not 700 <= self.altura - self.rodape <= 850:
            raise ValueError("vão da lava-louças: 440 a 640 mm de largura e 700 a 850 mm de altura")
        if self.profundidade < 550:
            raise ValueError("lava-louças embutida pede 550 mm de profundidade")
        return self


class Porta(ElementoBase, Frentes):
    """Porta de giro avulsa, colocada na frente de um vão de chapas."""

    tipo: Literal["porta"]
    profundidade: Medida | None = Field(None, alias="P")
    espessura: Espessura = Field(18, alias="e")
    portas: Literal[1] = Field(1, alias="n")
    rodape: Literal[0] = Field(0, alias="R")
    config_portas: Annotated[list[ConfigPorta], Field(max_length=1)] = Field([], alias="cfgPortas")


class GavetasBase(Acabamento):
    """Gavetas no padrão de mercado: quantidade, trilho e material das frentes."""

    gavetas: Annotated[int, Field(ge=1, le=8)] = Field(alias="G")
    trilho: Trilho = "telescopico"
    mat_frentes: Literal["mdf", "mdp", "compensado"] = Field("mdf", alias="matFrentes")
    fundo_gav: Literal["hdf3", "mdf6", "mdf15"] = Field("mdf6", alias="fundoGav")
    canal_prof: int | None = Field(None, ge=4, le=10, alias="canalProf")
    canal_alt: int | None = Field(None, ge=5, le=30, alias="canalAlt")


class Gaveteiro(CaixaBase, GavetasBase):
    """Caixa com gavetas no lugar das portas."""

    tipo: Literal["gaveteiro"]
    sifao: bool = False


class Gavetas(ElementoBase, GavetasBase):
    """Gavetas com trilhos dentro de um vão de chapas, sem caixa externa."""

    tipo: Literal["gavetas"]
    espessura: Espessura = Field(18, alias="e")
    interna: bool = False
    bandeja: bool = False
    frente_x0: Posicao = Field(alias="fx0")
    frente_x1: Posicao = Field(alias="fx1")
    frente_y0: Posicao = Field(alias="fy0")
    frente_y1: Posicao = Field(alias="fy1")

    @model_validator(mode="after")
    def checar_frente(self) -> Self:
        """A frente sobreposta precisa ter largura e altura."""
        if self.frente_x1 <= self.frente_x0 or self.frente_y1 <= self.frente_y0:
            raise ValueError("frente das gavetas sem largura ou altura")
        return self

    @model_validator(mode="after")
    def checar_bandeja(self) -> Self:
        """Prateleira deslizante fica atrás da porta e precisa de espaço para a corrediça."""
        if not self.bandeja:
            return self
        if not self.interna or self.trilho != "telescopico":
            raise ValueError("prateleira deslizante é interna, com corrediça telescópica")
        if self.largura < 200 or self.profundidade < 260 or self.altura / self.gavetas < 120:
            raise ValueError("vão pequeno para as prateleiras deslizantes")
        return self


class Nicho(CaixaBase):
    """Caixa aberta, sem portas e sem rodapé por padrão."""

    tipo: Literal["nicho"]
    portas: Literal[0] = Field(0, alias="n")
    nicho_escuro: bool = Field(False, alias="nichoEscuro")


class Metalon(ElementoBase):
    """Estrutura em tubo de metalon de piso ou suspensa no teto, com prateleiras e portas."""

    tipo: Literal["metalon"]
    espessura: Espessura = Field(alias="e")
    prateleiras: Annotated[int, Field(ge=0, le=20)] = Field(0, alias="N")
    tubo: Annotated[float, Field(ge=15, le=60)] = 30
    mat_prat: Literal["mdf", "vidro"] = Field("mdf", alias="matPrat")
    suspenso: bool = False
    prats: Annotated[int, Field(ge=1, le=10)] = 3
    vao_prat: Annotated[float, Field(gt=0, le=2000)] = Field(350, alias="vaoPrat")
    fundo_met: bool = Field(False, alias="fundoMet")
    portas_met: Annotated[int, Field(ge=0, le=4)] = Field(0, alias="portasMet")
    folha_met: Literal["vidro", "chapa"] = Field("vidro", alias="folhaMet")
    pendurado: bool = False

    @model_validator(mode="after")
    def checar_minimo_fisico(self) -> Self:
        """Exige que os tubos caibam na largura, na altura e na profundidade."""
        if min(self.largura, self.profundidade) <= 2 * self.tubo:
            raise ValueError("largura ou profundidade menor que dois tubos")
        if self.altura <= 100 + self.tubo + self.espessura:
            raise ValueError("altura menor que o primeiro nível da estrutura")
        return self


class Barra(ElementoBase):
    """Barra avulsa de tubo quadrado de metalon, para montar a estrutura peça por peça."""

    tipo: Literal["barra"]
    altura: Medida | None = Field(None, alias="A")
    profundidade: Medida | None = Field(None, alias="P")
    orient: Literal["horizontal", "vertical", "profundidade"] = "horizontal"
    tubo: Literal[20, 22, 25, 30, 40] = 30


ModeloAparelhoComum = Literal[
    "geladeira",
    "fogao",
    "forno",
    "micro",
    "coifa",
    "lavalouca",
    "lavadora",
    "coifailha",
    "banqueta",
    "pendente",
    "vinhos",
    "barra",
    "tv",
    "sofa",
    "parede",
    "tapete",
    "cama",
    "beliche",
    "cuba",
    "cubadupla",
    "churrasqueira",
    "frigobar",
    "adega",
    "cafeteira",
    "mesa",
    "cadeira",
    "secadora",
    "tanque",
    "varal",
    "tabua",
    "vaso",
    "box",
    "toalheiro",
    "espelho",
    "poltrona",
    "mesacentro",
    "mesalateral",
    "cadeiraescritorio",
    "monitor",
    "luminaria",
    "ar",
    "cortina",
]
ModeloAparelho = Literal[
    ModeloAparelhoComum,
    "abajur",
    "apoiomesa",
    "aquecedor",
    "boxbanho",
    "cesto",
    "volume",
    "estofado",
    "cadeirahome",
    "cubabanho",
    "cubamodelo",
    "espelhobanho",
    "impressora",
    "lavadoratopo",
    "ledbarra",
    "luminariamesa",
    "monitorhome",
    "ripadoparede",
    "tanquefrente",
    "teclado",
    "vasobanho",
]


class NichoDoEspelho(Contrato):
    """Nicho embutido ao lado do espelho do banheiro, com LED opcional."""

    x: Posicao
    largura: Medida = Field(alias="L")
    y: Altura
    altura: Medida = Field(alias="A")
    led: bool = False


class Aparelho(ElementoBase):
    """Eletrodoméstico ou objeto da casa: só volume de referência, fora do corte e do preço."""

    tipo: Literal["aparelho"]
    ap: ModeloAparelho
    raio: Raio = 0
    escuro: bool = False
    chamine: bool = False
    domo: bool = False
    colunas: Annotated[int, Field(ge=1, le=20)] = Field(5, alias="cols")
    linhas: Annotated[int, Field(ge=1, le=20)] = Field(3, alias="rows")
    divisoria: Annotated[float, Field(ge=0, le=60)] | None = Field(None, alias="div")
    vazias: Annotated[list[Annotated[int, Field(ge=0, le=400)]], Field(max_length=400)] = []
    colmeia: bool = True
    xis: bool = False
    chaise: Literal["nenhuma", "esquerda", "direita"] = "nenhuma"
    prof_assento: Annotated[float, Field(gt=0, le=3000)] | None = Field(None, alias="profAss")
    chaise_largura: Annotated[float, Field(gt=0, le=5000)] | None = Field(None, alias="chaiseL")
    couro: bool = False
    rev: Literal["tijolo", "cimento"] = "tijolo"
    juntas: bool = False
    modelo: Annotated[str, Field(pattern=r"^[a-z]{0,20}$")] = ""
    modo: Literal["embutir", "semi", "apoio"] = "embutir"
    formato: Literal["", "retangular", "redondo", "oval", "arco", "arredondado", "organico"] = ""
    moldura: Literal["nenhuma", "madeira", "preta"] = "nenhuma"
    metal: Literal["inox", "preto"] = "inox"
    acab: Literal["", "inox", "inox-preto", "branco", "preto-fosco", "latao", "cobre"] = ""
    cupula: Literal["", "domo", "cone", "globo", "lanterna", "simples"] = ""
    bocas: Literal[4, 5] = 4
    gourmet: bool = False
    redonda: bool = False
    torneira_parede: bool = Field(False, alias="torneiraParede")
    acessorios: Literal["", "esq", "dir"] = ""
    acessorios_junto: bool = Field(False, alias="acessoriosJunto")
    porta: Literal["", "esq", "dir"] = ""
    lado_vidro: Literal["nenhum", "esq", "dir"] = Field("nenhum", alias="ladoVidro")
    pedra: bool = False
    pedra_fundo: Annotated[float, Field(gt=0, le=1500)] | None = Field(None, alias="pedraP")
    chuveiro_x: Posicao | None = Field(None, alias="chuveiroX")
    nicho: NichoDoEspelho | None = None
    led: bool = False
    lanterna: bool = False
    cone: bool = False
    duto: Annotated[float, Field(ge=0, le=3000)] = 0
    fundo: Posicao = 0
    ripa_largura: Annotated[float, Field(gt=0, le=300)] = Field(40, alias="ripaL")
    ripa_vao: Annotated[float, Field(ge=0, le=300)] = Field(20, alias="ripaV")


class Cabideiro(ElementoBase):
    """Tubo oval cromado com um suporte em cada ponta, dentro de um módulo; y = base do suporte."""

    tipo: Literal["cabideiro"]
    altura: Medida = Field(42, alias="A")


class Pes(ElementoBase):
    """Quatro pés palito nos cantos, por baixo de um balcão."""

    tipo: Literal["pes"]
    diam: Annotated[float, Field(gt=0, le=150)] = 30


Elemento = Annotated[
    Painel
    | Caixa
    | Nicho
    | Metalon
    | Barra
    | Porta
    | Gaveteiro
    | Gavetas
    | Aparelho
    | Pes
    | Cabideiro,
    Field(discriminator="tipo"),
]


TipoComodo = Literal[
    "cozinha",
    "quarto_casal",
    "quarto_solteiro",
    "quarto_infantil",
    "sala",
    "sala_estar",
    "home_office",
    "closet",
    "banheiro",
    "lavabo",
    "lavanderia",
    "area_gourmet",
]
TextoIa = Annotated[str, Field(pattern=r"^[^<>\x00-\x08\x0b-\x1f]*$")]
Prioridade = Literal["guardar", "circulacao", "visual", "custo"]
NivelOrcamento = Literal["economico", "intermediario", "alto"]


class RespostasComodo(Contrato):
    """Respostas da antiga geração com IA; só para abrir e salvar ambientes antigos."""

    precisa: Annotated[
        list[Annotated[TextoIa, Field(min_length=1, max_length=60)]], Field(max_length=20)
    ] = []
    precisa_outros: Annotated[TextoIa, Field(max_length=300)] = ""
    prioridade: Prioridade
    nivel: NivelOrcamento = "intermediario"
    preferencias: Annotated[TextoIa, Field(max_length=500)] = ""

    @model_validator(mode="after")
    def checar_precisa(self) -> Self:
        """Exige ao menos uma coisa no que o cômodo precisa ter."""
        if not self.precisa and not self.precisa_outros.strip():
            raise ValueError("diga o que o cômodo precisa ter")
        return self


NomeAmbiente = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^<>\x00-\x1f]*$")]


ItemDoPedido = Literal[
    "cama",
    "criados",
    "guarda_roupa",
    "tv",
    "mesa",
    "banco",
    "poltrona",
    "penteadeira",
    "comoda",
    "estante",
    "espelho",
    "brincar",
    "torre",
    "despensa",
    "lava_loucas",
    "comer",
    "personalidade",
    "tijolinho",
]
PesoDoItem = Literal["obrigatoria", "se_couber"]


FormatoDaMesa = Literal["auto", "reta", "L", "integrada", "corrida", "compacta", "penteadeira"]
FormatoDaTv = Literal["auto", "compacta", "parede", "torre", "rasa", "ponte", "lado", "baixa"]
FormatoDaCama = Literal["auto", "reta", "inteira", "comoda", "ponte", "nicho", "canto", "nichos"]
FormatoDaGuarda = Literal["auto", "reta", "inteira", "L", "abrir", "tv", "mesa"]
FormatoDaEstante = Literal[
    "auto", "reta", "banco", "torre", "baixa", "prateleiras", "inteira", "nicho", "canto"
]
FormatoDosVinhos = Literal["auto", "armario", "xis"]
FormatoDaBancada = Literal["auto", "reta", "corrida", "banco", "canto", "janela", "aparador"]
FormatoDosAltos = Literal["auto", "reta", "ponte", "canto"]


class PedidoDoMotor(Contrato):
    """Respostas do pedido do cliente que o gerador sem IA usa; sem resposta, vale o padrão."""

    texto: Annotated[TextoIa, Field(max_length=600)] = ""
    itens: Annotated[dict[ItemDoPedido, PesoDoItem], Field(max_length=20)] | None = None
    sem: Annotated[set[ItemDoPedido], Field(max_length=20)] | None = None
    mesa_largura: Annotated[int, Field(ge=1000, le=1800)] | None = None

    cama: Literal["casal", "queen", "king"] | None = None
    guarda_roupa: Literal["compacto", "medio", "grande"] | None = None
    mesa: bool | None = None
    tv: Literal[43, 50, 55, 65, 75] | None = None
    lugares: Literal[4, 6, 8] | None = None
    leitura: bool | None = None
    pessoas: Literal[1, 2, 4, 6] | None = None
    bicama: bool | None = None
    beliche: bool | None = None
    mesa_formato: FormatoDaMesa | None = Field(None, alias="mesaFormato")
    tv_formato: FormatoDaTv | None = Field(None, alias="tvFormato")
    guarda_formato: FormatoDaGuarda | None = Field(None, alias="guardaFormato")
    cama_formato: FormatoDaCama | None = Field(None, alias="camaFormato")
    estante_formato: FormatoDaEstante | None = Field(None, alias="estanteFormato")
    altos_formato: FormatoDosAltos | None = Field(None, alias="altosFormato")
    bancada_formato: FormatoDaBancada | None = Field(None, alias="bancadaFormato")
    vinhos_formato: FormatoDosVinhos | None = Field(None, alias="vinhosFormato")
    porta_canto: Literal["igual", "maior"] | None = Field(None, alias="portaCanto")
    prioridade: Literal["armazenamento", "comodidade", "minimalismo"] | None = None


class Ambiente(Contrato):
    """Paredes medidas na obra e vãos mínimos do projeto, com nome, tipo de cômodo e estilo."""

    largura: Medida = Field(alias="L")
    profundidade: Medida = Field(alias="P")
    pe_direito: Medida = Field(alias="A")
    vao_min: Annotated[float, Field(ge=0, le=2000)] = Field(600, alias="vaoMin")
    vao_cook: Annotated[float, Field(ge=0, le=2000)] = Field(650, alias="vaoCook")
    planta: Planta | None = None
    nome: NomeAmbiente | None = None
    tipo: TipoComodo | None = None
    estilo: Identificador | None = None
    respostas_ia: RespostasComodo | None = Field(None, alias="respostasIa")
    pedido: PedidoDoMotor | None = None


class Movel(Contrato):
    """Móvel do ambiente; solto marca ilha, peça presa no teto ou objeto no chão."""

    id: Identificador
    nome: Annotated[str, Field(min_length=1, max_length=80)]
    solto: Literal["ilha", "teto", "chao"] | None = None


class TexturaDaPeca(Contrato):
    """Textura escolhida para uma peça."""

    tex: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]


ChavePeca = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}/[a-z][a-z0-9-]{0,39}$")]
GrupoDePeca = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
CorHex = Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]


class Grupo(Contrato):
    """Grupo de elementos (ex.: os módulos de um guarda-roupa); travado move junto mas não edita."""

    id: Identificador
    nome: NomeCurto
    travado: bool = False


Coordenada = Annotated[float, Field(ge=-100_000, le=100_000)]


class VistaRender(Contrato):
    """Enquadramento guardado do modo render: posição da câmera e ponto para onde ela olha (mm)."""

    nome: Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[^<>\x00-\x1f]*$")]
    pos: Annotated[list[Coordenada], Field(min_length=3, max_length=3)]
    alvo: Annotated[list[Coordenada], Field(min_length=3, max_length=3)]


class Projeto(Contrato):
    """Projeto inteiro do montador, como fica guardado e versionado."""

    versao_esquema: Literal[1] = VERSAO_ESQUEMA
    nome: Annotated[str, Field(min_length=1, max_length=120)]
    ambiente: Ambiente | None = Field(None, alias="amb")
    moveis: Annotated[list[Movel], Field(max_length=100)] = []
    grupos: Annotated[list[Grupo], Field(max_length=200)] = []
    elementos: Annotated[list[Elemento], Field(max_length=2000)]
    ov: Annotated[dict[ChavePeca, TexturaDaPeca], Field(max_length=20_000)] = {}
    ocultas: Annotated[dict[ChavePeca, bool], Field(max_length=20_000)] = {}
    cores: Annotated[dict[GrupoDePeca, CorHex], Field(max_length=40)] = {}
    vistas: Annotated[list[VistaRender], Field(max_length=12)] = []

    @model_validator(mode="after")
    def checar_referencias(self) -> Self:
        """Garante ids de elementos únicos e móveis citados existentes."""
        ids = [el.id for el in self.elementos]
        if len(ids) != len(set(ids)):
            raise ValueError("há elementos com o mesmo id")
        moveis = {m.id for m in self.moveis}
        if moveis and any(el.movel and el.movel not in moveis for el in self.elementos):
            raise ValueError("elemento aponta para um móvel que não existe")
        grupos = {g.id for g in self.grupos}
        if len(grupos) != len(self.grupos):
            raise ValueError("há grupos com o mesmo id")
        if any(el.grupo and el.grupo not in grupos for el in self.elementos):
            raise ValueError("elemento aponta para um grupo que não existe")
        return self
