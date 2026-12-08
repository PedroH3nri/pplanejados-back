import uuid
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status

from app.core.config import settings
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.usuarios.dtos.usuario_dtos import (
    LoginEntrada,
    TokenSaida,
    TrocarSenhaEntrada,
    UsuarioSaida,
)
from app.modules.usuarios.services import autenticacao_service as servico
from app.shared.autenticacao import SessaoBanco, UsuarioLogado, ip_cliente

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE = "pplanejados_refresh"


@router.post("/login")
def login(
    dados: LoginEntrada, request: Request, response: Response, sessao: SessaoBanco
) -> TokenSaida:
    """Confere as credenciais, devolve o token de acesso e grava o refresh em cookie httpOnly."""
    try:
        usuario = servico.autenticar(sessao, dados.email, dados.senha, ip_cliente(request) or "")
    except servico.MuitasTentativas as trava:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas tentativas. Tente de novo em alguns minutos.",
            headers={"Retry-After": str(trava.segundos)},
        ) from None
    except servico.SenhaErrada as erro:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "E-mail ou senha incorretos.",
            headers={"X-Tentativas-Restantes": str(erro.restantes)},
        ) from None
    aberta = servico.abrir_sessao(sessao, usuario, request.headers.get("user-agent"))
    return _sessao_aberta(usuario, aberta.id, response)


@router.post("/refresh")
def refresh(
    response: Response,
    sessao: SessaoBanco,
    pplanejados_refresh: Annotated[str | None, Cookie()] = None,
) -> TokenSaida:
    """Troca o cookie de refresh válido por um novo token de acesso."""
    try:
        usuario, aberta = servico.ler_sessao(sessao, pplanejados_refresh, "refresh")
    except servico.SessaoInvalida:
        _apagar_cookie(response)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Sessão expirada. Entre de novo."
        ) from None
    servico.marcar_uso(sessao, aberta)
    return _sessao_aberta(usuario, aberta.id, response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    sessao: SessaoBanco,
    pplanejados_refresh: Annotated[str | None, Cookie()] = None,
) -> None:
    """Tira este aparelho da conta e apaga o cookie; os outros aparelhos continuam."""
    with suppress(servico.SessaoInvalida):
        servico.encerrar_sessao(
            sessao, servico.ler_sessao(sessao, pplanejados_refresh, "refresh")[1]
        )
    _apagar_cookie(response)


@router.get("/me")
def eu(usuario: UsuarioLogado) -> UsuarioSaida:
    """Devolve o usuário logado."""
    return UsuarioSaida.model_validate(usuario)


@router.post("/senha", status_code=status.HTTP_204_NO_CONTENT)
def trocar_senha(
    dados: TrocarSenhaEntrada, usuario: UsuarioLogado, sessao: SessaoBanco, request: Request
) -> None:
    """Troca a senha do usuário logado e tira os outros aparelhos da conta."""
    try:
        servico.trocar_senha(
            sessao, usuario, dados.senha_atual, dados.nova_senha, request.state.sessao_id
        )
    except servico.CredenciaisInvalidas:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A senha atual não confere.") from None
    ip = ip_cliente(request)
    registrar(sessao, usuario, "usuario", usuario.id, "trocar_senha", None, None, ip)
    sessao.commit()


def _sessao_aberta(usuario, sessao_id: uuid.UUID, response: Response) -> TokenSaida:
    """Monta a resposta de login/refresh e grava o cookie de refresh."""
    acesso, expira, refresh_token = servico.emitir_tokens(usuario, sessao_id)
    response.set_cookie(
        COOKIE,
        refresh_token,
        max_age=settings.refresh_dias * 86400,
        httponly=True,
        secure=settings.cookie_seguro,
        samesite="strict",
        path=settings.cookie_path,
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenSaida(
        access_token=acesso, expira_em=expira, usuario=UsuarioSaida.model_validate(usuario)
    )


def _apagar_cookie(response: Response) -> None:
    """Remove o cookie de refresh do navegador."""
    response.delete_cookie(
        COOKIE,
        path=settings.cookie_path,
        httponly=True,
        secure=settings.cookie_seguro,
        samesite="strict",
    )
