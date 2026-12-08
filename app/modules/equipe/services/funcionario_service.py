import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import gerar_hash_senha
from app.modules.auditoria.models import RegistroAuditoria
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.equipe.dtos.equipe_dtos import (
    AcessoEntrada,
    FuncionarioAtualizar,
    FuncionarioCriar,
)
from app.modules.equipe.models import Equipe, Funcionario
from app.modules.usuarios.dtos.usuario_dtos import UsuarioCriar
from app.modules.usuarios.models import Usuario
from app.modules.usuarios.services import usuario_service
from app.modules.usuarios.services.autenticacao_service import derrubar_todas
from app.modules.usuarios.services.usuario_service import EmailEmUso, OperacaoProibida

LIMITE_HISTORICO = 30

__all__ = ["EmailEmUso", "OperacaoProibida"]


class FuncionarioNaoEncontrado(Exception):
    """Funcionário que não existe."""


class DadosInvalidos(Exception):
    """Combinação que não faz sentido (equipe para quem não é de obra, acesso sem senha...)."""


def listar(sessao: Session, inativos: bool = False) -> list[Funcionario]:
    """Funcionários em ordem alfabética; inativos só se pedido."""
    consulta = select(Funcionario)
    if not inativos:
        consulta = consulta.where(Funcionario.ativo.is_(True))
    pessoas = sessao.scalars(consulta).unique()
    return sorted(pessoas, key=lambda f: f.nome_atual.casefold())


def obter(sessao: Session, funcionario_id: uuid.UUID) -> Funcionario:
    """Busca um funcionário pelo id."""
    funcionario = sessao.get(Funcionario, funcionario_id)
    if funcionario is None:
        raise FuncionarioNaoEncontrado
    return funcionario


def do_usuario(sessao: Session, usuario_id: uuid.UUID) -> Funcionario | None:
    """O funcionário que usa este login, se houver."""
    return sessao.scalar(select(Funcionario).where(Funcionario.usuario_id == usuario_id))


def criar(
    sessao: Session, dados: FuncionarioCriar, autor: Usuario | None, ip: str | None
) -> Funcionario:
    """Cadastra o funcionário e, se ele usa o sistema, o login dele."""
    funcionario = Funcionario(
        nome=dados.nome,
        funcao=dados.funcao,
        telefone=dados.telefone,
        criado_por=autor.id if autor else None,
    )
    _definir_equipe(sessao, funcionario, dados.equipe_id)
    if dados.acesso:
        funcionario.usuario = _novo_login(sessao, dados.nome, dados.acesso, autor, ip)
        funcionario.usuario.telefone = dados.telefone
    sessao.add(funcionario)
    sessao.flush()
    depois = {"funcao": funcionario.funcao, "acesso": bool(dados.acesso)}
    registrar(sessao, autor, "funcionario", funcionario.id, "criar", None, depois, ip)
    sessao.commit()
    return funcionario


def atualizar(
    sessao: Session,
    funcionario_id: uuid.UUID,
    dados: FuncionarioAtualizar,
    autor: Usuario,
    ip: str | None,
) -> Funcionario:
    """Muda os dados, a equipe, o acesso ou a situação de um funcionário."""
    funcionario = obter(sessao, funcionario_id)
    mudancas = dados.model_dump(exclude_unset=True, exclude={"acesso"})
    antes = _resumo(funcionario)
    for campo in ("nome", "telefone"):
        if campo in mudancas:
            setattr(funcionario, campo, mudancas[campo])
            if funcionario.usuario:
                setattr(funcionario.usuario, campo, mudancas[campo])
    if "funcao" in mudancas:
        funcionario.funcao = mudancas["funcao"]
    if "equipe_id" in mudancas:
        _definir_equipe(sessao, funcionario, mudancas["equipe_id"])
    elif not funcionario.de_montagem:
        _sair_da_equipe(funcionario)
    if "acesso" in dados.model_fields_set:
        _trocar_acesso(sessao, funcionario, dados.acesso, autor, ip)
    if "ativo" in mudancas:
        _trocar_situacao(sessao, funcionario, mudancas["ativo"], autor, ip)
    depois = _resumo(funcionario)
    alterado = {k: v for k, v in depois.items() if antes[k] != v}
    if alterado:
        antes = {k: antes[k] for k in alterado}
        if "telefone" in alterado:
            antes["telefone"], alterado["telefone"] = "anterior", "novo"
        registrar(sessao, autor, "funcionario", funcionario.id, "alterar", antes, alterado, ip)
    sessao.commit()
    return funcionario


