import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import criar_token, gerar_hash_senha, ler_token, senha_confere
from app.modules.usuarios.models import SessaoUsuario, Usuario
from app.modules.usuarios.services.aparelho import nome_do_aparelho
from app.modules.usuarios.services.limite_tentativas import limite_login
from app.shared.entidade import agora_utc


class CredenciaisInvalidas(Exception):
    """E-mail ou senha errados, ou usuário inativo."""


class MuitasTentativas(Exception):
    """Login bloqueado temporariamente por excesso de erros."""

    def __init__(self, segundos: int) -> None:
        """Guarda quantos segundos faltam para liberar."""
        super().__init__(segundos)
        self.segundos = segundos


class SenhaErrada(CredenciaisInvalidas):
    """Credenciais erradas no login, com as tentativas que ainda restam."""

    def __init__(self, restantes: int) -> None:
        """Guarda quantas tentativas faltam antes de travar."""
        super().__init__(restantes)
        self.restantes = restantes


class SessaoInvalida(Exception):
    """Token ausente, vencido ou revogado."""


def autenticar(sessao: Session, email: str, senha: str, ip: str) -> Usuario:
    """Confere e-mail e senha respeitando o limite de tentativas."""
    chave = f"{email.lower()}|{ip}"
    if limite_login.bloqueado(chave):
        raise MuitasTentativas(limite_login.segundos_para_liberar(chave))
    usuario = sessao.scalar(select(Usuario).where(Usuario.email == email.lower()))
    if not senha_confere(senha, usuario.senha_hash if usuario else None) or not usuario.ativo:
        limite_login.registrar_falha(chave)
        raise SenhaErrada(limite_login.restantes(chave))
    limite_login.limpar(chave)
    return usuario


def abrir_sessao(sessao: Session, usuario: Usuario, user_agent: str | None) -> SessaoUsuario:
    """Registra o aparelho em que a conta acabou de ser aberta."""
    aberta = SessaoUsuario(usuario_id=usuario.id, aparelho=nome_do_aparelho(user_agent))
    sessao.add(aberta)
    sessao.commit()
    return aberta


def emitir_tokens(usuario: Usuario, sessao_id: uuid.UUID) -> tuple[str, object, str]:
    """Gera token de acesso, sua expiração e token de refresh da sessão."""
    acesso, expira = criar_token(usuario.id, "acesso", usuario.versao_token, sessao_id)
    refresh, _ = criar_token(usuario.id, "refresh", usuario.versao_token, sessao_id)
    return acesso, expira, refresh


def ler_sessao(sessao: Session, token: str | None, tipo: str) -> tuple[Usuario, SessaoUsuario]:
    """Devolve o usuário ativo e a sessão aberta donos de um token válido e não revogado."""
    lido = ler_token(token, tipo) if token else None
    if lido is None:
        raise SessaoInvalida
    usuario_id, versao, sessao_id = lido
    usuario = sessao.get(Usuario, usuario_id)
    aberta = sessao.get(SessaoUsuario, sessao_id)
    if usuario is None or not usuario.ativo or usuario.versao_token != versao:
        raise SessaoInvalida
    if aberta is None or aberta.usuario_id != usuario.id or aberta.encerrada_em is not None:
        raise SessaoInvalida
    return usuario, aberta


def usuario_do_token(sessao: Session, token: str | None, tipo: str) -> Usuario:
    """Devolve o usuário ativo dono de um token válido e não revogado."""
    return ler_sessao(sessao, token, tipo)[0]


def marcar_uso(sessao: Session, aberta: SessaoUsuario) -> None:
    """Anota que o aparelho acabou de renovar o acesso."""
    aberta.usada_em = agora_utc()
    sessao.commit()


def derrubar_todas(sessao: Session, usuario: Usuario) -> None:
    """Revoga os tokens e encerra os aparelhos do usuário (o commit fica com quem chamou)."""
    usuario.versao_token += 1
    _fechar(sessao, usuario.id, exceto=None)


def encerrar_sessao(sessao: Session, aberta: SessaoUsuario) -> None:
    """Tira um único aparelho da conta."""
    aberta.encerrada_em = agora_utc()
    sessao.commit()


def encerrar_outras(sessao: Session, usuario: Usuario, atual_id: uuid.UUID) -> None:
    """Tira da conta todos os aparelhos, menos o que fez o pedido."""
    _fechar(sessao, usuario.id, exceto=atual_id)
    sessao.commit()


def trocar_senha(
    sessao: Session, usuario: Usuario, atual: str, nova: str, atual_id: uuid.UUID
) -> None:
    """Troca a senha depois de conferir a atual e tira os outros aparelhos da conta."""
    if not senha_confere(atual, usuario.senha_hash):
        raise CredenciaisInvalidas
    usuario.senha_hash = gerar_hash_senha(nova)
    usuario.deve_trocar_senha = False
    encerrar_outras(sessao, usuario, atual_id)


def sessoes_abertas(sessao: Session, usuario_id: uuid.UUID) -> list[SessaoUsuario]:
    """Aparelhos com a conta aberta, do uso mais recente para o mais antigo."""
    consulta = (
        select(SessaoUsuario)
        .where(SessaoUsuario.usuario_id == usuario_id, SessaoUsuario.encerrada_em.is_(None))
        .order_by(SessaoUsuario.usada_em.desc())
    )
    return list(sessao.scalars(consulta))


def buscar_por_id(sessao: Session, usuario_id: uuid.UUID) -> Usuario | None:
    """Busca um usuário pelo id."""
    return sessao.get(Usuario, usuario_id)


def _fechar(sessao: Session, usuario_id: uuid.UUID, exceto: uuid.UUID | None) -> None:
    """Marca como encerradas as sessões abertas do usuário, menos a indicada."""
    filtro = [SessaoUsuario.usuario_id == usuario_id, SessaoUsuario.encerrada_em.is_(None)]
    if exceto is not None:
        filtro.append(SessaoUsuario.id != exceto)
    sessao.execute(update(SessaoUsuario).where(*filtro).values(encerrada_em=agora_utc()))
