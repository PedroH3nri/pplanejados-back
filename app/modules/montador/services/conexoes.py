"""Conferência do ambiente: apoio, união lateral, vãos, corredor da ilha, colisão e paredes.

Segue as regras do protótipo aprovado. Os vãos mínimos (bancada e aéreo, sobre o cooktop)
são do projeto, não fixos.
"""

import math
import re
from dataclasses import dataclass

from app.modules.montador.dtos.conexoes import Conexao, Conferencia, Correcao
from app.modules.montador.dtos.projeto import Ambiente, Aparelho, Elemento, Movel, Painel, Projeto
from app.modules.montador.services.aparelhos import arred
from app.modules.montador.services.geometria import Peca, pecas_no_ambiente, recortes_tampo
from app.modules.montador.services.planta import (
    Parede,
    altura_canto,
    dentro,
    distancia_parede,
    paredes,
    teto,
)

AMBIENTE_PADRAO = Ambiente(L=3000, P=2200, A=2700)
FORA_DA_CAIXA = {"cooktop", "queimador", "cuba", "rodabanca"}
ALTURA_SUSPENSO = 1000
FOLGA_GELADEIRA = 30
CORREDOR_MIN, CORREDOR_BOM, CORREDOR_LONGE = 900, 1000, 1300
LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ENCOSTADO = 30
FRENTE_JANELA, PASSAGEM, ALCANCE_TETO = 100, 600, 700
# tapete e o que fica rente ao chão não fecham a passagem; só a folha da porta, rente ao piso
RENTE_AO_CHAO = 20
# livre na frente da porta, como o batente dos motores (a folha que abre para dentro conta à parte)
FRENTE_PORTA = 400
CUBA_ATE, COOKTOP_ATE = 600, 1000
NOME_PONTO = {
    "tomada": "Tomada",
    "interruptor": "Interruptor",
    "quadro": "Quadro de luz",
    "ar": "Ponto do ar",
    "luz": "Ponto de luz",
}
FRENTE_LIVRE = {"quadro": 700}
TITULOS_DE_PONTO = ("Ponto escondido", "Recorte para tomada")
NOME_ABERTURA = {"porta": "da porta", "correr": "da porta de correr", "vao": "do vão livre"}
NOME_TIPO = {
    "caixa": "Caixa em chapa",
    "metalon": "Estrutura em metalon",
    "gaveteiro": "Gaveteiro",
    "nicho": "Nicho",
    "porta": "Porta",
    "gavetas": "Gavetas",
    "aparelho": "Eletrodoméstico",
    "pes": "Pés palito",
    "barra": "Barra de metalon",
    "painel": "Chapa",
    "cabideiro": "Cabideiro",
}


def nome_tipo(el: Elemento) -> str:
    """Nome do tipo do elemento; lava-louças embutida e prateleiras deslizantes têm o nome delas."""
    if getattr(el, "embutido", None):
        return "Lava-louças embutida"
    return "Prateleiras deslizantes" if getattr(el, "bandeja", False) else NOME_TIPO[el.tipo]


@dataclass
class Caixa:
    """Caixa que envolve um elemento ou um móvel no ambiente."""

    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float

    def juntar(self, o: "Caixa") -> "Caixa":
        """Caixa que envolve as duas."""
        return Caixa(
            min(self.x0, o.x0),
            max(self.x1, o.x1),
            min(self.y0, o.y0),
            max(self.y1, o.y1),
            min(self.z0, o.z0),
            max(self.z1, o.z1),
        )


_SEM_TIPO = re.compile(
    r" \((?:" + "|".join(n.lower() for n in (*NOME_TIPO.values(), "Lava-louças embutida")) + r")\)"
)


def mm(v: float) -> str:
    """Milímetros arredondados com ponto no milhar (1.000)."""
    return f"{arred(v):,}".replace(",", ".")


def _envolver(pecas: list[Peca]) -> Caixa | None:
    """Caixa que envolve as peças, ou None se não houver peças."""
    caixas = [Caixa(p.x0, p.x1, p.y0, p.y1, p.z0, p.z1) for p in pecas]
    if not caixas:
        return None
    total = caixas[0]
    for c in caixas[1:]:
        total = total.juntar(c)
    return total


def _sobrepoe(a: Caixa, b: Caixa) -> tuple[float, float, float]:
    """Quanto as caixas se sobrepõem em x, y e z (negativo é folga)."""
    return (
        min(a.x1, b.x1) - max(a.x0, b.x0),
        min(a.y1, b.y1) - max(a.y0, b.y0),
        min(a.z1, b.z1) - max(a.z0, b.z0),
    )


def _sobre(a: Caixa, b: Caixa) -> bool:
    """Uma caixa fica em cima (ou embaixo) da outra, olhando de cima."""
    ox, _, oz = _sobrepoe(a, b)
    return ox > 2 and oz > 2


