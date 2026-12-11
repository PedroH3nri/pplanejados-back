"""Conferência do programa do cômodo: o essencial, as zonas da cozinha, a TV e a mesa de trabalho.

Regras que vieram do julgamento às cegas do Pedro: quarto sem guarda-roupa, pia colada no fogão,
forno ao lado da adega, TV fora do eixo da cama, mesa com a janela atrás do monitor.
"""

import re
from unicodedata import normalize

from app.modules.montador.dtos.geracao_ia import (
    AparelhoIa,
    ArranjoIa,
    ComposicaoIa,
    MovelArranjo,
    PainelIa,
    ResumoPlanta,
)
from app.modules.montador.services.geometria import COOKTOPS, CUBAS
from app.modules.montador.services.vizinhanca_ia import (
    DESVIO_DA_TV,
    eh_cama,
    eh_tv,
    local,
    mundo,
    tem_geometria,
)

ENTRE_CUBA_E_COOKTOP = 600
MARGEM_DO_TAMPO = 100
LONGE_DO_CALOR = 150
CAMA_NO_CENTRO = 150

GUARDA_ROUPA = ("guarda-roupa", r"guarda.?roupa|roupeiro|armario")
ESSENCIAIS = {
    "quarto_casal": [("cama", r"\bcama"), GUARDA_ROUPA],
    "quarto_solteiro": [("cama", r"\bcama"), GUARDA_ROUPA],
    "quarto_infantil": [("cama", r"\bcama"), GUARDA_ROUPA],
    "sala": [("sofá", r"sofa")],
    "lavanderia": [("máquina de lavar", r"maquina|lavadora")],
    "banheiro": [
        ("gabinete com cuba", r"gabinete|\bpia|bancada|cuba"),
        ("espelho", r"espelh"),
        ("vaso sanitário", r"vaso|sanitario"),
        ("box do chuveiro", r"\bbox\b|chuveiro"),
    ],
    "closet": [("espelho de corpo inteiro", r"espelh")],
    "area_gourmet": [("churrasqueira", r"churrasq")],
    "cozinha": [("geladeira", r"geladeira|refrigerador")],
}
MESA_MINIMA = 1000
GUARDA_ROUPA_DE_CASAL = 2000
ESPELHO_NO_EIXO = 150
TRECHO_SEM_AEREO = 300
TIPOS_COM_AEREO = {"cozinha", "area_gourmet"}
BANCADA = re.compile(r"balcao|bancada|\bpia|cooktop")
AEREO = re.compile(r"aereo|coifa|prateleira|suspens|nicho|espelheira")
TOPO_DA_BANCADA = 1100
EIXO_DO_VASO = 400
VASO = re.compile(r"\bvaso|sanitario")
QUENTE = re.compile(r"forno|fogao|cooktop|torre quente|churrasq")
FRIO = re.compile(r"geladeira|refrigerador|adega|vinho")
MESA = re.compile(r"escrivaninha|\bmesa\b|home office|estacao de trabalho")
TIPOS_COM_MESA = {"home_office", "quarto_casal", "quarto_solteiro", "quarto_infantil"}
APARELHO_QUENTE = {"forno", "fogao", "micro"}
APARELHO_FRIO = {"geladeira", "vinhos"}


def _sem_acento(texto: str) -> str:
    """Texto em minúsculas e sem acento."""
    return normalize("NFD", texto).encode("ascii", "ignore").decode().lower()


def _texto(movel: MovelArranjo) -> str:
    """Nome e intenção do móvel, para reconhecer o que ele é."""
    return _sem_acento(f"{movel.nome} {movel.intencao}")


def essenciais_faltando(tipo: str, arranjo: ArranjoIa) -> list[str]:
    """O que o cômodo não pode deixar de ter (quarto sem guarda-roupa não é quarto planejado)."""
    textos = [_texto(m) for m in arranjo.moveis]
    return [
        f"Falta {nome}: é o essencial deste cômodo. Inclua e desenhe bem, com cara de planejado."
        for nome, padrao in ESSENCIAIS.get(tipo, [])
        if not any(re.search(padrao, t) for t in textos)
    ]


