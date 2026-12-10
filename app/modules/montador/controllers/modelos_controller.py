"""Rotas dos modelos de móvel ("Salvar como modelo" e "Inserir modelo" no montador)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.modules.montador.dtos.modelos import ModeloMovel, PedidoModeloMovel
from app.modules.montador.services import modelos as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.permissoes import Acao

router = APIRouter(prefix="/montador/modelos", tags=["montador"])
Montador = Annotated[Usuario, Depends(exigir(Acao.USAR_MONTADOR))]
Editor = Annotated[Usuario, Depends(exigir(Acao.EDITAR_CADASTROS))]


@router.get("")
def listar(usuario: Montador, sessao: SessaoBanco) -> list[ModeloMovel]:
    """Modelos da empresa para inserir no montador."""
    return servico.listar_modelos(sessao)


@router.post("", status_code=status.HTTP_201_CREATED)
def salvar(dados: PedidoModeloMovel, usuario: Montador, sessao: SessaoBanco) -> ModeloMovel:
    """Guarda a seleção como modelo, para todos da empresa."""
    modelo = servico.salvar_modelo(sessao, usuario.nome, dados)
    sessao.commit()
    return modelo


@router.delete("/{modelo_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar(modelo_id: int, usuario: Editor, sessao: SessaoBanco) -> Response:
    """Tira o modelo da lista (gerente e marceneiro); o registro fica guardado."""
    if not servico.apagar_modelo(sessao, modelo_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Modelo não encontrado.")
    sessao.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
