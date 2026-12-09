import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Select, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.clientes.dtos.cliente_dtos import ClienteCriar
from app.modules.clientes.models import Cliente, Origem
from app.modules.clientes.services import cliente_service
from app.modules.negociacoes.dtos.negociacao_dtos import (
    InteracaoEntrada,
    MudancaEtapa,
    NegociacaoAtualizar,
    NegociacaoCriar,
    PedidoConfigurador,
)
from app.modules.negociacoes.models import (
    ORDEM_FUNIL,
    Etapa,
    Interacao,
    MotivoPerda,
    Negociacao,
    TipoInteracao,
)
from app.modules.negociacoes.services import configurador_service
from app.modules.usuarios.models import Usuario
from app.shared.datas import hoje
from app.shared.entidade import agora_utc

LIMITE_CARTOES = 500
DIAS_ENCERRADAS_NO_FUNIL = 30
ROTULO_ETAPA = {
    Etapa.POSSIVEL_CLIENTE: "Possível cliente",
    Etapa.MEDICAO: "Medição",
    Etapa.PROJETO_3D: "Projeto 3D",
    Etapa.PROPOSTA_ENVIADA: "Proposta enviada",
    Etapa.GANHO: "Ganho",
    Etapa.PERDIDO: "Perdido",
}
ROTULO_MOTIVO = {
    MotivoPerda.PRECO: "preço",
    MotivoPerda.CONCORRENTE: "fechou com outra empresa",
    MotivoPerda.PRAZO: "prazo de entrega",
    MotivoPerda.DESISTIU: "desistiu da obra",
    MotivoPerda.SEM_RESPOSTA: "sem resposta do cliente",
}


class NegociacaoNaoEncontrada(Exception):
    """Negociação inexistente ou de outro vendedor."""


class OperacaoInvalida(Exception):
    """Mudança que o funil não permite."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem para a resposta HTTP."""
        super().__init__(mensagem)
        self.mensagem = mensagem


class CodigoJaImportado(Exception):
    """O código do configurador já virou negociação."""

    def __init__(self, negociacao_id: uuid.UUID | None) -> None:
        """Guarda a negociação existente, se o usuário puder vê-la."""
        super().__init__("código já importado")
        self.negociacao_id = negociacao_id


def visiveis(usuario: Usuario) -> Select[tuple[Negociacao]]:
    """Consulta base: negociações ativas do vendedor; gerente vê todas."""
    consulta = select(Negociacao).where(Negociacao.ativo.is_(True))
    if not cliente_service.ve_todos(usuario):
        consulta = consulta.where(Negociacao.vendedor_id == usuario.id)
    return consulta


def funil(
    sessao: Session,
    usuario: Usuario,
    busca: str | None,
    vendedor_id: uuid.UUID | None,
    vista: str | None = None,
) -> list[Negociacao]:
    """Negociações do quadro, filtradas pela vista (andamento, ganhas ou perdidas)."""
    consulta = visiveis(usuario).where(_condicao_vista(vista))
    if busca:
        por_cliente = select(Cliente.id).where(cliente_service.condicao_busca(busca))
        consulta = consulta.where(Negociacao.cliente_id.in_(por_cliente))
    if vendedor_id and cliente_service.ve_todos(usuario):
        consulta = consulta.where(Negociacao.vendedor_id == vendedor_id)
    consulta = consulta.order_by(Negociacao.atualizado_em.desc()).limit(LIMITE_CARTOES)
    return list(sessao.scalars(consulta).unique())


def _condicao_vista(vista: str | None):
    """Etapas de cada vista; sem vista, abertas e encerradas nos últimos 30 dias."""
    encerradas = (Etapa.GANHO, Etapa.PERDIDO)
    if vista == "andamento":
        return Negociacao.etapa.not_in(encerradas)
    if vista == "ganhas":
        return Negociacao.etapa == Etapa.GANHO
    if vista == "perdidas":
        return Negociacao.etapa == Etapa.PERDIDO
    corte = agora_utc() - timedelta(days=DIAS_ENCERRADAS_NO_FUNIL)
    return or_(Negociacao.etapa.not_in(encerradas), Negociacao.atualizado_em >= corte)


