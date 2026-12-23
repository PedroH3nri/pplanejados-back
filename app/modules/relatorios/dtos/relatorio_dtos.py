from typing import Literal

from pydantic import BaseModel


class Indicador(BaseModel):
    """Número do resumo no topo do relatório, já escrito para a tela."""

    rotulo: str
    valor: str
    detalhe: str = ""
    alerta: bool = False


class Linha(BaseModel):
    """Barra de um gráfico: rótulo, tamanho e o texto que aparece ao lado."""

    rotulo: str
    valor: float
    texto: str
    destaque: bool = False


class Bloco(BaseModel):
    """Gráfico de barras deitadas, de colunas ou tabela."""

    tipo: Literal["barras", "colunas", "tabela"]
    titulo: str
    dica: str = ""
    linhas: list[Linha] = []
    maximo: float | None = None
    cabecalho: list[str] = []
    celulas: list[list[str]] = []
    largo: bool = False


class RelatorioSaida(BaseModel):
    """Relatório pronto para a tela e para o CSV."""

    chave: str
    titulo: str
    grupo: str
    periodo: str
    usa_vendedor: bool
    indicadores: list[Indicador]
    blocos: list[Bloco]
    nota: str = ""


class RelatorioDisponivel(BaseModel):
    """Relatório que o usuário pode abrir, para o menu."""

    chave: str
    titulo: str
    grupo: str
