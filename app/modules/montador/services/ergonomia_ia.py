"""Conferência do uso de cada móvel: cama de verdade, cabeça livre, frentes livres, TV e espelho.

Regras que vieram da rodada 3 do julgamento às cegas do Pedro: prateleira na altura da cabeça
sobre a cama, chapa deitada em cima da cama, metalon tampando gavetas, armário colado na TV, TV
descartada dentro do painel e banheiro ou closet sem espelho.
"""

import re
from typing import Any
from unicodedata import normalize

from app.modules.montador.dtos.geracao_ia import (
    AparelhoIa,
    BarraIa,
    CaixaIa,
    ComposicaoIa,
    GavetasIa,
    GaveteiroIa,
    MetalonIa,
    MovelArranjo,
    PainelIa,
    PortaIa,
)
from app.modules.montador.services.aparelhos import FAIXAS
from app.modules.montador.services.vizinhanca_ia import eh_cama

CABECA_LIVRE = 1000
SALIENCIA = 100
PERTO_DA_TV = 300
NA_FRENTE = 600
FOLGA = 2
ESPELHO = re.compile(r"espelh")
SUSPENSO = 900
VIZINHO = re.compile(r"atras|ao lado|acima|perto|para |de apoio|aereo")
APARELHO_DO_NOME = [
    (r"maquina|lavadora|lava e seca", "lavadora"),
    (r"secadora", "secadora"),
    (r"churrasq", "churrasqueira"),
    (r"\bsofa", "sofa"),
    (r"vaso|sanitario", "vaso"),
    (r"\bbox\b|chuveiro", "box"),
    (r"geladeira|refrigerador", "geladeira"),
    (r"frigobar", "frigobar"),
    (r"adega climatizada", "adega"),
    (r"mesa de jantar", "mesa"),
]


def _sem_acento(texto: str) -> str:
    """Texto em minúsculas e sem acento."""
    return normalize("NFD", texto).encode("ascii", "ignore").decode().lower()


def _cruza(a0: float, a1: float, b0: float, b1: float) -> bool:
    """Os dois intervalos se sobrepõem."""
    return a0 < b1 - FOLGA and b0 < a1 - FOLGA


def _aparelho(composicao: ComposicaoIa, ap: str) -> AparelhoIa | None:
    """Primeiro aparelho do modelo dado."""
    return next((e for e in composicao.elementos if isinstance(e, AparelhoIa) and e.ap == ap), None)


def tv_na_frente_do_painel(composicao: ComposicaoIa) -> ComposicaoIa:
    """TV que entrou no painel vertical vai para a frente dele (não é descartada)."""
    paineis = [
        e for e in composicao.elementos if isinstance(e, PainelIa) and e.orient == "vertical"
    ]
    elementos = []
    for el in composicao.elementos:
        if isinstance(el, AparelhoIa) and el.ap == "tv":
            for p in paineis:
                if _cruza(el.x, el.x + el.L, p.x, p.x + p.L) and el.z < p.z + p.P:
                    el = el.model_copy(update={"z": max(el.z, p.z + p.P)})
        elementos.append(el)
    return composicao.model_copy(update={"elementos": elementos})


def cama_de_verdade(movel: MovelArranjo, composicao: ComposicaoIa) -> list[str]:
    """O móvel da cama tem o aparelho cama (nada de cama feita de chapas deitadas)."""
    if not eh_cama(movel) or _aparelho(composicao, "cama"):
        return []
    return [
        "O móvel da cama não tem a cama: use o aparelho cama (colchão e base) e monte só a "
        "cabeceira e os criados em chapa; nada de chapa deitada fazendo a cama."
    ]


def cabeca_livre(movel: MovelArranjo, composicao: ComposicaoIa) -> list[str]:
    """Sobre a cama, até 1.000 mm acima do colchão, nada avança da cabeceira (bate a cabeça)."""
    cama = _aparelho(composicao, "cama") if eh_cama(movel) else None
    if cama is None:
        return []
    colchao = cama.y + cama.A
    problemas = []
    for n, el in enumerate(composicao.elementos, start=1):
        if el is cama or isinstance(el, AparelhoIa) or el.P < SALIENCIA:
            continue
        sobre = _cruza(el.x, el.x + el.L, cama.x, cama.x + cama.L)
        if sobre and _cruza(el.y, el.y + el.A, colchao, colchao + CABECA_LIVRE):
            problemas.append(
                f"Elemento {n} ({el.tipo}) fica sobre a cama na altura da cabeça: até "
                f"{CABECA_LIVRE} mm acima do colchão (y = {colchao + CABECA_LIVRE}) nada avança "
                "da cabeceira. Suba, tire ou passe para os lados."
            )
    return problemas


def _tem_frente(el: Any) -> bool:
    """Elemento que abre na frente: gavetas, portas ou caixa com portas."""
    return isinstance(el, GaveteiroIa | GavetasIa | PortaIa) or (
        isinstance(el, CaixaIa) and el.portas > 0
    )


