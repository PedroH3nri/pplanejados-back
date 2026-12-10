"""Cálculo de produção do projeto: lista de corte, plano, ferragens, custo e preço."""

from app.modules.montador.dtos.calculo import Calculo, PedidoCalculo
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO, com_molduras
from app.modules.montador.services.corte import lista_de_corte, plano_corte
from app.modules.montador.services.custo import custo, ferragens


def calcular(
    pedido: PedidoCalculo,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
    pedras: dict[str, tuple[str, float, float]] | None = None,
    molduras: dict[str, ModeloMoldura] | None = None,
) -> Calculo:
    """Calcula tudo a partir do projeto, do estoque e dos parâmetros (sempre o mesmo resultado)."""
    projeto = com_molduras(pedido.projeto, molduras)
    pecas = lista_de_corte(projeto, puxadores, texturas)
    plano = plano_corte(pecas, list(pedido.estoque), pedido.usar_estoque)
    linhas, preco = custo(projeto, pecas, plano, pedido.parametros, puxadores, texturas, pedras)
    return Calculo(
        pecas=pecas,
        plano=plano,
        ferragens=ferragens(projeto, puxadores),
        linhas=linhas,
        preco=preco,
    )
