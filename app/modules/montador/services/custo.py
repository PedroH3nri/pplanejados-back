"""Ferragens, custo e preço do projeto, com os preços de exemplo do protótipo aprovado.

No sistema os preços vêm dos cadastros (gerente e marceneiro editam). Preço de venda é
custo / (1 − margem); a indicação sai do lucro; abaixo da margem mínima o gerente aprova.
"""

from dataclasses import dataclass, field
from math import ceil

from app.modules.montador.dtos.calculo import (
    GrupoCorte,
    ItemFerragem,
    LinhaCusto,
    ParametrosCusto,
    PecaCorte,
    Preco,
)
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.projeto import (
    Barra,
    Cabideiro,
    Caixa,
    CaixaBase,
    ConfigPorta,
    Elemento,
    Gavetas,
    Gaveteiro,
    Metalon,
    Nicho,
    Painel,
    Pes,
    Porta,
    Projeto,
)
from app.modules.montador.services.aparelhos import arred
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO, modelo_moldura, tem_miolo
from app.modules.montador.services.corte import nome_elemento, numero_js
from app.modules.montador.services.geometria import (
    TRILHOS_GAVETA,
    configs_portas,
    corpo_de,
    metalon_na_parede,
    modelo_puxador,
    pecas_do_elemento,
    recortes_tampo,
)
from app.modules.montador.services.interno import trilho_interno

AREA_CHAPA_PADRAO = 2750 * 1850
PRECO_CHAPA = {
    "mdf": {18: 289, 15: 249, 25: 389, 6: 159},
    "mdp": {18: 219, 15: 189, 25: 279},
    "compensado": {18: 320, 15: 280, 25: 410},
    "hdf": {3: 79},
    "flexivel": {10: 260},
}
NOME_MATERIAL = {
    "mdf": "MDF",
    "mdp": "MDP",
    "compensado": "Compensado",
    "hdf": "HDF",
    "flexivel": "MDF flexível",
}
PEDRAS_PADRAO = {
    "sao-gabriel": ("Granito preto São Gabriel", 650, 120),
    "branco-dallas": ("Granito branco Dallas", 520, 120),
    "quartzo-cinza": ("Quartzo cinza concreto", 1650, 120),
    "carrara": ("Mármore Carrara", 1400, 120),
    "quartzo": ("Quartzo branco", 1800, 120),
}
MIOLOS = {
    "palhinha": ("Palhinha", 190),
    "vidro": ("Vidro 4 mm", 180),
    "perfurado": ("Chapa perfurada", 140),
}
GRUPOS = (
    "Chapas",
    "Metalon",
    "Pedra (marmoraria)",
    "Vidros",
    "Ferragens",
    "Iluminação",
    "Usinagem",
    "Mão de obra",
    "Adicionais",
)


PRECO_BARRA_METALON = {20: 48, 22: 52, 25: 56, 30: 64, 40: 88}
BARRA_COMERCIAL = 6000
BARRA_TUBO_OVAL = 3000


def _barras_de_metalon(ln: "_Linhas", projeto: Projeto) -> None:
    """Barras avulsas de metalon somadas por bitola, compradas em barras de 6 m (perda de 5%)."""
    por_bitola: dict[int, float] = {}
    for el in projeto.elementos:
        if isinstance(el, Barra):
            por_bitola[el.tubo] = por_bitola.get(el.tubo, 0) + el.largura
    for t, mm in por_bitola.items():
        nome = f"Tubo de metalon {t} × {t} mm (barra de 6 m)"
        ln.add("Metalon", nome, ceil(mm * 1.05 / BARRA_COMERCIAL), "barra", PRECO_BARRA_METALON[t])


def _r(v: float, casas: int) -> float:
    """Arredonda como o protótipo (Math.round do JavaScript) com 1 ou 2 casas."""
    f = 10**casas
    return arred(v * f) / f


def _area(p) -> float:
    """Área da face maior da peça, em m²."""
    d = sorted((p.x1 - p.x0, p.y1 - p.y0, p.z1 - p.z0), reverse=True)
    return d[0] * d[1] / 1e6


