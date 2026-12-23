import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

ALGORITMO = "HS256"
TipoToken = Literal["acesso", "refresh"]

_hasher = PasswordHasher()
_HASH_FALSO = _hasher.hash("senha-que-nunca-confere")


def gerar_hash_senha(senha: str) -> str:
    """Gera o hash Argon2 de uma senha."""
    return _hasher.hash(senha)


def senha_confere(senha: str, senha_hash: str | None) -> bool:
    """Compara a senha com o hash, gastando o mesmo tempo mesmo sem usuário."""
    try:
        return _hasher.verify(senha_hash or _HASH_FALSO, senha) and senha_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def criar_token(
    usuario_id: uuid.UUID, tipo: TipoToken, versao: int, sessao_id: uuid.UUID
) -> tuple[str, datetime]:
    """Cria um JWT de acesso ou de refresh ligado a uma sessão e devolve o token e a expiração."""
    agora = datetime.now(UTC)
    duracao = (
        timedelta(minutes=settings.acesso_minutos)
        if tipo == "acesso"
        else timedelta(days=settings.refresh_dias)
    )
    expira = agora + duracao
    corpo = {
        "sub": str(usuario_id),
        "tipo": tipo,
        "ver": versao,
        "sid": str(sessao_id),
        "iat": agora,
        "exp": expira,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(corpo, _segredo(), algorithm=ALGORITMO), expira


def ler_token(token: str, tipo: TipoToken) -> tuple[uuid.UUID, int, uuid.UUID] | None:
    """Valida o JWT e devolve (usuario_id, versao, sessao_id) ou None se for inválido."""
    try:
        corpo = jwt.decode(
            token, _segredo(), algorithms=[ALGORITMO], options={"require": ["exp", "sub", "sid"]}
        )
        if corpo.get("tipo") != tipo:
            return None
        return uuid.UUID(corpo["sub"]), int(corpo.get("ver", 0)), uuid.UUID(corpo["sid"])
    except (jwt.PyJWTError, ValueError, TypeError):
        return None


def _segredo() -> str:
    """Devolve o segredo de assinatura dos tokens."""
    return settings.jwt_secret.get_secret_value()