def obter(sessao: Session, usuario: Usuario, negociacao_id: uuid.UUID) -> Negociacao:
    """Negociação visível ao usuário."""
    negociacao = sessao.scalar(visiveis(usuario).where(Negociacao.id == negociacao_id))
    if negociacao is None:
        raise NegociacaoNaoEncontrada
    return negociacao


def criar(sessao: Session, usuario: Usuario, dados: NegociacaoCriar, ip: str | None) -> Negociacao:
    """Abre uma negociação em Possível cliente, cadastrando o cliente se for novo."""
    if dados.cliente_id:
        cliente = cliente_service.obter(sessao, usuario, dados.cliente_id)
    else:
        cliente = cliente_service.novo(
            sessao,
            usuario,
            ClienteCriar(**dados.cliente.model_dump(), vendedor_id=dados.vendedor_id),
        )
    return _abrir(
        sessao,
        usuario,
        cliente,
        dados.ambientes,
        dados.valor_estimado,
        ip,
        {
            "vendedor_id": cliente_service.vendedor_permitido(sessao, usuario, dados.vendedor_id),
        },
    )


def importar_configurador(
    sessao: Session, usuario: Usuario, dados: PedidoConfigurador, ip: str | None
) -> Negociacao:
    """Cria cliente (ou usa o do mesmo telefone) e negociação a partir do pedido do site."""
    leitura = configurador_service.ler(dados.mensagem)
    _conferir_codigo_livre(sessao, usuario, leitura.codigo)
    vendedor_id = cliente_service.vendedor_permitido(sessao, usuario, dados.vendedor_id)
    cliente = cliente_service.por_telefone(sessao, usuario, dados.telefone)
    if cliente is None:
        novo = ClienteCriar(
            nome=dados.nome,
            telefone=dados.telefone,
            origem=Origem.CONFIGURADOR,
            vendedor_id=vendedor_id,
        )
        cliente = cliente_service.novo(sessao, usuario, novo)
    extras = {
        "vendedor_id": vendedor_id,
        "codigo_configurador": leitura.codigo,
        "pedido_configurador": dados.mensagem,
    }
    ambientes = (leitura.movel or "Pedido do configurador")[:200]
    nota = f"Chegou pelo configurador 3D ({leitura.codigo})"
    return _abrir(sessao, usuario, cliente, ambientes, None, ip, extras, nota)


def ler_configurador(
    sessao: Session, usuario: Usuario, mensagem: str
) -> tuple[configurador_service.Leitura, uuid.UUID | None]:
    """Lê a mensagem e diz se o código já virou negociação visível ao usuário."""
    leitura = configurador_service.ler(mensagem)
    existente = sessao.scalar(
        visiveis(usuario).where(Negociacao.codigo_configurador == leitura.codigo)
    )
    return leitura, existente.id if existente else None


def atualizar(
    sessao: Session,
    usuario: Usuario,
    negociacao_id: uuid.UUID,
    dados: NegociacaoAtualizar,
    ip: str | None,
) -> Negociacao:
    """Altera ambientes, valor estimado ou vendedor (este só quem vê todas as carteiras)."""
    negociacao = obter(sessao, usuario, negociacao_id)
    mudancas = dados.model_dump(exclude_unset=True, exclude_none=True)
    if "vendedor_id" in mudancas:
        mudancas["vendedor_id"] = cliente_service.vendedor_permitido(
            sessao, usuario, mudancas["vendedor_id"]
        )
    for campo, valor in mudancas.items():
        setattr(negociacao, campo, valor)
    campos = sorted(mudancas)
    registrar(sessao, usuario, "negociacao", negociacao.id, "alterar", None, {"campos": campos}, ip)
    sessao.commit()
    return negociacao