def nome_grupo(g: GrupoCorte, texturas: tuple[Textura, ...] = TEXTURAS_PADRAO) -> str:
    """Nome do grupo do plano: MDF 18 mm · Freijó."""
    nomes = {t.id: t.nome for t in texturas}
    tex = "branco (padrão)" if g.tex == "padrao" else nomes.get(g.tex, g.tex)
    return f"{NOME_MATERIAL[g.mat]} {numero_js(g.esp)} mm · {tex}"


def preco_chapa(g: GrupoCorte, texturas: tuple[Textura, ...] = TEXTURAS_PADRAO) -> float:
    """Preço da chapa nova do grupo: adicional da textura (padrão: madeirado +25%, outra +10%)."""
    v = PRECO_CHAPA.get(g.mat, {}).get(int(g.esp), 289)
    textura = next((t for t in texturas if t.id == g.tex), None)
    if textura is not None and textura.adicional is not None:
        return v * (1 + textura.adicional / 100)
    tipos = {t.id: t.tipo for t in texturas}
    if g.tex != "padrao" and tipos.get(g.tex) == "madeira":
        return v * 1.25
    return v * 1.1 if g.tex != "padrao" else v


def _qtd_frentes(el: Elemento) -> int:
    """Portas ou frentes de gaveta do elemento (as que levam puxador)."""
    if isinstance(el, Caixa):
        return el.portas
    if isinstance(el, Porta):
        return 1
    if isinstance(el, Gaveteiro | Gavetas):
        return 0 if getattr(el, "bandeja", False) else el.gavetas
    return 0


def _portas_giro(el: Elemento) -> list[ConfigPorta]:
    """Configuração de cada porta de giro do elemento (vazio para correr e outros tipos)."""
    if isinstance(el, Caixa) and el.abertura == "giro":
        return configs_portas(el.config_portas, el.portas, el)
    if isinstance(el, Porta):
        return configs_portas(el.config_portas, 1, el)
    return []


def _trilho(el: Gaveteiro | Gavetas) -> int:
    """Tamanho da corrediça: a maior de 250 a 550 que cabe na profundidade − 10."""
    prof = corpo_de(el) if isinstance(el, Gaveteiro) else el.profundidade
    return max((t for t in TRILHOS_GAVETA if t <= prof - 10), default=0)


@dataclass
class _Ferragens:
    """Soma ferragens e parafusos por nome, guardando a primeira observação."""

    itens: dict[str, ItemFerragem] = field(default_factory=dict)

    def add(self, nome: str, qtd: float, un: str, obs: str = "") -> None:
        """Soma a quantidade ao item (quantidade zero não entra)."""
        if not qtd:
            return
        atual = self.itens.get(nome)
        total = qtd + (atual.qtd if atual else 0)
        self.itens[nome] = ItemFerragem(
            nome=nome, qtd=total, un=un, obs=atual.obs if atual else obs
        )


def ferragens(
    projeto: Projeto, puxadores: dict[str, ModeloPuxador] | None = None
) -> list[ItemFerragem]:
    """Ferragens e parafusos do móvel (parafusos são estimativa, a confirmar com a marcenaria)."""
    fz = _Ferragens()
    for el in projeto.elementos:
        if isinstance(el, Gaveteiro | Gavetas):
            _ferragens_gavetas(fz, el)
        if isinstance(el, Caixa | Porta):
            dob = sum(c.dobradicas for c in _portas_giro(el))
            fz.add("Dobradiça de caneco 35 mm", dob, "un")
            fz.add("Parafuso 3,5 × 16 (dobradiça e calço)", dob * 4, "un", "4 por dobradiça")
            if isinstance(el, Caixa) and el.abertura == "correr" and el.portas:
                fz.add("Kit de porta de correr (trilhos e roldanas)", 1, "kit")
        if isinstance(el, Caixa | Nicho) and not getattr(el, "embutido", None):
            d, n = el.divisorias, el.prateleiras
            fz.add("Parafuso 4,0 × 50 (estrutura)", 8 + 4 * d, "un")
            pinos = _prateleiras_internas(el) if el.interno else n * (d + 1)
            fz.add("Suporte de prateleira (pino)", 4 * pinos, "un")
            _grampos(fz, el)
            if el.interno:
                _ferragens_interno(fz, el)
        if isinstance(el, Cabideiro):
            _ferragens_interno(fz, el)
        qtd = _qtd_frentes(el)
        m = modelo_puxador(el, puxadores) if qtd else None
        if m and m.forma == "sobreposto" and m.unidade != "m":
            fz.add(f"Puxador {m.nome}", qtd, "un")
            fz.add("Parafuso M4 (puxador)", qtd * (2 if m.entre_furos > 0 else 1), "un")
    return list(fz.itens.values())


