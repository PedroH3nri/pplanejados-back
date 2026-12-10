"""Rotas dos Cadastros do montador: texturas, puxadores, molduras, pedras, mão de obra e margem."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.montador.dtos.cadastros import (
    EntradaFoto,
    LinhaPermissao,
    MolduraCadastro,
    Pedra,
    PuxadorCadastro,
    Regra,
    SaidaFoto,
    TexturaCadastro,
    Valores,
)
from app.modules.montador.services import cadastros as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/montador/cadastros", tags=["montador"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.USAR_MONTADOR))]
Editor = Annotated[Usuario, Depends(exigir(Acao.EDITAR_CADASTROS))]
VeCustos = Annotated[Usuario, Depends(exigir(Acao.VER_CUSTOS))]
Gerente = Annotated[Usuario, Depends(exigir(Acao.EDITAR_CUSTOS))]
Tipo = Literal["texturas", "puxadores", "pedras"]


@router.get("/texturas")
def texturas(usuario: Leitor, sessao: SessaoBanco) -> list[TexturaCadastro]:
    """Todas as texturas, inclusive as fora de linha."""
    return servico.listar_texturas(sessao, todas=True)


@router.put("/texturas/{item_id}")
def salvar_textura(
    item_id: str, dados: TexturaCadastro, usuario: Editor, sessao: SessaoBanco, request: Request
) -> TexturaCadastro:
    """Cria ou atualiza a textura; vale para orçamentos novos."""
    _mesmo_id(item_id, dados.id)
    salvo = servico.salvar_textura(sessao, usuario.perfil, dados)
    _auditar(sessao, usuario, "textura", dados.model_dump(mode="json"), request)
    return salvo


@router.get("/puxadores")
def puxadores(usuario: Leitor, sessao: SessaoBanco) -> list[PuxadorCadastro]:
    """Todos os modelos de puxador, inclusive os fora de linha."""
    return servico.listar_puxadores(sessao, todas=True)


@router.put("/puxadores/{item_id}")
def salvar_puxador(
    item_id: str, dados: PuxadorCadastro, usuario: Editor, sessao: SessaoBanco, request: Request
) -> PuxadorCadastro:
    """Cria ou atualiza o modelo de puxador; o 3D sai das medidas."""
    _mesmo_id(item_id, dados.id)
    salvo = servico.salvar_puxador(sessao, usuario.perfil, dados)
    _auditar(sessao, usuario, "puxador", dados.model_dump(mode="json"), request)
    return salvo


@router.get("/molduras")
def molduras(usuario: Leitor, sessao: SessaoBanco) -> list[MolduraCadastro]:
    """Todos os modelos de moldura, inclusive os fora de linha."""
    return servico.listar_molduras(sessao, todas=True)


@router.put("/molduras/{item_id}")
def salvar_moldura(
    item_id: str, dados: MolduraCadastro, usuario: Editor, sessao: SessaoBanco, request: Request
) -> MolduraCadastro:
    """Cria ou atualiza o modelo de moldura; o 3D e o custo saem das medidas."""
    _mesmo_id(item_id, dados.id)
    salvo = servico.salvar_moldura(sessao, usuario.perfil, dados)
    _auditar(sessao, usuario, "moldura", dados.model_dump(mode="json"), request)
    return salvo


@router.get("/pedras")
def pedras(usuario: Leitor, sessao: SessaoBanco) -> list[Pedra]:
    """Todas as pedras do tampo, inclusive as fora de linha."""
    return servico.listar_pedras(sessao, todas=True)


@router.put("/pedras/{item_id}")
def salvar_pedra(
    item_id: str, dados: Pedra, usuario: Editor, sessao: SessaoBanco, request: Request
) -> Pedra:
    """Cria ou atualiza a pedra; vale para orçamentos novos."""
    _mesmo_id(item_id, dados.id)
    salvo = servico.salvar_pedra(sessao, usuario.perfil, dados)
    _auditar(sessao, usuario, "pedra", dados.model_dump(mode="json"), request)
    return salvo


@router.get("/{tipo}/{item_id}/foto")
def foto(tipo: Tipo, item_id: str, usuario: Leitor, sessao: SessaoBanco) -> SaidaFoto:
    """Foto do item do cadastro, se tiver."""
    try:
        return SaidaFoto(foto=servico.foto(sessao, tipo, item_id))
    except servico.ItemNaoEncontradoError as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item não encontrado.") from erro


@router.put("/{tipo}/{item_id}/foto", status_code=status.HTTP_204_NO_CONTENT)
def trocar_foto(
    tipo: Tipo,
    item_id: str,
    dados: EntradaFoto,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Troca ou tira a foto do item."""
    try:
        servico.trocar_foto(sessao, usuario.perfil, tipo, item_id, dados.foto)
    except servico.ItemNaoEncontradoError as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item não encontrado.") from erro
    depois = {"tipo": tipo, "id": item_id, "tem_foto": dados.foto is not None}
    _auditar(sessao, usuario, "foto_cadastro", depois, request)


@router.get("/valores")
def valores(usuario: VeCustos, sessao: SessaoBanco) -> Valores:
    """Mão de obra e margem da empresa."""
    return servico.valores(sessao)


@router.put("/valores")
def salvar_valores(
    dados: Valores, usuario: Gerente, sessao: SessaoBanco, request: Request
) -> Valores:
    """Grava mão de obra e margem; só o gerente."""
    antes = servico.valores(sessao).model_dump()
    salvo = servico.salvar_valores(sessao, usuario.perfil, dados)
    registrar(
        sessao,
        usuario,
        "valores_montador",
        None,
        "editar",
        antes,
        salvo.model_dump(),
        ip_cliente(request),
    )
    sessao.commit()
    return salvo


@router.get("/regras")
def regras(usuario: Leitor) -> list[Regra]:
    """Regras construtivas que o montador aplica."""
    return servico.regras()


@router.get("/permissoes")
def permissoes(usuario: Leitor) -> list[LinhaPermissao]:
    """O que cada perfil pode fazer."""
    return servico.permissoes()


def _mesmo_id(item_id: str, corpo: str) -> None:
    """O id da rota e o do corpo precisam ser o mesmo."""
    if item_id != corpo:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Id diferente do da rota.")


def _auditar(
    sessao: Session, usuario: Usuario, entidade: str, depois: dict, request: Request
) -> None:
    """Registra a alteração do cadastro e grava."""
    registrar(sessao, usuario, entidade, None, "salvar", None, depois, ip_cliente(request))
    sessao.commit()
