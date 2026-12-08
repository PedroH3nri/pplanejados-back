import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.modules.usuarios.dtos.usuario_dtos import RedefinirSenhaEntrada, UsuarioSaida
from app.modules.usuarios.models import Usuario
from app.modules.usuarios.services import usuario_service as servico
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/usuarios", tags=["usuarios"])
Gerente = Annotated[Usuario, Depends(exigir(Acao.REDEFINIR_SENHA))]
EquipeLogada = Annotated[Usuario, Depends(exigir(Acao.LISTAR_USUARIOS))]


@router.get("")
def listar(_: EquipeLogada, sessao: SessaoBanco) -> list[UsuarioSaida]:
    """Lista os usuários (filtros de vendedor); o cadastro fica em Equipe › Funcionários."""
    return [UsuarioSaida.model_validate(u) for u in servico.listar(sessao)]


@router.post("/{usuario_id}/senha", status_code=status.HTTP_204_NO_CONTENT)
def redefinir_senha(
    usuario_id: uuid.UUID,
    dados: RedefinirSenhaEntrada,
    admin: Gerente,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Define uma senha nova para quem esqueceu a sua (só gerente)."""
    try:
        servico.redefinir_senha(sessao, usuario_id, dados.nova_senha, admin, ip_cliente(request))
    except servico.UsuarioNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado.") from None