def _ferragens_gavetas(fz: _Ferragens, el: Gaveteiro | Gavetas) -> None:
    """Corrediças e parafusos das gavetas (e da estrutura, no gaveteiro)."""
    g, tl = el.gavetas, _trilho(el)
    tipo = "oculta com amortecedor" if el.trilho == "oculto" else "telescópica"
    if tl:
        fz.add(f"Corrediça {tipo} {tl} mm (par)", g, "par", "um par por gaveta")
    fz.add("Parafuso 3,5 × 12 (fixar corrediça)", g * 14, "un", "7 por corrediça")
    fz.add("Parafuso 3,5 × 35 (caixa da gaveta)", g * 8, "un")
    fz.add("Parafuso 3,5 × 25 (frente na caixa)", g * 4, "un", "regulagem da frente")
    if isinstance(el, Gavetas) and el.bandeja:
        fz.add("Parafuso 3,5 × 30 (calço da corrediça)", g * 4, "un", "2 por calço")
    if isinstance(el, Gaveteiro):
        fz.add("Parafuso 4,0 × 50 (estrutura)", 8, "un")
        _grampos(fz, el)


def _prof_corpo(el: Caixa | Nicho | Cabideiro) -> float:
    """Profundidade atrás das frentes (o cabideiro avulso não tem frente)."""
    return el.profundidade if isinstance(el, Cabideiro) else corpo_de(el)


def _espessura(el: Caixa | Nicho | Cabideiro) -> float:
    """Espessura da chapa do elemento (o cabideiro avulso não tem chapa: usa 18)."""
    return 18 if isinstance(el, Cabideiro) else el.espessura


def _prateleiras_internas(el: Caixa | Nicho) -> int:
    """Prateleiras soltas do interno (a de cima do gaveteiro interno também vai em pino)."""
    return sum(1 for p in pecas_do_elemento(el) if p.g == "prateleira")


def _ferragens_interno(fz: _Ferragens, el: Caixa | Nicho | Cabideiro) -> None:
    """Tubos cortados na medida, suportes, corrediças e parafusos das gavetas internas."""
    pecas = pecas_do_elemento(el)
    tubos = [p for p in pecas if p.g == "tubo-cabide"]
    for t in tubos:
        nome = f"Tubo oval cromado 30 × 15 mm, corte de {numero_js(round(t.x1 - t.x0))} mm"
        fz.add(nome, 1, "un", "barra de 3 m")
    fz.add("Suporte de tubo oval (flange)", 2 * len(tubos), "un", "um em cada ponta")
    g, tl = (
        sum(1 for p in pecas if p.g == "gav-frente"),
        trilho_interno(_prof_corpo(el), _espessura(el)),
    )
    if tl:
        fz.add(f"Corrediça telescópica {tl} mm (par)", g, "par", "um par por gaveta")
    fz.add("Parafuso 3,5 × 12 (fixar corrediça)", g * 14, "un", "7 por corrediça")
    fz.add("Parafuso 3,5 × 35 (caixa da gaveta)", g * 8, "un")


