"""Cadastros do montador no banco: catálogo, valores, regras e permissões.

Gerente e marceneiro editam texturas, puxadores, molduras e pedras; valores só o gerente.
O cálculo de orçamentos novos lê o catálogo daqui; o que já foi salvo fica congelado.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.montador.dtos.cadastros import (
    LinhaPermissao,
    MolduraCadastro,
    Pedra,
    PuxadorCadastro,
    Regra,
    TexturaCadastro,
    Valores,
)
from app.modules.montador.dtos.calculo import ParametrosCusto
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.models.catalogo import (
    MontadorModeloMoldura,
    MontadorModeloPuxador,
    MontadorPedra,
    MontadorTextura,
    MontadorValor,
)
from app.modules.montador.services.catalogo import (
    MOLDURAS_PADRAO,
    PUXADORES_PADRAO,
    TEXTURAS_PADRAO,
)
from app.modules.montador.services.custo import PEDRAS_PADRAO
from app.shared.permissoes import MATRIZ, Acao, Perfil, pode

VALORES_PADRAO = Valores(
    hora_marcenaria=65,
    hora_instalacao=80,
    usinagem_recorte=35,
    frete=180,
    margem_padrao=35,
    margem_minima=25,
    desconto_maximo=8,
)
_MEDIDAS_MOLDURA = (
    "larg",
    "prof",
    "raio",
    "vao",
    "filete",
    "canal",
    "passo",
    "margem",
    "usinagem",
)
_MEDIDAS_PUXADOR = (
    "comprimento",
    "altura",
    "projecao",
    "entre_furos",
    "profundidade",
    "recuo",
    "preco",
)
TIPOS = {"texturas": MontadorTextura, "puxadores": MontadorModeloPuxador, "pedras": MontadorPedra}
REGRAS = (
    ("Folga entre portas", "3 mm (2 mm na borda)", "Portas de giro"),
    ("Dobradiças por altura da porta", "2 até 900, 3 até 1600, 4 até 2200, 5 acima", "Ferragens"),
    ("Fita de borda", "0,45 ou 1 mm, +10% de sobra", "Custo e etiquetas"),
    ("Serra e refilo", "4 mm e 10 mm", "Plano de corte"),
    ("Chapa nova", "2750 × 1840 mm", "Plano de corte"),
    ("Retalho aproveitável", "a partir de 300 × 200 mm", "Estoque"),
    ("Prateleira", "recuada 20 mm e 2 mm mais estreita", "Montar no vão"),
    ("Força do pistão pela massa da porta", "60, 80, 100 ou 120 N", "Portas basculantes"),
)
PERMISSOES = (
    ("Montar móveis e usar os móveis salvos", Acao.USAR_MONTADOR),
    ("Salvar móvel no orçamento", Acao.SALVAR_ORCAMENTO),
    ("Editar texturas, puxadores, molduras e pedras", Acao.EDITAR_CADASTROS),
    ("Ver custos e margem", Acao.VER_CUSTOS),
    ("Editar valores de mão de obra e margem", Acao.EDITAR_CUSTOS),
    ("Mexer no estoque, fornecedores e pedidos de compra", Acao.EDITAR_INVENTARIO),
    ("Enviar para a marcenaria e avançar a produção", Acao.EDITAR_PRODUCAO),
    ("Aprovar desconto alto ou margem abaixo da mínima", Acao.APROVAR_ORCAMENTO),
)


class SemPermissaoError(PermissionError):
    """O papel do usuário não pode alterar este cadastro."""


class ItemNaoEncontradoError(LookupError):
    """Item do cadastro não existe."""


def listar_texturas(sessao: Session, todas: bool = False) -> list[TexturaCadastro]:
    """Texturas (só as ativas, ou todas para o cadastro), por grupo e nome."""
    consulta = select(MontadorTextura).order_by(MontadorTextura.grupo, MontadorTextura.nome)
    if not todas:
        consulta = consulta.where(MontadorTextura.ativo)
    return [_textura(t) for t in sessao.scalars(consulta)]


def salvar_textura(sessao: Session, papel: str, textura: TexturaCadastro) -> TexturaCadastro:
    """Cria ou atualiza uma textura; só gerente e marceneiro."""
    _checar(papel, Acao.EDITAR_CADASTROS)
    dados = textura.model_dump(exclude={"tem_foto"})
    dados["espessuras"] = _texto(textura.espessuras)
    return _textura(_gravar(sessao, MontadorTextura, textura.id, dados))


def listar_puxadores(sessao: Session, todas: bool = False) -> list[PuxadorCadastro]:
    """Modelos de puxador (só os ativos, ou todos para o cadastro), por nome."""
    consulta = select(MontadorModeloPuxador).order_by(MontadorModeloPuxador.nome)
    if not todas:
        consulta = consulta.where(MontadorModeloPuxador.ativo)
    return [_puxador(m) for m in sessao.scalars(consulta)]


def salvar_puxador(sessao: Session, papel: str, modelo: PuxadorCadastro) -> PuxadorCadastro:
    """Cria ou atualiza um modelo de puxador; só gerente e marceneiro."""
    _checar(papel, Acao.EDITAR_CADASTROS)
    dados = modelo.model_dump(by_alias=False, exclude={"tem_foto"})
    return _puxador(_gravar(sessao, MontadorModeloPuxador, modelo.id, dados))


def listar_molduras(sessao: Session, todas: bool = False) -> list[MolduraCadastro]:
    """Modelos de moldura (só os ativos, ou todos para o cadastro), por nome."""
    consulta = select(MontadorModeloMoldura).order_by(MontadorModeloMoldura.nome)
    if not todas:
        consulta = consulta.where(MontadorModeloMoldura.ativo)
    return [_moldura(m) for m in sessao.scalars(consulta)]


def salvar_moldura(sessao: Session, papel: str, modelo: MolduraCadastro) -> MolduraCadastro:
    """Cria ou atualiza um modelo de moldura; só gerente e marceneiro."""
    _checar(papel, Acao.EDITAR_CADASTROS)
    return _moldura(_gravar(sessao, MontadorModeloMoldura, modelo.id, modelo.model_dump()))


def listar_pedras(sessao: Session, todas: bool = False) -> list[Pedra]:
    """Pedras do tampo (só as ativas, ou todas para o cadastro), por nome."""
    consulta = select(MontadorPedra).order_by(MontadorPedra.nome)
    if not todas:
        consulta = consulta.where(MontadorPedra.ativo)
    return [_pedra(p) for p in sessao.scalars(consulta)]


def salvar_pedra(sessao: Session, papel: str, pedra: Pedra) -> Pedra:
    """Cria ou atualiza uma pedra; só gerente e marceneiro."""
    _checar(papel, Acao.EDITAR_CADASTROS)
    dados = pedra.model_dump(exclude={"tem_foto"})
    dados["espessuras"] = _texto(pedra.espessuras)
    return _pedra(_gravar(sessao, MontadorPedra, pedra.id, dados))


def valores(sessao: Session) -> Valores:
    """Mão de obra e margem gravadas; o que faltar vem do padrão."""
    gravados = {v.chave: float(v.valor) for v in sessao.scalars(select(MontadorValor))}
    return VALORES_PADRAO.model_copy(update=gravados)


def salvar_valores(sessao: Session, papel: str, novos: Valores) -> Valores:
    """Grava mão de obra e margem; só o gerente."""
    _checar(papel, Acao.EDITAR_CUSTOS)
    for chave, valor in novos.model_dump().items():
        sessao.merge(MontadorValor(chave=chave, valor=Decimal(str(valor))))
    sessao.flush()
    return valores(sessao)


def parametros(sessao: Session, fita: str = "045") -> ParametrosCusto:
    """Parâmetros de custo da empresa para o cálculo de um móvel novo."""
    v = valores(sessao)
    return ParametrosCusto(
        fita=fita,
        valorHora=v.hora_marcenaria,
        horaInstalacao=v.hora_instalacao,
        recorte=v.usinagem_recorte,
        frete=v.frete,
        margem=v.margem_padrao,
        minima=v.margem_minima,
    )


def precos_atuais(sessao: Session) -> dict:
    """Valores de hoje que entram no custo, sem mexer na margem escolhida no móvel."""
    v = valores(sessao)
    return {
        "valor_hora": v.hora_marcenaria,
        "hora_instalacao": v.hora_instalacao,
        "recorte": v.usinagem_recorte,
        "frete": v.frete,
    }


def catalogo(sessao: Session) -> dict:
    """Puxadores, texturas, pedras e molduras ativos no formato que o cálculo usa."""
    puxadores = {
        p.id: ModeloPuxador(**p.model_dump(exclude={"ativo", "tem_foto"}))
        for p in listar_puxadores(sessao)
    }
    texturas = tuple(
        Textura(**t.model_dump(exclude={"ativo", "tem_foto", "espessuras"}))
        for t in listar_texturas(sessao)
    )
    pedras = {p.id: (p.nome, p.preco_m2, p.recorte) for p in listar_pedras(sessao)}
    molduras = {
        m.id: ModeloMoldura(**m.model_dump(exclude={"ativo"})) for m in listar_molduras(sessao)
    }
    return {
        "puxadores": puxadores or None,
        "texturas": texturas or TEXTURAS_PADRAO,
        "pedras": pedras or None,
        "molduras": molduras or None,
    }


def regras() -> list[Regra]:
    """Regras construtivas que o montador aplica hoje."""
    return [Regra(regra=r, valor=v, usado_em=u) for r, v, u in REGRAS]


def permissoes() -> list[LinhaPermissao]:
    """O que cada perfil pode fazer, lido da matriz de permissões."""
    return [
        LinhaPermissao(
            pode=texto,
            gerente=Perfil.GERENTE in MATRIZ[acao],
            marceneiro=Perfil.MARCENEIRO in MATRIZ[acao],
            vendas=Perfil.VENDAS in MATRIZ[acao],
        )
        for texto, acao in PERMISSOES
    ]


def foto(sessao: Session, tipo: str, item_id: str) -> str | None:
    """Foto do item do cadastro."""
    return _linha(sessao, tipo, item_id).foto


def trocar_foto(sessao: Session, papel: str, tipo: str, item_id: str, nova: str | None) -> None:
    """Troca (ou tira) a foto do item; só gerente e marceneiro."""
    _checar(papel, Acao.EDITAR_CADASTROS)
    _linha(sessao, tipo, item_id).foto = nova
    sessao.flush()


def semear(sessao: Session) -> None:
    """Grava o catálogo inicial do protótipo quando as tabelas estão vazias."""
    if sessao.scalar(select(MontadorModeloPuxador.id).limit(1)) is None:
        sessao.add_all(MontadorModeloPuxador(**m.model_dump()) for m in PUXADORES_PADRAO)
    if sessao.scalar(select(MontadorModeloMoldura.id).limit(1)) is None:
        sessao.add_all(MontadorModeloMoldura(**m.model_dump()) for m in MOLDURAS_PADRAO)
    if sessao.scalar(select(MontadorTextura.id).limit(1)) is None:
        sessao.add_all(MontadorTextura(**t.model_dump()) for t in TEXTURAS_PADRAO)
    if sessao.scalar(select(MontadorPedra.id).limit(1)) is None:
        sessao.add_all(
            MontadorPedra(id=k, nome=n, preco_m2=m2, recorte=r)
            for k, (n, m2, r) in PEDRAS_PADRAO.items()
        )
    sessao.flush()


def _checar(papel: str, acao: Acao) -> None:
    """Barra quem não tem a ação."""
    if not pode(papel, acao):
        raise SemPermissaoError(acao.value)


def _gravar(sessao: Session, modelo: type, item_id: str, dados: dict) -> object:
    """Cria ou atualiza a linha, mantendo a foto que já existe."""
    linha = sessao.get(modelo, item_id)
    if linha is None:
        linha = modelo(**dados)
        sessao.add(linha)
    else:
        for campo, valor in dados.items():
            setattr(linha, campo, valor)
    sessao.flush()
    return linha


def _linha(sessao: Session, tipo: str, item_id: str) -> object:
    """Linha do cadastro pelo tipo e id; erro se não existe."""
    linha = sessao.get(TIPOS[tipo], item_id)
    if linha is None:
        raise ItemNaoEncontradoError(item_id)
    return linha


def _texto(espessuras: list[int]) -> str:
    """Espessuras como texto ("15, 18")."""
    return ", ".join(str(e) for e in sorted(set(espessuras)))


def _lista(texto: str) -> list[int]:
    """Espessuras do texto gravado."""
    return [int(e) for e in texto.split(",") if e.strip()]


def _dados(linha: object, campos: object) -> dict:
    """Campos da linha do banco que o DTO conhece."""
    return {k: getattr(linha, k) for k in campos if hasattr(linha, k)}


def _textura(t: MontadorTextura) -> TexturaCadastro:
    """Linha de textura como DTO do cadastro."""
    dados = _dados(t, TexturaCadastro.model_fields)
    dados["espessuras"] = _lista(t.espessuras or "")
    dados["adicional"] = None if t.adicional is None else float(t.adicional)
    dados["tem_foto"] = bool(t.foto)
    return TexturaCadastro.model_validate(dados)


def _puxador(m: MontadorModeloPuxador) -> PuxadorCadastro:
    """Linha de puxador como DTO do cadastro, com as medidas em float."""
    dados = _dados(m, PuxadorCadastro.model_fields)
    for campo in _MEDIDAS_PUXADOR:
        dados[campo] = float(dados[campo])
    dados["tem_foto"] = bool(m.foto)
    return PuxadorCadastro.model_validate(dados)


def _moldura(m: MontadorModeloMoldura) -> MolduraCadastro:
    """Linha de moldura como DTO do cadastro, com as medidas em float."""
    dados = _dados(m, MolduraCadastro.model_fields)
    for campo in _MEDIDAS_MOLDURA:
        dados[campo] = float(dados[campo])
    return MolduraCadastro.model_validate(dados)


def _pedra(p: MontadorPedra) -> Pedra:
    """Linha de pedra como DTO."""
    dados = _dados(p, Pedra.model_fields)
    dados.update(
        espessuras=_lista(p.espessuras or ""),
        preco_m2=float(p.preco_m2),
        recorte=float(p.recorte),
        tem_foto=bool(p.foto),
    )
    return Pedra.model_validate(dados)
