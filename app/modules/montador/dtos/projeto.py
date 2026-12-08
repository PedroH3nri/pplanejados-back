"""Contrato do projeto do montador: ambiente, móveis e elementos, no formato salvo em JSONB."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSAO_ESQUEMA = 1
MEDIDA_MAXIMA = 20_000
POSICAO_MAXIMA = 50_000

Identificador = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
Medida = Annotated[float, Field(gt=0, le=MEDIDA_MAXIMA)]
Posicao = Annotated[float, Field(ge=-POSICAO_MAXIMA, le=POSICAO_MAXIMA)]
Altura = Annotated[float, Field(ge=0, le=POSICAO_MAXIMA)]
Espessura = Annotated[float, Field(gt=0, le=100)]


class Contrato(BaseModel):
    """Base dos DTOs do montador: rejeita campo desconhecido e aceita os nomes do protótipo."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, frozen=True)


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


class Painel(ElementoBase):
    """Chapa avulsa (lateral, deitada ou de frente), lisa ou ripada."""

    tipo: Literal["painel"]
    orient: Literal["lateral", "horizontal", "vertical"]
    espessura: Espessura = Field(alias="e")
    mat: Literal["mdf", "mdp", "compensado"] = "mdf"
    raio: Literal[0] = 0
    cantos: Literal["todos", "frente", "cima"] = "todos"
    ripado: bool = False
    ripa_largura: Annotated[float, Field(gt=0, le=300)] = Field(40, alias="ripaL")
    ripa_vao: Annotated[float, Field(ge=0, le=300)] = Field(20, alias="ripaV")
    ripa_profundidade: Annotated[float, Field(gt=0, le=100)] = Field(25, alias="ripaP")


class CaixaBase(ElementoBase):
    """Corpo em chapa com laterais, base, tampo, divisórias, prateleiras, rodapé e fundo."""

    espessura: Espessura = Field(alias="e")
    divisorias: Annotated[int, Field(ge=0, le=10)] = Field(0, alias="D")
    prateleiras: Annotated[int, Field(ge=0, le=20)] = Field(0, alias="N")
    rodape: Annotated[float, Field(ge=0, le=300)] = Field(0, alias="R")
    fundo: bool = True
    raio: Literal[0] = 0
    mat_caixa: Literal["mdf", "mdp", "compensado"] = Field("mdf", alias="matCaixa")

    @model_validator(mode="after")
    def checar_minimo_fisico(self) -> Self:
        """Exige espaço para as chapas: largura e altura maiores que as espessuras somadas."""
        if self.largura <= (2 + self.divisorias) * self.espessura:
            raise ValueError("largura menor que as laterais e divisórias somadas")
        if self.altura <= self.rodape + (2 + self.prateleiras) * self.espessura:
            raise ValueError("altura menor que base, tampo, prateleiras e rodapé somados")
        return self


class Caixa(CaixaBase):
    """Caixa em chapa; portas entram na fase 3."""

    tipo: Literal["caixa"]
    portas: Literal[0] = Field(0, alias="n")


class Nicho(CaixaBase):
    """Caixa aberta, sem portas e sem rodapé por padrão."""

    tipo: Literal["nicho"]
    portas: Literal[0] = Field(0, alias="n")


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

    @model_validator(mode="after")
    def checar_minimo_fisico(self) -> Self:
        """Exige que os tubos caibam na largura, na altura e na profundidade."""
        if min(self.largura, self.profundidade) <= 2 * self.tubo:
            raise ValueError("largura ou profundidade menor que dois tubos")
        if self.altura <= 100 + self.tubo + self.espessura:
            raise ValueError("altura menor que o primeiro nível da estrutura")
        return self


Elemento = Annotated[Painel | Caixa | Nicho | Metalon, Field(discriminator="tipo")]


class Ambiente(Contrato):
    """Paredes medidas na obra e vãos mínimos do projeto."""

    largura: Medida = Field(alias="L")
    profundidade: Medida = Field(alias="P")
    pe_direito: Medida = Field(alias="A")
    vao_min: Annotated[float, Field(ge=0, le=2000)] = Field(600, alias="vaoMin")
    vao_cook: Annotated[float, Field(ge=0, le=2000)] = Field(650, alias="vaoCook")


class Movel(Contrato):
    """Móvel do ambiente; solto marca ilha, peça presa no teto ou objeto no chão."""

    id: Identificador
    nome: Annotated[str, Field(min_length=1, max_length=80)]
    solto: Literal["ilha", "teto", "chao"] | None = None


class TexturaDaPeca(Contrato):
    """Textura escolhida para uma peça."""

    tex: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]


ChavePeca = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}/[a-z][a-z0-9-]{0,39}$")]


class Projeto(Contrato):
    """Projeto inteiro do montador, como fica guardado e versionado."""

    versao_esquema: Literal[1] = VERSAO_ESQUEMA
    nome: Annotated[str, Field(min_length=1, max_length=120)]
    ambiente: Ambiente | None = Field(None, alias="amb")
    moveis: Annotated[list[Movel], Field(max_length=100)] = []
    elementos: Annotated[list[Elemento], Field(max_length=2000)]
    ov: Annotated[dict[ChavePeca, TexturaDaPeca], Field(max_length=20_000)] = {}
    ocultas: Annotated[dict[ChavePeca, bool], Field(max_length=20_000)] = {}

    @model_validator(mode="after")
    def checar_referencias(self) -> Self:
        """Garante ids de elementos únicos e móveis citados existentes."""
        ids = [el.id for el in self.elementos]
        if len(ids) != len(set(ids)):
            raise ValueError("há elementos com o mesmo id")
        moveis = {m.id for m in self.moveis}
        if moveis and any(el.movel and el.movel not in moveis for el in self.elementos):
            raise ValueError("elemento aponta para um móvel que não existe")
        return self
