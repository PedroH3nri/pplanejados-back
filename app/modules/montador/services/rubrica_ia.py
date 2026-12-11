"""Rubrica de design da geração com IA: uma nota de 0 a 100 que mede "cara de projeto assinado".

Só mede, não corrige. Os critérios não dependem do conceito, para comparar gerações com e sem a
etapa do conceito na mesma régua: linhas que se alinham, ritmo de módulos, um foco claro,
destaques repetidos com contenção, frentes variadas, circulação livre (portas e frentes) e a
medida certa de móvel para o tipo de cômodo (menos é mais).
"""

from collections import Counter
from dataclasses import dataclass
from statistics import median

from app.modules.montador.dtos.geracao_ia import ArranjoIa, ComposicaoIa, ResumoPlanta
from app.modules.montador.services.vizinhanca_ia import conflitos_do_arranjo, tem_geometria

ALINHADO_MM = 30
ALTO_MM = 1800
BAIXO_MM = 1200
MAX_DESTAQUES = 4
PORTA_LISA_MAX = 0.75
PESOS = {
    "linhas": 15,
    "foco": 15,
    "repeticao": 10,
    "contencao": 10,
    "ritmo": 10,
    "frentes": 10,
    "circulacao": 15,
    "medida": 15,
}
OCUPACAO_MAXIMA = {
    "banheiro": 0.15,
    "lavanderia": 0.3,
    "sala": 0.3,
    "quarto_infantil": 0.3,
    "home_office": 0.35,
    "quarto_casal": 0.4,
    "quarto_solteiro": 0.4,
    "area_gourmet": 0.4,
    "cozinha": 0.55,
    "closet": 0.7,
}
CAMA_E_MESA = ("cama", "mesa", "escrivaninha")
TIPOS_DE_MODULO = {"caixa", "nicho", "gaveteiro", "metalon"}


@dataclass(frozen=True)
class Criterio:
    """Nota de 0 a 1 de um critério e a explicação curta."""

    nota: float
    detalhe: str


def destaques(elemento) -> set[str]:
    """Recursos de destaque que o elemento usa (vidro, LED, ripado, contraste...)."""
    achados = set()
    if getattr(elemento, "folha", "chapa") in {"vidro", "espelho"}:
        achados.add(elemento.folha)
    if getattr(elemento, "miolo", "chapa") in {"palhinha", "vidro", "perfurado"}:
        achados.add(elemento.miolo)
    for campo, nome in (("led", "led"), ("ripado", "ripado"), ("fundo_escuro", "nicho_escuro")):
        if getattr(elemento, campo, False):
            achados.add(nome)
    if getattr(elemento, "cor", "") == "contraste":
        achados.add("contraste")
    if getattr(elemento, "frente", "lisa") == "shaker":
        achados.add("shaker")
    if getattr(elemento, "pedra", False):
        achados.add("pedra")
    if elemento.tipo in {"metalon", "barra"}:
        achados.add("metalon")
    return achados


def _destaques_do_movel(composicao: ComposicaoIa) -> Counter:
    """Quantos elementos do móvel usam cada destaque."""
    contagem = Counter()
    for elemento in composicao.elementos:
        contagem.update(destaques(elemento))
    return contagem


def _pares_alinhados(topos: list[int]) -> float:
    """Fração dos pares de topos que batem dentro da tolerância (1 com menos de dois)."""
    pares = [(a, b) for i, a in enumerate(topos) for b in topos[i + 1 :]]
    if not pares:
        return 1.0
    return sum(abs(a - b) <= ALINHADO_MM for a, b in pares) / len(pares)


def nota_linhas(arranjo: ArranjoIa) -> Criterio:
    """Topos dos móveis altos iguais entre si, e o mesmo para os baixos de chão."""
    altos = [m.altura_do_chao_mm + m.altura_mm for m in arranjo.moveis if m.altura_mm >= ALTO_MM]
    baixos = [
        m.altura_mm for m in arranjo.moveis if m.altura_mm <= BAIXO_MM and m.altura_do_chao_mm == 0
    ]
    nota = (_pares_alinhados(altos) + _pares_alinhados(baixos)) / 2
    return Criterio(nota, f"topos altos {sorted(set(altos))}, baixos {sorted(set(baixos))}")


def nota_foco(composicoes: list[ComposicaoIa]) -> Criterio:
    """Um móvel concentra o destaque, bem acima dos outros."""
    pesos = [sum(_destaques_do_movel(c).values()) for c in composicoes]
    if len(pesos) < 2 or max(pesos) == 0:
        return Criterio(0.0 if not pesos or max(pesos) == 0 else 1.0, f"destaques {pesos}")
    ordenados = sorted(pesos, reverse=True)
    if ordenados[0] == ordenados[1]:
        return Criterio(0.25, f"empate no topo {pesos}")
    resto = median(ordenados[1:])
    return Criterio(1.0 if ordenados[0] >= 2 * max(resto, 1) else 0.6, f"destaques {pesos}")


def nota_repeticao(composicoes: list[ComposicaoIa]) -> Criterio:
    """Destaques que aparecem em dois móveis ou mais (assinaturas que costuram o cômodo)."""
    por_movel = Counter()
    for composicao in composicoes:
        por_movel.update(set(_destaques_do_movel(composicao)))
    repetidos = sorted(d for d, n in por_movel.items() if n >= 2)
    return Criterio(min(len(repetidos) / 2, 1.0), f"repetidos {repetidos}")


