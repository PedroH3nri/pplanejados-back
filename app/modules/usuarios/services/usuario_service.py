import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import gerar_hash_senha
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.usuarios.dtos.usuario_dtos import UsuarioCriar
from app.modules.usuarios.models import Perfil, Usuario
from app.modules.usuarios.services.autenticacao_service import derrubar_todas


class EmailEmUso(Exception):
    """Já existe usuário com este e-mail."""


class UsuarioNaoEncontrado(Exception):
    """Usuário inexistente."""


class OperacaoProibida(Exception):
    """Ação que deixaria o sistema sem gerente ativo."""


def listar(sessao: Session) -> list[Usuario]:
    """Lista todos os usuários em ordem alfabética."""
    return list(sessao.scalars(select(Usuario).order_by(Usuario.nome)))


def preparar(
    sessao: Session, dados: UsuarioCriar, autor: Usuario | None, ip: str | None
) -> Usuario:
    """Cria o usuário com auditoria, sem commit (quem chama grava junto o resto)."""
    email = dados.email.lower()
    if email_em_uso(sessao, email):
        raise EmailEmUso
    usuario = Usuario(
        nome=dados.nome,
        email=email,
        perfil=dados.perfil,
        senha_hash=gerar_hash_senha(dados.senha_inicial),
        deve_trocar_senha=autor is not None,
        criado_por=autor.id if autor else None,
    )
    sessao.add(usuario)
    sessao.flush()
    registrar(sessao, autor, "usuario", usuario.id, "criar", None, {"perfil": usuario.perfil}, ip)
    return usuario


def email_em_uso(sessao: Session, email: str, exceto: uuid.UUID | None = None) -> bool:
    """Diz se outro usuário já tem este e-mail."""
    consulta = select(Usuario.id).where(Usuario.email == email.lower())
    if exceto is not None:
        consulta = consulta.where(Usuario.id != exceto)
    return sessao.scalar(consulta) is not None


def aplicar(
    sessao: Session, usuario: Usuario, mudancas: dict, autor: Usuario | None, ip: str | None
) -> None:
    """Muda nome, e-mail, perfil ou situação sem commit, sem deixar o sistema sem gerente."""
    mudancas = {k: v for k, v in mudancas.items() if getattr(usuario, k) != v}
    if not mudancas:
        return
    perde_gerente = usuario.perfil == Perfil.GERENTE and (
        mudancas.get("perfil", Perfil.GERENTE) != Perfil.GERENTE or mudancas.get("ativo") is False
    )
    if perde_gerente and usuario.ativo and _gerentes_ativos(sessao) <= 1:
        raise OperacaoProibida
    if "email" in mudancas and email_em_uso(sessao, mudancas["email"], usuario.id):
        raise EmailEmUso
    antes = {k: getattr(usuario, k) for k in mudancas}
    for campo, valor in mudancas.items():
        setattr(usuario, campo, valor)
    if {"perfil", "email"} & mudancas.keys() or mudancas.get("ativo") is False:
        derrubar_todas(sessao, usuario)
    registrar(sessao, autor, "usuario", usuario.id, "alterar", antes, mudancas, ip)


def redefinir_senha(
    sessao: Session, usuario_id: uuid.UUID, nova_senha: str, autor: Usuario, ip: str | None
) -> None:
    """Define uma senha nova para o usuário e derruba as sessões abertas dele."""
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise UsuarioNaoEncontrado
    usuario.senha_hash = gerar_hash_senha(nova_senha)
    usuario.deve_trocar_senha = True
    derrubar_todas(sessao, usuario)
    registrar(sessao, autor, "usuario", usuario.id, "redefinir_senha", None, None, ip)
    sessao.commit()


def _gerentes_ativos(sessao: Session) -> int:
    """Conta gerentes ativos."""
    consulta = select(func.count()).where(Usuario.perfil == Perfil.GERENTE, Usuario.ativo.is_(True))
    return sessao.scalar(consulta) or 0