def _grampos(fz: _Ferragens, el: CaixaBase) -> None:
    """Grampos do fundo HDF, um a cada 150 mm do contorno."""
    if el.fundo:
        qtd = ceil(2 * (el.largura + el.altura) / 150)
        fz.add("Grampo ou prego para o fundo HDF", qtd, "un", "a cada 150 mm")


@dataclass
class _Linhas:
    """Linhas do custo na ordem em que aparecem (quantidade zero não entra)."""

    lista: list[LinhaCusto] = field(default_factory=list)

    def add(self, grupo: str, nome: str, qtd: float, un: str, unit: float) -> None:
        """Acrescenta a linha (total = quantidade × unitário) ou soma numa igual já existente."""
        if qtd <= 0:
            return
        for i, ln in enumerate(self.lista):
            if (ln.grupo, ln.nome, ln.un, ln.unit) == (grupo, nome, un, unit):
                soma = ln.qtd + qtd
                self.lista[i] = ln.model_copy(update={"qtd": soma, "total": soma * unit})
                return
        self.lista.append(
            LinhaCusto(grupo=grupo, nome=nome, qtd=qtd, un=un, unit=unit, total=qtd * unit)
        )


@dataclass
class _Contagem:
    """Contagens do projeto que entram nas horas da marcenaria e nas ferragens."""

    dob_amort: int = 0
    dob_sem: int = 0
    portas: int = 0
    gavetas: int = 0
    kits_correr: int = 0
    pistoes: int = 0


def custo(
    projeto: Projeto,
    pecas: list[PecaCorte],
    plano: list[GrupoCorte],
    parametros: ParametrosCusto,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
    pedras: dict[str, tuple[str, float, float]] | None = None,
) -> tuple[list[LinhaCusto], Preco]:
    """Linhas do custo por grupo e o preço com margem, indicação e lucro."""
    ln, cont = _Linhas(), _Contagem()
    _chapas(ln, plano, pecas, parametros, texturas)
    for el in projeto.elementos:
        _por_elemento(ln, cont, projeto, el, puxadores)
    _barras_de_metalon(ln, projeto)
    ln.add("Ferragens", "Dobradiça de caneco com amortecedor", cont.dob_amort, "un", 12.9)
    ln.add("Ferragens", "Dobradiça de caneco sem amortecedor", cont.dob_sem, "un", 7.9)
    ln.add("Ferragens", "Kit de porta de correr (trilhos e roldanas)", cont.kits_correr, "kit", 140)
    _vidros(ln, projeto, puxadores)
    ln.add("Ferragens", "Pistão a gás", cont.pistoes, "un", 28)
    for el in projeto.elementos:
        if isinstance(el, Painel) and el.mat == "pedra":
            _pedra(ln, el, pedras or PEDRAS_PADRAO)
    recortes = sum(
        len(recortes_tampo(el))
        for el in projeto.elementos
        if isinstance(el, Painel)
        and el.mat != "pedra"
        and el.orient == "horizontal"
        and not el.raio
    )
    recorte = 35 if parametros.recorte is None else parametros.recorte
    ln.add("Usinagem", "Recorte de cooktop ou cuba no tampo", recortes, "un", recorte)
    n_led = _iluminacao(ln, projeto, puxadores)
    ln.add("Ferragens", "Parafusos, cavilhas e cola", len(pecas), "peça", 0.5)
    # barra de metalon é uma peça da estrutura, não um móvel: conta a hora de uma peça
    n_barras = sum(1 for el in projeto.elementos if isinstance(el, Barra))
    n_els = sum(1 for el in projeto.elementos if el.tipo != "aparelho") - n_barras
    horas = _r(
        (len(pecas) + n_barras) * 0.1
        + n_els * 0.5
        + cont.portas * 0.25
        + cont.gavetas * 0.3
        + n_led * 0.5,
        1,
    )
    vh = parametros.valor_hora
    ln.add("Mão de obra", "Corte, fita e montagem na marcenaria", horas, "h", vh)
    vi = vh if parametros.hora_instalacao is None else parametros.hora_instalacao
    ln.add("Mão de obra", "Instalação na obra", parametros.instalacao_h, "h", vi)
    ln.add(
        "Adicionais", "Frete e entrega", 1 if parametros.frete > 0 else 0, "un", parametros.frete
    )
    ln.add("Adicionais", "Outros", 1 if parametros.outros > 0 else 0, "un", parametros.outros)
    return ln.lista, _preco(ln.lista, parametros, horas)


