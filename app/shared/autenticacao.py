from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.banco import obter_sessao
from app.modules.usuarios.models import Usuario
from app.modules.usuarios.services.autenticacao_service import SessaoInvalida, ler_sessao
from app.shared.permissoes import Acao, pode

_bearer = HTTPBearer(auto_error=False)

SessaoBanco = Annotated[Session, Depends(obter_sessao)]


def usuario_atual(
    request: Request,
    sessao: SessaoBanco,
    credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Usuario:
    """Exige um token de acesso válido, guarda a sessão do aparelho e devolve o usuário logado."""
    try:
        token = credenciais.credentials if credenciais else None
        usuario, aberta = ler_sessao(sessao, token, "acesso")
        request.state.sessao_id = aberta.id
        return usuario
    except SessaoInvalida:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sessão expirada. Entre de novo.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


UsuarioLogado = Annotated[Usuario, Depends(usuario_atual)]


def exigir(acao: Acao) -> Callable[[Usuario], Usuario]:
    """Cria uma dependência que só deixa passar quem a matriz de permissões libera."""

    def _checar(usuario: UsuarioLogado) -> Usuario:
        """Barra com 403 quem não pode fazer a ação."""
        if not pode(usuario.perfil, acao):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Seu perfil não tem acesso a isto.")
        return usuario

    return _checar


def ip_cliente(request: Request) -> str | None:
    """IP de quem chamou, já resolvido pelo proxy (Nginx)."""
    return request.client.host if request.client else None
