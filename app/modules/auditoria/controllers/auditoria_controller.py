from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.modules.auditoria.dtos.auditoria_dtos import RegistroAuditoriaSaida
from app.modules.auditoria.services import auditoria_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/auditoria", tags=["auditoria"])
Gerente = Annotated[Usuario, Depends(exigir(Acao.VER_AUDITORIA))]


@router.get("")
def listar(
    _: Gerente,
    sessao: SessaoBanco,
    entidade: Annotated[str | None, Query(max_length=40)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[RegistroAuditoriaSaida]:
    """Lista o log de auditoria, do mais novo para o mais antigo."""
    itens, total = servico.listar(sessao, entidade, limite, deslocamento)
    nomes = servico.nomes_dos_autores(sessao, itens)
    saida = [
        RegistroAuditoriaSaida.model_validate(r).model_copy(
            update={"usuario_nome": nomes.get(r.usuario_id)}
        )
        for r in itens
    ]
    return Pagina(itens=saida, total=total)
