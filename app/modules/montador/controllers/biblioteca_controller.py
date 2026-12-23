"""Rotas dos móveis salvos do montador (Fábrica > Móveis salvos e "Usar móvel salvo")."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.modules.montador.dtos.orcamento import AmbienteMovel, MovelSalvo, PedidoMovelSalvo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services import biblioteca as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/montador/moveis-salvos", tags=["montador"])
Montador = Annotated[Usuario, Depends(exigir(Acao.USAR_MONTADOR))]


class FotoMovel(BaseModel):
    """Foto do móvel salvo (data URL de imagem)."""

    foto: str | None


@router.get("")
def listar(
    usuario: Montador,
    sessao: SessaoBanco,
    busca: Annotated[str, Query(max_length=80)] = "",
    ambiente: AmbienteMovel | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 12,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[MovelSalvo]:
    """Móveis salvos, mais novos primeiro, por nome, orçamento ou ambiente."""
    itens, total = servico.listar_moveis(
        sessao, usuario.perfil, busca, ambiente or "", limite, deslocamento
    )
    return Pagina(itens=itens, total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def salvar(dados: PedidoMovelSalvo, usuario: Montador, sessao: SessaoBanco) -> MovelSalvo:
    """Guarda uma cópia do móvel na biblioteca, com medidas e preço de hoje."""
    movel = servico.salvar_movel(sessao, usuario.perfil, usuario.nome, dados)
    sessao.commit()
    return movel


@router.get("/{movel_id}")
def abrir(movel_id: int, usuario: Montador, sessao: SessaoBanco) -> Projeto:
    """Projeto do móvel salvo (para ver; não conta uso)."""
    projeto = servico.abrir_movel(sessao, usuario.perfil, movel_id)
    if projeto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Móvel salvo não encontrado.")
    return projeto


@router.post("/{movel_id}/usar")
def usar(movel_id: int, usuario: Montador, sessao: SessaoBanco) -> Projeto:
    """Cópia do projeto para um móvel novo; conta mais um uso. O salvo não muda."""
    projeto = servico.usar_movel(sessao, usuario.perfil, movel_id)
    if projeto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Móvel salvo não encontrado.")
    return projeto


@router.get("/{movel_id}/foto")
def foto(movel_id: int, usuario: Montador, sessao: SessaoBanco) -> FotoMovel:
    """Foto guardada com o móvel, se tiver."""
    return FotoMovel(foto=servico.foto_do_movel(sessao, usuario.perfil, movel_id))