def _preco(linhas: list[LinhaCusto], par: ParametrosCusto, horas: float) -> Preco:
    """Preço = custo / (1 − margem); indicação sai do lucro; confere a margem mínima."""
    total = 0.0
    for linha in linhas:
        total += linha.total
    preco = total / (1 - min(0.9, par.margem / 100))
    indic = preco * par.indicacao / 100
    lucro = preco - total - indic
    margem = 100 * lucro / preco if preco else 0
    return Preco(
        custo=total,
        preco=preco,
        indicacao=indic,
        lucro=lucro,
        margem_final=margem,
        abaixo_minima=_r(margem, 2) < par.minima,
        horas_marcenaria=horas,
    )


def _chapas(
    ln: _Linhas,
    plano: list[GrupoCorte],
    pecas: list[PecaCorte],
    par: ParametrosCusto,
    texturas: tuple[Textura, ...],
) -> None:
    """Chapas novas a preço cheio, as do estoque pela área usada e a fita de borda (+10%)."""
    for g in plano:
        pr, nome = preco_chapa(g, texturas), nome_grupo(g, texturas)
        novas = sum(1 for c in g.chapas if c.origem == "comprar")
        area = 0.0
        for c in g.chapas:
            if c.origem != "comprar":
                for q in c.pos:
                    area += q.w * q.h
        ln.add("Chapas", f"{nome} · chapa nova", novas, "chapa", pr)
        ln.add(
            "Chapas",
            f"{nome} · do estoque (área usada)",
            _r(area / AREA_CHAPA_PADRAO, 2),
            "chapa",
            pr,
        )
    fita = 0.0
    for p in pecas:
        fita += p.fita
    um = par.fita == "1"
    nome_fita = "Fita de borda " + ("1 mm" if um else "0,45 mm")
    ln.add("Chapas", nome_fita, _r(1.1 * fita / 1000, 1), "m", 2.1 if um else 1.2)


def _por_elemento(
    ln: _Linhas,
    cont: _Contagem,
    projeto: Projeto,
    el: Elemento,
    puxadores: dict[str, ModeloPuxador] | None,
) -> None:
    """Trilhos, puxadores, moldura, curvatura, sapatas e pés de um elemento."""
    for c in _portas_giro(el):
        if c.amortecedor:
            cont.dob_amort += c.dobradicas
        else:
            cont.dob_sem += c.dobradicas
        if c.lado == "cima" and c.pistao:
            cont.pistoes += 2
    if isinstance(el, Caixa) and el.abertura == "correr" and el.portas:
        cont.kits_correr += 1
    if isinstance(el, Caixa | Porta):
        cont.portas += _qtd_frentes(el)
    if isinstance(el, Gaveteiro | Gavetas):
        cont.gavetas += el.gavetas
        oculto = el.trilho == "oculto"
        tipo = "ocultos com amortecedor" if oculto else "telescópicos"
        nome = f"Par de trilhos {tipo} {_trilho(el)} mm"
        ln.add("Ferragens", nome, el.gavetas, "par", 95 if oculto else 38)
    if (isinstance(el, Caixa | Nicho) and el.interno) or isinstance(el, Cabideiro):
        _custo_interno(ln, cont, el)
    qtd = _qtd_frentes(el)
    if qtd:
        _puxador_e_frentes(ln, projeto, el, qtd, puxadores)
    if isinstance(el, CaixaBase) and el.raio > 0:
        nome = f"Curvatura dos cantos ({nome_elemento(projeto, el)})"
        ln.add("Usinagem", nome, 4, "canto", 18)
    if isinstance(el, Metalon) and not el.suspenso and not metalon_na_parede(el):
        ln.add("Ferragens", "Sapata niveladora", 4, "un", 3.5)
    if isinstance(el, Pes):
        nome = f"Pé palito de metal preto {numero_js(el.altura)} mm, com placa e parafusos"
        ln.add("Ferragens", nome, 4, "un", 24)


