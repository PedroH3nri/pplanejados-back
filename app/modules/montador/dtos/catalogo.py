"""Contratos dos cadastros do montador: modelos de puxador e texturas (dados da empresa)."""

from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.projeto import Contrato, Identificador

Milimetros = Annotated[float, Field(ge=0, le=3000)]


class ModeloPuxador(Contrato):
    """Modelo de puxador cadastrado: o 3D é gerado a partir destas medidas."""

    id: Identificador
    nome: Annotated[str, Field(min_length=1, max_length=80)]
    forma: Literal["sobreposto", "perfil", "embutido", "recorte", "toque"]
    contorno: Literal["barra", "redondo", "retangulo", "oblongo", "meia-lua"] = "retangulo"
    comprimento: Milimetros = Field(120, alias="C")
    altura: Milimetros = Field(12, alias="H")
    projecao: Milimetros = Field(30, alias="Pj")
    entre_furos: Milimetros = Field(0, alias="furos")
    profundidade: Milimetros = Field(0, alias="prof")
    inteiro: bool = False
    onde: Literal["centro", "borda"] = "centro"
    recuo: Milimetros = 40
    preco: Annotated[float, Field(ge=0, le=100_000)] = 0
    unidade: Literal["un", "m"] = "un"
    codigo: Annotated[str, Field(max_length=40)] = ""


class Textura(Contrato):
    """Textura do catálogo (padrão de chapa, revestimento, miolo ou pintura do metalon)."""

    id: Identificador
    nome: Annotated[str, Field(min_length=1, max_length=80)]
    grupo: Annotated[str, Field(min_length=1, max_length=40)]
    tipo: Literal[
        "liso", "madeira", "linho", "tijolo", "concreto", "palhinha", "perfurado", "escovado"
    ]
    base: Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]
    veio: Annotated[str, Field(pattern=r"^(#[0-9a-f]{6})?$")] = ""
    metal: bool = False
    lamina: Literal["fina", "marcada"] = "fina"
    adicional: Annotated[float, Field(ge=0, le=300)] | None = None
