"""Período dos relatórios e formatação dos números no jeito brasileiro."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from app.modules.relatorios.dtos import Bloco, Linha
from app.shared.datas import FUSO

PERIODOS = ("30", "90", "ano")
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
MESES_LONGOS = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)


@dataclass(frozen=True)
class Filtro:
    """Período pedido (30 dias, 90 dias ou no ano), o anterior de mesmo tamanho e o vendedor."""

    hoje: date
    periodo: str = "30"
    vendedor_id: uuid.UUID | None = None

    @property
    def de(self) -> date:
        """Primeiro dia do período."""
        if self.periodo == "ano":
            return self.hoje.replace(month=1, day=1)
        return self.hoje - timedelta(days=int(self.periodo) - 1)

    @property
    def anterior(self) -> tuple[date, date]:
        """Período anterior com o mesmo número de dias."""
        if self.periodo == "ano":
            inicio = self.de.replace(year=self.de.year - 1)
            return inicio, self.hoje.replace(year=self.hoje.year - 1)
        dias = (self.hoje - self.de).days + 1
        return self.de - timedelta(days=dias), self.de - timedelta(days=1)

    def dentro(self, dia: date) -> bool:
        """Dia dentro do período."""
        return self.de <= dia <= self.hoje

    def no_anterior(self, dia: date) -> bool:
        """Dia dentro do período anterior."""
        inicio, fim = self.anterior
        return inicio <= dia <= fim

    def texto(self) -> str:
        """Período em palavras: últimos 30 dias (10/11 a 09/12)."""
        trecho = f"({self.de:%d/%m} a {self.hoje:%d/%m})"
        if self.periodo == "ano":
            return f"em {self.hoje.year} {trecho}"
        return f"últimos {self.periodo} dias {trecho}"


def dia_de(instante: datetime) -> date:
    """Dia em Brasília de um instante gravado (o SQLite devolve sem fuso: é UTC)."""
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=UTC)
    return instante.astimezone(FUSO).date()


def inicio_de(dia: date) -> datetime:
    """Meia-noite de Brasília, em UTC, para filtrar no banco."""
    return datetime.combine(dia, time(), FUSO).astimezone(UTC)


def numero(valor: float | int, casas: int = 0) -> str:
    """Número com ponto no milhar e vírgula nos decimais."""
    texto = f"{float(valor):,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def brl(valor: Decimal | float) -> str:
    """Reais sem centavos: R$ 28.460."""
    return f"R$ {numero(round(float(valor)))}"


def mil(valor: Decimal | float) -> str:
    """Reais em mil para gráficos: R$ 68,4 mil (abaixo de mil, o valor cheio)."""
    if abs(float(valor)) < 1000:
        return brl(valor)
    return f"R$ {numero(float(valor) / 1000, 1)} mil"


def pct(fracao: float | None, casas: int = 0) -> str:
    """Fração como porcentagem: 0,38 vira 38%."""
    return "–" if fracao is None else f"{numero(fracao * 100, casas)}%"


def quantos(n: int, singular: str, plural: str) -> str:
    """Contagem com a palavra no número certo."""
    return f"{numero(n)} {singular if n == 1 else plural}"


def taxa(parte: int, todo: int) -> float | None:
    """Fração de 0 a 1; None quando não há base."""
    return parte / todo if todo else None


def media(valores: list[float]) -> float | None:
    """Média simples; None sem valores."""
    return sum(valores) / len(valores) if valores else None


def variacao(atual: float | None, anterior: float | None, sobre: str = "o anterior") -> str:
    """Texto da variação contra o período anterior: +18% sobre o período anterior."""
    if atual is None or not anterior:
        return "sem base para comparar"
    delta = (atual - anterior) / anterior
    sinal = "+" if delta >= 0 else "−"
    return f"{sinal}{pct(abs(delta))} sobre {sobre}"


def barras(titulo: str, pares: list[tuple[str, float, str]], dica: str = "", maximo=None) -> Bloco:
    """Bloco de barras deitadas a partir de (rótulo, valor, texto)."""
    linhas = [Linha(rotulo=r, valor=float(v), texto=t) for r, v, t in pares]
    return Bloco(tipo="barras", titulo=titulo, dica=dica, linhas=linhas, maximo=maximo)


def tabela(titulo: str, cabecalho: list[str], celulas: list[list[str]], dica: str = "") -> Bloco:
    """Bloco de tabela, na largura toda."""
    return Bloco(
        tipo="tabela", titulo=titulo, dica=dica, cabecalho=cabecalho, celulas=celulas, largo=True
    )
