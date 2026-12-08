import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.modules.clientes.dtos.cliente_dtos import PessoaResumo
from app.modules.clientes.services import cliente_service
from app.modules.negociacoes.dtos.negociacao_dtos import (
    CartaoFunil,
    InteracaoEntrada,
    InteracaoSaida,
    LeituraConfigurador,
    MensagemConfigurador,
    MudancaEtapa,
    NegociacaoAtualizar,
    NegociacaoCriar,
    NegociacaoDetalhe,
    PedidoConfigurador,
)
from app.modules.negociacoes.models import Interacao, Negociacao
from app.modules.negociacoes.services import configurador_service
from app.modules.negociacoes.services import negociacao_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.formatos import formatar_telefone
from app.shared.permissoes import Acao

router = APIRouter(prefix="/negociacoes", tags=["negociacoes"])
Vendedor = Annotated[Usuario, Depends(exigir(Acao.NEGOCIAR))]


@router.get("")
def funil(
    usuario: Vendedor,
    sessao: SessaoBanco,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    vendedor_id: uuid.UUID | None = None,
    vista: Literal["andamento", "ganhas", "perdidas"] | None = None,
) -> list[CartaoFunil]:
    """Cards do quadro de negociação."""
    negociacoes = servico.funil(sessao, usuario, busca, vendedor_id, vista)
    retornos = servico.proximos_retornos(sessao, [n.id for n in negociacoes])
    return [CartaoFunil(**_cartao(n, retornos.get(n.id))) for n in negociacoes]


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(
    dados: NegociacaoCriar, usuario: Vendedor, sessao: SessaoBanco, request: Request
) -> NegociacaoDetalhe:
    """Novo possível cliente no funil."""
    with _erros():
        return _detalhe(sessao, servico.criar(sessao, usuario, dados, ip_cliente(request)))


@router.post("/configurador/ler")
def ler_configurador(
    dados: MensagemConfigurador, usuario: Vendedor, sessao: SessaoBanco
) -> LeituraConfigurador:
    """Lê a mensagem colada do WhatsApp e mostra o que o configurador mandou."""
    with _erros():
        leitura, existente = servico.ler_configurador(sessao, usuario, dados.mensagem)
    return LeituraConfigurador(
        codigo=leitura.codigo, movel=leitura.movel, itens=leitura.itens, negociacao_id=existente
    )


@router.post("/configurador", status_code=status.HTTP_201_CREATED)
def importar_configurador(
    dados: PedidoConfigurador, usuario: Vendedor, sessao: SessaoBanco, request: Request
) -> NegociacaoDetalhe:
    """Cria cliente e negociação a partir do pedido do configurador 3D."""
    with _erros():
        negociacao = servico.importar_configurador(sessao, usuario, dados, ip_cliente(request))
        return _detalhe(sessao, negociacao)


@router.get("/{negociacao_id}")
def obter(negociacao_id: uuid.UUID, usuario: Vendedor, sessao: SessaoBanco) -> NegociacaoDetalhe:
    """Ficha da negociação com o histórico."""
    with _erros():
        return _detalhe(sessao, servico.obter(sessao, usuario, negociacao_id))


@router.patch("/{negociacao_id}")
def atualizar(
    negociacao_id: uuid.UUID,
    dados: NegociacaoAtualizar,
    usuario: Vendedor,
    sessao: SessaoBanco,
    request: Request,
) -> NegociacaoDetalhe:
    """Altera ambientes, valor estimado ou vendedor."""
    with _erros():
        negociacao = servico.atualizar(sessao, usuario, negociacao_id, dados, ip_cliente(request))
        return _detalhe(sessao, negociacao)


@router.post("/{negociacao_id}/etapa")
def mudar_etapa(
    negociacao_id: uuid.UUID,
    dados: MudancaEtapa,
    usuario: Vendedor,
    sessao: SessaoBanco,
    request: Request,
) -> NegociacaoDetalhe:
    """Move o card no funil."""
    with _erros():
        negociacao = servico.mudar_etapa(sessao, usuario, negociacao_id, dados, ip_cliente(request))
        return _detalhe(sessao, negociacao)


@router.post("/{negociacao_id}/interacoes", status_code=status.HTTP_201_CREATED)
def registrar_contato(
    negociacao_id: uuid.UUID, dados: InteracaoEntrada, usuario: Vendedor, sessao: SessaoBanco
) -> InteracaoSaida:
    """Registra WhatsApp, ligação, visita ou e-mail."""
    with _erros():
        return _interacao(servico.registrar_contato(sessao, usuario, negociacao_id, dados))


def _cartao(n: Negociacao, retorno) -> dict:
    """Campos do card."""
    return {
        "id": n.id,
        "cliente_id": n.cliente_id,
        "cliente_nome": n.cliente.nome,
        "etapa": n.etapa,
        "ambientes": n.ambientes,
        "valor": n.valor_estimado,
        "origem": n.cliente.origem,
        "vendedor": PessoaResumo.model_validate(n.vendedor),
        "proximo_retorno": retorno,
        "etiqueta": servico.etiqueta(n, retorno),
        "motivo_perda": n.motivo_perda,
        "atualizado_em": n.atualizado_em,
        "etapa_desde": n.etapa_desde,
    }


def _detalhe(sessao: SessaoBanco, n: Negociacao) -> NegociacaoDetalhe:
    """Ficha lateral da negociação."""
    retorno = servico.proximos_retornos(sessao, [n.id]).get(n.id)
    return NegociacaoDetalhe(
        **_cartao(n, retorno),
        telefone=formatar_telefone(n.cliente.telefone),
        codigo_configurador=n.codigo_configurador,
        pedido_configurador=n.pedido_configurador,
        detalhe_perda=n.detalhe_perda,
        interacoes=[_interacao(i) for i in servico.interacoes(sessao, n.id)],
    )


def _interacao(i: Interacao) -> InteracaoSaida:
    """Item da linha do tempo."""
    return InteracaoSaida(
        id=i.id,
        tipo=i.tipo,
        nota=i.nota,
        proximo_retorno=i.proximo_retorno,
        criado_em=i.criado_em,
        usuario_nome=i.usuario.nome,
    )


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros dos serviços em respostas HTTP."""
    try:
        yield
    except (servico.NegociacaoNaoEncontrada, cliente_service.ClienteNaoEncontrado):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Negociação não encontrada.") from None
    except servico.OperacaoInvalida as e:
        raise HTTPException(status.HTTP_409_CONFLICT, e.mensagem) from None
    except servico.CodigoJaImportado as e:
        detalhe = {"mensagem": "Este pedido do configurador já virou negociação."}
        if e.negociacao_id:
            detalhe["negociacao_id"] = str(e.negociacao_id)
        raise HTTPException(status.HTTP_409_CONFLICT, detalhe) from None
    except configurador_service.MensagemSemCodigo:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Não achei o código CFG-XXXX na mensagem. Cole a mensagem inteira do WhatsApp.",
        ) from None
    except cliente_service.VendedorInvalido:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Escolha um vendedor ativo."
        ) from None
    except cliente_service.DocumentoEmUso:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cliente já cadastrado.") from None
