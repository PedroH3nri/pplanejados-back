import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.usuarios.models import SessaoUsuario, Usuario
from app.modules.usuarios.services import autenticacao_service
from app.shared import arquivos

PASTA_FOTOS = "usuarios"
LIMITE_HISTORICO = 30


class SessaoNaoEncontrada(Exception):
    """Aparelho que não existe, já saiu ou é de outra pessoa."""


def atualizar(sessao: Session, usuario: Usuario, mudancas: dict, ip: str | None) -> Usuario:
    """Grava nome, telefone do próprio usuário, com auditoria."""
    antes = {campo: getattr(usuario, campo) for campo in mudancas}
    for campo, valor in mudancas.items():
        setattr(usuario, campo, valor)
    registrar(sessao, usuario, "usuario", usuario.id, "atualizar_perfil", antes, mudancas, ip)
    sessao.commit()
    return usuario


def trocar_foto(sessao: Session, usuario: Usuario, conteudo: bytes, ip: str | None) -> Usuario:
    """Grava a foto nova do perfil e apaga a anterior."""
    nome = arquivos.salvar_imagem(conteudo, PASTA_FOTOS)
    anterior, usuario.foto = usuario.foto, nome
    registrar(sessao, usuario, "usuario", usuario.id, "trocar_foto", None, None, ip)
    sessao.commit()
    arquivos.remover(anterior, PASTA_FOTOS)
    return usuario


def remover_foto(sessao: Session, usuario: Usuario, ip: str | None) -> Usuario:
    """Tira a foto do perfil e apaga o arquivo."""
    anterior, usuario.foto = usuario.foto, None
    registrar(sessao, usuario, "usuario", usuario.id, "remover_foto", None, None, ip)
    sessao.commit()
    arquivos.remover(anterior, PASTA_FOTOS)
    return usuario


def caminho_da_foto(usuario: Usuario) -> str | None:
    """Caminho do arquivo da foto no disco, ou None se não houver."""
    return str(arquivos.pasta(PASTA_FOTOS) / usuario.foto) if usuario.foto else None


def tirar_aparelho(sessao: Session, usuario: Usuario, sessao_id: uuid.UUID) -> None:
    """Tira da conta um aparelho do próprio usuário."""
    aberta = sessao.get(SessaoUsuario, sessao_id)
    if aberta is None or aberta.usuario_id != usuario.id or aberta.encerrada_em is not None:
        raise SessaoNaoEncontrada
    autenticacao_service.encerrar_sessao(sessao, aberta)


def historico(sessao: Session, usuario: Usuario) -> list[RegistroAuditoria]:
    """O que o próprio usuário fez no sistema, do mais novo para o mais antigo."""
    consulta = (
        select(RegistroAuditoria)
        .where(RegistroAuditoria.usuario_id == usuario.id)
        .order_by(RegistroAuditoria.criado_em.desc())
        .limit(LIMITE_HISTORICO)
    )
    return list(sessao.scalars(consulta))
