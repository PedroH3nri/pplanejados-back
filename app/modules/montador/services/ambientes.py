"""Estilos do montador (cadastro com padrões) e ambientes salvos (planta e móveis juntos)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.ambientes import (
    AmbienteAberto,
    AmbienteSalvo,
    Estilo,
    PedidoAmbiente,
)
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.models.orcamento import MontadorAmbiente, MontadorEstilo
from app.shared.permissoes import Acao, pode

ESTILOS_PADRAO = (
    Estilo(
        id="claro",
        nome="Claro monocromático",
        descricao="Carvalho claro, perfil de alumínio, granito claro e LED",
        frente="carvalho-claro",
        interno="carvalho-claro",
        tampo="branco-dallas",
        puxador="perfil-al",
        base="pes",
        personalidade="vidro",
        contexto=(
            "Ambientes claros e calmos, para quem gosta de casa leve. Madeira clara do chão ao "
            "teto, linhas retas e poucas alças: perfil de alumínio sempre que der. Valorize a luz "
            "natural e o LED quente embaixo dos aéreos. Vidro canelado em sequência nas portas de "
            "cima para não pesar. Evite preto, metalon e muitos nichos abertos."
        ),
    ),
    Estilo(
        id="industrial",
        nome="Industrial",
        descricao="Freijó com grafite, metalon preto e alça barra",
        frente="grafite",
        interno="freijo",
        tampo="quartzo-cinza",
        puxador="alca-160",
        base="rodape",
        personalidade="metalon",
        metalon=True,
        contexto=(
            "Clima de loft: grafite com freijó, metalon preto aparente e alça barra. Estante de "
            "metalon com prateleiras de madeira, nichos com LED e bancada escura. Pode deixar "
            "coisas à mostra (adega, temperos) sem bagunçar. Evite branco brilhante e vidro "
            "espelhado; prefira texturas foscas."
        ),
    ),
    Estilo(
        id="americano",
        nome="Americano moderno",
        descricao="Branco com carvalho natural, azul-marinho, botão e moldura shaker",
        frente="branco-tx",
        interno="branco-tx",
        tampo="carrara",
        puxador="botao-30",
        base="rodape",
        personalidade="nicho",
        contexto=(
            "Casa de família clássica e clara: tudo branco com moldura shaker, carvalho natural "
            "nos tampos e prateleiras e um móvel em azul-marinho de destaque. Puxador botão e "
            "alça; mármore claro. Evite metalon e cores escuras nas frentes."
        ),
    ),
    Estilo(
        id="japandi",
        nome="Japandi",
        descricao="Carvalho claro com off-white, ripado fino, palhinha e abertura por toque",
        frente="carvalho-claro",
        interno="off-white",
        tampo="quartzo",
        puxador="toque",
        base="suspenso",
        personalidade="ripado",
        contexto=(
            "Calmo e baixo: carvalho claro, off-white e linho, ripado fino e palhinha clara. "
            "Móveis baixos e poucos à vista, abertura por toque, nada de alça aparente."
        ),
    ),
    Estilo(
        id="organico",
        nome="Orgânico moderno",
        descricao="Areia com carvalho natural, cantos redondos, terracota e puxador meia-lua",
        frente="areia",
        interno="off-white",
        tampo="carrara",
        puxador="meia-lua",
        base="rodape",
        personalidade="nicho",
        contexto=(
            "Formas suaves: frentes areia, carvalho natural, cantos e nichos arredondados e um "
            "toque de terracota. A curva fica nas portas, nichos e móveis soltos; tampo segue "
            "a caixa."
        ),
    ),
    Estilo(
        id="midcentury",
        nome="Mid-century moderno",
        descricao="Nogueira com off-white, mostarda, pés palito e ripado largo",
        frente="off-white",
        interno="nogueira",
        tampo="branco-dallas",
        puxador="meia-lua",
        base="pes",
        personalidade="ripado",
        contexto=(
            "Anos 60: nogueira com off-white, frentes de destaque em mostarda, pés palito e "
            "ripado largo. Linhas retas, móveis leves sobre pés."
        ),
    ),
    Estilo(
        id="rustico",
        nome="Rústico contemporâneo",
        descricao="Cumaru com off-white, verde-sálvia, tábuas, palhinha e alça preta",
        frente="cumaru",
        interno="off-white",
        tampo="sao-gabriel",
        puxador="alca-128",
        base="rodape",
        personalidade="palhinha",
        contexto=(
            "Madeira escura de verdade (cumaru), tábuas largas, palhinha natural e verde-sálvia "
            "de destaque, com alça e ferragens pretas. Cimento queimado na parede da TV."
        ),
    ),
)


class SemPermissaoError(PermissionError):
    """O papel do usuário não pode fazer isso nos ambientes."""


def listar_estilos(sessao: Session, papel: str, todos: bool = False) -> list[Estilo]:
    """Estilos padrão com as mudanças do cadastro por cima e os criados; só ativos por padrão."""
    _checar(papel, Acao.USAR_MONTADOR)
    por_id = {e.id: e for e in ESTILOS_PADRAO}
    for linha in sessao.scalars(select(MontadorEstilo).order_by(MontadorEstilo.nome)):
        por_id[linha.id] = Estilo.model_validate(linha.dados | {"ativo": linha.ativo})
    return [e for e in por_id.values() if todos or e.ativo]


def estilo_cadastrado(sessao: Session, estilo_id: str) -> Estilo | None:
    """Estilo do cadastro pelo id (padrão ou salvo), sem checar perfil; para uso interno."""
    linha = sessao.get(MontadorEstilo, estilo_id)
    if linha is not None:
        return Estilo.model_validate(linha.dados | {"ativo": linha.ativo})
    return next((e for e in ESTILOS_PADRAO if e.id == estilo_id), None)


def salvar_estilo(sessao: Session, papel: str, estilo: Estilo) -> Estilo:
    """Cria ou atualiza o estilo; vale para os próximos ambientes gerados."""
    _checar(papel, Acao.EDITAR_CADASTROS)
    linha = sessao.get(MontadorEstilo, estilo.id)
    dados = estilo.model_dump(mode="json", exclude={"ativo"})
    if linha is None:
        sessao.add(MontadorEstilo(id=estilo.id, nome=estilo.nome, dados=dados, ativo=estilo.ativo))
    else:
        linha.nome, linha.dados, linha.ativo = estilo.nome, dados, estilo.ativo
    sessao.flush()
    return estilo


def salvar_ambiente(
    sessao: Session, papel: str, autor: str, pedido: PedidoAmbiente
) -> AmbienteSalvo:
    """Guarda o ambiente como versão 1."""
    _checar(papel, Acao.USAR_MONTADOR)
    linha = MontadorAmbiente(autor=autor, versao=1, **_campos(pedido))
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return _ambiente(linha)


def atualizar_ambiente(
    sessao: Session, papel: str, autor: str, ambiente_id: int, pedido: PedidoAmbiente
) -> AmbienteSalvo | None:
    """Salva por cima e passa para a versão seguinte."""
    _checar(papel, Acao.USAR_MONTADOR)
    linha = _ativo(sessao, ambiente_id, travar=True)
    if linha is None:
        return None
    for campo, valor in _campos(pedido).items():
        setattr(linha, campo, valor)
    linha.versao += 1
    linha.autor = autor
    sessao.flush()
    sessao.refresh(linha)
    return _ambiente(linha)


def listar_ambientes(
    sessao: Session,
    papel: str,
    busca: str = "",
    tipo: str = "",
    limite: int = 50,
    deslocamento: int = 0,
) -> tuple[list[AmbienteSalvo], int]:
    """Ambientes ativos, mais recentes primeiro; a busca olha nome, orçamento e cômodo."""
    _checar(papel, Acao.USAR_MONTADOR)
    consulta = select(MontadorAmbiente).where(MontadorAmbiente.ativo.is_(True))
    termo = busca.strip()[:80]
    if termo:
        padrao = f"%{termo}%"
        consulta = consulta.where(
            MontadorAmbiente.nome.ilike(padrao)
            | MontadorAmbiente.orcamento.ilike(padrao)
            | MontadorAmbiente.comodo.ilike(padrao)
        )
    if tipo:
        consulta = consulta.where(MontadorAmbiente.tipo == tipo)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery()))
    ordem = (MontadorAmbiente.atualizado_em.desc(), MontadorAmbiente.id.desc())
    pagina = consulta.order_by(*ordem).limit(limite).offset(deslocamento)
    return [_ambiente(a) for a in sessao.scalars(pagina)], total or 0


def abrir_ambiente(sessao: Session, papel: str, ambiente_id: int) -> AmbienteAberto | None:
    """Ambiente com o projeto validado de novo pelo contrato atual."""
    _checar(papel, Acao.USAR_MONTADOR)
    linha = _ativo(sessao, ambiente_id)
    if linha is None:
        return None
    return AmbienteAberto(ambiente=_ambiente(linha), projeto=Projeto.model_validate(linha.dados))


def duplicar_ambiente(
    sessao: Session, papel: str, autor: str, ambiente_id: int
) -> AmbienteSalvo | None:
    """Cópia com "(cópia)" no nome, na versão 1; o original não muda."""
    _checar(papel, Acao.USAR_MONTADOR)
    linha = _ativo(sessao, ambiente_id)
    if linha is None:
        return None
    copia = MontadorAmbiente(
        nome=f"{linha.nome[:72]} (cópia)",
        tipo=linha.tipo,
        estilo=linha.estilo,
        orcamento=linha.orcamento,
        comodo=linha.comodo,
        dados=linha.dados,
        moveis=linha.moveis,
        versao=1,
        autor=autor,
    )
    sessao.add(copia)
    sessao.flush()
    sessao.refresh(copia)
    return _ambiente(copia)


def apagar_ambiente(sessao: Session, papel: str, ambiente_id: int) -> bool:
    """Exclusão lógica (só o gerente); o registro fica no banco."""
    _checar(papel, Acao.APAGAR_AMBIENTES)
    linha = _ativo(sessao, ambiente_id)
    if linha is None:
        return False
    linha.ativo = False
    sessao.flush()
    return True


def _campos(pedido: PedidoAmbiente) -> dict:
    """Colunas do ambiente a partir do pedido."""
    projeto = pedido.projeto
    return {
        "nome": pedido.nome,
        "tipo": pedido.tipo,
        "estilo": pedido.estilo,
        "orcamento": pedido.orcamento,
        "comodo": pedido.comodo,
        "dados": projeto.model_dump(mode="json", by_alias=True, exclude_none=True),
        "moveis": len(projeto.moveis),
    }


def _ativo(sessao: Session, ambiente_id: int, travar: bool = False) -> MontadorAmbiente | None:
    """Ambiente que não foi apagado."""
    linha = sessao.get(MontadorAmbiente, ambiente_id, with_for_update=travar)
    return linha if linha is not None and linha.ativo else None


def _checar(papel: str, acao: Acao) -> None:
    """Barra o papel que não pode fazer a ação."""
    if not pode(papel, acao):
        raise SemPermissaoError(f"sem permissão para {acao.value}")


def _ambiente(linha: MontadorAmbiente) -> AmbienteSalvo:
    """Linha do banco como DTO."""
    return AmbienteSalvo(
        id=linha.id,
        nome=linha.nome,
        tipo=linha.tipo,
        estilo=linha.estilo,
        orcamento=linha.orcamento,
        comodo=linha.comodo,
        versao=linha.versao,
        moveis=linha.moveis,
        autor=linha.autor,
        atualizado_em=linha.atualizado_em,
    )