def historico(sessao: Session, funcionario: Funcionario) -> list[RegistroAuditoria]:
    """Registros de auditoria do funcionário, do mais novo para o mais antigo."""
    consulta = (
        select(RegistroAuditoria)
        .where(
            RegistroAuditoria.entidade == "funcionario",
            RegistroAuditoria.entidade_id == funcionario.id,
        )
        .order_by(RegistroAuditoria.criado_em.desc())
        .limit(LIMITE_HISTORICO)
    )
    return list(sessao.scalars(consulta))


def _definir_equipe(sessao: Session, funcionario: Funcionario, equipe_id: uuid.UUID | None) -> None:
    """Põe ou tira a pessoa de uma equipe; só quem trabalha nas obras fica numa equipe."""
    if equipe_id is None or not funcionario.de_montagem:
        if equipe_id is not None:
            raise DadosInvalidos("Só quem trabalha nas obras fica numa equipe.")
        _sair_da_equipe(funcionario)
        return
    equipe = sessao.get(Equipe, equipe_id)
    if equipe is None or not equipe.ativo:
        raise DadosInvalidos("Equipe não encontrada.")
    if funcionario.equipe is not equipe:
        _sair_da_equipe(funcionario)
        funcionario.equipe = equipe


def _sair_da_equipe(funcionario: Funcionario) -> None:
    """Tira a pessoa da equipe e da liderança dela."""
    equipe = funcionario.equipe
    if equipe is not None and equipe.lider_id == funcionario.id:
        equipe.lider = None
    funcionario.equipe = None


def _novo_login(
    sessao: Session, nome: str, acesso: AcessoEntrada, autor: Usuario | None, ip: str | None
) -> Usuario:
    """Cria o login; até o convite por e-mail, o gerente define a senha inicial."""
    if not acesso.senha_inicial:
        raise DadosInvalidos("Defina a senha inicial (a pessoa troca em Meu perfil).")
    dados = UsuarioCriar(
        nome=nome, email=acesso.email, perfil=acesso.perfil, senha_inicial=acesso.senha_inicial
    )
    return usuario_service.preparar(sessao, dados, autor, ip)


def _trocar_acesso(
    sessao: Session,
    funcionario: Funcionario,
    acesso: AcessoEntrada | None,
    autor: Usuario,
    ip: str | None,
) -> None:
    """Dá, muda ou tira o login (tirar desativa o usuário e derruba os aparelhos)."""
    usuario = funcionario.usuario
    if acesso is None:
        if usuario is not None:
            usuario_service.aplicar(sessao, usuario, {"ativo": False}, autor, ip)
        return
    if usuario is None:
        funcionario.usuario = _novo_login(sessao, funcionario.nome, acesso, autor, ip)
        funcionario.usuario.telefone = funcionario.telefone
        return
    mudancas = {"email": acesso.email.lower(), "perfil": acesso.perfil, "ativo": True}
    usuario_service.aplicar(sessao, usuario, mudancas, autor, ip)
    if acesso.senha_inicial:
        usuario.senha_hash = gerar_hash_senha(acesso.senha_inicial)
        derrubar_todas(sessao, usuario)
        registrar(sessao, autor, "usuario", usuario.id, "redefinir_senha", None, None, ip)


def _trocar_situacao(
    sessao: Session, funcionario: Funcionario, ativo: bool, autor: Usuario, ip: str | None
) -> None:
    """Desativar tira da equipe e bloqueia o login; reativar devolve o login."""
    if funcionario.ativo == ativo:
        return
    if funcionario.usuario is not None:
        usuario_service.aplicar(sessao, funcionario.usuario, {"ativo": ativo}, autor, ip)
    if not ativo:
        _sair_da_equipe(funcionario)
    funcionario.ativo = ativo


def _resumo(funcionario: Funcionario) -> dict:
    """O que a auditoria compara (o telefone vai para o registro só como "anterior" e "novo")."""
    usuario = funcionario.usuario
    return {
        "nome": funcionario.nome_atual,
        "funcao": funcionario.funcao.value,
        "telefone": funcionario.telefone_atual,
        "equipe": funcionario.equipe.nome if funcionario.equipe else None,
        "acesso": usuario.perfil.value if usuario and usuario.ativo else None,
        "ativo": funcionario.ativo,
    }
