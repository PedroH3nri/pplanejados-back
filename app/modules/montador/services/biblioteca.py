"""Biblioteca de móveis salvos: guardar um móvel e usá-lo como ponto de partida."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.estoque.services import chapas_montador
from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.orcamento import MovelSalvo, PedidoMovelSalvo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.models.orcamento import MontadorMovelSalvo
from app.modules.montador.services import cadastros
from app.modules.montador.services.calculo import calcular
from app.shared.permissoes import pode


class SemPermissaoError(PermissionError):
    """O papel do usuário não usa o montador."""


def salvar_movel(sessao: Session, papel: str, autor: str, pedido: PedidoMovelSalvo) -> MovelSalvo:
    """Guarda o móvel na biblioteca (cópia; editar depois não muda o salvo) com medidas e preço."""
    _checar(papel)
    projeto = pedido.projeto
    linha = MontadorMovelSalvo(
        nome=pedido.nome,
        orcamento=pedido.orcamento,
        dados=projeto.model_dump(mode="json", by_alias=True, exclude_none=True),
        elementos=len(projeto.elementos),
        ambiente=pedido.ambiente,
        medidas=medidas(projeto),
        preco=_preco(sessao, projeto),
        foto=pedido.foto,
        autor=autor,
    )
    sessao.add(linha)
    sessao.flush()
    sessao.refresh(linha)
    return _movel(linha)


def listar_moveis(
    sessao: Session,
    papel: str,
    busca: str = "",
    ambiente: str = "",
    limite: int = 200,
    deslocamento: int = 0,
) -> tuple[list[MovelSalvo], int]:
    """Móveis salvos, mais novos primeiro; a busca olha o nome e o orçamento."""
    _checar(papel)
    consulta = select(MontadorMovelSalvo)
    termo = busca.strip()[:80]
    if termo:
        padrao = f"%{termo}%"
        consulta = consulta.where(
            MontadorMovelSalvo.nome.ilike(padrao) | MontadorMovelSalvo.orcamento.ilike(padrao)
        )
    if ambiente:
        consulta = consulta.where(MontadorMovelSalvo.ambiente == ambiente)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery()))
    pagina = consulta.order_by(MontadorMovelSalvo.id.desc()).limit(limite).offset(deslocamento)
    return [_movel(m) for m in sessao.scalars(pagina)], total or 0


def abrir_movel(sessao: Session, papel: str, movel_id: int) -> Projeto | None:
    """Projeto do móvel salvo, validado de novo pelo contrato atual."""
    _checar(papel)
    linha = sessao.get(MontadorMovelSalvo, movel_id)
    return Projeto.model_validate(linha.dados) if linha else None


def usar_movel(sessao: Session, papel: str, movel_id: int) -> Projeto | None:
    """Projeto do móvel salvo para virar um móvel novo; conta mais um uso."""
    _checar(papel)
    linha = sessao.get(MontadorMovelSalvo, movel_id, with_for_update=True)
    if linha is None:
        return None
    linha.usos += 1
    sessao.commit()
    return Projeto.model_validate(linha.dados)


def foto_do_movel(sessao: Session, papel: str, movel_id: int) -> str | None:
    """Foto (data URL) guardada com o móvel, se tiver."""
    _checar(papel)
    linha = sessao.get(MontadorMovelSalvo, movel_id)
    return linha.foto if linha else None


def medidas(projeto: Projeto) -> str:
    """Largura × altura × profundidade do conjunto em mm (girado troca largura e fundo)."""
    if not projeto.elementos:
        return ""
    caixas = []
    for el in projeto.elementos:
        girado = getattr(el, "rot", 0) in (90, 270)
        frente, fundo = (el.profundidade, el.largura) if girado else (el.largura, el.profundidade)
        caixas.append((el.x, el.x + frente, el.y, el.y + el.altura, el.z, el.z + (fundo or 0)))
    largura = max(c[1] for c in caixas) - min(c[0] for c in caixas)
    altura = max(c[3] for c in caixas) - min(c[2] for c in caixas)
    fundo = max(c[5] for c in caixas) - min(c[4] for c in caixas)
    return f"{largura:.0f} × {altura:.0f} × {fundo:.0f}"


def _preco(sessao: Session, projeto: Projeto) -> Decimal | None:
    """Preço sugerido de hoje, com o estoque do banco; sem preço se o móvel não calcula."""
    try:
        pedido = PedidoCalculo(
            projeto=projeto,
            estoque=chapas_montador.chapas(sessao),
            parametros=cadastros.parametros(sessao),
        )
        calc = calcular(pedido, **cadastros.catalogo(sessao))
    except ValueError:
        return None
    return Decimal(str(round(calc.preco.preco, 2)))


def _checar(papel: str) -> None:
    """Barra quem não usa o montador."""
    if not pode(papel, "usar_montador"):
        raise SemPermissaoError("só vendas, gerente e marceneiro usam o montador")


def _movel(linha: MontadorMovelSalvo) -> MovelSalvo:
    """Linha do banco como DTO."""
    return MovelSalvo(
        id=linha.id,
        nome=linha.nome,
        orcamento=linha.orcamento,
        elementos=linha.elementos,
        ambiente=linha.ambiente,
        medidas=linha.medidas,
        preco=float(linha.preco) if linha.preco is not None else None,
        usos=linha.usos,
        tem_foto=bool(linha.foto),
        autor=linha.autor,
        criado_em=linha.criado_em,
    )
