"""Rotas dos dados fiscais da empresa (Ajustes > Dados fiscais da empresa)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.modules.empresa.dtos.empresa_dtos import DadosFiscaisEntrada, DadosFiscaisSaida
from app.modules.empresa.models import ConfiguracaoEmpresa
from app.modules.empresa.services import empresa_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/empresa", tags=["empresa"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_INVENTARIO))]
Gerente = Annotated[Usuario, Depends(exigir(Acao.EDITAR_DADOS_FISCAIS))]


@router.get("/fiscal")
def obter(_: Leitor, sessao: SessaoBanco) -> DadosFiscaisSaida:
    """Regime e dados fiscais da empresa (o cadastro de produto usa o regime)."""
    configuracao = servico.obter(sessao)
    sessao.commit()
    return saida(configuracao)


@router.put("/fiscal")
def salvar(
    dados: DadosFiscaisEntrada, gerente: Gerente, sessao: SessaoBanco, request: Request
) -> DadosFiscaisSaida:
    """Só o gerente troca o regime e os dados fiscais."""
    return saida(servico.salvar(sessao, gerente, dados, ip_cliente(request)))


def saida(configuracao: ConfiguracaoEmpresa) -> DadosFiscaisSaida:
    """Dados fiscais com o tipo de código de ICMS e o PIS/COFINS do regime."""
    pis, cofins = servico.pis_cofins(configuracao.regime_tributario)
    return DadosFiscaisSaida(
        razao_social=configuracao.razao_social,
        cnpj=configuracao.cnpj,
        inscricao_estadual=configuracao.inscricao_estadual,
        uf=configuracao.uf,
        regime_tributario=configuracao.regime_tributario,
        icms_por="csosn" if servico.usa_csosn(configuracao.regime_tributario) else "cst",
        pis=pis,
        cofins=cofins,
    )