def calor_perto_do_frio(arranjo: ArranjoIa) -> list[str]:
    """Torre quente, forno ou fogão encostado em geladeira ou adega na mesma parede."""
    problemas = []
    for q in arranjo.moveis:
        if not QUENTE.search(_texto(q)) or FRIO.search(_sem_acento(q.nome)):
            continue
        for f in arranjo.moveis:
            if f is q or f.parede != q.parede or not FRIO.search(_sem_acento(f.nome)):
                continue
            if _vao(q, f) < LONGE_DO_CALOR:
                problemas.append(
                    f"{q.nome} (quente) fica colado em {f.nome} (frio): separe com um despenseiro, "
                    f"gaveteiro ou pelo menos {LONGE_DO_CALOR} mm de bancada."
                )
    return problemas


def _vao(a: MovelArranjo, b: MovelArranjo) -> int:
    """Distância entre dois móveis da mesma parede (negativa quando se cruzam)."""
    fim_a, fim_b = a.inicio_mm + a.largura_mm, b.inicio_mm + b.largura_mm
    return max(b.inicio_mm - fim_a, a.inicio_mm - fim_b)


def _janelas(planta: ResumoPlanta) -> dict[str, list[tuple[int, int]]]:
    """Trechos de janela por parede."""
    return {
        p.letra: [(a.inicio, a.inicio + a.largura) for a in p.aberturas if a.tipo == "janela"]
        for p in planta.paredes
    }


def mesa_contra_a_janela(tipo: str, planta: ResumoPlanta, arranjo: ArranjoIa) -> list[str]:
    """Mesa de trabalho de frente ou de costas para a janela: a janela fica de lado."""
    if tipo not in TIPOS_COM_MESA or not tem_geometria(planta):
        return []
    paredes, janelas = {p.letra: p for p in planta.paredes}, _janelas(planta)
    problemas = []
    for m in arranjo.moveis:
        p = paredes.get(m.parede)
        if p is None or not MESA.search(_sem_acento(m.nome)):
            continue
        fim = m.inicio_mm + m.largura_mm
        de_frente = any(a < fim and m.inicio_mm < b for a, b in janelas.get(m.parede, []))
        opostas = [
            o.letra
            for o in planta.paredes
            if janelas.get(o.letra)
            and p.para_dentro[0] * o.para_dentro[0] + p.para_dentro[1] * o.para_dentro[1] < -0.9
        ]
        if de_frente or opostas:
            onde = "de frente para a janela" if de_frente else "de costas para a janela"
            problemas.append(
                f"{m.nome} fica {onde}: a luz bate no monitor ou ofusca. Ponha a mesa numa "
                "parede com a janela de lado."
            )
    return problemas


def posicionar_cuba_e_cooktop(el: PainelIa, campos: dict) -> dict:
    """Cuba numa ponta e cooktop na outra (zona molhada e quente); cuba sozinha fica no meio."""
    cuba, cooktop = CUBAS.get(el.cuba), COOKTOPS.get(el.cooktop)
    if cuba and cooktop:
        return campos | {
            "cubaX": round(MARGEM_DO_TAMPO + cuba[1] / 2),
            "cooktopX": round(el.L - MARGEM_DO_TAMPO - cooktop[1] / 2),
        }
    if cuba:
        return campos | {"cubaX": round(el.L / 2)}
    return campos


def conferir_zonas(composicao: ComposicaoIa) -> list[str]:
    """Tampo com cuba e cooktop curto demais e aparelho quente encostado no frio."""
    problemas = []
    for n, el in enumerate(composicao.elementos, start=1):
        if not isinstance(el, PainelIa) or el.cuba not in CUBAS or el.cooktop not in COOKTOPS:
            continue
        cuba, cooktop = CUBAS[el.cuba], COOKTOPS[el.cooktop]
        minimo = 2 * MARGEM_DO_TAMPO + cuba[1] + cooktop[1] + ENTRE_CUBA_E_COOKTOP
        if minimo > el.L:
            problemas.append(
                f"Elemento {n} (painel): cuba e cooktop no mesmo tampo de {el.L} mm ficam colados; "
                f"com os dois, o tampo precisa de {minimo} mm ({ENTRE_CUBA_E_COOKTOP} livres "
                "entre eles). Separe em balcões diferentes ou alongue o tampo."
            )
    aparelhos = [
        (n, el) for n, el in enumerate(composicao.elementos, start=1) if isinstance(el, AparelhoIa)
    ]
    for n, q in aparelhos:
        for m, f in aparelhos:
            if q.ap in APARELHO_QUENTE and f.ap in APARELHO_FRIO and _encostados(q, f):
                problemas.append(
                    f"Elemento {n} ({q.ap}) fica encostado no elemento {m} ({f.ap}): calor estraga "
                    f"o frio; separe com {LONGE_DO_CALOR} mm, um despenseiro ou um gaveteiro."
                )
    return problemas


