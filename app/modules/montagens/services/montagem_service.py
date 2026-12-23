"""Montagens: abre ao terminar a produção, avança os passos, agenda a equipe e guarda fotos."""

import uuid
from pathlib import Path

from sqlalchemy import func, nulls_last, select, true
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.clientes.services.cliente_service import ve_todos
from app.modules.equipe.models import Equipe
from app.modules.montagens.dtos.montagem_dtos import AgendaMontagem
from app.modules.montagens.models import ENTREGUE, PASSOS_MONTAGEM, FotoMontagem, Montagem
from app.modules.orcamentos.models import Orcamento
from app.modules.producao.models import OrdemProducao
from app.modules.usuarios.models import Usuario
from app.modules.vendas.models import Venda
from app.shared import arquivos
from app.shared.datas import hoje
from app.shared.entidade import agora_utc
from app.shared.permissoes import Acao, pode

PASTA_FOTOS = "montagens"
FOTOS_POR_MONTAGEM = 40


class MontagemNaoEncontrada(LookupError):
    """Montagem, foto ou equipe inexistente ou fora do alcance do usuário."""


class OperacaoInvalida(ValueError):
    """Pedido fora da regra da montagem, com a mensagem para a tela."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem mostrada ao usuário."""
        super().__init__(mensagem)
        self.mensagem = mensagem


def abrir(sessao: Session, ordem: OrdemProducao) -> Montagem:
    """Cria a montagem da ordem pronta para entrega (uma só por ordem)."""
    existente = sessao.scalar(select(Montagem).where(Montagem.ordem_id == ordem.id))
    if existente:
        return existente
    montagem = Montagem(
        codigo=_proximo_codigo(sessao),
        ordem_id=ordem.id,
        venda_id=ordem.venda_id,
        passos={},
    )
    sessao.add(montagem)
    sessao.flush()
    return montagem


def visiveis(usuario: Usuario):
    """Filtro: gerente e quem monta veem todas; o vendedor só as das suas vendas."""
    if ve_todos(usuario) or pode(usuario.perfil, Acao.EDITAR_MONTAGENS):
        return true()
    return Montagem.venda.has(Venda.vendedor_id == usuario.id)


def listar(
    sessao: Session, usuario: Usuario, entregues: bool, limite: int, deslocamento: int
) -> tuple[list[Montagem], int]:
    """Montagens em andamento (próximo compromisso primeiro) ou entregues (mais recentes)."""
    passo = Montagem.etapa == ENTREGUE if entregues else Montagem.etapa < ENTREGUE
    filtro = passo & visiveis(usuario) & Montagem.ativo
    ordem = (
        (Montagem.concluida_em.desc(),)
        if entregues
        else (nulls_last(Montagem.proximo_em.asc()), Montagem.codigo)
    )
    total = sessao.scalar(select(func.count()).select_from(Montagem).where(filtro))
    itens = sessao.scalars(
        select(Montagem).where(filtro).order_by(*ordem).limit(limite).offset(deslocamento)
    ).unique()
    return list(itens), total or 0


def concluidas(sessao: Session) -> list[Montagem]:
    """Montagens entregues, para escolher de onde nasce um projeto do portfólio."""
    consulta = select(Montagem).where(Montagem.etapa == ENTREGUE, Montagem.ativo)
    return list(sessao.scalars(consulta.order_by(Montagem.concluida_em.desc())).unique())


def obter(
    sessao: Session, usuario: Usuario | None, montagem_id: uuid.UUID, travar: bool = False
) -> Montagem:
    """Montagem pelo id, se o usuário pode vê-la; erro se não existe."""
    consulta = select(Montagem).where(Montagem.id == montagem_id, Montagem.ativo)
    if usuario is not None:
        consulta = consulta.where(visiveis(usuario))
    if travar:
        consulta = consulta.with_for_update(of=Montagem)
    montagem = sessao.scalar(consulta)
    if montagem is None:
        raise MontagemNaoEncontrada
    return montagem


def avancar(sessao: Session, usuario: Usuario, montagem_id: uuid.UUID, ip: str | None) -> Montagem:
    """Conclui o passo atual (entrega, montagem, ajustes ou vistoria) e guarda a data."""
    montagem = obter(sessao, usuario, montagem_id, travar=True)
    if montagem.etapa >= ENTREGUE:
        raise OperacaoInvalida("Esta montagem já foi entregue.")
    antes = {"etapa": montagem.etapa}
    agora = agora_utc()
    montagem.passos = {**montagem.passos, str(montagem.etapa): agora.isoformat()}
    montagem.etapa += 1
    montagem.proximo_em = None
    montagem.proximo_nota = None
    if montagem.etapa == ENTREGUE:
        montagem.concluida_em = agora
    registrar(
        sessao, usuario, "montagem", montagem.id, "avancar", antes, {"etapa": montagem.etapa}, ip
    )
    sessao.commit()
    return montagem