def _ap(el: Elemento, *nomes: str) -> bool:
    """O elemento é um dos aparelhos citados."""
    return isinstance(el, Aparelho) and el.ap in nomes


class _Ambiente:
    """Dados prontos para conferir: peças, caixas por elemento e por móvel, e nomes."""

    def __init__(self, projeto: Projeto) -> None:
        """Calcula as peças com as portas fechadas e as caixas de cada elemento."""
        self.amb = projeto.ambiente or AMBIENTE_PADRAO
        self.els = list(projeto.elementos)
        self.moveis = list(projeto.moveis) or [Movel(id="m1", nome=projeto.nome)]
        self.pecas = {el.id: pecas_no_ambiente(el) for el in self.els}
        self.caixa = {
            el.id: c
            for el in self.els
            if (c := _envolver([p for p in self.pecas[el.id] if p.g not in FORA_DA_CAIXA]))
        }

    def movel_de(self, el: Elemento) -> str:
        """Móvel do elemento (m1 quando não tem)."""
        return el.movel or "m1"

    def nome_movel(self, mid: str) -> str:
        """Nome do móvel pelo id."""
        return next((m.nome for m in self.moveis if m.id == mid), "Móvel")

    def nome_el(self, el: Elemento) -> str:
        """Nome do móvel, com o tipo do elemento quando o móvel tem mais de um."""
        mid = self.movel_de(el)
        varios = sum(1 for o in self.els if self.movel_de(o) == mid) > 1
        return self.nome_movel(mid) + (f" ({nome_tipo(el).lower()})" if varios else "")

    def caixa_movel(self, mid: str) -> Caixa | None:
        """Caixa que envolve todos os elementos do móvel."""
        caixas = [
            self.caixa[e.id] for e in self.els if self.movel_de(e) == mid and e.id in self.caixa
        ]
        if not caixas:
            return None
        total = caixas[0]
        for c in caixas[1:]:
            total = total.juntar(c)
        return total

    def caixas_do_movel(self, mid: str) -> list[Caixa]:
        """Caixa de cada elemento do móvel, da mais alta para a mais baixa."""
        caixas = [
            self.caixa[e.id] for e in self.els if self.movel_de(e) == mid and e.id in self.caixa
        ]
        return sorted(caixas, key=lambda c: -c.y1)

    def ids_do_movel(self, mid: str) -> list[str]:
        """Ids dos elementos do móvel."""
        return [e.id for e in self.els if self.movel_de(e) == mid]


def conferir(projeto: Projeto) -> Conferencia:
    """Confere o ambiente inteiro e resume em "Tudo encaixado" ou nos pontos para conferir."""
    amb = _Ambiente(projeto)
    conexoes: list[Conexao] = []
    conexoes += _pares(amb)
    conexoes += _vaos(amb)
    for m in amb.moveis:
        conexoes += _movel(amb, m)
    if amb.amb.planta:
        conexoes += _aparelhos_e_pontos(amb)
    conexoes = _sem_repetidas(amb, conexoes)
    n = sum(1 for c in conexoes if c.tipo != "ok")
    resumo = "Tudo encaixado" if not n else f"{n} {'ponto' if n == 1 else 'pontos'} para conferir"
    return Conferencia(resumo=resumo, pontos_para_conferir=n, conexoes=conexoes)


def _pares(amb: _Ambiente) -> list[Conexao]:
    """Colisão, apoio e união lateral entre elementos de móveis diferentes."""
    out: list[Conexao] = []
    for i, a in enumerate(amb.els):
        for b in amb.els[i + 1 :]:
            if amb.movel_de(a) == amb.movel_de(b) or a.id not in amb.caixa or b.id not in amb.caixa:
                continue
            out += _par(amb, a, b)
    return out


def _sofa_em_l(el: Elemento) -> bool:
    """Sofá com chaise: a caixa dele tem um canto vazio."""
    return isinstance(el, Aparelho) and el.ap == "sofa" and el.chaise != "nenhuma"


def _pecas_batem(amb: _Ambiente, a: Elemento, b: Elemento) -> bool:
    """Alguma peça de um elemento ocupa o espaço de uma peça do outro."""
    for p in amb.pecas[a.id]:
        cp = Caixa(p.x0, p.x1, p.y0, p.y1, p.z0, p.z1)
        for q in amb.pecas[b.id]:
            if min(_sobrepoe(cp, Caixa(q.x0, q.x1, q.y0, q.y1, q.z0, q.z1))) > 2:
                return True
    return False


