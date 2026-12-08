"""Linha de cozinha: alturas padrão, módulos da esquerda para a direita e torre por andares."""

from typing import Annotated, Literal

from pydantic import Field

from app.modules.montador.dtos.projeto import Contrato, Identificador

MedidaLinha = Annotated[float, Field(ge=0, le=5000)]


class AlturasCozinha(Contrato):
    """Alturas e profundidades padrão; mudar um valor refaz a linha inteira."""

    pes: MedidaLinha = 150
    corpo: MedidaLinha = 700
    tampo: Annotated[float, Field(gt=0, le=100)] = 20
    topo: MedidaLinha = 2300
    aereo: MedidaLinha = 650
    prof_balcao: MedidaLinha = Field(540, alias="profB")
    prof_aereo: MedidaLinha = Field(350, alias="profA")


class Andar(Contrato):
    """Andar da torre; o último vai até o topo."""

    t: Literal["porta", "forno", "micro", "nicho", "gavetas", "basculante"]
    altura: MedidaLinha = Field(0, alias="A")


class ModuloLinha(Contrato):
    """Módulo da linha: torre, balcão com portas, pia, gaveteiro, fogão, geladeira ou vão livre."""

    tipo: Literal["torre", "portas", "pia", "gav", "fogao", "geladeira", "livre"]
    largura: MedidaLinha = Field(0, alias="L")
    portas: Literal[1, 2] | None = Field(None, alias="n")
    gavetas: Literal[2, 3, 4] | None = Field(None, alias="G")
    aereo: bool = False
    andares: Annotated[list[Andar], Field(max_length=8)] = []


class AcabamentoLinha(Contrato):
    """Acabamento único da linha: base, textura, puxador, pedra e nichos pretos por dentro."""

    base: Literal["pes", "rodape"] = "pes"
    tex: Identificador = "cinza-fosco"
    pux: Identificador = "cava-reta"
    pedra: Identificador = "sao-gabriel"
    nicho_preto: bool = Field(True, alias="nichoPreto")


class LinhaCozinha(Contrato):
    """Linha de cozinha encostada na parede do fundo."""

    mods: Annotated[list[ModuloLinha], Field(min_length=1, max_length=30)]
    acab: AcabamentoLinha = AcabamentoLinha()
    alturas: AlturasCozinha = Field(AlturasCozinha(), alias="alt")
