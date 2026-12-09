"""Opções fixas do orçamento: tipos de cômodo e materiais vindos dos cadastros do montador."""

from app.modules.montador.services.catalogo import PUXADORES_PADRAO, TEXTURAS_PADRAO
from app.modules.montador.services.custo import PEDRAS_PADRAO

TIPOS_COMODO = (
    "Cozinha",
    "Sala",
    "Sala de jantar",
    "Sala e cozinha",
    "Quarto",
    "Suíte",
    "Closet",
    "Banheiro",
    "Lavabo",
    "Área de serviço",
    "Escritório",
    "Varanda",
    "Área gourmet",
    "Corredor",
    "Loja",
    "Sala comercial",
    "Outro",
)
PARTES = ("caixa", "portas", "puxador", "tampo")
GRUPOS_DE_CHAPA = {"Unicolor", "Madeirado"}


def _chapas() -> list[dict]:
    """Padrões de MDF que servem para caixa e portas (unicolor e madeirado)."""
    return [
        {"valor": f"textura:{t.id}", "rotulo": f"MDF {t.nome}", "cor": t.base}
        for t in TEXTURAS_PADRAO
        if t.grupo in GRUPOS_DE_CHAPA
    ]


def materiais() -> dict[str, list[dict]]:
    """Opções de cada parte; o valor guardado é o id da opção (ex.: textura:freijo)."""
    portas_extra = [{"valor": "portas:laca", "rotulo": "Laca fosca (cor a definir)", "cor": None}]
    puxadores = [
        {"valor": f"puxador:{p.id}", "rotulo": p.nome, "cor": None} for p in PUXADORES_PADRAO
    ]
    pedras = [
        {"valor": f"pedra:{k}", "rotulo": nome, "cor": None}
        for k, (nome, _, _) in PEDRAS_PADRAO.items()
    ]
    tampo_extra = [
        {"valor": "tampo:mdf", "rotulo": "MDF igual às portas", "cor": None},
        {"valor": "tampo:sem", "rotulo": "Sem tampo", "cor": None},
    ]
    return {
        "caixa": _chapas(),
        "portas": _chapas() + portas_extra,
        "puxador": puxadores,
        "tampo": pedras + tampo_extra,
    }


def material_valido(parte: str, valor: str | None) -> bool:
    """Diz se o valor é uma opção da parte (vazio = cliente ainda não escolheu)."""
    return valor is None or any(o["valor"] == valor for o in materiais()[parte])
