"""Rotas de categorias e produtos (Inventário > Produtos e Categorias)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.modules.catalogo.dtos.catalogo_dtos import (
    CategoriaAtualizar,
    CategoriaCriar,
    CategoriaSaida,
    CategoriaSalva,
    ProdutoAtualizar,
    ProdutoCriar,
    ProdutoRapido,
    ProdutoSaida,
)
from app.modules.catalogo.models import CategoriaProduto, Produto
from app.modules.catalogo.services import categoria_service
from app.modules.catalogo.services import produto_service as servico
from app.modules.catalogo.services.categoria_service import Contagem
from app.modules.catalogo.services.fiscal import fiscal_completo
from app.modules.empresa.models import ConfiguracaoEmpresa
from app.modules.empresa.services import empresa_service
from app.modules.usuarios.models import Usuario
from app.shared.arquivos import TAMANHO_MAXIMO, ImagemInvalida
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/catalogo", tags=["catalogo"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_INVENTARIO))]
Editor = Annotated[Usuario, Depends(exigir(Acao.EDITAR_INVENTARIO))]
TIPOS = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


@router.get("/categorias")
def listar_categorias(
    _: Leitor, sessao: SessaoBanco, inativas: bool = False
) -> list[CategoriaSaida]:
    """Categorias com o padrão, os produtos e o valor em estoque de cada uma."""
    return [categoria_saida(c, n) for c, n in categoria_service.listar(sessao, inativas)]


@router.post("/categorias", status_code=status.HTTP_201_CREATED)
def criar_categoria(
    dados: CategoriaCriar, editor: Editor, sessao: SessaoBanco, request: Request
) -> CategoriaSaida:
    """Cadastra uma categoria; ela já aparece no cadastro de produto."""
    with _erros():
        categoria = categoria_service.criar(sessao, dados, editor, ip_cliente(request))
    return categoria_saida(categoria, Contagem())


@router.patch("/categorias/{categoria_id}")
def atualizar_categoria(
    categoria_id: uuid.UUID,
    dados: CategoriaAtualizar,
    editor: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> CategoriaSalva:
    """Altera a categoria e atualiza o fiscal dos produtos que herdam dela."""
    with _erros():
        categoria, atualizados, mantidos = categoria_service.atualizar(
            sessao, categoria_id, dados, editor, ip_cliente(request)
        )
    contagem = categoria_service.contar(sessao).get(categoria.id, Contagem())
    saida = categoria_saida(categoria, contagem).model_dump()
    return CategoriaSalva(**saida, atualizados=atualizados, mantidos=mantidos)


@router.get("/produtos")
def listar_produtos(
    _: Leitor,
    sessao: SessaoBanco,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    categoria_id: uuid.UUID | None = None,
    abaixo_minimo: bool = False,
    inativos: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ProdutoSaida]:
    """Produtos por categoria e nome, com busca por nome ou código."""
    filtro = servico.FiltroProdutos(
        busca, categoria_id, abaixo_minimo, inativos, limite, deslocamento
    )
    itens, total = servico.listar(sessao, filtro)
    configuracao = empresa_service.obter(sessao)
    sessao.commit()
    return Pagina(itens=[produto_saida(p, configuracao) for p in itens], total=total)


@router.get("/produtos/{produto_id}")
def obter_produto(produto_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> ProdutoSaida:
    """Um produto com saldo, custo médio e fiscal."""
    with _erros():
        produto = servico.obter(sessao, produto_id)
    return produto_saida(produto, empresa_service.obter(sessao))


@router.post("/produtos", status_code=status.HTTP_201_CREATED)
def criar_produto(
    dados: ProdutoCriar, editor: Editor, sessao: SessaoBanco, request: Request
) -> ProdutoSaida:
    """Cadastra um produto."""
    with _erros():
        produto = servico.criar(sessao, dados, editor, ip_cliente(request))
    return produto_saida(produto, empresa_service.obter(sessao))


@router.post("/produtos/rapido", status_code=status.HTTP_201_CREATED)
def criar_produto_rapido(
    dados: ProdutoRapido, editor: Editor, sessao: SessaoBanco, request: Request
) -> ProdutoSaida:
    """Cadastro rápido dentro da nota ou do pedido; fica como cadastro incompleto."""
    with _erros():
        produto = servico.criar_rapido(sessao, dados, editor, ip_cliente(request))
    return produto_saida(produto, empresa_service.obter(sessao))


@router.patch("/produtos/{produto_id}")
def atualizar_produto(
    produto_id: uuid.UUID,
    dados: ProdutoAtualizar,
    editor: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> ProdutoSaida:
    """Altera um produto (saldo e custo só mudam pelo estoque)."""
    with _erros():
        produto = servico.atualizar(sessao, produto_id, dados, editor, ip_cliente(request))
    return produto_saida(produto, empresa_service.obter(sessao))


@router.put("/produtos/{produto_id}/foto")
async def trocar_foto(
    produto_id: uuid.UUID, foto: UploadFile, editor: Editor, sessao: SessaoBanco, request: Request
) -> ProdutoSaida:
    """Troca a foto do produto (JPEG, PNG ou WebP até 5 MB)."""
    conteudo = await foto.read(TAMANHO_MAXIMO + 1)
    with _erros():
        produto = servico.trocar_foto(sessao, produto_id, conteudo, editor, ip_cliente(request))
    return produto_saida(produto, empresa_service.obter(sessao))


@router.get("/produtos/{produto_id}/foto")
def baixar_foto(produto_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> FileResponse:
    """Foto do produto (só para quem está logado)."""
    with _erros():
        caminho = servico.caminho_da_foto(sessao, produto_id)
    if not caminho.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    return FileResponse(
        caminho,
        media_type=TIPOS.get(caminho.suffix.lstrip("."), "application/octet-stream"),
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


def produto_saida(produto: Produto, configuracao: ConfiguracaoEmpresa) -> ProdutoSaida:
    """Produto com livre, valor em estoque e o fiscal calculado para o regime."""
    pis, cofins = empresa_service.pis_cofins(configuracao.regime_tributario)
    campos = {c: getattr(produto, c) for c in ProdutoSaida.model_fields if hasattr(produto, c)}
    return ProdutoSaida.model_validate(
        {
            **campos,
            "valor_estoque": (produto.saldo * produto.custo_medio).quantize(produto.saldo),
            "tem_foto": bool(produto.foto),
            "pis_aliquota": pis,
            "cofins_aliquota": cofins,
            "fiscal_completo": fiscal_completo(produto, configuracao),
        }
    )


def categoria_saida(categoria: CategoriaProduto, contagem: Contagem) -> CategoriaSaida:
    """Categoria com a contagem de produtos e o valor em estoque."""
    campos = {
        c: getattr(categoria, c) for c in CategoriaSaida.model_fields if hasattr(categoria, c)
    }
    numeros = {**contagem.__dict__, "valor_estoque": round(contagem.valor_estoque, 2)}
    return CategoriaSaida.model_validate({**campos, **numeros})


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros do catálogo em respostas HTTP."""
    erros = {
        servico.ProdutoNaoEncontrado: (404, "Produto não encontrado."),
        servico.NomeOuCodigoEmUso: (409, "Já existe um produto com esse nome ou código."),
        servico.ChapaSemTamanho: (422, "Chapa precisa da largura e da altura em mm."),
        servico.TexturaInvalida: (422, "Textura não encontrada nos cadastros do montador."),
        categoria_service.CategoriaNaoEncontrada: (422, "Categoria não encontrada."),
        categoria_service.NomeDeCategoriaEmUso: (409, "Já existe uma categoria com esse nome."),
        ImagemInvalida: (422, "Envie uma foto JPEG, PNG ou WebP até 5 MB."),
    }
    try:
        yield
    except tuple(erros) as erro:
        codigo, mensagem = erros[type(erro)]
        raise HTTPException(codigo, mensagem) from None
