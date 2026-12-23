import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.modules.auditoria.dtos.auditoria_dtos import ItemHistorico
from app.modules.usuarios.dtos.usuario_dtos import PerfilAtualizar, PerfilSaida, SessaoSaida
from app.modules.usuarios.services import autenticacao_service
from app.modules.usuarios.services import perfil_service as servico
from app.shared.arquivos import TAMANHO_MAXIMO, ImagemInvalida
from app.shared.autenticacao import SessaoBanco, UsuarioLogado, ip_cliente

router = APIRouter(prefix="/perfil", tags=["perfil"])
TIPOS_DE_FOTO = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


@router.get("")
def ver(usuario: UsuarioLogado) -> PerfilSaida:
    """Dados do próprio usuário para a tela Meu perfil."""
    return PerfilSaida.model_validate(usuario)


@router.patch("")
def atualizar(
    dados: PerfilAtualizar, usuario: UsuarioLogado, sessao: SessaoBanco, request: Request
) -> PerfilSaida:
    """Muda nome, telefone do próprio usuário."""
    mudancas = dados.model_dump(exclude_unset=True)
    item = servico.atualizar(sessao, usuario, mudancas, ip_cliente(request))
    return PerfilSaida.model_validate(item)


@router.get("/foto")
def baixar_foto(usuario: UsuarioLogado) -> FileResponse:
    """Arquivo da foto do próprio usuário (só para quem está logado)."""
    caminho = servico.caminho_da_foto(usuario)
    if caminho is None or not Path(caminho).is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Você ainda não tem foto.")
    extensao = caminho.rsplit(".", 1)[-1]
    return FileResponse(
        caminho,
        media_type=TIPOS_DE_FOTO.get(extensao, "application/octet-stream"),
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/foto")
async def trocar_foto(
    foto: UploadFile, usuario: UsuarioLogado, sessao: SessaoBanco, request: Request
) -> PerfilSaida:
    """Troca a foto do perfil (JPEG, PNG ou WebP até 5 MB)."""
    conteudo = await foto.read(TAMANHO_MAXIMO + 1)
    try:
        item = servico.trocar_foto(sessao, usuario, conteudo, ip_cliente(request))
    except ImagemInvalida:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Envie uma foto JPEG, PNG ou WebP até 5 MB."
        ) from None
    return PerfilSaida.model_validate(item)


@router.delete("/foto")
def remover_foto(usuario: UsuarioLogado, sessao: SessaoBanco, request: Request) -> PerfilSaida:
    """Tira a foto do perfil."""
    return PerfilSaida.model_validate(servico.remover_foto(sessao, usuario, ip_cliente(request)))


@router.get("/aparelhos")
def aparelhos(usuario: UsuarioLogado, sessao: SessaoBanco, request: Request) -> list[SessaoSaida]:
    """Aparelhos com a conta aberta, marcando o que fez o pedido."""
    atual = request.state.sessao_id
    return [
        SessaoSaida.model_validate(s).model_copy(update={"atual": s.id == atual})
        for s in autenticacao_service.sessoes_abertas(sessao, usuario.id)
    ]


@router.delete("/aparelhos/{sessao_id}", status_code=status.HTTP_204_NO_CONTENT)
def tirar_aparelho(sessao_id: uuid.UUID, usuario: UsuarioLogado, sessao: SessaoBanco) -> None:
    """Tira um aparelho da conta; ele sai na hora, no próximo pedido que fizer."""
    try:
        servico.tirar_aparelho(sessao, usuario, sessao_id)
    except servico.SessaoNaoEncontrada:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aparelho não encontrado.") from None


@router.post("/aparelhos/sair-dos-outros", status_code=status.HTTP_204_NO_CONTENT)
def sair_dos_outros(usuario: UsuarioLogado, sessao: SessaoBanco, request: Request) -> None:
    """Tira da conta todos os aparelhos, menos este."""
    autenticacao_service.encerrar_outras(sessao, usuario, request.state.sessao_id)


@router.get("/historico")
def historico(usuario: UsuarioLogado, sessao: SessaoBanco) -> list[ItemHistorico]:
    """O que o próprio usuário fez no sistema, sem IP."""
    return [ItemHistorico.model_validate(r) for r in servico.historico(sessao, usuario)]
