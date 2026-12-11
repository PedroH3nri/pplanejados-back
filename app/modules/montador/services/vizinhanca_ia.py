"""Camada 2 da conferência: arranjo e móveis olhados junto com os vizinhos e a planta.

Precisa da geometria das paredes (origem, direção e lado de dentro) que o front manda no resumo
da planta; sem ela, nada aqui é conferido. Devolve bloqueantes (voltam para a IA corrigir) e
avisos (só aparecem para o usuário).
"""

import re
from dataclasses import dataclass
from unicodedata import normalize

from app.modules.montador.dtos.geracao_ia import (
    ArranjoIa,
    CaixaIa,
    ComposicaoIa,
    GavetasIa,
    GaveteiroIa,
    MovelArranjo,
    ParedeResumo,
    PortaIa,
    ResumoPlanta,
)

FRENTE_LIVRE = 700
FUNDO_MINIMO_DA_FRENTE = 300
FUNDO_DA_LINHA = 700
PASSAGEM = 600
ALTURA_DA_PORTA = 2100
CHAO_DO_AEREO = 1200
TOPO_DA_BANCADA = 1100
COBRE_A_BANCADA = 0.8
DESVIO_DA_TV = 150
BATENTE = 200
ENTRADA = 1500
AO_LADO_DA_PORTA = 600
MOVEL_ALTO = 1100
SOFA_PERTO, SOFA_LONGE, FUNDO_DO_SOFA = 1500, 2500, 800
JUNTO = 50
DEGRAU_PEQUENO = 100
FOLGA = 2

CAMA = re.compile(r"\bcama|cabeceira")
TV = re.compile(r"\btv\b|televis|home theater")
SOFA = re.compile(r"sofa")
AEREO = re.compile(r"aereo|espelheira")
SOBRE_APARELHO = re.compile(r"maquina|lavadora|geladeira|refrigerador|coifa|cooktop|fogao")
LINHA = re.compile(
    r"balcao|bancada|\bpia|cozinha|aereo|cooktop|torre|forno|geladeira|despens|lavanderia"
    r"|tanque|gabinete"
)

Ret = tuple[float, float, float, float]


@dataclass
class Posto:
    """Móvel já posto no cômodo: a parede, a caixa vista de cima e a faixa de altura."""

    movel: MovelArranjo
    parede: ParedeResumo
    ocupa: Ret
    faixa: tuple[int, int]


def _sem_acento(texto: str) -> str:
    """Texto em minúsculas e sem acento, para reconhecer o tipo do móvel pelo nome."""
    return normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


def eh_cama(movel: MovelArranjo) -> bool:
    """O móvel é cama ou cabeceira."""
    return bool(CAMA.search(_sem_acento(movel.nome)))


def eh_tv(movel: MovelArranjo) -> bool:
    """O móvel é da TV (pelo nome ou pela intenção), sem ser a cama."""
    return bool(TV.search(_sem_acento(f"{movel.nome} {movel.intencao}"))) and not eh_cama(movel)


def _linha(movel: MovelArranjo) -> bool:
    """O móvel é da linha de cozinha ou lavanderia."""
    return bool(LINHA.search(_sem_acento(movel.nome)))


def tem_geometria(planta: ResumoPlanta) -> bool:
    """Todas as paredes vieram com origem, direção e lado de dentro."""
    return all(p.origem and p.direcao and p.para_dentro for p in planta.paredes)


def mundo(p: ParedeResumo, s: float, d: float) -> tuple[float, float]:
    """Ponto no chão a s mm ao longo da parede e d mm para dentro do cômodo."""
    return (
        p.origem[0] + p.direcao[0] * s + p.para_dentro[0] * d,
        p.origem[1] + p.direcao[1] * s + p.para_dentro[1] * d,
    )


def local(p: ParedeResumo, x: float, z: float) -> tuple[float, float]:
    """Ponto do chão no sistema da parede: (ao longo, para dentro)."""
    dx, dz = x - p.origem[0], z - p.origem[1]
    return dx * p.direcao[0] + dz * p.direcao[1], dx * p.para_dentro[0] + dz * p.para_dentro[1]


def caixa(p: ParedeResumo, s0: float, s1: float, d0: float, d1: float) -> Ret:
    """Retângulo visto de cima (x0, x1, z0, z1) do trecho da parede entre d0 e d1 para dentro."""
    pts = [mundo(p, s, d) for s in (s0, s1) for d in (d0, d1)]
    xs, zs = [q[0] for q in pts], [q[1] for q in pts]
    return min(xs) + FOLGA, max(xs) - FOLGA, min(zs) + FOLGA, max(zs) - FOLGA