def _custo_interno(ln: _Linhas, cont: _Contagem, el: Caixa | Nicho | Cabideiro) -> None:
    """Tubo oval por barra de 3 m (5% de perda), suportes e trilhos das gavetas internas."""
    pecas = pecas_do_elemento(el)
    tubo = sum(p.x1 - p.x0 for p in pecas if p.g == "tubo-cabide")
    barras = ceil(tubo * 1.05 / BARRA_TUBO_OVAL)
    ln.add("Ferragens", "Tubo oval cromado 30 × 15 mm (barra de 3 m)", barras, "barra", 38)
    pares = sum(1 for p in pecas if p.g == "suporte-cabide") / 2
    ln.add("Ferragens", "Suporte de tubo oval (par)", pares, "par", 3.5)
    g = sum(1 for p in pecas if p.g == "gav-frente")
    cont.gavetas += g
    nome = f"Par de trilhos telescópicos {trilho_interno(_prof_corpo(el), _espessura(el))} mm"
    ln.add("Ferragens", nome, g, "par", 38)


def _puxador_e_frentes(
    ln: _Linhas,
    projeto: Projeto,
    el: Caixa | Porta | Gaveteiro | Gavetas,
    qtd: int,
    puxadores: dict[str, ModeloPuxador] | None,
) -> None:
    """Puxador do catálogo e o acabamento das frentes (moldura shaker ou moldura com miolo)."""
    m = modelo_puxador(el, puxadores)
    grupo = "Usinagem" if m.forma == "recorte" else "Ferragens"
    gaveta = isinstance(el, Gaveteiro | Gavetas)
    if m.unidade == "m":
        ln.add(
            grupo,
            m.nome,
            arred(qtd * (el.largura if gaveta else el.altura) / 100) / 10,
            "m",
            m.preco,
        )
    else:
        ln.add(grupo, m.nome, qtd, "un", m.preco)
    if el.frente != "shaker":
        return
    nome_el = nome_elemento(projeto, el)
    if tem_miolo(el):
        miolos = [p for p in pecas_do_elemento(el, puxadores) if p.miolo]
        area = 0.0
        for p in miolos:
            area += _area(p)
        nome, preco = MIOLOS[el.miolo]
        if el.miolo != "vidro":
            nome += f", furo {numero_js(_furo(el)[0])} a cada {numero_js(_furo(el)[1])} mm"
        ln.add(
            "Usinagem",
            f"Moldura de réguas com rebaixo para o miolo ({nome_el})",
            len(miolos),
            "frente",
            32,
        )
        ln.add("Adicionais", f"Miolo: {nome} ({nome_el})", _r(area, 2), "m²", preco)
        return
    chapa = sum(1 for c in _portas_giro(el) if c.folha == "chapa")
    n_shk = el.gavetas if gaveta else chapa
    rodape = el.rodape if isinstance(el, Caixa) else 0
    area = el.largura * (el.altura - rodape) / 1e6 * (n_shk / qtd)
    md = modelo_moldura(el)
    if el.moldura_modelo is None:
        nome = f"Moldura shaker {el.moldura_largura} mm fresada ({nome_el})"
        ln.add("Usinagem", nome, n_shk, "frente", 38)
    else:
        nome = f"Moldura {md.nome} fresada ({nome_el})"
        ln.add("Usinagem", nome, n_shk, "frente", md.usinagem)
    if md.pintar:
        nome = "Pintura PU das frentes com moldura (2 faces e bordas)"
        ln.add("Adicionais", nome, _r(area * 2.2, 2), "m²", 160)


def _furo(el: Caixa | Porta | Gaveteiro | Gavetas) -> tuple[float, float]:
    """Diâmetro do furo e distância entre furos do miolo (palhinha 6/10, perfurada 5/12)."""
    pal = el.miolo == "palhinha"
    d = el.furo or (6 if pal else 5)
    return d, max(d + 2, el.passo_furo or (10 if pal else 12))


