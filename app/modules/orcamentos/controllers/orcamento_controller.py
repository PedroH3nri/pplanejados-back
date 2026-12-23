"""Rotas do orçamento: lista, rascunho por cômodos, medidas, materiais e fotos."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.modules.agenda.models import ROTULO_TIPO, Visita
from app.modules.agenda.services.vinculo import instante
from app.modules.clientes.dtos.cliente_dtos import PessoaResumo
from app.modules.clientes.models import Endereco
from app.modules.clientes.services import cliente_service
from app.modules.montador.dtos.planta import Planta
from app.modules.orcamentos.dtos.orcamento_dtos import (
    ComodoAtualizar,
    ComodoSaida,
    EnderecoResumo,
    FotoSaida,
    MedidaSaida,
    OpcoesOrcamento,
    OrcamentoCriar,
    OrcamentoDetalhe,
    OrcamentoResumo,
    VisitaDoOrcamento,
)
from app.modules.orcamentos.models import Comodo, Orcamento, SituacaoOrcamento
from app.modules.orcamentos.services import opcoes, proposta_service
from app.modules.orcamentos.services import orcamento_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.arquivos import TAMANHO_MAXIMO, ImagemInvalida
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.datas import FUSO
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/orcamentos", tags=["orcamentos"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_ORCAMENTOS))]
Editor = Annotated[Usuario, Depends(exigir(Acao.SALVAR_ORCAMENTO))]
TIPOS_DE_FOTO = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


@router.get("")
def listar(
    usuario: Leitor,
    sessao: SessaoBanco,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    situacao: SituacaoOrcamento | None = None,
    vendedor_id: uuid.UUID | None = None,
    cliente_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[OrcamentoResumo]:
    """Orçamentos da carteira do usuário (gerente vê todos)."""
    filtro = servico.FiltroOrcamentos(
        busca, situacao, vendedor_id, cliente_id, limite, deslocamento
    )
    itens, total = servico.listar(sessao, usuario, filtro)
    return Pagina(itens=[_resumo(sessao, o) for o in itens], total=total)


@router.get("/opcoes")
def ver_opcoes(usuario: Leitor) -> OpcoesOrcamento:
    """Tipos de cômodo e materiais de cada parte, para os selects."""
    return OpcoesOrcamento(tipos_comodo=list(opcoes.TIPOS_COMODO), materiais=opcoes.materiais())


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(
    dados: OrcamentoCriar, usuario: Editor, sessao: SessaoBanco, request: Request
) -> OrcamentoDetalhe:
    """Abre um rascunho para um endereço do cliente."""
    with _erros():
        orcamento = servico.criar(
            sessao,
            usuario,
            dados.cliente_id,
            dados.endereco_id,
            ip_cliente(request),
            dados.visita_id,
        )
    return _detalhe(sessao, orcamento)


@router.get("/{orcamento_id}")
def obter(orcamento_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> OrcamentoDetalhe:
    """Orçamento com cômodos, medidas, fotos e materiais."""
    with _erros():
        return _detalhe(sessao, servico.obter(sessao, usuario, orcamento_id))


@router.post("/{orcamento_id}/comodos", status_code=status.HTTP_201_CREATED)
def adicionar_comodo(
    orcamento_id: uuid.UUID, usuario: Editor, sessao: SessaoBanco, request: Request
) -> ComodoSaida:
    """Inclui um cômodo vazio no rascunho."""
    with _erros():
        comodo = servico.adicionar_comodo(sessao, usuario, orcamento_id, ip_cliente(request))
    return _comodo(comodo)


@router.patch("/{orcamento_id}/comodos/{comodo_id}")
def atualizar_comodo(
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    dados: ComodoAtualizar,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> ComodoSaida:
    """Grava tipo, identificação, pedido, materiais e medidas do cômodo."""
    with _erros():
        comodo = servico.atualizar_comodo(
            sessao, usuario, orcamento_id, comodo_id, dados, ip_cliente(request)
        )
    sessao.refresh(comodo)
    return _comodo(comodo)


@router.put("/{orcamento_id}/comodos/{comodo_id}/planta")
def salvar_planta(
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    planta: Planta,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> ComodoSaida:
    """Grava a planta do cômodo (paredes, aberturas, pontos), usada por todos os móveis dele."""
    with _erros():
        comodo = servico.salvar_planta(
            sessao, usuario, orcamento_id, comodo_id, planta, ip_cliente(request)
        )
    sessao.refresh(comodo)
    return _comodo(comodo)


@router.delete("/{orcamento_id}/comodos/{comodo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_comodo(
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Tira o cômodo do rascunho."""
    with _erros():
        servico.remover_comodo(sessao, usuario, orcamento_id, comodo_id, ip_cliente(request))


