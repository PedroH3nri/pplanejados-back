"""Agenda da equipe: visitas salvas no sistema (fonte da verdade) e montagens do período."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.agenda.dtos.agenda_dtos import VisitaCriar, VisitaRemarcar
from app.modules.agenda.models import ABERTAS, ROTULO_TIPO, SituacaoVisita, Visita
from app.modules.agenda.services.vinculo import instante
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.clientes.models import Endereco
from app.modules.clientes.services import cliente_service
from app.modules.clientes.services.cliente_service import ve_todos
from app.modules.montagens.models import ENTREGUE, PASSOS_MONTAGEM, Montagem
from app.modules.montagens.services import montagem_service
from app.modules.negociacoes.services import negociacao_service
from app.modules.orcamentos.models import Orcamento
from app.modules.usuarios.models import Usuario
from app.shared.datas import FUSO, hoje
from app.shared.entidade import agora_utc
from app.shared.permissoes import Acao, pode

MAXIMO_DE_DIAS = 42
S = SituacaoVisita


class VisitaNaoEncontrada(Exception):
    """Visita inexistente ou de outra pessoa."""


class SemPermissao(Exception):
    """Vendedor tentando marcar ou mexer na visita de outra pessoa."""


class Conflito(Exception):
    """Responsável já tem outro compromisso nesse horário, ou a visita não está nessa situação."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a explicação para a tela."""
        super().__init__(mensagem)
        self.mensagem = mensagem


class DadosInvalidos(Exception):
    """Endereço de outro cliente, responsável inexistente, período longo ou data passada."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a explicação para a tela."""
        super().__init__(mensagem)
        self.mensagem = mensagem


def _inicio_do_dia(dia: date) -> datetime:
    """Meia-noite de Brasília, em UTC."""
    return datetime.combine(dia, time(), FUSO).astimezone(UTC)


def periodo(sessao: Session, usuario: Usuario, de: date, ate: date) -> dict:
    """Pessoas, visitas e montagens entre as duas datas (inclusive)."""
    if ate < de or (ate - de).days >= MAXIMO_DE_DIAS:
        raise DadosInvalidos(f"Escolha um período de até {MAXIMO_DE_DIAS} dias.")
    visitas = sessao.scalars(
        select(Visita)
        .where(
            Visita.ativo.is_(True),
            Visita.situacao != S.CANCELADA,
            Visita.inicio >= _inicio_do_dia(de),
            Visita.inicio < _inicio_do_dia(ate + timedelta(days=1)),
        )
        .order_by(Visita.inicio)
    ).unique()
    return {
        "de": de,
        "ate": ate,
        "pessoas": _pessoas(sessao),
        "visitas": [cartao(v, usuario) for v in visitas],
        "montagens": _montagens(sessao, usuario, de, ate),
    }


def _pessoas(sessao: Session) -> list[dict]:
    """Usuários ativos, em ordem de nome."""
    usuarios = sessao.scalars(select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.nome))
    return [{"id": u.id, "nome": u.nome, "perfil": u.perfil.value} for u in usuarios]


def ve_detalhe(visita: Visita, usuario: Usuario) -> bool:
    """Gerente vê tudo; os outros veem as visitas de que são responsáveis ou que marcaram."""
    return ve_todos(usuario) or usuario.id in (visita.responsavel_id, visita.criado_por)


def cartao(visita: Visita, usuario: Usuario) -> dict:
    """Visita na grade; a de outra pessoa aparece só como horário ocupado."""
    base = {
        "id": visita.id,
        "responsavel_id": visita.responsavel_id,
        "responsavel": visita.responsavel.nome,
        "inicio": instante(visita.inicio),
        "duracao_min": visita.duracao_min,
        "situacao": visita.situacao,
        "ocupado": not ve_detalhe(visita, usuario),
    }
    if base["ocupado"]:
        return base
    bairro = visita.endereco.bairro if visita.endereco else None
    detalhe = {"tipo": visita.tipo, "cliente_id": visita.cliente_id, "bairro": bairro}
    return base | detalhe | {"cliente": visita.cliente.nome}


def _montagens(sessao: Session, usuario: Usuario, de: date, ate: date) -> list[dict]:
    """Passos de montagem com dia marcado no período (quem vê montagens)."""
    if not pode(usuario.perfil, Acao.VER_MONTAGENS):
        return []
    consulta = select(Montagem).where(
        Montagem.ativo.is_(True),
        montagem_service.visiveis(usuario),
        Montagem.etapa < ENTREGUE,
        Montagem.proximo_em >= de,
        Montagem.proximo_em <= ate,
    )
    itens = []
    for m in sessao.scalars(consulta).unique():
        membros = m.equipe.membros if m.equipe else []
        itens.append(
            {
                "id": m.id,
                "dia": m.proximo_em,
                "titulo": f"{PASSOS_MONTAGEM[m.etapa]} · {m.venda.cliente.nome}",
                "nota": m.proximo_nota,
                "bairro": montagem_service.bairro(sessao, m),
                "pessoas": [p.usuario_id for p in membros if p.usuario_id],
                "equipe": " e ".join(p.nome.split()[0] for p in membros) or "Sem equipe",
            }
        )
    return sorted(itens, key=lambda x: (x["dia"], x["titulo"]))