def agendar(
    sessao: Session, usuario: Usuario, montagem_id: uuid.UUID, dados: AgendaMontagem, ip: str | None
) -> Montagem:
    """Define a equipe e o próximo compromisso (dia e observação) da montagem."""
    montagem = obter(sessao, usuario, montagem_id, travar=True)
    if montagem.etapa >= ENTREGUE:
        raise OperacaoInvalida("Esta montagem já foi entregue.")
    if dados.equipe_id and not sessao.scalar(
        select(Equipe.id).where(Equipe.id == dados.equipe_id, Equipe.ativo)
    ):
        raise MontagemNaoEncontrada
    antes = _agenda(montagem)
    montagem.equipe_id = dados.equipe_id
    montagem.proximo_em = dados.proximo_em
    montagem.proximo_nota = dados.proximo_nota
    registrar(sessao, usuario, "montagem", montagem.id, "agendar", antes, _agenda(montagem), ip)
    sessao.commit()
    sessao.refresh(montagem)
    return montagem


def _agenda(montagem: Montagem) -> dict:
    """Equipe e próximo compromisso, para a auditoria."""
    return {
        "equipe_id": str(montagem.equipe_id) if montagem.equipe_id else None,
        "proximo_em": montagem.proximo_em.isoformat() if montagem.proximo_em else None,
        "proximo_nota": montagem.proximo_nota,
    }


def fotos(montagem: Montagem) -> list[FotoMontagem]:
    """Fotos ativas da montagem, da mais antiga para a mais nova."""
    return [f for f in montagem.fotos if f.ativo]


def adicionar_foto(
    sessao: Session, usuario: Usuario, montagem_id: uuid.UUID, conteudo: bytes, ip: str | None
) -> FotoMontagem:
    """Guarda uma foto da montagem (JPEG, PNG ou WebP até 5 MB) com nome aleatório."""
    montagem = obter(sessao, usuario, montagem_id, travar=True)
    if len(fotos(montagem)) >= FOTOS_POR_MONTAGEM:
        raise OperacaoInvalida(f"A montagem já tem {FOTOS_POR_MONTAGEM} fotos.")
    nome = arquivos.salvar_imagem(conteudo, PASTA_FOTOS)
    foto = FotoMontagem(montagem_id=montagem.id, arquivo=nome, criado_por=usuario.id)
    sessao.add(foto)
    sessao.flush()
    registrar(
        sessao, usuario, "foto_montagem", foto.id, "criar", None, {"montagem": montagem.codigo}, ip
    )
    sessao.commit()
    return foto


def remover_foto(
    sessao: Session, usuario: Usuario, montagem_id: uuid.UUID, foto_id: uuid.UUID, ip: str | None
) -> None:
    """Tira a foto da montagem e dos projetos do portfólio (o arquivo fica com o registro)."""
    foto = foto_da(obter(sessao, usuario, montagem_id), foto_id)
    foto.ativo = False
    registrar(sessao, usuario, "foto_montagem", foto.id, "remover", None, None, ip)
    sessao.commit()


def foto_da(montagem: Montagem, foto_id: uuid.UUID) -> FotoMontagem:
    """Foto ativa da montagem; erro se não for dela."""
    foto = next((f for f in fotos(montagem) if f.id == foto_id), None)
    if foto is None:
        raise MontagemNaoEncontrada
    return foto


def caminho(foto: FotoMontagem) -> Path:
    """Caminho do arquivo da foto no disco."""
    return arquivos.pasta(PASTA_FOTOS) / Path(foto.arquivo).name


def ambientes(montagem: Montagem) -> str:
    """Ambientes dos móveis da ordem, sem repetir: "Cozinha + Sala"."""
    nomes = list(dict.fromkeys(m.get("ambiente") or "" for m in montagem.ordem.moveis))
    return " + ".join(n for n in nomes if n) or "Móveis planejados"


def bairro(sessao: Session, montagem: Montagem) -> str:
    """Bairro do endereço do orçamento da venda."""
    orcamento = sessao.get(Orcamento, montagem.venda.orcamento_id)
    return orcamento.endereco.bairro if orcamento else ""


def nome_do_passo(etapa: int) -> str:
    """Nome do passo atual."""
    return PASSOS_MONTAGEM[etapa]


def atrasada(montagem: Montagem) -> bool:
    """Próximo compromisso com data que já passou e passo ainda não concluído."""
    return montagem.etapa < ENTREGUE and bool(montagem.proximo_em) and montagem.proximo_em < hoje()


def _proximo_codigo(sessao: Session) -> str:
    """Próximo código do ano: MT-2026-001."""
    prefixo = f"MT-{hoje().year}-"
    codigos = sessao.scalars(select(Montagem.codigo).where(Montagem.codigo.like(f"{prefixo}%")))
    maior = max((int(c.removeprefix(prefixo)) for c in codigos), default=0)
    return f"{prefixo}{maior + 1:03d}"
