"""AR na obra: modelo 3D do retrato salvo e as fotos da obra guardadas no orçamento."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.orcamento import FotoObra, PedidoFotoObra
from app.modules.montador.models.orcamento import MontadorFotoObra, MontadorRetrato
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO
from app.modules.montador.services.exportacao import glb, malhas, usdz
from app.modules.montador.services.orcamento import RetratoNaoEncontradoError
from app.modules.montador.services.permissoes import pode

FORMATOS = {"glb": ("model/gltf-binary", glb), "usdz": ("model/vnd.usdz+zip", usdz)}


class SemPermissaoError(PermissionError):
    """O papel do usuário não usa o montador."""


def modelo_ar(
    sessao: Session,
    papel: str,
    retrato_id: int,
    formato: str,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
) -> tuple[str, bytes]:
    """Tipo e bytes do modelo 3D (GLB ou USDZ) do retrato congelado, em escala 1:1."""
    _checar(papel)
    if formato not in FORMATOS:
        raise ValueError("formato deve ser glb ou usdz")
    linha = sessao.get(MontadorRetrato, retrato_id)
    if linha is None:
        raise RetratoNaoEncontradoError(retrato_id)
    projeto = PedidoCalculo.model_validate(linha.pedido).projeto
    tipo, gerar = FORMATOS[formato]
    return tipo, gerar(malhas(projeto, puxadores, texturas))


def salvar_foto_obra(sessao: Session, papel: str, autor: str, pedido: PedidoFotoObra) -> FotoObra:
    """Guarda a foto da obra no item do orçamento (a foto é a da câmera, sem edição por IA)."""
    _checar(papel)
    existe = sessao.scalar(
        select(MontadorRetrato.id).where(
            MontadorRetrato.orcamento == pedido.orcamento, MontadorRetrato.item == pedido.item
        )
    )
    if existe is None:
        raise RetratoNaoEncontradoError(f"{pedido.orcamento} item {pedido.item}")
    linha = MontadorFotoObra(**pedido.model_dump(), autor=autor)
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return _foto(linha)


def fotos_obra(sessao: Session, papel: str, orcamento: str, item: int) -> list[FotoObra]:
    """Fotos da obra do item, da mais antiga à mais nova."""
    _checar(papel)
    linhas = sessao.scalars(
        select(MontadorFotoObra)
        .where(MontadorFotoObra.orcamento == orcamento, MontadorFotoObra.item == item)
        .order_by(MontadorFotoObra.id)
    )
    return [_foto(f) for f in linhas]


def _checar(papel: str) -> None:
    """Barra quem não usa o montador."""
    if not pode(papel, "usar_montador"):
        raise SemPermissaoError("só vendas, gerente e marceneiro usam o montador")


def _foto(linha: MontadorFotoObra) -> FotoObra:
    """Linha do banco como DTO."""
    return FotoObra(
        id=linha.id,
        orcamento=linha.orcamento,
        item=linha.item,
        legenda=linha.legenda,
        foto=linha.foto,
        autor=linha.autor,
        criado_em=linha.criado_em,
    )