def obter(sessao: Session, usuario: Usuario, visita_id: uuid.UUID) -> Visita:
    """Visita que o usuário pode abrir."""
    visita = sessao.get(Visita, visita_id)
    if visita is None or not visita.ativo or not ve_detalhe(visita, usuario):
        raise VisitaNaoEncontrada
    return visita


def criar(sessao: Session, usuario: Usuario, dados: VisitaCriar, ip: str | None) -> Visita:
    """Marca a visita depois de conferir cliente, endereço, responsável e choque de horário."""
    cliente = cliente_service.obter(sessao, usuario, dados.cliente_id)
    _conferir_endereco(sessao, cliente.id, dados.endereco_id)
    _conferir_responsavel(sessao, usuario, dados.responsavel_id)
    _conferir_data(dados.inicio)
    _conferir_choque(sessao, dados.responsavel_id, dados.inicio, dados.duracao_min)
    visita = Visita(**dados.model_dump(), criado_por=usuario.id)
    sessao.add(visita)
    sessao.flush()
    registrar(sessao, usuario, "visita", visita.id, "criar", None, _resumo(visita), ip)
    sessao.commit()
    return visita


def remarcar(
    sessao: Session, usuario: Usuario, visita_id: uuid.UUID, dados: VisitaRemarcar, ip: str | None
) -> Visita:
    """Muda horário, duração, responsável ou lembrete; visita com falta volta a agendada."""
    visita = obter(sessao, usuario, visita_id)
    if visita.situacao not in (*ABERTAS, S.FALTOU):
        raise Conflito("Visita feita ou cancelada não muda mais.")
    antes = _resumo(visita)
    mudancas = dados.model_dump(exclude_unset=True)
    if "responsavel_id" in mudancas:
        _conferir_responsavel(sessao, usuario, dados.responsavel_id)
    if "inicio" in mudancas:
        _conferir_data(dados.inicio)
    for campo, valor in mudancas.items():
        if valor is not None or campo == "lembrete_min":
            setattr(visita, campo, valor)
    inicio = instante(visita.inicio)
    _conferir_choque(sessao, visita.responsavel_id, inicio, visita.duracao_min, visita.id)
    if visita.situacao == S.FALTOU or "inicio" in mudancas:
        visita.situacao, visita.relato, visita.encerrada_em = S.AGENDADA, None, None
    registrar(sessao, usuario, "visita", visita.id, "remarcar", antes, _resumo(visita), ip)
    sessao.commit()
    return visita


def confirmar(sessao: Session, usuario: Usuario, visita_id: uuid.UUID, ip: str | None) -> Visita:
    """Cliente confirmou que vai estar em casa."""
    return _mudar(sessao, usuario, visita_id, (S.AGENDADA,), S.CONFIRMADA, None, ip)


def concluir(
    sessao: Session, usuario: Usuario, visita_id: uuid.UUID, relato: str, ip: str | None
) -> Visita:
    """Marca como feita com o relato, que também vai para o histórico da negociação do cliente."""
    visita = _mudar(sessao, usuario, visita_id, ABERTAS, S.FEITA, relato, ip, commit=False)
    nota = f"{ROTULO_TIPO[visita.tipo]} feita: {relato}"
    negociacao_service.anotar_visita(sessao, usuario, visita.cliente_id, nota[:1000])
    sessao.commit()
    return visita


def faltou(sessao: Session, usuario: Usuario, visita_id: uuid.UUID, ip: str | None) -> Visita:
    """Cliente não estava em casa; a visita pode ser remarcada."""
    relato = "Cliente não compareceu."
    return _mudar(sessao, usuario, visita_id, ABERTAS, S.FALTOU, relato, ip)


def cancelar(sessao: Session, usuario: Usuario, visita_id: uuid.UUID, ip: str | None) -> Visita:
    """Tira a visita da agenda."""
    return _mudar(sessao, usuario, visita_id, (*ABERTAS, S.FALTOU), S.CANCELADA, None, ip)


def _mudar(
    sessao: Session,
    usuario: Usuario,
    visita_id: uuid.UUID,
    de: tuple,
    para: SituacaoVisita,
    relato: str | None,
    ip: str | None,
    commit: bool = True,
) -> Visita:
    """Troca a situação, guarda quem encerrou e registra na auditoria (sem o relato)."""
    visita = obter(sessao, usuario, visita_id)
    if visita.situacao not in de:
        raise Conflito("A visita não está numa situação que permita isso.")
    antes = {"situacao": visita.situacao}
    visita.situacao = para
    if para in (S.FEITA, S.FALTOU):
        visita.relato = relato
        visita.encerrada_em, visita.encerrada_por = agora_utc(), usuario.id
    registrar(sessao, usuario, "visita", visita.id, para.value, antes, {"situacao": para}, ip)
    if commit:
        sessao.commit()
    return visita