def _vidros(ln: _Linhas, projeto: Projeto, puxadores: dict[str, ModeloPuxador] | None) -> None:
    """Vidro e espelho das portas, perfil de alumínio e prateleiras de vidro do metalon."""
    vidro = espelho = perfil = vidro8 = 0.0
    for el in projeto.elementos:
        for p in pecas_do_elemento(el, puxadores):
            if p.g == "porta" and p.folha == "vidro" or p.g == "vidro-met":
                vidro += _area(p)
            elif p.g == "porta" and p.folha == "espelho":
                espelho += _area(p)
            elif p.g == "perfil-porta":
                perfil += 2 * (p.x1 - p.x0 + p.y1 - p.y0)
            elif p.g == "prat-met" and isinstance(el, Metalon) and el.mat_prat == "vidro":
                vidro8 += _area(p)
    ln.add("Vidros", "Vidro 4 mm", _r(vidro, 2), "m²", 180)
    ln.add("Vidros", "Espelho 4 mm", _r(espelho, 2), "m²", 220)
    ln.add("Vidros", "Perfil de alumínio da porta", _r(perfil / 1000, 1), "m", 38)
    ln.add("Vidros", "Vidro temperado 8 mm (prateleiras)", _r(vidro8, 2), "m²", 260)


def _pedra(ln: _Linhas, el: Painel, pedras: dict[str, tuple[str, float, float]]) -> None:
    """Tampo de pedra da marmoraria parceira: m², recortes, acabamento e instalação."""
    nome, m2, por_recorte = pedras.get(el.pedra or "", PEDRAS_PADRAO["carrara"])
    lg, p = el.largura, el.profundidade
    area = lg * p / 1e6 + (lg * el.rodabanca / 1e6 if el.rodabanca else 0)
    area += lg * 40 / 1e6 if el.borda == "saia" else 0
    extras = (", com rodabanca" if el.rodabanca else "") + (" e saia" if el.borda == "saia" else "")
    preco = m2 * (1.3 if el.espessura == 30 else 1)
    ln.add(
        "Pedra (marmoraria)",
        f"{nome} {numero_js(el.espessura)} mm{extras}",
        _r(area, 2),
        "m²",
        preco,
    )
    ln.add(
        "Pedra (marmoraria)",
        "Recortes de cooktop e cuba na pedra",
        len(recortes_tampo(el)),
        "un",
        por_recorte,
    )
    if el.borda != "reta":
        saia = el.borda == "saia"
        nome_b = "Acabamento meia-esquadria" if saia else "Acabamento boleado"
        ln.add("Pedra (marmoraria)", nome_b, _r((lg + 2 * p) / 1000, 1), "m", 90 if saia else 45)
    ln.add("Pedra (marmoraria)", "Gabarito, transporte e instalação", 1, "serviço", 250)


def _iluminacao(ln: _Linhas, projeto: Projeto, puxadores: dict[str, ModeloPuxador] | None) -> int:
    """Fita de LED (+10%), fonte por elemento e sensor; devolve quantos elementos têm LED."""
    com_led = [
        el
        for el in projeto.elementos
        if isinstance(el, CaixaBase) and el.led and el.led != "nenhum"
    ]
    metros = 0.0
    for el in com_led:
        for p in pecas_do_elemento(el, puxadores):
            if p.g == "led":
                metros += max(p.x1 - p.x0, p.y1 - p.y0, p.z1 - p.z0) / 1000
    sensores = sum(1 for el in com_led if el.led_acionamento in ("sensor", "toque"))
    ln.add("Iluminação", "Fita de LED 12 V com perfil e difusor", _r(metros * 1.1, 1), "m", 38)
    ln.add("Iluminação", "Fonte 12 V", len(com_led), "un", 65)
    ln.add("Iluminação", "Sensor de porta ou toque", sensores, "un", 45)
    return len(com_led)
