"""Catálogo inicial do montador (o mesmo do protótipo). No sistema vem dos cadastros no banco."""

from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.dtos.projeto import Acabamento, Projeto


def _modelo(id_: str, nome: str, forma: str, **medidas: object) -> ModeloPuxador:
    """Cria um modelo de puxador com os padrões do protótipo."""
    return ModeloPuxador.model_validate({"id": id_, "nome": nome, "forma": forma, **medidas})


PUXADORES_PADRAO = (
    _modelo(
        "alca-160",
        "Alça barra 160",
        "sobreposto",
        contorno="barra",
        C=184,
        H=12,
        Pj=36,
        furos=160,
        preco=18.9,
        codigo="AL-160",
    ),
    _modelo(
        "alca-128",
        "Alça barra 128",
        "sobreposto",
        contorno="barra",
        C=150,
        H=12,
        Pj=34,
        furos=128,
        preco=15.5,
        codigo="AL-128",
    ),
    _modelo(
        "botao-30",
        "Botão redondo 30",
        "sobreposto",
        contorno="redondo",
        C=30,
        H=30,
        Pj=28,
        preco=8.9,
        codigo="BT-30",
    ),
    _modelo(
        "perfil-al",
        "Perfil de alumínio",
        "perfil",
        H=24,
        Pj=20,
        inteiro=True,
        onde="borda",
        recuo=0,
        preco=42,
        unidade="m",
        codigo="PF-24",
    ),
    _modelo(
        "embutido-120",
        "Embutido retangular",
        "embutido",
        C=120,
        H=40,
        prof=12,
        onde="borda",
        recuo=25,
        preco=24.5,
        codigo="EB-120",
    ),
    _modelo(
        "meia-lua",
        "Recorte meia-lua",
        "recorte",
        contorno="meia-lua",
        C=120,
        H=45,
        prof=18,
        onde="borda",
        recuo=0,
        preco=8,
        codigo="USI-ML",
    ),
    _modelo(
        "cava-reta",
        "Cava reta usinada",
        "recorte",
        H=30,
        prof=12,
        inteiro=True,
        onde="borda",
        recuo=0,
        preco=22,
        unidade="m",
        codigo="USI-CV",
    ),
    _modelo(
        "rasgo-fresado",
        "Rasgo fresado na frente",
        "recorte",
        H=20,
        prof=10,
        inteiro=True,
        onde="borda",
        recuo=70,
        preco=24,
        unidade="m",
        codigo="USI-RF",
    ),
    _modelo("toque", "Sem puxador (fecho toque)", "toque", preco=12, codigo="FT-01"),
)

PUXADOR_PADRAO = "alca-160"

_TEXTURAS = (
    ("padrao", "Cinza padrão", "Sem textura", "liso", "#cfcfcc", ""),
    ("branco-tx", "Branco TX", "Unicolor", "liso", "#efeee9", ""),
    ("off-white", "Off-white", "Unicolor", "liso", "#e9e3d6", ""),
    ("cinza-cristal", "Cinza cristal", "Unicolor", "liso", "#b9bcbf", ""),
    ("cinza-fosco", "Cinza fosco", "Unicolor", "liso", "#8e9196", ""),
    ("grafite", "Grafite", "Unicolor", "liso", "#55585e", ""),
    ("preto-tx", "Preto TX", "Unicolor", "liso", "#2b2b2d", ""),
    ("areia", "Areia", "Unicolor", "liso", "#d6c6a8", ""),
    ("verde-salvia", "Verde sálvia", "Unicolor", "liso", "#9fa98e", ""),
    ("azul-marinho", "Azul-marinho", "Unicolor", "liso", "#2f3b50", ""),
    ("terracota", "Terracota", "Unicolor", "liso", "#b26b4d", ""),
    ("mostarda", "Mostarda", "Unicolor", "liso", "#c79a3b", ""),
    ("carvalho-claro", "Carvalho claro", "Madeirado", "madeira", "#d8bf98", "#bf9f72"),
    ("carvalho-natural", "Carvalho natural", "Madeirado", "madeira", "#c19a6b", "#a27a4c"),
    ("freijo", "Freijó", "Madeirado", "madeira", "#b98a5a", "#976a3e"),
    ("teca", "Teca", "Madeirado", "madeira", "#a8743f", "#87592c"),
    ("cumaru", "Cumaru", "Madeirado", "madeira", "#8e5b36", "#6c4125"),
    ("nogueira", "Nogueira", "Madeirado", "madeira", "#7a5538", "#5b3d27"),
    ("pinus", "Pinus", "Madeirado", "madeira", "#e2c995", "#c9ab72"),
    ("linho", "Linho", "Tecido", "linho", "#d9d2c3", "#bfb5a0"),
    ("tijolo-aparente", "Tijolinho aparente", "Revestimento", "tijolo", "#9a5a40", "#d6cbbd"),
    ("cimento-queimado", "Cimento queimado", "Revestimento", "concreto", "#8e8c88", "#7f7d79"),
    ("concreto", "Concreto", "Pedra e cimento", "concreto", "#a9a7a2", "#8f8d88"),
    ("palhinha-natural", "Palhinha natural", "Miolo da moldura", "palhinha", "#7d6646", "#eddcb6"),
    ("palhinha-clara", "Palhinha clara", "Miolo da moldura", "palhinha", "#8d8677", "#f3eee2"),
    ("palhinha-preta", "Palhinha preta", "Miolo da moldura", "palhinha", "#0f0f10", "#3a3836"),
    ("mdf-perfurado", "Chapa perfurada", "Miolo da moldura", "perfurado", "#e8e5de", "#4d4a45"),
)
_METAIS = (
    ("aco-cinza", "Aço cinza (padrão)", "liso", "#8d8f93", ""),
    ("aco-preto", "Aço preto fosco", "liso", "#2a2b2e", ""),
    ("aco-branco", "Aço branco", "liso", "#e4e4e1", ""),
    ("aco-grafite", "Aço grafite", "liso", "#5d6168", ""),
    ("aco-escovado", "Aço escovado", "escovado", "#b5b8bc", "#9ea1a6"),
)