def ligados(sessao: Session, visita: Visita) -> list[dict]:
    """Orçamentos abertos durante a visita."""
    orcamentos = sessao.scalars(
        select(Orcamento)
        .where(Orcamento.visita_id == visita.id, Orcamento.ativo.is_(True))
        .order_by(Orcamento.criado_em)
    ).unique()
    return [
        {"tipo": "orcamento", "id": o.id, "codigo": o.codigo, "situacao": o.situacao.value}
        for o in orcamentos
    ]


def desligar(
    sessao: Session, usuario: Usuario, visita_id: uuid.UUID, orcamento_id: uuid.UUID, ip: str | None
) -> None:
    """Orçamento que não é desta visita: tira a ligação."""
    visita = obter(sessao, usuario, visita_id)
    orcamento = sessao.get(Orcamento, orcamento_id)
    if orcamento is None or orcamento.visita_id != visita.id:
        raise VisitaNaoEncontrada
    orcamento.visita_id = None
    depois = {"orcamento": str(orcamento.id)}
    registrar(sessao, usuario, "visita", visita.id, "desligar_orcamento", None, depois, ip)
    sessao.commit()


def texto_endereco(visita: Visita) -> str | None:
    """Endereço em uma linha, para a janela e o "Como chegar"."""
    e = visita.endereco
    if e is None:
        return None
    complemento = f", {e.complemento}" if e.complemento else ""
    return f"{e.logradouro}, {e.numero}{complemento} · {e.bairro}, {e.cidade}/{e.uf}"


def whatsapp(visita: Visita) -> str:
    """Conversa com o cliente já com o pedido de confirmação."""
    quando = instante(visita.inicio).astimezone(FUSO)
    primeiro = visita.cliente.nome.split()[0]
    mensagem = (
        f"Olá, {primeiro}! Aqui é da Real Planejados. Confirmando a "
        f"{ROTULO_TIPO[visita.tipo].lower()} no dia {quando:%d/%m} às {quando:%H:%M}. "
        "Pode confirmar que vai ter alguém em casa?"
    )
    return f"https://wa.me/55{visita.cliente.telefone}?text={quote(mensagem)}"


def pode_editar(visita: Visita, usuario: Usuario) -> bool:
    """Quem pode mexer: gerente, o responsável ou quem marcou."""
    return ve_detalhe(visita, usuario)


def _conferir_endereco(sessao: Session, cliente_id: uuid.UUID, endereco_id) -> None:
    """Endereço, se informado, tem de ser do cliente e ativo."""
    if endereco_id is None:
        return
    endereco = sessao.get(Endereco, endereco_id)
    if endereco is None or endereco.cliente_id != cliente_id or not endereco.ativo:
        raise DadosInvalidos("Escolha um endereço do cliente.")


def _conferir_responsavel(sessao: Session, usuario: Usuario, responsavel_id: uuid.UUID) -> None:
    """Gerente marca para qualquer pessoa ativa; vendedor só para si."""
    if not ve_todos(usuario) and responsavel_id != usuario.id:
        raise SemPermissao
    responsavel = sessao.get(Usuario, responsavel_id)
    if responsavel is None or not responsavel.ativo:
        raise DadosInvalidos("Escolha uma pessoa ativa da equipe.")


def _conferir_data(inicio: datetime) -> None:
    """Visita não começa em dia que já passou."""
    if inicio.astimezone(FUSO).date() < hoje():
        raise DadosInvalidos("Escolha um dia de hoje em diante.")


def _conferir_choque(
    sessao: Session,
    responsavel_id: uuid.UUID,
    inicio: datetime,
    duracao_min: int,
    ignorar: uuid.UUID | None = None,
) -> None:
    """Responsável não pode ter duas visitas abertas no mesmo horário."""
    inicio = inicio.astimezone(UTC)
    fim = inicio + timedelta(minutes=duracao_min)
    vizinhas = sessao.scalars(
        select(Visita).where(
            Visita.responsavel_id == responsavel_id,
            Visita.ativo.is_(True),
            Visita.situacao.in_(ABERTAS),
            Visita.inicio < fim,
            Visita.inicio > inicio - timedelta(hours=12),
        )
    ).unique()
    for outra in vizinhas:
        comeco = instante(outra.inicio)
        if (
            outra.id != ignorar
            and comeco < fim
            and inicio < comeco + timedelta(minutes=outra.duracao_min)
        ):
            hora = comeco.astimezone(FUSO)
            raise Conflito(f"Já tem um compromisso às {hora:%H:%M} nesse dia.")


def _resumo(visita: Visita) -> dict:
    """O que vai para a auditoria (sem relato nem dado pessoal)."""
    return {
        "responsavel": str(visita.responsavel_id),
        "inicio": instante(visita.inicio).isoformat(),
        "duracao_min": visita.duracao_min,
        "tipo": visita.tipo.value if visita.tipo else None,
    }