def frentes_livres(composicao: ComposicaoIa) -> list[str]:
    """Tubo, prateleira ou estrutura parada na frente de gaveta ou porta do mesmo móvel."""
    problemas = []
    frentes = [(n, e) for n, e in enumerate(composicao.elementos, start=1) if _tem_frente(e)]
    for n, el in enumerate(composicao.elementos, start=1):
        if not isinstance(el, BarraIa | PainelIa | MetalonIa):
            continue
        for m, f in frentes:
            face = f.z + f.P
            na_frente = face - FOLGA <= el.z < face + NA_FRENTE
            if (
                na_frente
                and _cruza(el.x, el.x + el.L, f.x, f.x + f.L)
                and _cruza(el.y, el.y + el.A, f.y, f.y + f.A)
            ):
                problemas.append(
                    f"Elemento {n} ({el.tipo}) fica na frente do elemento {m} ({f.tipo}) e não "
                    "deixa abrir: a frente de gavetas e portas fica livre; ponha a estrutura "
                    "atrás, dos lados ou acima."
                )
    return problemas


def armario_longe_da_tv(composicao: ComposicaoIa) -> list[str]:
    """Armário (caixa ou gaveteiro) a menos de 300 mm da TV, em cima ou dos lados."""
    tv = _aparelho(composicao, "tv")
    if tv is None:
        return []
    problemas = []
    for n, el in enumerate(composicao.elementos, start=1):
        if not isinstance(el, CaixaIa | GaveteiroIa) or el.y + el.A <= tv.y + FOLGA:
            continue
        perto_x = _cruza(el.x, el.x + el.L, tv.x - PERTO_DA_TV, tv.x + tv.L + PERTO_DA_TV)
        perto_y = _cruza(el.y, el.y + el.A, tv.y, tv.y + tv.A + PERTO_DA_TV)
        if perto_x and perto_y:
            problemas.append(
                f"Elemento {n} ({el.tipo}) fica colado na TV: deixe {PERTO_DA_TV} mm livres em "
                "cima e dos lados dela (armário mais alto, mais afastado ou nicho aberto)."
            )
    return problemas


def tem_espelho(movel: MovelArranjo, composicao: ComposicaoIa) -> list[str]:
    """O móvel do espelho tem folha de espelho (porta ou caixa com folha=espelho)."""
    if not ESPELHO.search(_sem_acento(f"{movel.nome}")):
        return []
    if any(getattr(e, "folha", "") == "espelho" for e in composicao.elementos):
        return []
    return [
        "O móvel do espelho não tem espelho: use folha=espelho nas portas (espelheira) ou uma "
        "porta avulsa com folha=espelho na frente de um nicho raso, centralizada."
    ]


def aparelhos_do_movel(movel: MovelArranjo, composicao: ComposicaoIa) -> list[str]:
    """O móvel que diz ter um aparelho (máquina, churrasqueira, sofá...) tem ele de verdade."""
    nome = _sem_acento(movel.nome)
    tem = {e.ap for e in composicao.elementos if isinstance(e, AparelhoIa)}
    if movel.altura_do_chao_mm >= SUSPENSO:
        return []
    faltam = []
    for padrao, ap in APARELHO_DO_NOME:
        achado = re.search(padrao, nome)
        if achado and ap not in tem and not VIZINHO.search(nome[: achado.start()]):
            faltam.append(
                f"{movel.nome} precisa do aparelho ap={ap} dentro dele (o vão sozinho não mostra "
                "o que é): ponha o aparelho no lugar dele, com o tamanho típico."
            )
    return faltam


def aparelhos_no_tamanho(composicao: ComposicaoIa) -> list[str]:
    """Cada aparelho dentro da faixa de tamanho típica dele (largura, altura e profundidade)."""
    problemas = []
    for n, el in enumerate(composicao.elementos, start=1):
        faixa = FAIXAS.get(el.ap) if isinstance(el, AparelhoIa) else None
        if faixa is None:
            continue
        fora = [
            f"{k} entre {faixa[k][0]} e {faixa[k][1]}"
            for k in ("L", "A", "P")
            if not faixa[k][0] <= getattr(el, k) <= faixa[k][1]
        ]
        if fora:
            problemas.append(
                f"Elemento {n} (aparelho {el.ap}) fora do tamanho real: use {', '.join(fora)}."
            )
    return problemas


def churrasqueira_no_chao(movel: MovelArranjo, composicao: ComposicaoIa) -> list[str]:
    """Churrasqueira apoiada no chão sobre a base de tijolo dela, nunca em cima de MDF."""
    churrasqueira = _aparelho(composicao, "churrasqueira")
    if churrasqueira is None:
        return []
    c = churrasqueira
    embaixo = any(
        not isinstance(e, AparelhoIa)
        and _cruza(e.x, e.x + e.L, c.x, c.x + c.L)
        and e.y + e.A <= c.y + FOLGA
        for e in composicao.elementos
    )
    if movel.altura_do_chao_mm + c.y <= FOLGA and not embaixo:
        return []
    return [
        "A churrasqueira vai no chão (y = 0, móvel com altura_do_chao_mm 0), sobre a base de "
        "tijolo dela: nada de caixa, gaveteiro ou tampo de MDF embaixo, por causa do calor."
    ]
