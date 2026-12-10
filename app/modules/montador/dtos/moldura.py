"""Contrato do modelo de moldura das frentes: o 3D, a usinagem e o custo saem destas medidas."""

from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.base import Contrato, Identificador

TextoLivre = Annotated[str, Field(max_length=40, pattern=r"^[^<>\x00-\x1f]*$")]


class ModeloMoldura(Contrato):
    """Modelo de moldura do cadastro: quadro (shaker), quadro duplo com filete ou canais."""

    id: Identificador
    nome: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^<>\x00-\x1f]*$")]
    desenho: Literal["quadro", "duplo", "canais"]
    larg: Annotated[float, Field(ge=0, le=200)] = 65
    prof: Annotated[float, Field(ge=0, le=12)] = 4
    perfil: Literal["reto", "chanfrado", "boleado"] = "reto"
    cantos: Literal["retos", "redondos", "arco"] = "retos"
    raio: Annotated[float, Field(ge=0, le=300)] = 0
    vao: Annotated[float, Field(ge=0, le=200)] = 20
    filete: Annotated[float, Field(ge=0, le=60)] = 10
    sentido: Literal["vertical", "horizontal"] = "vertical"
    canal: Annotated[float, Field(ge=0, le=40)] = 8
    passo: Annotated[float, Field(ge=0, le=400)] = 30
    margem: Annotated[float, Field(ge=0, le=200)] = 0
    miolo: bool = False
    usinagem: Annotated[float, Field(ge=0, le=10_000)] = 38
    pintar: bool = True
    codigo: TextoLivre = ""
