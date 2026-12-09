"""Rotas dos estilos do montador e dos ambientes salvos (planta e móveis juntos)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.modules.montador.dtos.ambientes import (
    AmbienteAberto,
    AmbienteSalvo,
    Estilo,
    PedidoAmbiente,
    TipoComodo,
)
from app.modules.montador.dtos.base import Identificador
from app.modules.montador.services import ambientes as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

estilos = APIRouter(prefix="/montador/estilos", tags=["montador"])
router = APIRouter(prefix="/montador/ambientes", tags=["montador"])
Montador = Annotated[Usuario, Depends(exigir(Acao.USAR_MONTADOR))]
Editor = Annotated[Usuario, Depends(exigir(Acao.EDITAR_CADASTROS))]
Gerente = Annotated[Usuario, Depends(exigir(Acao.APAGAR_AMBIENTES))]
NAO_ACHOU = "Ambiente não encontrado."


@estilos.get("")
def listar_estilos(usuario: Montador, sessao: SessaoBanco, todos: bool = False) -> list[Estilo]:
    """Estilos para escolher no ambiente; com todos=true vêm também os desativados."""
    return servico.listar_estilos(sessao, usuario.perfil, todos)


@estilos.put("/{estilo_id}")
def salvar_estilo(
    estilo_id: Identificador, dados: Estilo, usuario: Editor, sessao: SessaoBanco
) -> Estilo:
    """Cria ou atualiza o estilo (gerente e marceneiro)."""
    if dados.id != estilo_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "O id do estilo não confere.")
    estilo = servico.salvar_estilo(sessao, usuario.perfil, dados)
    sessao.commit()
    return estilo


@router.get("")
def listar(
    usuario: Montador,
    sessao: SessaoBanco,
    busca: Annotated[str, Query(max_length=80)] = "",
    tipo: TipoComodo | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[AmbienteSalvo]:
    """Ambientes salvos, mais recentes primeiro, por nome, orçamento ou cômodo."""
    itens, total = servico.listar_ambientes(
        sessao, usuario.perfil, busca, tipo or "", limite, deslocamento
    )
    return Pagina(itens=itens, total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def salvar(dados: PedidoAmbiente, usuario: Montador, sessao: SessaoBanco) -> AmbienteSalvo:
    """Guarda o ambiente (planta e móveis) como versão 1."""
    ambiente = servico.salvar_ambiente(sessao, usuario.perfil, usuario.nome, dados)
    sessao.commit()
    return ambiente


@router.get("/{ambiente_id}")
def abrir(ambiente_id: int, usuario: Montador, sessao: SessaoBanco) -> AmbienteAberto:
    """Ambiente com o projeto, para abrir ou colar no montador."""
    return _achado(servico.abrir_ambiente(sessao, usuario.perfil, ambiente_id))


@router.put("/{ambiente_id}")
def atualizar(
    ambiente_id: int, dados: PedidoAmbiente, usuario: Montador, sessao: SessaoBanco
) -> AmbienteSalvo:
    """Salva por cima e sobe a versão."""
    ambiente = _achado(
        servico.atualizar_ambiente(sessao, usuario.perfil, usuario.nome, ambiente_id, dados)
    )
    sessao.commit()
    return ambiente


@router.post("/{ambiente_id}/duplicar", status_code=status.HTTP_201_CREATED)
def duplicar(ambiente_id: int, usuario: Montador, sessao: SessaoBanco) -> AmbienteSalvo:
    """Cópia do ambiente com "(cópia)" no nome."""
    copia = _achado(servico.duplicar_ambiente(sessao, usuario.perfil, usuario.nome, ambiente_id))
    sessao.commit()
    return copia


@router.delete("/{ambiente_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar(ambiente_id: int, usuario: Gerente, sessao: SessaoBanco) -> Response:
    """Tira o ambiente da lista (só o gerente); o registro fica guardado."""
    if not servico.apagar_ambiente(sessao, usuario.perfil, ambiente_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NAO_ACHOU)
    sessao.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _achado[T](valor: T | None) -> T:
    """Devolve o valor ou responde 404."""
    if valor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NAO_ACHOU)
    return valor
