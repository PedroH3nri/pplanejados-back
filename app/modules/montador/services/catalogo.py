"""Catálogo inicial do montador (o mesmo do protótipo). No sistema vem dos cadastros no banco."""

from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura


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