def nota_contencao(composicoes: list[ComposicaoIa]) -> Criterio:
    """Poucos destaques diferentes no cômodo e vidro num móvel só."""
    usados = set()
    com_vidro = 0
    for composicao in composicoes:
        contagem = _destaques_do_movel(composicao)
        usados |= set(contagem)
        com_vidro += bool({"vidro", "espelho"} & set(contagem))
    nota = 1.0 - 0.25 * max(len(usados) - MAX_DESTAQUES, 0) - 0.25 * max(com_vidro - 1, 0)
    return Criterio(max(nota, 0.0), f"{len(usados)} destaques, vidro em {com_vidro} móveis")


def nota_ritmo(composicoes: list[ComposicaoIa]) -> Criterio:
    """Larguras de módulo que se repetem (ritmo), em vez de uma medida diferente por coluna."""
    larguras = [
        round(e.L / 50) * 50
        for c in composicoes
        for e in c.elementos
        if e.tipo in TIPOS_DE_MODULO and e.A >= 400
    ]
    if len(larguras) < 3:
        return Criterio(0.5, f"{len(larguras)} módulos")
    distintas = len(set(larguras))
    nota = 1 - (distintas - 1) / (len(larguras) - 1)
    return Criterio(min(max(nota * 1.5, 0.0), 1.0), f"{distintas} larguras em {len(larguras)}")


def _so_porta_lisa(elemento) -> bool:
    """Frente fechada sem destaque: caixa ou porta lisa de chapa."""
    return (
        elemento.tipo in {"caixa", "porta"}
        and not destaques(elemento)
        and (elemento.tipo == "porta" or elemento.portas > 0)
    )


def nota_frentes(composicoes: list[ComposicaoIa]) -> Criterio:
    """Frentes variadas: no máximo 75% da área de frente em porta lisa em cada móvel grande."""
    notas = []
    for composicao in composicoes:
        frentes = [e for e in composicao.elementos if e.tipo != "aparelho"]
        area = sum(e.L * e.A for e in frentes)
        if len(frentes) < 2 or area == 0:
            continue
        lisa = sum(e.L * e.A for e in frentes if _so_porta_lisa(e)) / area
        notas.append(1.0 if lisa <= PORTA_LISA_MAX else max(0.0, 1 - (lisa - PORTA_LISA_MAX) * 4))
    if not notas:
        return Criterio(0.5, "sem móvel com frentes")
    return Criterio(sum(notas) / len(notas), f"{len(notas)} móveis avaliados")


def nota_circulacao(arranjo: ArranjoIa, planta: ResumoPlanta | None) -> Criterio:
    """Porta do cômodo abrindo inteira e frentes livres: cada bloqueio tira um terço."""
    if planta is None or not tem_geometria(planta):
        return Criterio(0.5, "sem planta")
    bloqueios = conflitos_do_arranjo(planta, arranjo)[0]
    return Criterio(max(0.0, 1 - len(bloqueios) / 3), f"{len(bloqueios)} bloqueios")


def nota_medida(arranjo: ArranjoIa, tipo: str | None, planta: ResumoPlanta | None) -> Criterio:
    """Parede ocupada por móvel (sem cama e mesa) até o teto do tipo de cômodo."""
    if planta is None or tipo not in OCUPACAO_MAXIMA:
        return Criterio(0.5, "sem planta")
    parede = sum(p.comprimento for p in planta.paredes if not p.diagonal) * planta.pe_direito
    ocupada = sum(
        m.largura_mm * m.altura_mm
        for m in arranjo.moveis
        if not any(nome in m.nome.lower() for nome in CAMA_E_MESA)
    )
    fracao = ocupada / parede if parede else 0
    teto = OCUPACAO_MAXIMA[tipo]
    nota = 1.0 if fracao <= teto else max(0.0, 1 - (fracao - teto) / teto)
    return Criterio(nota, f"{round(fracao * 100)}% da parede, até {round(teto * 100)}%")


def avaliar(
    arranjo: ArranjoIa, composicoes: list[ComposicaoIa],
    tipo: str | None = None, planta: ResumoPlanta | None = None,
) -> dict:  # fmt: skip
    """Nota de 0 a 100 e os critérios, para guardar no pedido e comparar na bancada."""
    criterios = {
        "linhas": nota_linhas(arranjo),
        "foco": nota_foco(composicoes),
        "repeticao": nota_repeticao(composicoes),
        "contencao": nota_contencao(composicoes),
        "ritmo": nota_ritmo(composicoes),
        "frentes": nota_frentes(composicoes),
        "circulacao": nota_circulacao(arranjo, planta),
        "medida": nota_medida(arranjo, tipo, planta),
    }
    total = sum(PESOS[n] * c.nota for n, c in criterios.items())
    return {
        "nota": round(total * 100 / sum(PESOS.values())),
        "criterios": {
            n: {"nota": round(c.nota * 100), "peso": PESOS[n], "detalhe": c.detalhe}
            for n, c in criterios.items()
        },
    }