def _encostados(a: AparelhoIa, b: AparelhoIa) -> bool:
    """Lado a lado ou um em cima do outro a menos de 150 mm."""
    vao_x = max(b.x - (a.x + a.L), a.x - (b.x + b.L))
    vao_y = max(b.y - (a.y + a.A), a.y - (b.y + b.A))
    return (vao_x < LONGE_DO_CALOR and vao_y < 0) or (vao_y < LONGE_DO_CALOR and vao_x < 0)


def cama_no_centro(movel: MovelArranjo, composicao: ComposicaoIa) -> list[str]:
    """A cama fica no meio do seu móvel (criados iguais dos dois lados), para alinhar com a TV."""
    if not eh_cama(movel):
        return []
    camas = [el for el in composicao.elementos if isinstance(el, AparelhoIa) and el.ap == "cama"]
    if not camas:
        return []
    desvio = round(abs(camas[0].x + camas[0].L / 2 - movel.largura_mm / 2))
    if desvio <= CAMA_NO_CENTRO:
        return []
    return [
        f"A cama está {desvio} mm fora do meio do móvel: centralize (criados iguais dos dois "
        "lados), para a TV ficar no eixo dela."
    ]


def tv_no_eixo(
    planta: ResumoPlanta, arranjo: ArranjoIa, indice: int, composicao: ComposicaoIa
) -> list[str]:
    """No móvel da TV, o centro do aparelho tv fica na linha do centro da cama (até 300 mm)."""
    movel = arranjo.moveis[indice]
    cama = next((m for m in arranjo.moveis if eh_cama(m)), None)
    tv = next(
        (el for el in composicao.elementos if isinstance(el, AparelhoIa) and el.ap == "tv"), None
    )
    paredes = {p.letra: p for p in planta.paredes}
    if not (eh_tv(movel) and cama and tv and tem_geometria(planta)):
        return []
    p_tv, p_cama = paredes.get(movel.parede), paredes.get(cama.parede)
    if p_tv is None or p_cama is None:
        return []
    centro = mundo(p_cama, cama.inicio_mm + cama.largura_mm / 2, 0)
    alvo = local(p_tv, *centro)[0] - movel.inicio_mm
    atual = tv.x + tv.L / 2
    if abs(alvo - atual) <= DESVIO_DA_TV or not 0 <= alvo <= movel.largura_mm:
        return []
    return [
        f"A TV está {round(abs(alvo - atual))} mm fora do eixo da cama: ponha o centro do aparelho "
        f"tv em x = {round(alvo)} (x da TV = {round(alvo - tv.L / 2)})."
    ]


def medidas_minimas(tipo: str, arranjo: ArranjoIa) -> list[str]:
    """Mesa de trabalho com 1.000 mm ou mais e guarda-roupa de casal com 2.000 mm ou mais."""
    problemas = [
        f"{m.nome} tem {m.largura_mm} mm: mesa de trabalho ou estudo precisa de {MESA_MINIMA} mm "
        "ou mais de largura. Alargue ou tire a mesa (se não foi pedida)."
        for m in arranjo.moveis
        if MESA.search(_sem_acento(m.nome)) and m.largura_mm < MESA_MINIMA
    ]
    if tipo == "quarto_casal":
        roupa = [m for m in arranjo.moveis if re.search(GUARDA_ROUPA[1], _sem_acento(m.nome))]
        total = sum(m.largura_mm for m in roupa)
        if roupa and total < GUARDA_ROUPA_DE_CASAL:
            problemas.append(
                f"O guarda-roupa do casal tem {total} mm: precisa de {GUARDA_ROUPA_DE_CASAL} mm ou "
                "mais de largura (de correr, se faltar frente livre)."
            )
    return problemas