def mudar_etapa(
    sessao: Session,
    usuario: Usuario,
    negociacao_id: uuid.UUID,
    dados: MudancaEtapa,
    ip: str | None,
) -> Negociacao:
    """Move a negociação no funil, com as regras de ganho e perda."""
    negociacao = obter(sessao, usuario, negociacao_id)
    anterior = negociacao.etapa
    if dados.etapa == anterior:
        return negociacao
    if anterior == Etapa.GANHO:
        raise OperacaoInvalida("Venda fechada não volta no funil.")
    if dados.etapa == Etapa.GANHO and anterior != Etapa.PROPOSTA_ENVIADA:
        raise OperacaoInvalida("Ganho só depois da proposta enviada.")
    nota = f"{ROTULO_ETAPA[anterior]} → {ROTULO_ETAPA[dados.etapa]}"
    if dados.etapa == Etapa.PERDIDO:
        nota = f"Perdido: {ROTULO_MOTIVO[dados.motivo]}"
        nota += f" ({dados.detalhe})" if dados.detalhe else ""
        negociacao.motivo_perda, negociacao.detalhe_perda = dados.motivo, dados.detalhe
    else:
        negociacao.motivo_perda, negociacao.detalhe_perda = None, None
    negociacao.etapa = dados.etapa
    negociacao.etapa_desde = agora_utc()
    _registrar_alcance(negociacao)
    _anotar(sessao, usuario, negociacao, TipoInteracao.ETAPA, nota)
    antes, depois = {"etapa": anterior}, {"etapa": dados.etapa, "motivo": dados.motivo}
    registrar(sessao, usuario, "negociacao", negociacao.id, "mudar_etapa", antes, depois, ip)
    sessao.commit()
    return negociacao


def ganhar_pela_venda(
    sessao: Session, usuario: Usuario, cliente_id: uuid.UUID, valor: Decimal, nota: str
) -> Negociacao | None:
    """Leva a negociação aberta mais recente do cliente para Ganho (sem commit)."""
    negociacao = sessao.scalar(
        select(Negociacao)
        .where(
            Negociacao.cliente_id == cliente_id,
            Negociacao.ativo.is_(True),
            Negociacao.etapa.not_in([Etapa.GANHO, Etapa.PERDIDO]),
        )
        .order_by(Negociacao.atualizado_em.desc())
        .limit(1)
    )
    if negociacao is None:
        return None
    negociacao.etapa = Etapa.GANHO
    negociacao.etapa_desde = agora_utc()
    _registrar_alcance(negociacao)
    negociacao.valor_estimado = valor
    negociacao.motivo_perda, negociacao.detalhe_perda = None, None
    _anotar(sessao, usuario, negociacao, TipoInteracao.SISTEMA, nota)
    return negociacao


def anotar_visita(sessao: Session, usuario: Usuario, cliente_id: uuid.UUID, nota: str) -> bool:
    """Põe o relato da visita na negociação aberta mais recente do cliente (sem commit)."""
    negociacao = sessao.scalar(
        select(Negociacao)
        .where(
            Negociacao.cliente_id == cliente_id,
            Negociacao.ativo.is_(True),
            Negociacao.etapa.not_in([Etapa.GANHO, Etapa.PERDIDO]),
        )
        .order_by(Negociacao.atualizado_em.desc())
        .limit(1)
    )
    if negociacao is None:
        return False
    _anotar(sessao, usuario, negociacao, TipoInteracao.VISITA, nota)
    return True


def registrar_contato(
    sessao: Session, usuario: Usuario, negociacao_id: uuid.UUID, dados: InteracaoEntrada
) -> Interacao:
    """Registra um contato; o retorno combinado vira o próximo retorno do card."""
    negociacao = obter(sessao, usuario, negociacao_id)
    if negociacao.etapa in (Etapa.GANHO, Etapa.PERDIDO):
        raise OperacaoInvalida("Negociação encerrada não recebe contato novo.")
    interacao = _anotar(sessao, usuario, negociacao, dados.tipo, dados.nota, dados.proximo_retorno)
    sessao.commit()
    return interacao