def cruza(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Os dois intervalos se sobrepõem de verdade (mais que o arredondamento)."""
    return min(a[1], b[1]) - max(a[0], b[0]) > FOLGA


def cruza_planta(a: Ret, b: Ret) -> bool:
    """Os dois retângulos vistos de cima se sobrepõem."""
    return cruza((a[0], a[1]), (b[0], b[1])) and cruza((a[2], a[3]), (b[2], b[3]))


def _faixa(movel: MovelArranjo) -> tuple[int, int]:
    """Do chão ao topo do móvel."""
    return movel.altura_do_chao_mm, movel.altura_do_chao_mm + movel.altura_mm


def _ocupa(p: ParedeResumo, movel: MovelArranjo) -> Ret:
    """Caixa do móvel vista de cima."""
    fim = movel.inicio_mm + movel.largura_mm
    return caixa(p, movel.inicio_mm, fim, 0, movel.profundidade_mm)


def _frente(p: ParedeResumo, movel: MovelArranjo) -> Ret:
    """Faixa de 700 mm na frente do móvel, que fica livre para abrir portas e gavetas."""
    fim, fundo = movel.inicio_mm + movel.largura_mm, movel.profundidade_mm
    return caixa(p, movel.inicio_mm, fim, fundo, fundo + FRENTE_LIVRE)


def postos(planta: ResumoPlanta, arranjo: ArranjoIa) -> tuple[list[Posto], list[str]]:
    """Põe os móveis no cômodo; o que bate em outro de outra parede no canto fica de fora."""
    paredes = {p.letra: p for p in planta.paredes}
    bons: list[Posto] = []
    batidas: list[str] = []
    for movel in arranjo.moveis:
        p = paredes.get(movel.parede)
        if p is None or p.diagonal:
            continue
        posto = Posto(movel, p, _ocupa(p, movel), _faixa(movel))
        bate = next((o for o in bons if _bate_no_canto(o, posto)), None)
        if bate:
            batidas.append(
                f"{movel.nome} (parede {movel.parede}) bate em {bate.movel.nome} (parede "
                f"{bate.movel.parede}) no canto: comece depois da profundidade dele ou diminua "
                "a largura."
            )
        else:
            bons.append(posto)
    return bons, batidas


def _bate_no_canto(a: Posto, b: Posto) -> bool:
    """Móveis de paredes diferentes ocupando o mesmo lugar."""
    return (
        a.movel.parede != b.movel.parede
        and cruza_planta(a.ocupa, b.ocupa)
        and cruza(a.faixa, b.faixa)
    )


def conflitos_do_arranjo(planta: ResumoPlanta, arranjo: ArranjoIa) -> tuple[list[str], list[str]]:
    """Bloqueantes (canto, giro da porta, frentes, aéreo, TV e cama) e avisos (alinhamento)."""
    if not tem_geometria(planta):
        return [], []
    bons, bloqueantes = postos(planta, arranjo)
    bloqueantes += no_giro_da_porta(planta, bons) + na_frente_de_quem_entra(planta, bons)
    bloqueantes += _frentes_bloqueadas(bons)
    bloqueantes += aereos_sem_bancada(bons)
    bloqueantes += tv_de_frente_para_cama(planta, bons) + sofa_de_frente_para_tv(bons)
    return bloqueantes, desalinhados(bons)


def zonas_das_portas(planta: ResumoPlanta) -> list[tuple[str, Ret]]:
    """Área que a porta precisa livre: giro da folha (ou passagem) e 200 mm do lado do batente."""
    zonas = []
    for p in planta.paredes:
        for abertura in p.aberturas:
            if abertura.tipo == "janela":
                continue
            gira = abertura.tipo == "porta" and abertura.abre == "dentro"
            fundo = max(abertura.largura if gira else PASSAGEM, PASSAGEM)
            fim = abertura.inicio + abertura.largura
            nome = f"porta da parede {p.letra} ({abertura.inicio} a {fim} mm)"
            zonas.append((nome, caixa(p, abertura.inicio - BATENTE, fim + BATENTE, 0, fundo)))
    return zonas


def no_giro_da_porta(planta: ResumoPlanta, bons: list[Posto]) -> list[str]:
    """Móvel (de qualquer parede, cama e mesa inclusive) dentro do giro ou da passagem da porta."""
    avisos = []
    for nome, zona in zonas_das_portas(planta):
        for o in bons:
            if o.faixa[0] < ALTURA_DA_PORTA and cruza_planta(o.ocupa, zona):
                avisos.append(
                    f"{o.movel.nome} (parede {o.movel.parede}) fica no giro da {nome}: a folha "
                    "precisa abrir inteira, a passagem fica livre e nada encosta no batente "
                    f"({BATENTE} mm de folga dos lados). Afaste o móvel, diminua a largura ou "
                    "mude de parede."
                )
    return avisos


def na_frente_de_quem_entra(planta: ResumoPlanta, bons: list[Posto]) -> list[str]:
    """Móvel alto no caminho de quem entra (até 1.500 mm da porta): ninguém entra dando de cara."""
    problemas = []
    for p in planta.paredes:
        for a in p.aberturas:
            if a.tipo == "janela":
                continue
            frente = caixa(p, a.inicio, a.inicio + a.largura, 0, ENTRADA)
            problemas += _alto_ao_lado_da_porta(p.letra, a.inicio, a.inicio + a.largura, bons)
            for o in bons:
                alto = o.faixa[1] > MOVEL_ALTO and o.faixa[0] < ALTURA_DA_PORTA
                if alto and o.movel.parede != p.letra and cruza_planta(o.ocupa, frente):
                    problemas.append(
                        f"{o.movel.nome} (parede {o.movel.parede}) fica na frente de quem entra "
                        f"pela porta da parede {p.letra}: até {ENTRADA} mm da porta, nada alto no "
                        "caminho. Mude de parede ou de lugar."
                    )
    return problemas


def _alto_ao_lado_da_porta(letra: str, ini: int, fim: int, bons: list[Posto]) -> list[str]:
    """Na parede da porta, móvel alto fica a 600 mm ou mais da abertura (não fica colado nela)."""
    problemas = []
    for o in bons:
        if o.movel.parede != letra or o.faixa[1] <= MOVEL_ALTO or o.faixa[0] >= ALTURA_DA_PORTA:
            continue
        m0, m1 = o.movel.inicio_mm, o.movel.inicio_mm + o.movel.largura_mm
        vao = max(ini - m1, m0 - fim)
        if 0 <= vao < AO_LADO_DA_PORTA:
            problemas.append(
                f"{o.movel.nome} (parede {letra}) fica colado na porta ({vao} mm): móvel alto na "
                f"parede da porta fica a {AO_LADO_DA_PORTA} mm ou mais da abertura."
            )
    return problemas


def aereos_sem_bancada(bons: list[Posto]) -> list[str]:
    """Aéreo solto na parede: precisa de balcão ou bancada embaixo (salvo sobre aparelho)."""
    avisos = []
    for a in bons:
        texto = _sem_acento(f"{a.movel.nome} {a.movel.intencao}")
        if not AEREO.search(_sem_acento(a.movel.nome)) or a.faixa[0] < CHAO_DO_AEREO:
            continue
        if SOBRE_APARELHO.search(texto):
            continue
        ini, fim = a.movel.inicio_mm, a.movel.inicio_mm + a.movel.largura_mm
        coberto = sum(
            max(0, min(fim, b.movel.inicio_mm + b.movel.largura_mm) - max(ini, b.movel.inicio_mm))
            for b in bons
            if b is not a and b.movel.parede == a.movel.parede and b.faixa[1] <= TOPO_DA_BANCADA
        )
        if coberto < COBRE_A_BANCADA * (fim - ini):
            avisos.append(
                f"{a.movel.nome} (parede {a.movel.parede}) é aéreo sem balcão ou bancada "
                "embaixo: aéreo só vai sobre bancada (ou sobre a máquina, a geladeira ou a coifa)."
            )
    return avisos


def _frentes_bloqueadas(bons: list[Posto]) -> list[str]:
    """Móvel parado na frente de armário, balcão ou gaveteiro de outro."""
    avisos = []
    for a in bons:
        if eh_cama(a.movel) or a.movel.profundidade_mm < FUNDO_MINIMO_DA_FRENTE:
            continue
        frente = _frente(a.parede, a.movel)
        for o in bons:
            if o is a or not cruza_planta(o.ocupa, frente) or not cruza(o.faixa, a.faixa):
                continue
            if so_no_canto(a, o, frente):
                continue
            avisos.append(
                f"{o.movel.nome} (parede {o.movel.parede}) bloqueia a frente de {a.movel.nome} "
                f"(parede {a.movel.parede}): deixe {FRENTE_LIVRE} mm livres na frente de "
                "armários, balcões e gaveteiros."
            )
    return avisos


def _mesmo_nivel(a: Posto, o: Posto) -> bool:
    """Dois balcões ou dois aéreos: torre e armário alto nunca entram na ponta do canto."""
    baixos = a.faixa[1] <= TOPO_DA_BANCADA and o.faixa[1] <= TOPO_DA_BANCADA
    return baixos or (a.faixa[0] >= CHAO_DO_AEREO and o.faixa[0] >= CHAO_DO_AEREO)


def so_no_canto(a: Posto, o: Posto, frente: Ret) -> bool:
    """Canto em L da cozinha: o balcão da outra parede pode ocupar a ponta morta deste."""
    if o.movel.parede == a.movel.parede or o.movel.profundidade_mm > FUNDO_DA_LINHA:
        return False
    if not (_linha(a.movel) and _linha(o.movel)) or not _mesmo_nivel(a, o):
        return False
    x0, x1 = max(o.ocupa[0], frente[0]), min(o.ocupa[1], frente[1])
    z0, z1 = max(o.ocupa[2], frente[2]), min(o.ocupa[3], frente[3])
    ss = [local(a.parede, x, z)[0] for x, z in ((x0, z0), (x1, z1))]
    s0, s1, faixa = min(ss), max(ss), o.movel.profundidade_mm + 50
    fim = a.parede.comprimento - faixa
    entra_no_inicio = a.movel.inicio_mm <= faixa
    entra_no_fim = a.movel.inicio_mm + a.movel.largura_mm >= fim
    return (entra_no_inicio and s1 <= faixa) or (entra_no_fim and s0 >= fim)


def tv_de_frente_para_cama(planta: ResumoPlanta, bons: list[Posto]) -> list[str]:
    """A TV fica na parede de frente para os pés da cama e no eixo dela (até 300 mm)."""
    cama = next((o for o in bons if eh_cama(o.movel)), None)
    tv = next((o for o in bons if eh_tv(o.movel)), None)
    if cama is None or tv is None:
        return []
    a, b = cama.parede.para_dentro, tv.parede.para_dentro
    if a[0] * b[0] + a[1] * b[1] < -0.9:
        return _fora_do_eixo(cama, tv)
    opostas = [
        p.letra
        for p in planta.paredes
        if not p.diagonal and a[0] * p.para_dentro[0] + a[1] * p.para_dentro[1] < -0.9
    ]
    onde = f"na parede {' ou '.join(opostas)}, " if opostas else ""
    return [
        f"{tv.movel.nome} (parede {tv.movel.parede}) não fica de frente para {cama.movel.nome} "
        f"(parede {cama.movel.parede}): ponha a TV {onde}de frente para os pés da cama, ou a "
        "cama de frente para a TV."
    ]


def eh_sofa(movel: MovelArranjo) -> bool:
    """O móvel é o sofá (pelo nome)."""
    return bool(SOFA.search(_sem_acento(movel.nome)))


def sofa_de_frente_para_tv(bons: list[Posto]) -> list[str]:
    """Sofá na parede de frente para a TV, com a frente dele a 1.500-2.500 mm da TV."""
    sofa = next((o for o in bons if eh_sofa(o.movel)), None)
    tv = next((o for o in bons if eh_tv(o.movel) and not eh_sofa(o.movel)), None)
    if sofa is None or tv is None:
        return []
    n = tv.parede.para_dentro
    if n[0] * sofa.parede.para_dentro[0] + n[1] * sofa.parede.para_dentro[1] > -0.9:
        return [
            f"{sofa.movel.nome} (parede {sofa.movel.parede}) não fica de frente para "
            f"{tv.movel.nome} (parede {tv.movel.parede}): ponha o sofá na parede oposta à da TV."
        ]
    o_s, o_t = sofa.parede.origem, tv.parede.origem
    entre = abs((o_s[0] - o_t[0]) * n[0] + (o_s[1] - o_t[1]) * n[1])
    distancia = round(entre - sofa.movel.profundidade_mm - tv.movel.profundidade_mm)
    alvo = round(entre - tv.movel.profundidade_mm - (SOFA_PERTO + SOFA_LONGE) / 2)
    eixo = _fora_do_eixo(sofa, tv, sofa=True)
    if SOFA_PERTO <= distancia <= SOFA_LONGE or alvo < FUNDO_DO_SOFA:
        return eixo
    return eixo + [
        f"A frente de {sofa.movel.nome} fica a {distancia} mm da TV: precisa ficar entre "
        f"{SOFA_PERTO} e {SOFA_LONGE} mm. Use profundidade_mm = {alvo} no móvel do sofá (o sofá "
        "vai na frente dele, afastado da parede, com aparador ou prateleira baixa atrás)."
    ]


def _fora_do_eixo(base: Posto, tv: Posto, sofa: bool = False) -> list[str]:
    """Aviso quando o centro da TV fica mais de 150 mm fora do centro da cama (ou do sofá)."""

    def centro(o: Posto) -> tuple[float, float]:
        return mundo(o.parede, o.movel.inicio_mm + o.movel.largura_mm / 2, 0)

    c, t = centro(base), centro(tv)
    u = base.parede.direcao
    desvio = round(abs((t[0] - c[0]) * u[0] + (t[1] - c[1]) * u[1]))
    if desvio <= DESVIO_DA_TV:
        return []
    if sofa:
        alvo = round(local(base.parede, *t)[0] - base.movel.largura_mm / 2)
        return [
            f"{base.movel.nome} está {desvio} mm fora do eixo de {tv.movel.nome}: o sofá fica de "
            f"frente para a TV, centralizado nela (inicio_mm = {alvo} no móvel do sofá)."
        ]
    return [
        f"{tv.movel.nome} (parede {tv.movel.parede}) está {desvio} mm fora do eixo de "
        f"{base.movel.nome}: alinhe o centro da TV com o centro da cama (até "
        f"{DESVIO_DA_TV} mm de diferença)."
    ]


def desalinhados(bons: list[Posto]) -> list[str]:
    """Vizinhos colados na mesma parede com alturas quase iguais (degrau pequeno parece erro)."""
    avisos = []
    for a in bons:
        for b in bons:
            if b.movel.parede != a.movel.parede or b.movel.inicio_mm <= a.movel.inicio_mm:
                continue
            fim = a.movel.inicio_mm + a.movel.largura_mm
            if abs(b.movel.inicio_mm - fim) > JUNTO or a.faixa[0] != b.faixa[0]:
                continue
            degrau = abs(a.faixa[1] - b.faixa[1])
            if 0 < degrau <= DEGRAU_PEQUENO:
                avisos.append(
                    f"{a.movel.nome} e {b.movel.nome} (parede {a.movel.parede}) têm topos com "
                    f"{degrau} mm de diferença: alinhe os dois ou marque o degrau."
                )
    return avisos


def aberturas_que_batem(
    planta: ResumoPlanta, arranjo: ArranjoIa, indice: int, composicao: ComposicaoIa
) -> list[str]:
    """Porta ou gaveta do móvel que, ao abrir, bate num vizinho (de outra parede, no canto)."""
    if not tem_geometria(planta):
        return []
    bons, _ = postos(planta, arranjo)
    meu = next((o for o in bons if o.movel is arranjo.moveis[indice]), None)
    if meu is None:
        return []
    outros = [o for o in bons if o is not meu]
    problemas = []
    for n, el in enumerate(composicao.elementos, start=1):
        alcance = _alcance(el)
        if not alcance:
            continue
        s0 = meu.movel.inicio_mm + el.x
        fundo = meu.movel.profundidade_mm
        giro = caixa(meu.parede, s0, s0 + el.L, fundo, fundo + alcance)
        y0 = meu.faixa[0] + el.y
        for o in outros:
            if cruza_planta(o.ocupa, giro) and cruza((y0, y0 + el.A), o.faixa):
                problemas.append(
                    f"Elemento {n} ({el.tipo}): ao abrir bate em {o.movel.nome} (parede "
                    f"{o.movel.parede}). Afaste do canto com um tampão, troque por nicho aberto "
                    "ou mude o lado de abrir."
                )
                break
    return problemas


def _alcance(el) -> int:
    """Quanto a frente do elemento avança para fora do móvel ao abrir (0 se não abre)."""
    if isinstance(el, PortaIa):
        return 0 if el.lado == "cima" else el.L
    if isinstance(el, CaixaIa):
        if not el.portas or el.abertura == "correr" or el.abre_para_cima:
            return 0
        return el.L // el.portas
    if isinstance(el, GaveteiroIa | GavetasIa):
        return el.P
    return 0
