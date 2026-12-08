from pydantic import BaseModel, Field


class Pagina[T](BaseModel):
    """Lista paginada com o total de itens que atendem ao filtro."""

    itens: list[T]
    total: int


class ParametrosPagina(BaseModel):
    """Limite e deslocamento de uma listagem."""

    limite: int = Field(10, ge=1, le=100)
    deslocamento: int = Field(0, ge=0)
