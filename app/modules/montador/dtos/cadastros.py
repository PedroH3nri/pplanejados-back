"""Contratos da tela Cadastros do montador (Fábrica > Montador > Cadastros do montador)."""

from typing import Annotated

from pydantic import BaseModel, Field

from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.dtos.projeto import Identificador

Nome = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^<>\x00-\x1f]*$")]
Espessuras = Annotated[list[Annotated[int, Field(ge=1, le=100)]], Field(max_length=8)]
Preco = Annotated[float, Field(ge=0, le=1_000_000)]
FotoCadastro = Annotated[
    str, Field(max_length=400_000, pattern=r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$")
]


class TexturaCadastro(Textura):
    """Textura com o que só o cadastro mostra: espessuras, situação e se tem foto."""

    espessuras: Espessuras = []
    ativo: bool = True
    tem_foto: bool = False


class PuxadorCadastro(ModeloPuxador):
    """Modelo de puxador com a situação e se tem foto."""

    ativo: bool = True
    tem_foto: bool = False


class MolduraCadastro(ModeloMoldura):
    """Modelo de moldura com a situação (fora de linha continua abrindo móveis antigos)."""

    ativo: bool = True


class Pedra(BaseModel):
    """Pedra do tampo: preço por m² e por recorte, da marmoraria parceira."""

    id: Identificador
    nome: Nome
    espessuras: Espessuras = [20, 30]
    preco_m2: Preco
    recorte: Preco = 120
    fornecedor: Annotated[str, Field(max_length=80, pattern=r"^[^<>\x00-\x1f]*$")] = (
        "Marmoraria parceira"
    )
    ativo: bool = True
    tem_foto: bool = False


class Valores(BaseModel):
    """Mão de obra e margem da empresa; mudar vale para orçamentos novos."""

    hora_marcenaria: Preco
    hora_instalacao: Preco
    usinagem_recorte: Preco
    frete: Preco
    margem_padrao: Annotated[float, Field(ge=0, le=90)]
    margem_minima: Annotated[float, Field(ge=0, le=90)]
    desconto_maximo: Annotated[float, Field(ge=0, le=50)]


class Regra(BaseModel):
    """Regra construtiva que o montador aplica (só leitura)."""

    regra: str
    valor: str
    usado_em: str


class LinhaPermissao(BaseModel):
    """O que cada perfil pode fazer (só leitura, vem da matriz do back)."""

    pode: str
    gerente: bool
    marceneiro: bool
    vendas: bool


class EntradaFoto(BaseModel):
    """Foto nova do item do cadastro (ou nenhuma, para tirar)."""

    foto: FotoCadastro | None


class SaidaFoto(BaseModel):
    """Foto do item do cadastro."""

    foto: str | None