def interacoes(sessao: Session, negociacao_id: uuid.UUID) -> list[Interacao]:
    """Contatos e mudanças de etapa, do mais novo para o mais antigo."""
    consulta = (
        select(Interacao)
        .where(Interacao.negociacao_id == negociacao_id, Interacao.ativo.is_(True))
        .order_by(Interacao.criado_em.desc())
        .limit(200)
    )
    return list(sessao.scalars(consulta).unique())


def proximos_retornos(sessao: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, date | None]:
    """Retorno combinado no contato mais recente de cada negociação."""
    if not ids:
        return {}
    consulta = (
        select(Interacao.negociacao_id, Interacao.proximo_retorno)
        .where(
            Interacao.negociacao_id.in_(ids),
            Interacao.ativo.is_(True),
            Interacao.tipo.not_in((TipoInteracao.ETAPA, TipoInteracao.SISTEMA)),
        )
        .order_by(Interacao.criado_em.desc())
    )
    retornos: dict[uuid.UUID, date | None] = {}
    for negociacao_id, retorno in sessao.execute(consulta):
        retornos.setdefault(negociacao_id, retorno)
    return retornos


def etiqueta(negociacao: Negociacao, retorno: date | None) -> str | None:
    """Etiqueta do card: retorno atrasado ou para hoje, só em negociação aberta."""
    if retorno is None or negociacao.etapa in (Etapa.GANHO, Etapa.PERDIDO):
        return None
    dia = hoje()
    if retorno < dia:
        return "retorno_atrasado"
    return "retorno_hoje" if retorno == dia else None


def _abrir(
    sessao: Session,
    usuario: Usuario,
    cliente: Cliente,
    ambientes: str,
    valor,
    ip: str | None,
    extras: dict,
    nota: str = "Negociação aberta",
) -> Negociacao:
    """Grava a negociação nova, a primeira linha do histórico e a auditoria."""
    negociacao = Negociacao(
        cliente=cliente,
        ambientes=ambientes,
        valor_estimado=valor,
        etapa_desde=agora_utc(),
        criado_por=usuario.id,
        **extras,
    )
    sessao.add(negociacao)
    try:
        sessao.flush()
    except IntegrityError:
        sessao.rollback()
        raise cliente_service.DocumentoEmUso from None
    _anotar(sessao, usuario, negociacao, TipoInteracao.SISTEMA, nota)
    registrar(sessao, usuario, "negociacao", negociacao.id, "criar", None, None, ip)
    sessao.commit()
    return negociacao


def _registrar_alcance(negociacao: Negociacao) -> None:
    """Guarda a etapa mais avançada que a negociação já alcançou (base do funil de conversão)."""
    posicao = ORDEM_FUNIL.get(negociacao.etapa)
    if posicao is not None and posicao > (negociacao.etapa_maxima or 0):
        negociacao.etapa_maxima = posicao


def _anotar(
    sessao: Session,
    usuario: Usuario,
    negociacao: Negociacao,
    tipo: TipoInteracao,
    nota: str,
    retorno: date | None = None,
) -> Interacao:
    """Acrescenta uma linha ao histórico e marca a negociação como mexida agora."""
    interacao = Interacao(
        negociacao_id=negociacao.id,
        usuario_id=usuario.id,
        criado_por=usuario.id,
        tipo=tipo,
        nota=nota,
        proximo_retorno=retorno,
    )
    sessao.add(interacao)
    negociacao.atualizado_em = agora_utc()
    return interacao


def _conferir_codigo_livre(sessao: Session, usuario: Usuario, codigo: str) -> None:
    """Barra o mesmo pedido do configurador importado duas vezes."""
    existente = sessao.scalar(select(Negociacao.id).where(Negociacao.codigo_configurador == codigo))
    if existente:
        visivel = sessao.scalar(visiveis(usuario).where(Negociacao.id == existente))
        raise CodigoJaImportado(visivel.id if visivel else None)
