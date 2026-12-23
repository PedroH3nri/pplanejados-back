import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.modules.auditoria.dtos.auditoria_dtos import ItemHistorico
from app.modules.equipe.dtos.equipe_dtos import (
    EquipeEntrada,
    EquipeSaida,
    FuncionarioAtualizar,
    FuncionarioCriar,
    FuncionarioResumo,
    FuncionarioSaida,
    PessoaDeMontagem,
)
from app.modules.equipe.models import Equipe
from app.modules.equipe.services import equipe_service, funcionario_service
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/equipe", tags=["equipe"])
Admin = Annotated[Usuario, Depends(exigir(Acao.GERIR_EQUIPE))]
Gestao = Annotated[Usuario, Depends(exigir(Acao.VER_EQUIPE))]
DeMontagem = Annotated[Usuario, Depends(exigir(Acao.MONTAR_EQUIPES))]


@router.get("/funcionarios")
def listar_funcionarios(
    _: Gestao, sessao: SessaoBanco, inativos: bool = False
) -> list[FuncionarioSaida]:
    """Todo mundo da empresa, do escritório e da obra."""
    return [
        FuncionarioSaida.model_validate(f) for f in funcionario_service.listar(sessao, inativos)
    ]


@router.post("/funcionarios", status_code=status.HTTP_201_CREATED)
def criar_funcionario(
    dados: FuncionarioCriar, admin: Admin, sessao: SessaoBanco, request: Request
) -> FuncionarioSaida:
    """Cadastra um funcionário; só quem usa o sistema recebe login."""
    with _erros():
        funcionario = funcionario_service.criar(sessao, dados, admin, ip_cliente(request))
    return FuncionarioSaida.model_validate(funcionario)


@router.get("/funcionarios/{funcionario_id}")
def obter_funcionario(
    funcionario_id: uuid.UUID, _: Gestao, sessao: SessaoBanco
) -> FuncionarioSaida:
    """Dados de um funcionário para a ficha."""
    with _erros():
        return FuncionarioSaida.model_validate(funcionario_service.obter(sessao, funcionario_id))


@router.patch("/funcionarios/{funcionario_id}")
def atualizar_funcionario(
    funcionario_id: uuid.UUID,
    dados: FuncionarioAtualizar,
    admin: Admin,
    sessao: SessaoBanco,
    request: Request,
) -> FuncionarioSaida:
    """Muda dados, equipe, acesso ou situação de um funcionário."""
    with _erros():
        funcionario = funcionario_service.atualizar(
            sessao, funcionario_id, dados, admin, ip_cliente(request)
        )
    return FuncionarioSaida.model_validate(funcionario)


@router.get("/funcionarios/{funcionario_id}/historico")
def historico_funcionario(
    funcionario_id: uuid.UUID, _: Gestao, sessao: SessaoBanco
) -> list[ItemHistorico]:
    """O que mudou no cadastro do funcionário."""
    with _erros():
        funcionario = funcionario_service.obter(sessao, funcionario_id)
    return [
        ItemHistorico.model_validate(r) for r in funcionario_service.historico(sessao, funcionario)
    ]


@router.get("/pessoas")
def pessoas_de_montagem(_: DeMontagem, sessao: SessaoBanco) -> list[PessoaDeMontagem]:
    """Quem vai às montagens (ativos e de montagem), para montar a equipe."""
    return [
        PessoaDeMontagem.model_validate(f)
        for f in funcionario_service.listar(sessao)
        if f.de_montagem
    ]


@router.get("/equipes")
def listar_equipes(_: DeMontagem, sessao: SessaoBanco) -> list[EquipeSaida]:
    """Equipes com as pessoas ativas de cada uma."""
    return [_saida(e) for e in equipe_service.listar(sessao)]


@router.post("/equipes", status_code=status.HTTP_201_CREATED)
def criar_equipe(
    dados: EquipeEntrada, usuario: DeMontagem, sessao: SessaoBanco, request: Request
) -> EquipeSaida:
    """Cria uma equipe com as pessoas e o líder."""
    with _erros():
        return _saida(equipe_service.salvar(sessao, None, dados, usuario, ip_cliente(request)))


@router.patch("/equipes/{equipe_id}")
def atualizar_equipe(
    equipe_id: uuid.UUID,
    dados: EquipeEntrada,
    usuario: DeMontagem,
    sessao: SessaoBanco,
    request: Request,
) -> EquipeSaida:
    """Troca nome, pessoas e líder da equipe."""
    with _erros():
        return _saida(equipe_service.salvar(sessao, equipe_id, dados, usuario, ip_cliente(request)))


def _saida(equipe: Equipe) -> EquipeSaida:
    """Equipe só com as pessoas ativas."""
    saida = EquipeSaida.model_validate(equipe)
    membros = [FuncionarioResumo.model_validate(m) for m in equipe.membros if m.ativo]
    return saida.model_copy(update={"membros": membros})


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz os erros dos serviços de equipe em respostas HTTP."""
    try:
        yield
    except (funcionario_service.FuncionarioNaoEncontrado, equipe_service.EquipeNaoEncontrada):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None
    except funcionario_service.EmailEmUso:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe login com este e-mail.") from None
    except equipe_service.NomeDeEquipeEmUso:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe equipe com este nome.") from None
    except funcionario_service.OperacaoProibida:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "O sistema precisa de pelo menos um gerente ativo."
        ) from None
    except (funcionario_service.DadosInvalidos, equipe_service.MembrosInvalidos) as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from None
