"""Rotas de vendas e pagamentos: fechar venda, parcelas, recebimentos, comprovantes e indicações."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse, Response

from app.modules.clientes.dtos.cliente_dtos import PessoaResumo
from app.modules.orcamentos.services import orcamento_service as orcamentos
from app.modules.usuarios.models import Usuario
from app.modules.vendas.dtos.venda_dtos import (
    FecharVenda,
    ParcelaSaida,
    ResumoPagamentos,
    VendaSaida,
)
from app.modules.vendas.models import Parcela, Venda
from app.modules.vendas.services import venda_service as servico
from app.shared.arquivos import TAMANHO_MAXIMO, ComprovanteInvalido
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(tags=["vendas"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_PAGAMENTOS))]
LeitorOrcamento = Annotated[Usuario, Depends(exigir(Acao.VER_ORCAMENTOS))]
Vendedor = Annotated[Usuario, Depends(exigir(Acao.FECHAR_VENDA))]
Caixa = Annotated[Usuario, Depends(exigir(Acao.RECEBER_PAGAMENTO))]
Pagador = Annotated[Usuario, Depends(exigir(Acao.PAGAR_INDICACAO))]
Aba = Literal["receber", "recebidos"]
TIPOS = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp", "pdf": "application/pdf"}


@router.post("/orcamentos/{orcamento_id}/fechar-venda", status_code=status.HTTP_201_CREATED)
def fechar(
    orcamento_id: uuid.UUID,
    dados: FecharVenda,
    usuario: Vendedor,
    sessao: SessaoBanco,
    request: Request,
) -> VendaSaida:
    """Cliente aprovou: fecha a venda da versão enviada e gera as parcelas."""
    with _erros():
        venda = servico.fechar(sessao, usuario, orcamento_id, dados, ip_cliente(request))
    sessao.refresh(venda)
    return _venda(venda)


@router.get("/orcamentos/{orcamento_id}/venda")
def venda_do_orcamento(
    orcamento_id: uuid.UUID, usuario: LeitorOrcamento, sessao: SessaoBanco
) -> VendaSaida | None:
    """Venda nascida do orçamento, se já foi fechada."""
    with _erros():
        orcamentos.obter(sessao, usuario, orcamento_id)
    venda = servico.da_venda(sessao, usuario, orcamento_id)
    return _venda(venda) if venda else None


@router.get("/pagamentos")
def listar_parcelas(
    usuario: Leitor,
    sessao: SessaoBanco,
    aba: Aba = "receber",
    busca: Annotated[str | None, Query(max_length=100)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ParcelaSaida]:
    """Parcelas a receber ou recebidas, 10 por página."""
    filtro = servico.FiltroParcelas(aba, busca, limite, deslocamento)
    itens, total = servico.listar_parcelas(sessao, usuario, filtro)
    return Pagina(itens=[_parcela(p) for p in itens], total=total)


@router.get("/pagamentos/resumo")
def ver_resumo(usuario: Leitor, sessao: SessaoBanco) -> ResumoPagamentos:
    """A receber e recebido no mês, atrasos e entradas aguardando."""
    return ResumoPagamentos(**servico.resumo(sessao, usuario))


@router.get("/pagamentos/csv")
def exportar(usuario: Leitor, sessao: SessaoBanco, aba: Aba = "receber") -> Response:
    """CSV das parcelas da aba (até 5.000 linhas), para abrir no Excel."""
    filtro = servico.FiltroParcelas(aba, None, 5000, 0)
    itens, _ = servico.listar_parcelas(sessao, usuario, filtro)
    return Response(
        servico.csv_parcelas(itens),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="pagamentos-{aba}.csv"'},
    )


@router.post("/pagamentos/{parcela_id}/receber")
async def receber(
    parcela_id: uuid.UUID,
    usuario: Caixa,
    sessao: SessaoBanco,
    request: Request,
    recebida_em: Annotated[date, Form()],
    comprovante: UploadFile | None = None,
) -> ParcelaSaida:
    """Registra o recebimento, com comprovante opcional (imagem ou PDF até 5 MB)."""
    conteudo = await comprovante.read(TAMANHO_MAXIMO + 1) if comprovante else None
    with _erros():
        parcela = servico.receber(
            sessao, usuario, parcela_id, recebida_em, conteudo, ip_cliente(request)
        )
    return _parcela(parcela)


@router.get("/pagamentos/{parcela_id}/comprovante")
def baixar_comprovante(parcela_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> FileResponse:
    """Arquivo do comprovante (só para quem vê a venda)."""
    with _erros():
        caminho = servico.caminho_do_comprovante(sessao, usuario, parcela_id)
    if not caminho.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comprovante não encontrado.")
    return FileResponse(
        caminho,
        media_type=TIPOS.get(caminho.suffix.lstrip("."), "application/octet-stream"),
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/vendas")
def listar_vendas(
    usuario: Leitor,
    sessao: SessaoBanco,
    indicacoes: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[VendaSaida]:
    """Vendas com o andamento dos pagamentos (ou só as que têm indicação)."""
    itens, total = servico.listar_vendas(sessao, usuario, indicacoes, limite, deslocamento)
    return Pagina(itens=[_venda(v) for v in itens], total=total)


@router.post("/vendas/{venda_id}/indicacao/paga")
def pagar_indicacao(
    venda_id: uuid.UUID, usuario: Pagador, sessao: SessaoBanco, request: Request
) -> VendaSaida:
    """Marca a indicação da venda como paga (depois da entrada)."""
    with _erros():
        venda = servico.pagar_indicacao(sessao, usuario, venda_id, ip_cliente(request))
    return _venda(venda)


def _parcela(parcela: Parcela) -> ParcelaSaida:
    """Parcela com a venda, o cliente e a situação de hoje."""
    return ParcelaSaida(
        id=parcela.id,
        venda_id=parcela.venda_id,
        venda=parcela.venda.codigo,
        orcamento_id=parcela.venda.orcamento_id,
        cliente=PessoaResumo.model_validate(parcela.venda.cliente),
        forma=parcela.forma.nome,
        descricao=servico.descricao(parcela),
        vencimento=parcela.vencimento,
        valor=float(parcela.valor),
        recebida_em=parcela.recebida_em,
        tem_comprovante=bool(parcela.comprovante),
        situacao=servico.situacao_parcela(parcela),
    )


def _venda(venda: Venda) -> VendaSaida:
    """Venda com pago, próxima parcela e situação da indicação."""
    abertas = [p for p in venda.parcelas if not p.recebida_em]
    abertas.sort(key=lambda p: (p.vencimento, p.ordem))
    return VendaSaida(
        id=venda.id,
        codigo=venda.codigo,
        orcamento_id=venda.orcamento_id,
        cliente=PessoaResumo.model_validate(venda.cliente),
        vendedor=PessoaResumo.model_validate(venda.vendedor),
        versao=venda.versao,
        valor=float(venda.valor),
        pago=float(sum(p.valor for p in venda.parcelas if p.recebida_em)),
        fechada_em=venda.criado_em,
        condicao=servico.condicao(venda),
        proxima=_parcela(abertas[0]) if abertas else None,
        situacao=servico.situacao_venda(venda),
        indicacao=float(venda.indicacao),
        indicacao_pct=float(venda.indicacao_pct),
        indicador=venda.indicador,
        indicacao_situacao=servico.situacao_indicacao(venda),
        indicacao_paga_em=venda.indicacao_paga_em,
    )


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros de vendas e pagamentos em respostas HTTP."""
    erros = {
        orcamentos.OrcamentoNaoEncontrado: (404, "Orçamento não encontrado."),
        servico.OrcamentoNaoEnviado: (409, "Envie a proposta ao cliente antes de fechar a venda."),
        servico.VendaJaFechada: (409, "Este orçamento já virou venda."),
        servico.SomaDiferente: (422, "As formas de pagamento precisam fechar o valor aprovado."),
        servico.FormaInvalida: (422, "Confira as formas, as parcelas e os vencimentos."),
        servico.ParcelaNaoEncontrada: (404, "Pagamento não encontrado."),
        servico.ParcelaJaRecebida: (409, "Este pagamento já foi registrado."),
        servico.DataInvalida: (422, "A data do recebimento não pode ser no futuro."),
        servico.VendaNaoEncontrada: (404, "Venda não encontrada."),
        servico.IndicacaoIndisponivel: (409, "A indicação só é paga depois da entrada."),
        ComprovanteInvalido: (422, "Envie o comprovante em JPEG, PNG, WebP ou PDF até 5 MB."),
    }
    try:
        yield
    except tuple(erros) as erro:
        codigo, mensagem = erros[type(erro)]
        raise HTTPException(codigo, mensagem) from None