@router.post("/{orcamento_id}/comodos/{comodo_id}/fotos", status_code=status.HTTP_201_CREATED)
async def adicionar_foto(
    orcamento_id: uuid.UUID,
    comodo_id: uuid.UUID,
    foto: UploadFile,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> FotoSaida:
    """Envia uma foto do cômodo (JPEG, PNG ou WebP até 5 MB)."""
    conteudo = await foto.read(TAMANHO_MAXIMO + 1)
    with _erros():
        item = servico.adicionar_foto(
            sessao, usuario, orcamento_id, comodo_id, conteudo, ip_cliente(request)
        )
    return FotoSaida.model_validate(item)


@router.get("/{orcamento_id}/fotos/{foto_id}")
def baixar_foto(
    orcamento_id: uuid.UUID, foto_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco
) -> FileResponse:
    """Arquivo da foto (só para quem vê o orçamento)."""
    with _erros():
        caminho = servico.caminho_da_foto(sessao, usuario, orcamento_id, foto_id)
    if not caminho.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    return FileResponse(
        caminho,
        media_type=TIPOS_DE_FOTO.get(caminho.suffix.lstrip("."), "application/octet-stream"),
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{orcamento_id}/fotos/{foto_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_foto(
    orcamento_id: uuid.UUID,
    foto_id: uuid.UUID,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Tira a foto do cômodo."""
    with _erros():
        servico.remover_foto(sessao, usuario, orcamento_id, foto_id, ip_cliente(request))


def _endereco(endereco: Endereco) -> EnderecoResumo:
    """Endereço numa linha: rua, número, bairro e cidade."""
    linha = f"{endereco.logradouro}, {endereco.numero} · {endereco.bairro} · {endereco.cidade}"
    return EnderecoResumo(
        id=endereco.id, apelido=endereco.apelido, linha=linha, bairro=endereco.bairro
    )


def _comodo(comodo: Comodo) -> ComodoSaida:
    """Cômodo com nome para exibir, medidas, fotos e materiais por parte."""
    return ComodoSaida(
        id=comodo.id,
        ordem=comodo.ordem,
        tipo=comodo.tipo,
        identificacao=comodo.identificacao,
        nome=servico.nome_do_comodo(comodo),
        pedido=comodo.pedido,
        combinacao=comodo.combinacao,
        materiais={p: getattr(comodo, f"material_{p}") for p in opcoes.PARTES},
        medidas=[MedidaSaida.model_validate(m) for m in comodo.medidas],
        fotos=[FotoSaida.model_validate(f) for f in comodo.fotos],
        planta=Planta.model_validate(comodo.planta) if comodo.planta else None,
    )


def _detalhe(sessao: SessaoBanco, orcamento: Orcamento) -> OrcamentoDetalhe:
    """Orçamento completo, relido do banco depois de qualquer mudança."""
    sessao.refresh(orcamento)
    return OrcamentoDetalhe(
        id=orcamento.id,
        codigo=orcamento.codigo,
        situacao=orcamento.situacao,
        versao=orcamento.versao,
        cliente=PessoaResumo.model_validate(orcamento.cliente),
        endereco=_endereco(orcamento.endereco),
        vendedor=PessoaResumo.model_validate(orcamento.vendedor),
        comodos=[_comodo(c) for c in orcamento.comodos],
        visita=_visita(sessao, orcamento),
        criado_em=orcamento.criado_em,
        atualizado_em=orcamento.atualizado_em,
    )


def _visita(sessao: SessaoBanco, orcamento: Orcamento) -> VisitaDoOrcamento | None:
    """Visita ligada ao orçamento, descrita como "Medição de 09/12 às 14:00 com Marcos"."""
    visita = sessao.get(Visita, orcamento.visita_id) if orcamento.visita_id else None
    if visita is None:
        return None
    quando = instante(visita.inicio).astimezone(FUSO)
    tipo = ROTULO_TIPO[visita.tipo]
    quem = visita.responsavel.nome.split()[0]
    descricao = f"{tipo} de {quando:%d/%m} às {quando:%H:%M} com {quem}"
    return VisitaDoOrcamento(id=visita.id, descricao=descricao)


def _resumo(sessao: SessaoBanco, orcamento: Orcamento) -> OrcamentoResumo:
    """Linha da lista com os nomes dos cômodos, a versão e o total da proposta."""
    resumo = proposta_service.calcular(sessao, orcamento)
    pendente = orcamento.aprovacao_pedida_em is not None and orcamento.situacao == "rascunho"
    return OrcamentoResumo(
        id=orcamento.id,
        codigo=orcamento.codigo,
        situacao=orcamento.situacao,
        cliente=PessoaResumo.model_validate(orcamento.cliente),
        endereco=_endereco(orcamento.endereco),
        vendedor=PessoaResumo.model_validate(orcamento.vendedor),
        comodos=[servico.nome_do_comodo(c) for c in orcamento.comodos],
        versao=orcamento.versao,
        total=float(resumo.total),
        aprovacao_pedida=pendente,
        atualizado_em=orcamento.atualizado_em,
    )


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros do serviço de orçamentos em respostas HTTP."""
    erros = {
        servico.OrcamentoNaoEncontrado: (404, "Orçamento não encontrado."),
        servico.ComodoNaoEncontrado: (404, "Cômodo não encontrado."),
        servico.FotoNaoEncontrada: (404, "Foto não encontrada."),
        cliente_service.ClienteNaoEncontrado: (404, "Cliente não encontrado."),
        servico.EnderecoInvalido: (422, "Escolha um endereço deste cliente."),
        servico.VisitaInvalida: (422, "Escolha uma visita deste cliente."),
        servico.OrcamentoFechado: (409, "Orçamento já enviado: crie uma nova versão para mudar."),
        servico.LimiteDeFotos: (422, f"Cada cômodo aceita até {servico.FOTOS_POR_COMODO} fotos."),
        ImagemInvalida: (422, "Envie uma foto JPEG, PNG ou WebP até 5 MB."),
    }
    try:
        yield
    except tuple(erros) as erro:
        codigo, mensagem = erros[type(erro)]
        raise HTTPException(codigo, mensagem) from None