def espelho_na_cuba(tipo: str, arranjo: ArranjoIa) -> list[str]:
    """No banheiro, o espelho fica na parede do gabinete e com o centro sobre o dele."""
    if tipo != "banheiro":
        return []
    gabinete = next((m for m in arranjo.moveis if re.search(r"gabinete|cuba", _texto(m))), None)
    espelho = next((m for m in arranjo.moveis if re.search(r"espelh", _sem_acento(m.nome))), None)
    if gabinete is None or espelho is None or espelho is gabinete:
        return []
    desvio = abs(_centro(espelho) - _centro(gabinete))
    if espelho.parede == gabinete.parede and desvio <= ESPELHO_NO_EIXO:
        return []
    return [
        f"{espelho.nome} precisa ficar na parede {gabinete.parede}, com o centro em "
        f"{round(_centro(gabinete))} mm (o centro de {gabinete.nome}); armários de vidro, se "
        "houver, contornam o espelho dos lados."
    ]


def _centro(movel: MovelArranjo) -> float:
    """Centro do móvel na parede."""
    return movel.inicio_mm + movel.largura_mm / 2


def aereo_acompanha_a_bancada(tipo: str, planta: ResumoPlanta, arranjo: ArranjoIa) -> list[str]:
    """Na parede com aéreo, ele acompanha a bancada inteira (fora janela e trechos curtos)."""
    if tipo not in TIPOS_COM_AEREO:
        return []
    paredes = {p.letra: p for p in planta.paredes}
    problemas = []
    for letra, p in paredes.items():
        da_parede = [m for m in arranjo.moveis if m.parede == letra]
        bancadas = [_faixa(m) for m in da_parede if _baixo(m) and BANCADA.search(_texto(m))]
        aereos = [_faixa(m) for m in da_parede if not _baixo(m) and AEREO.search(_texto(m))]
        if not bancadas or not aereos:
            continue
        altos = [tuple(f) for f in p.livre_alto] or [(0, p.comprimento)]
        sobra = _menos(_cruzar(bancadas, altos), aereos)
        trechos = [(a, b) for a, b in sobra if b - a >= TRECHO_SEM_AEREO]
        if trechos:
            lista = ", ".join(f"{a} a {b} mm" for a, b in trechos)
            problemas.append(
                f"Na parede {letra} o aéreo para antes do fim da bancada ({lista} sem nada em "
                "cima): estenda o aéreo (ou ponha prateleira) até acompanhar a bancada inteira."
            )
    return problemas


def _baixo(movel: MovelArranjo) -> bool:
    """Móvel que fica abaixo da altura da bancada."""
    return movel.altura_do_chao_mm + movel.altura_mm <= TOPO_DA_BANCADA


def _faixa(movel: MovelArranjo) -> tuple[int, int]:
    """Trecho da parede que o móvel ocupa."""
    return movel.inicio_mm, movel.inicio_mm + movel.largura_mm


def _cruzar(a: list[tuple[int, int]], b: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Trechos que estão nas duas listas."""
    return [(max(x0, y0), min(x1, y1)) for x0, x1 in a for y0, y1 in b if max(x0, y0) < min(x1, y1)]


def _menos(a: list[tuple[int, int]], b: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Trechos de a que não estão em b."""
    for y0, y1 in b:
        a = [t for x0, x1 in a for t in ((x0, min(x1, y0)), (max(x0, y1), x1)) if t[0] < t[1]]
    return a


def vaso_com_espaco(tipo: str, planta: ResumoPlanta, arranjo: ArranjoIa) -> list[str]:
    """Centro do vaso a 400 mm ou mais do box, dos móveis vizinhos e do fim da parede."""
    if tipo != "banheiro":
        return []
    paredes = {p.letra: p for p in planta.paredes}
    problemas = []
    for v in arranjo.moveis:
        p = paredes.get(v.parede)
        if p is None or not VASO.search(_sem_acento(v.nome)):
            continue
        c = _centro(v)
        bordas = [0, p.comprimento] + [
            b
            for m in arranjo.moveis
            if m is not v and m.parede == v.parede
            for b in (m.inicio_mm, m.inicio_mm + m.largura_mm)
        ]
        perto = min(abs(c - b) for b in bordas)
        if perto < EIXO_DO_VASO:
            problemas.append(
                f"O centro de {v.nome} fica a {round(perto)} mm do vizinho ou da parede: precisa "
                f"de {EIXO_DO_VASO} mm ou mais de cada lado (afaste do box e dos móveis)."
            )
    return problemas