TEXTURAS_PADRAO = tuple(
    Textura(id=i, nome=n, grupo=g, tipo=t, base=b, veio=v) for i, n, g, t, b, v in _TEXTURAS
) + tuple(
    Textura(id=i, nome=n, grupo="Pintura do metalon", tipo=t, base=b, veio=v, metal=True)
    for i, n, t, b, v in _METAIS
)


def puxadores_por_id(modelos: tuple[ModeloPuxador, ...] = PUXADORES_PADRAO) -> dict:
    """Indexa os modelos de puxador pelo id."""
    return {m.id: m for m in modelos}


def _moldura(id_: str, nome: str, desenho: str, **medidas: object) -> ModeloMoldura:
    """Cria um modelo de moldura com os padrões do protótipo."""
    return ModeloMoldura.model_validate({"id": id_, "nome": nome, "desenho": desenho, **medidas})


MOLDURAS_PADRAO = (
    _moldura("shaker-65", "Shaker 65", "quadro", miolo=True, codigo="MD-SH65"),
    _moldura(
        "shaker-fino",
        "Shaker fino 35",
        "quadro",
        larg=35,
        perfil="chanfrado",
        miolo=True,
        codigo="MD-SH35",
    ),
    _moldura(
        "quadro-duplo",
        "Quadro duplo com filete",
        "duplo",
        larg=55,
        vao=25,
        filete=10,
        usinagem=52,
        codigo="MD-QD",
    ),
    _moldura(
        "cantos-redondos",
        "Quadro de cantos redondos",
        "quadro",
        larg=60,
        cantos="redondos",
        raio=60,
        usinagem=48,
        codigo="MD-CR",
    ),
    _moldura(
        "arco", "Moldura em arco", "quadro", larg=60, cantos="arco", usinagem=65, codigo="MD-ARC"
    ),
    _moldura(
        "ripado-vertical",
        "Ripado vertical",
        "canais",
        canal=8,
        passo=30,
        usinagem=70,
        codigo="MD-RPV",
    ),
    _moldura(
        "frisos-horizontais",
        "Frisos horizontais",
        "canais",
        sentido="horizontal",
        canal=6,
        passo=120,
        prof=3,
        usinagem=45,
        codigo="MD-FRH",
    ),
)


def molduras_por_id(modelos: tuple[ModeloMoldura, ...] = MOLDURAS_PADRAO) -> dict:
    """Indexa os modelos de moldura pelo id."""
    return {m.id: m for m in modelos}


def modelo_moldura(el: Acabamento) -> ModeloMoldura:
    """Moldura da frente: a cópia guardada, o modelo do catálogo ou o shaker antigo do móvel."""
    if el.modelo_moldura is not None:
        return el.modelo_moldura
    escolhido = molduras_por_id().get(el.moldura_modelo or "")
    return escolhido or ModeloMoldura(
        id="shaker",
        nome="Shaker",
        desenho="quadro",
        larg=el.moldura_largura,
        prof=el.moldura_rebaixo,
        perfil=el.moldura_perfil,
        miolo=True,
    )


def tem_miolo(el: Acabamento) -> bool:
    """A frente leva miolo numa moldura de réguas? Só se o modelo de moldura aceita."""
    return el.frente == "shaker" and el.miolo != "chapa" and modelo_moldura(el).miolo


def com_molduras(projeto: Projeto, molduras: dict[str, ModeloMoldura] | None) -> Projeto:
    """Copia para cada frente o modelo de moldura do cadastro, para o cálculo e para congelar.

    Sem o cadastro (None), só completa as frentes sem cópia, com o catálogo inicial.
    """
    catalogo = molduras if molduras is not None else molduras_por_id()
    elementos = []
    for el in projeto.elementos:
        modelo = None
        if isinstance(el, Acabamento) and (molduras is not None or el.modelo_moldura is None):
            modelo = catalogo.get(el.moldura_modelo or "")
        elementos.append(el.model_copy(update={"modelo_moldura": modelo}) if modelo else el)
    return projeto.model_copy(update={"elementos": elementos})
