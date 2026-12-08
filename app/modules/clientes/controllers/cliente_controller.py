import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.modules.clientes.dtos.cliente_dtos import (
    ClienteAtualizar,
    ClienteCriar,
    ClienteDetalhe,
    ClienteResumo,
    EnderecoAtualizar,
    EnderecoCriar,
    EnderecoSaida,
    EventoCliente,
    NegociacaoDoCliente,
    PessoaResumo,
    SituacaoCliente,
)
from app.modules.clientes.models import Cliente, TipoPessoa
from app.modules.clientes.services import cliente_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.formatos import formatar_documento, formatar_telefone
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/clientes", tags=["clientes"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_CLIENTES))]
Editor = Annotated[Usuario, Depends(exigir(Acao.EDITAR_CLIENTES))]


@router.get("")
def listar(
    usuario: Leitor,
    sessao: SessaoBanco,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    vendedor_id: uuid.UUID | None = None,
    tipo: TipoPessoa | None = None,
    situacao: SituacaoCliente | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ClienteResumo]:
    """Lista os clientes da carteira do usuário (gerente vê todos)."""
    filtro = servico.FiltroClientes(busca, vendedor_id, tipo, situacao, limite, deslocamento)
    itens, total = servico.listar(sessao, usuario, filtro)
    situacoes = servico.situacoes(sessao, itens)
    return Pagina(itens=[ClienteResumo(**_campos(c, situacoes[c.id])) for c in itens], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(
    dados: ClienteCriar, usuario: Editor, sessao: SessaoBanco, request: Request
) -> ClienteDetalhe:
    """Cadastra um cliente."""
    with _erros():
        return _detalhe(sessao, servico.criar(sessao, usuario, dados, ip_cliente(request)))


@router.get("/{cliente_id}")
def obter(cliente_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> ClienteDetalhe:
    """Ficha do cliente com documento, endereços e negociações."""
    with _erros():
        return _detalhe(sessao, servico.obter(sessao, usuario, cliente_id))


@router.patch("/{cliente_id}")
def atualizar(
    cliente_id: uuid.UUID,
    dados: ClienteAtualizar,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> ClienteDetalhe:
    """Altera dados do cliente."""
    with _erros():
        cliente = servico.atualizar(sessao, usuario, cliente_id, dados, ip_cliente(request))
        return _detalhe(sessao, cliente)


@router.get("/{cliente_id}/historico")
def historico(cliente_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> list[EventoCliente]:
    """Contatos e mudanças de etapa das negociações do cliente."""
    with _erros():
        eventos = servico.historico(sessao, usuario, cliente_id)
    return [EventoCliente(texto=t, quando=q, usuario_nome=u) for t, q, u in eventos]


@router.post("/{cliente_id}/enderecos", status_code=status.HTTP_201_CREATED)
def adicionar_endereco(
    cliente_id: uuid.UUID,
    dados: EnderecoCriar,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> EnderecoSaida:
    """Inclui um endereço de obra."""
    with _erros():
        endereco = servico.adicionar_endereco(
            sessao, usuario, cliente_id, dados, ip_cliente(request)
        )
    return EnderecoSaida.model_validate(endereco)


@router.patch("/{cliente_id}/enderecos/{endereco_id}")
def atualizar_endereco(
    cliente_id: uuid.UUID,
    endereco_id: uuid.UUID,
    dados: EnderecoAtualizar,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> EnderecoSaida:
    """Altera um endereço de obra."""
    with _erros():
        endereco = servico.atualizar_endereco(
            sessao, usuario, cliente_id, endereco_id, dados, ip_cliente(request)
        )
    return EnderecoSaida.model_validate(endereco)


@router.delete("/{cliente_id}/enderecos/{endereco_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_endereco(
    cliente_id: uuid.UUID,
    endereco_id: uuid.UUID,
    usuario: Editor,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Remove um endereço de obra da ficha."""
    with _erros():
        servico.remover_endereco(sessao, usuario, cliente_id, endereco_id, ip_cliente(request))


def _detalhe(sessao: SessaoBanco, cliente: Cliente) -> ClienteDetalhe:
    """Monta a ficha com documento formatado, endereços ativos e negociações."""
    situacao = servico.situacoes(sessao, [cliente])[cliente.id]
    return ClienteDetalhe(
        **_campos(cliente, situacao),
        documento=formatar_documento(cliente.documento),
        email=cliente.email,
        consentimento_contato_em=cliente.consentimento_contato_em,
        criado_em=cliente.criado_em,
        enderecos=[EnderecoSaida.model_validate(e) for e in cliente.enderecos if e.ativo],
        negociacoes=[
            NegociacaoDoCliente.model_validate(n)
            for n in servico.negociacoes_do_cliente(sessao, cliente.id)
        ],
    )


def _campos(cliente: Cliente, situacao: servico.Situacao) -> dict:
    """Campos comuns à lista e à ficha."""
    enderecos = [e for e in cliente.enderecos if e.ativo]
    return {
        "id": cliente.id,
        "tipo": cliente.tipo,
        "nome": cliente.nome,
        "telefone": formatar_telefone(cliente.telefone),
        "bairro": enderecos[0].bairro if enderecos else None,
        "cidade": f"{enderecos[0].cidade}/{enderecos[0].uf}" if enderecos else None,
        "origem": cliente.origem,
        "situacao": situacao.texto,
        "ultimo_contato": situacao.ultimo_contato,
        "vendedor": PessoaResumo.model_validate(cliente.vendedor),
        "atualizado_em": cliente.atualizado_em,
    }


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz erros do serviço de clientes em respostas HTTP."""
    try:
        yield
    except servico.ClienteNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente não encontrado.") from None
    except servico.EnderecoNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Endereço não encontrado.") from None
    except servico.DocumentoEmUso:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "CPF/CNPJ já cadastrado em outro cliente."
        ) from None
    except servico.VendedorInvalido:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Escolha um vendedor ativo."
        ) from None
    except servico.DocumentoIncompativel:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "CPF/CNPJ inválido para o tipo de cliente."
        ) from None