def _par(amb: _Ambiente, a: Elemento, b: Elemento) -> list[Conexao]:
    """Confere um par de elementos de móveis diferentes."""
    ca, cb = amb.caixa[a.id], amb.caixa[b.id]
    ox, oy, oz = _sobrepoe(ca, cb)
    if min(ox, oy, oz) > 2:
        if (_sofa_em_l(a) or _sofa_em_l(b)) and not _pecas_batem(amb, a, b):
            return []
        detalhe = (
            f"{amb.nome_el(a)} e {amb.nome_el(b)} ocupam o mesmo espaço "
            f"({mm(min(ox, oy, oz))} mm). Afaste um dos dois."
        )
        return [Conexao(tipo="erro", ids=[a.id, b.id], titulo="Colisão", detalhe=detalhe)]
    out = []
    for p, cp, q, cq in ((a, ca, b, cb), (b, cb, a, ca)):
        if abs(cp.y1 - cq.y0) <= 2 and ox > 2 and oz > 2:
            sobra = arred(cq.z1 - cp.z1)
            fim = f"; sobra {sobra} mm na frente (pingadeira)." if sobra > 0 else "."
            detalhe = (
                f"{amb.nome_el(q)} apoiada sobre {amb.nome_el(p)}. "
                f"Fixar com cantoneira por baixo e silicone{fim}"
            )
            out.append(Conexao(tipo="ok", ids=[p.id, q.id], titulo="Apoio", detalhe=detalhe))
        if abs(cp.x1 - cq.x0) <= 2 and oy > 2 and oz > 2:
            n = max(2, -(-oy // 400))
            detalhe = (
                f"{amb.nome_el(p)} encosta em {amb.nome_el(q)}: "
                f"{int(n)} parafusos de união, frentes alinhadas."
            )
            out.append(
                Conexao(tipo="ok", ids=[p.id, q.id], titulo="União lateral", detalhe=detalhe)
            )
    return out


def _vaos(amb: _Ambiente) -> list[Conexao]:
    """Vão entre a bancada (ou o que estiver logo abaixo) e cada elemento suspenso."""
    out = []
    for up in amb.els:
        u = amb.caixa.get(up.id)
        if not u or u.y0 < ALTURA_SUSPENSO:
            continue
        baixo = _logo_abaixo(amb, up, u)
        if baixo:
            out += _vao(amb, up, u, baixo)
    return out


def _chapa_em_pe(el: Elemento) -> bool:
    """Chapa em pé (painel de parede, mural, pé lateral): não é bancada para medir vão."""
    return isinstance(el, Painel) and el.orient != "horizontal"


def _logo_abaixo(amb: _Ambiente, up: Elemento, u: Caixa) -> Elemento | None:
    """Elemento de outro móvel mais alto que fica embaixo do suspenso."""
    abaixo = [
        o
        for o in amb.els
        if amb.movel_de(o) != amb.movel_de(up)
        and not _chapa_em_pe(o)
        and o.id in amb.caixa
        and amb.caixa[o.id].y1 <= u.y0 + 1
        and _sobre(amb.caixa[o.id], u)
    ]
    return max(abaixo, key=lambda o: amb.caixa[o.id].y1, default=None)


def _vao(amb: _Ambiente, up: Elemento, u: Caixa, baixo: Elemento) -> list[Conexao]:
    """Confere o vão de um suspenso sobre o elemento de baixo."""
    vao, mid, ids = arred(u.y0 - amb.caixa[baixo.id].y1), amb.movel_de(up), [baixo.id, up.id]
    if _ap(baixo, "geladeira"):
        return [_sobre_geladeira(amb, up, vao, mid, ids)]
    if isinstance(baixo, Aparelho) and baixo.ap != "fogao":
        return []
    if vao <= 2:
        return []
    if _ap(up, "pendente", "barra", "parede", "tv"):
        return []
    mesmo_movel_embaixo = any(
        o is not up
        and amb.movel_de(o) == mid
        and o.id in amb.caixa
        and abs(amb.caixa[o.id].y1 - u.y0) <= 2
        and _sobre(amb.caixa[o.id], u)
        for o in amb.els
    )
    if mesmo_movel_embaixo:
        return []
    coifa_em_cima = any(
        _ap(o, "coifa")
        and amb.movel_de(o) == mid
        and o.id in amb.caixa
        and _sobre(amb.caixa[o.id], u)
        for o in amb.els
    )
    if _ap(baixo, "fogao") and not isinstance(up, Aparelho) and coifa_em_cima:
        return []
    sobre_cooktop = _ap(baixo, "fogao") or _cooktop_embaixo(baixo, u)
    minimo = amb.amb.vao_cook if sobre_cooktop else amb.amb.vao_min
    titulo, entre = f"Vão de {mm(vao)} mm", f"Entre {amb.nome_el(baixo)} e {amb.nome_el(up)}"
    if vao < minimo:
        regra = (
            f"Está em cima do cooktop: o mínimo deste projeto é {mm(minimo)} mm "
            "(confira o manual do cooktop e da coifa)."
            if sobre_cooktop
            else f"O mínimo deste projeto é {mm(minimo)} mm."
        )
        falta = arred(minimo - vao)
        correcao = Correcao(texto=f"Subir o aéreo {falta} mm", movel=mid, dy=falta)
        return [
            Conexao(
                tipo="aviso", ids=ids, titulo=titulo, detalhe=f"{entre}. {regra}", correcao=correcao
            )
        ]
    if sobre_cooktop:
        fim = (
            f". Sobre o fogão: o mínimo deste projeto é {mm(minimo)} mm "
            "(confira o manual da coifa)."
        )
    elif vao > 800:
        fim = ". Acima de 800 mm o aéreo fica alto para alcançar."
    else:
        fim = f". Dentro do mínimo do projeto ({mm(minimo)} mm)."
    return [Conexao(tipo="ok", ids=ids, titulo=titulo, detalhe=entre + fim)]


def _sobre_geladeira(amb: _Ambiente, up: Elemento, vao: int, mid: str, ids: list[str]) -> Conexao:
    """Aéreo sobre a geladeira precisa de folga para a ventilação."""
    if vao < FOLGA_GELADEIRA:
        falta = FOLGA_GELADEIRA - vao
        return Conexao(
            tipo="aviso",
            ids=ids,
            titulo=f"Folga de {mm(vao)} mm",
            detalhe=(
                f"{amb.nome_el(up)} sobre a geladeira: deixe pelo menos 30 mm "
                "para a ventilação (confira o manual)."
            ),
            correcao=Correcao(texto=f"Subir o aéreo {falta} mm", movel=mid, dy=falta),
        )
    return Conexao(
        tipo="ok",
        ids=ids,
        titulo="Sobre a geladeira",
        detalhe=f"{amb.nome_el(up)} com {mm(vao)} mm de folga para a ventilação.",
    )


def _cooktop_embaixo(baixo: Elemento, u: Caixa) -> bool:
    """O tampo de baixo tem recorte de cooktop debaixo do suspenso."""
    if not isinstance(baixo, Painel):
        return False
    return any(
        r.tipo == "cooktop" and r.cx + baixo.x + r.w / 2 > u.x0 and r.cx + baixo.x - r.w / 2 < u.x1
        for r in recortes_tampo(baixo)
    )


def _movel(amb: _Ambiente, m: Movel) -> list[Conexao]:
    """Como o móvel fica preso (parede, piso, teto, ilha) e se cabe nas paredes medidas."""
    c = amb.caixa_movel(m.id)
    if not c:
        return []
    ids, nome = amb.ids_do_movel(m.id), amb.nome_movel(m.id)
    if m.solto == "ilha":
        out = [_ilha(amb, m, c, ids, nome)]
    elif m.solto == "teto":
        coifa = any(_ap(e, "coifailha") for e in amb.els if amb.movel_de(e) == m.id)
        texto = "coifa fixada na laje com chumbador e duto até a saída de ar; " if coifa else ""
        detalhe = f"{nome}: {texto}pendentes no ponto de luz do teto."
        out = [Conexao(tipo="ok", ids=ids, titulo="Preso no teto", detalhe=detalhe)]
    elif m.solto:
        detalhe = f"{nome}: peças soltas, fora da marcenaria."
        out = [Conexao(tipo="ok", ids=ids, titulo="Solto", detalhe=detalhe)]
    elif amb.amb.planta:
        out = [_na_parede_da_planta(amb, m, c, ids, nome)]
    else:
        out = [_na_parede(amb, m, c, ids, nome)]
    so_revestimento = all(_ap(e, "parede") for e in amb.els if amb.movel_de(e) == m.id)
    tol = 20 if so_revestimento else 1
    if amb.amb.planta:
        if m.solto != "teto":
            out += _contra_a_planta(amb, m, ids, nome)
        return out + _fora_da_planta(amb, c, ids, nome, tol)
    a = amb.amb
    if c.x1 > a.largura + tol or c.y1 > a.pe_direito + 1 or c.z1 > a.profundidade + tol:
        detalhe = f"{nome} passa das paredes medidas. Confira as medidas do ambiente."
        out.append(Conexao(tipo="erro", ids=ids, titulo="Fora do ambiente", detalhe=detalhe))
    return out


def _ilha(amb: _Ambiente, m: Movel, c: Caixa, ids: list[str], nome: str) -> Conexao:
    """Corredor entre a ilha e o balcão da parede: de 900 a 1.200 mm."""
    cor = _corredor(amb, c)
    if cor is None:
        detalhe = f"{nome} solta no ambiente, sem balcão em frente."
        return Conexao(tipo="ok", ids=ids, titulo="Ilha", detalhe=detalhe)
    titulo, entre = f"Corredor de {mm(cor)} mm", f"Entre {nome.lower()} e o balcão da parede"
    if cor < CORREDOR_MIN:
        detalhe = (
            f"{entre}. Para duas pessoas e porta de lava-louças aberta, deixe de 900 a 1.200 mm."
        )
        correcao = Correcao(texto="Afastar para 1.000 mm", movel=m.id, dz=CORREDOR_BOM - cor)
        return Conexao(tipo="aviso", ids=ids, titulo=titulo, detalhe=detalhe, correcao=correcao)
    if cor > CORREDOR_LONGE:
        fim = ". Acima de 1.300 mm a cozinha fica com passos demais entre pia e cooktop."
    else:
        tem_cooktop = any(
            isinstance(e, Painel) and any(r.tipo == "cooktop" for r in recortes_tampo(e))
            for e in amb.els
            if amb.movel_de(e) == m.id
        )
        energia = (
            "; elétrica do cooktop pelo piso."
            if tem_cooktop
            else "; tomada no piso ou na lateral da ilha para os eletroportáteis."
        )
        fim = (
            f": dentro do recomendado (900 a 1.200 mm). Ilha presa no piso com cantoneiras{energia}"
        )
    return Conexao(tipo="ok", ids=ids, titulo=titulo, detalhe=entre + fim)


def _corredor(amb: _Ambiente, c: Caixa) -> int | None:
    """Menor distância entre a ilha e os balcões presos na parede à frente ou atrás dela."""
    soltos = {m.id for m in amb.moveis if m.solto}
    distancias = []
    for e in amb.els:
        b = amb.caixa.get(e.id)
        if amb.movel_de(e) in soltos or not b or b.y0 >= ALTURA_SUSPENSO:
            continue
        if not (b.z1 <= c.z0 + 1 or b.z0 >= c.z1 - 1):
            continue
        if min(b.x1, c.x1) - max(b.x0, c.x0) <= 2:
            continue
        distancias.append(c.z0 - b.z1 if b.z1 <= c.z0 + 1 else b.z0 - c.z1)
    return arred(min(distancias)) if distancias else None


def _na_parede(
    amb: _Ambiente, m: Movel, c: Caixa, ids: list[str], nome: str, encostado: bool = False
) -> Conexao:
    """Móvel preso na parede do fundo ou da frente; avisa se ficou afastado."""
    fundo, frente = c.z0, amb.amb.profundidade - c.z1
    if not encostado and min(fundo, frente) > 2:
        na_frente = frente < fundo
        dz = frente if na_frente else fundo
        parede = "da frente" if na_frente else "do fundo"
        return Conexao(
            tipo="aviso",
            ids=ids,
            titulo="Afastado da parede",
            detalhe=f"{nome} está a {mm(dz)} mm da parede {parede}.",
            correcao=Correcao(texto="Encostar na parede", movel=m.id, dz=dz if na_frente else -dz),
        )
    if c.y0 >= ALTURA_SUSPENSO:
        return Conexao(
            tipo="ok",
            ids=ids,
            titulo="Pendurado na parede",
            detalhe=(
                f"{nome}: trilho de aço e 2 suportes reguláveis por módulo, bucha 8 na alvenaria."
            ),
        )
    fixacao = (
        ": rodabanca de 100 mm e silicone na junta com a parede."
        if c.y0 > 2
        else ": sapatas reguláveis e 2 cantoneiras na parede."
    )
    return Conexao(tipo="ok", ids=ids, titulo="Encostado na parede", detalhe=nome + fixacao)


def _sem_repetidas(amb: _Ambiente, conexoes: list[Conexao]) -> list[Conexao]:
    """Junta conexões com o mesmo título entre os mesmos móveis (sem o tipo do elemento)."""
    por_id = {e.id: e for e in amb.els}

    def chave(c: Conexao) -> tuple[str, tuple[str, ...], str]:
        """Título e móveis envolvidos (e o ponto, que cada um conta à parte)."""
        moveis = tuple(sorted(amb.movel_de(por_id[i]) for i in c.ids if i in por_id))
        return c.titulo, moveis, c.detalhe if c.titulo in TITULOS_DE_PONTO else ""

    out: list[Conexao] = []
    vistos: dict[tuple[str, tuple[str, ...], str], int] = {}
    for c in conexoes:
        k = chave(c)
        if k not in vistos:
            vistos[k] = len(out)
            out.append(c)
            continue
        j = vistos[k]
        ids = list(dict.fromkeys(out[j].ids + c.ids))
        detalhe = _SEM_TIPO.sub("", out[j].detalhe)
        out[j] = out[j].model_copy(update={"ids": ids, "detalhe": detalhe})
    return out


def _cantos(c: Caixa) -> list[tuple[float, float]]:
    """Os quatro cantos do móvel no piso."""
    return [(c.x0, c.z0), (c.x1, c.z0), (c.x1, c.z1), (c.x0, c.z1)]


def _faixa(p: Parede, x0: float, x1: float, fundo: float, frente: float) -> Caixa:
    """Caixa no piso de uma faixa da parede, de x0 a x1, entre 'fundo' e 'frente' mm para dentro."""
    pts = [p.ponto(x, d) for x in (x0, x1) for d in (fundo, frente)]
    xs, zs = [q[0] for q in pts], [q[1] for q in pts]
    return Caixa(min(xs), max(xs), 0, 0, min(zs), max(zs))


def _no_piso(a: Caixa, b: Caixa) -> bool:
    """As duas caixas se sobrepõem olhando de cima."""
    return min(a.x1, b.x1) - max(a.x0, b.x0) > 2 and min(a.z1, b.z1) - max(a.z0, b.z0) > 2


def _parede_mais_perto(amb: _Ambiente, c: Caixa) -> tuple[Parede, float]:
    """Parede da planta mais perto do móvel e a distância até ela."""
    ps = paredes(amb.amb.planta.cantos)
    return min(
        ((p, min(distancia_parede(p, q) for q in _cantos(c))) for p in ps), key=lambda t: t[1]
    )


def _no_revestimento(amb: _Ambiente, m: Movel, c: Caixa) -> bool:
    """O móvel encosta num revestimento de parede (cimento, tijolinho) de outro móvel."""
    for e in amb.els:
        b = amb.caixa.get(e.id)
        if amb.movel_de(e) == m.id or not b or not _ap(e, "parede"):
            continue
        folga = max(b.x0 - c.x1, c.x0 - b.x1, b.z0 - c.z1, c.z0 - b.z1)
        if folga <= 2 and min(b.y1, c.y1) - max(b.y0, c.y0) > 2:
            return True
    return False


def _apoiado_em_outro(amb: _Ambiente, m: Movel, c: Caixa) -> bool:
    """O móvel está apoiado sobre outro (testeira sobre o armário): preso nele, não na parede."""
    return any(
        amb.movel_de(e) != m.id
        and e.id in amb.caixa
        and abs(amb.caixa[e.id].y1 - c.y0) <= 2
        and _sobre(amb.caixa[e.id], c)
        for e in amb.els
    )


def _na_parede_da_planta(amb: _Ambiente, m: Movel, c: Caixa, ids: list[str], nome: str) -> Conexao:
    """Móvel preso na parede mais perto dele na planta; avisa se ficou afastado."""
    p, d = _parede_mais_perto(amb, c)
    dentro_todo = all(dentro(amb.amb.planta, x, z) for x, z in _cantos(c))
    solto_da_parede = not _no_revestimento(amb, m, c) and not _apoiado_em_outro(amb, m, c)
    if d > 2 and dentro_todo and solto_da_parede:
        reta = abs(p.u[0]) > 0.999 or abs(p.u[1]) > 0.999
        correcao = (
            Correcao(
                texto="Encostar na parede", movel=m.id, dx=arred(p.n[0] * d), dz=arred(p.n[1] * d)
            )
            if reta
            else None
        )
        return Conexao(
            tipo="aviso",
            ids=ids,
            titulo="Afastado da parede",
            detalhe=f"{nome} está a {mm(d)} mm da parede {LETRAS[p.i]}.",
            correcao=correcao,
        )
    return _na_parede(amb, m, c, ids, nome, encostado=True)


def _fora_da_planta(
    amb: _Ambiente, c: Caixa, ids: list[str], nome: str, tol: float
) -> list[Conexao]:
    """O móvel passa das paredes ou do teto da planta."""
    planta = amb.amb.planta
    teto_max = max(altura_canto(planta, i) for i in range(len(planta.cantos)))
    fora = any(not dentro(planta, x, z, tol) for x, z in _cantos(c)) or c.y1 > teto_max + 1
    if not fora:
        return []
    detalhe = f"{nome} passa das paredes medidas. Confira a planta do cômodo."
    return [Conexao(tipo="erro", ids=ids, titulo="Fora do ambiente", detalhe=detalhe)]


def _contra_a_planta(amb: _Ambiente, m: Movel, ids: list[str], nome: str) -> list[Conexao]:
    """Pilar, porta, janela, viga e pontos que algum elemento do móvel encobre ou em que bate.

    Confere elemento por elemento: a caixa do móvel inteiro cobriria o vão entre o balcão e o
    aéreo (tomada da bancada, janela sobre a cuba) e o canto vazio de um móvel em L.
    """
    planta, out = amb.amb.planta, []
    ps = paredes(planta.cantos)
    cortina = all(_ap(e, "cortina") for e in amb.els if amb.movel_de(e) == m.id)
    for c in amb.caixas_do_movel(m.id):
        out += _pilares_e_colunas(planta, ps, c, ids, nome)
        for o in planta.aberturas:
            if not (cortina and o.tipo == "janela"):
                out += _abertura(ps[o.parede], o, c, ids, nome)
        for d in planta.detalhes:
            if d.tipo in ("viga", "rebaixo"):
                out += _teto_baixo(planta, ps[d.parede], d, c, m.id, ids, nome)
        out += _pontos_atras(planta, ps, c, ids, nome)
    return out


def _pilares_e_colunas(planta, ps: list[Parede], c: Caixa, ids: list[str], nome: str) -> list:
    """Pilar encostado ou coluna solta no lugar do elemento."""
    out = []
    for pi in planta.pilares:
        if _no_piso(c, _faixa(ps[pi.parede], pi.x, pi.x + pi.largura, 0, pi.prof)):
            detalhe = f"{nome} ocupa o lugar do pilar da parede {LETRAS[pi.parede]}."
            out.append(Conexao(tipo="erro", ids=ids, titulo="Bate no pilar", detalhe=detalhe))
    for co in planta.colunas:
        mx = co.largura / 2
        mz = (co.largura if co.formato == "redonda" else co.prof) / 2
        pe = Caixa(co.x - mx, co.x + mx, 0, 0, co.z - mz, co.z + mz)
        if _no_piso(c, pe):
            detalhe = f"{nome} ocupa o lugar da coluna {co.id}."
            out.append(Conexao(tipo="erro", ids=ids, titulo="Bate na coluna", detalhe=detalhe))
    return out


def _na_folha(p: Parede, o, c: Caixa) -> bool:
    """A folha da porta varre a caixa (quarto de círculo a partir da dobradiça), olhando de cima."""
    q = _faixa(p, o.x, o.x + o.largura, 0, o.largura)
    x0, x1, z0, z1 = max(c.x0, q.x0), min(c.x1, q.x1), max(c.z0, q.z0), min(c.z1, q.z1)
    hx, hz = p.ponto(o.x if o.lado == "esq" else o.x + o.largura, 0)
    dx, dz = min(max(hx, x0), x1) - hx, min(max(hz, z0), z1) - hz
    return math.hypot(dx, dz) < o.largura - 2


def _abertura(p: Parede, o, c: Caixa, ids: list[str], nome: str) -> list[Conexao]:
    """Móvel na passagem de porta ou vão, ou na frente da janela."""
    letra = LETRAS[p.i]
    if o.tipo == "janela":
        if not _no_piso(c, _faixa(p, o.x, o.x + o.largura, 0, FRENTE_JANELA)):
            return []
        if c.y0 >= o.peitoril + o.altura or c.y1 <= o.peitoril:
            return []
        detalhe = (
            f"{nome} fica na frente da janela da parede {letra} (peitoril de {mm(o.peitoril)} mm)."
        )
        return [Conexao(tipo="aviso", ids=ids, titulo="Cobre a janela", detalhe=detalhe)]
    giro = o.tipo == "porta" and o.abre == "dentro"
    frente = FRENTE_PORTA if o.tipo == "porta" else PASSAGEM
    if c.y0 >= o.altura:
        return []
    na_frente = c.y1 > RENTE_AO_CHAO and _no_piso(c, _faixa(p, o.x, o.x + o.largura, 0, frente))
    na_folha = (
        giro and _no_piso(c, _faixa(p, o.x, o.x + o.largura, 0, o.largura)) and _na_folha(p, o, c)
    )
    if not na_frente and not na_folha:
        return []
    detalhe = f"{nome} fica na passagem {NOME_ABERTURA[o.tipo]} da parede {letra}."
    return [Conexao(tipo="erro", ids=ids, titulo="Na frente da porta", detalhe=detalhe)]


def _teto_baixo(
    planta, p: Parede, d, c: Caixa, mid: str, ids: list[str], nome: str
) -> list[Conexao]:
    """Móvel que sobe além da viga ou do rebaixo junto da parede."""
    if not _no_piso(c, _faixa(p, d.x, d.x + d.largura, 0, ALCANCE_TETO)):
        return []
    limite = min(teto(planta, p.i, d.x), teto(planta, p.i, d.x + d.largura)) - d.altura
    if c.y1 <= limite + 1:
        return []
    qual = "a viga" if d.tipo == "viga" else "o rebaixo"
    detalhe = (
        f"{nome} sobe até {mm(c.y1)} mm e {qual} da parede {LETRAS[p.i]} desce até {mm(limite)} mm."
    )
    desce = arred(c.y1 - limite)
    correcao = Correcao(texto=f"Descer {mm(desce)} mm", movel=mid, dy=-desce)
    return [
        Conexao(tipo="aviso", ids=ids, titulo=f"Bate n{qual}", detalhe=detalhe, correcao=correcao)
    ]


def _area_do_ponto(pt) -> tuple[float, float, float, float]:
    """Retângulo do ponto na parede (x0, x1, y0, y1) com a zona morta em volta."""
    if pt.ocupa is None:
        return pt.x - 5, pt.x + 5, pt.y, pt.y
    z = pt.zona or 0
    meia_l, meia_a = pt.ocupa.largura / 2 + z, pt.ocupa.altura / 2 + z
    return pt.x - meia_l, pt.x + meia_l, pt.y - meia_a, pt.y + meia_a


def _cobre_ponto(c: Caixa, p: Parede, pt, frente: float) -> bool:
    """O móvel cobre o ponto (com a zona morta) ou ocupa a frente livre dele."""
    x0, x1, y0, y1 = _area_do_ponto(pt)
    if not _no_piso(c, _faixa(p, x0, x1, 0, max(ENCOSTADO, frente))):
        return False
    if pt.ocupa is None:
        return c.y0 < pt.y < c.y1
    return min(c.y1, y1) - max(c.y0, y0) > 2


def _onde(pt) -> str:
    """Onde o ponto está na parede, pelo centro."""
    return f"{mm(pt.x)} mm da esquerda, {mm(pt.y)} mm do chão"


def _recorte(pt) -> str:
    """Medida do recorte no fundo para a tomada (tamanho dela mais 20 mm)."""
    if pt.ocupa is None:
        return "recorte no fundo para alcançar"
    return f"recorte de {mm(pt.ocupa.largura + 20)} × {mm(pt.ocupa.altura + 20)} mm no fundo"


def _pontos_atras(planta, ps: list[Parede], c: Caixa, ids: list[str], nome: str) -> list[Conexao]:
    """Tomada atrás do móvel vira recorte no fundo; os outros pontos e a zona morta ficam livres."""
    out = []
    for pt in planta.pontos:
        if pt.tipo not in NOME_PONTO or (pt.tipo == "luz" and pt.ocupa is None):
            continue
        p, letra = ps[pt.parede], f"{LETRAS[pt.parede]} ({_onde(pt)})"
        frente = FRENTE_LIVRE.get(pt.tipo, 0) if pt.ocupa is not None else 0
        if not _cobre_ponto(c, p, pt, frente):
            continue
        if pt.tipo == "tomada" and not pt.zona:
            detalhe = f"Tomada da parede {letra} atrás de {nome}: {_recorte(pt)}."
            out.append(Conexao(tipo="ok", ids=ids, titulo="Recorte para tomada", detalhe=detalhe))
        else:
            detalhe = f"{NOME_PONTO[pt.tipo]} da parede {letra} fica escondido atrás de {nome}."
            if frente:
                detalhe += f" A frente dele precisa de {mm(frente)} mm livres."
            elif pt.zona:
                detalhe += f" A zona morta em volta é de {mm(pt.zona)} mm."
            out.append(Conexao(tipo="aviso", ids=ids, titulo="Ponto escondido", detalhe=detalhe))
    return out


def _centros(amb: _Ambiente, grupo: str) -> list[tuple[Elemento, tuple[float, float]]]:
    """Centro no piso de cada cuba ou cooktop, com o elemento dono."""
    out = []
    for el in amb.els:
        ps = [q for q in amb.pecas[el.id] if q.g == grupo]
        if ps:
            x = (min(q.x0 for q in ps) + max(q.x1 for q in ps)) / 2
            z = (min(q.z0 for q in ps) + max(q.z1 for q in ps)) / 2
            out.append((el, (x, z)))
    return out


def _mais_perto(planta, tipos: tuple[str, ...], centro: tuple[float, float]) -> float | None:
    """Distância no piso até o ponto mais perto dos tipos pedidos (None se não houver)."""
    ps = paredes(planta.cantos)
    ds = [
        (
            (ps[pt.parede].ponto(pt.x)[0] - centro[0]) ** 2
            + (ps[pt.parede].ponto(pt.x)[1] - centro[1]) ** 2
        )
        ** 0.5
        for pt in planta.pontos
        if pt.tipo in tipos
    ]
    return min(ds) if ds else None


def _aparelhos_e_pontos(amb: _Ambiente) -> list[Conexao]:
    """Cuba perto da água e do esgoto; cooktop perto do gás ou de uma tomada."""
    planta, out = amb.amb.planta, []
    for el, centro in _centros(amb, "cuba"):
        for tipos, nome_ponto, titulo in (
            (("agua", "quente"), "água", "Cuba longe da água"),
            (("esgoto",), "esgoto", "Cuba longe do esgoto"),
        ):
            d = _mais_perto(planta, tipos, centro)
            if d is None:
                detalhe = (
                    f"Nenhum ponto de {nome_ponto} marcado na planta "
                    f"para a cuba de {amb.nome_el(el)}."
                )
            elif d > CUBA_ATE:
                detalhe = (
                    f"Cuba de {amb.nome_el(el)} a {mm(d)} mm do ponto de {nome_ponto} (até 600 mm)."
                )
            else:
                continue
            out.append(Conexao(tipo="aviso", ids=[el.id], titulo=titulo, detalhe=detalhe))
    for el, centro in _centros(amb, "cooktop"):
        d = _mais_perto(planta, ("gas", "tomada"), centro)
        if d is None or d > COOKTOP_ATE:
            detalhe = (
                f"Nenhum ponto de gás ou tomada a menos de 1 m do cooktop de {amb.nome_el(el)}."
            )
            out.append(
                Conexao(
                    tipo="aviso", ids=[el.id], titulo="Cooktop sem gás nem tomada", detalhe=detalhe
                )
            )
    return out
