"""Saída para a produção: ordem de produção, etiquetas, pedido da marmoraria e plano de montagem.

Segue o protótipo aprovado (v16 a v22). Tudo sai do mesmo cálculo do plano de corte, então o
código P01.. da etiqueta é o mesmo no plano, no PDF e na montagem.
"""

from math import ceil

from app.modules.montador.dtos.calculo import Calculo, PecaCorte
from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.moldura import ModeloMoldura
from app.modules.montador.dtos.producao import (
    EtapaProducao,
    Etiqueta,
    PassoMontagem,
    PecaPasso,
    PedidoPedra,
    Producao,
    Recorte,
)
from app.modules.montador.dtos.projeto import (
    Barra,
    Caixa,
    CaixaBase,
    Elemento,
    Gavetas,
    Gaveteiro,
    Metalon,
    Painel,
    Pes,
    Porta,
    Projeto,
)
from app.modules.montador.services.aparelhos import arred
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO, modelo_moldura
from app.modules.montador.services.corte import nome_elemento, numero_js
from app.modules.montador.services.custo import NOME_MATERIAL, PEDRAS_PADRAO
from app.modules.montador.services.geometria import (
    FUNDO_CANAL,
    FUNDO_RECUO,
    PECAS_DA_MAQUINA,
    Peca,
    configs_portas,
    pecas_do_elemento,
    recortes_tampo,
)
from app.modules.montador.services.interno import fundo_do_elemento

MIOLO = {"chapa": "Mesma chapa", "palhinha": "Palhinha", "vidro": "Vidro 4 mm"}
MIOLO_PERFURADO = "Chapa perfurada"
BORDAS = {
    "reta": "reta, polida",
    "boleada": "boleada na frente e nas laterais",
    "saia": "meia-esquadria com saia de 40 mm",
}
ETAPAS_MONTAGEM = (
    ("estrutura", "Montar a estrutura"),
    ("prateleiras", "Prateleiras"),
    ("fundo", "Fundo"),
    ("gavetas", "Gavetas e trilhos"),
    ("portas", "Portas e dobradiças"),
    ("acabamento", "Puxadores, LED e rodapé"),
)
G_PORTAS = {"porta", "dobradica", "perfil-porta", "quadro-porta", "pistao", "trilho-correr"}


def fmt(v: float, casas: int = 0) -> str:
    """Número em pt-BR (1.234,5), arredondado como o JavaScript."""
    f = 10**casas
    texto = f"{arred(v * f) / f:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def cod(n: int) -> str:
    """Código da peça na etiqueta (P01, P02...)."""
    return f"P{n:02d}"


def _plural(n: int, um: str, varios: str) -> str:
    """Escolhe singular ou plural."""
    return um if n == 1 else varios


def _sem_aparelho(projeto: Projeto) -> list[Elemento]:
    """Elementos que a marcenaria fabrica ou instala (sem eletrodomésticos)."""
    return [el for el in projeto.elementos if el.tipo != "aparelho"]


def etapas_producao(projeto: Projeto, calc: Calculo) -> list[EtapaProducao]:
    """Etapas da ordem de produção com as horas estimadas (separar, cortar, fita, usinar...)."""
    chapas = [c for g in calc.plano for c in g.chapas]
    comprar = sum(1 for c in chapas if c.origem == "comprar")
    locais = list(dict.fromkeys(c.local for c in chapas if c.local))
    txt_comprar = f"{comprar} {_plural(comprar, 'chapa nova', 'chapas novas')}"
    if len(chapas) > comprar:
        separar = "Do estoque: " + ", ".join(locais)
        separar += f". Comprar {txt_comprar}." if comprar else "."
    else:
        separar = f"Comprar {comprar} {_plural(comprar, 'chapa', 'chapas')}."
    fita = 0.0
    for p in calc.pecas:
        fita += p.fita
    fita = 1.1 * fita / 1000
    n_dob = sum(c.dobradicas for el in projeto.elementos for c in _giro(el))
    curvas = any(isinstance(el, CaixaBase) and el.raio > 0 for el in projeto.elementos)
    usinagem = f"{n_dob} furos de caneco, sistema 32" + (
        ", cantos arredondados na CNC" if curvas else ""
    )
    n_ch, n_p = len(chapas), len(calc.pecas)
    return [
        EtapaProducao(nome="Separar material", info=separar, horas=0.3),
        EtapaProducao(
            nome="Corte",
            info=f"{n_ch} {_plural(n_ch, 'chapa', 'chapas')}, {n_p} peças, seguindo o PDF do plano",
            horas=0.35 * n_ch + 0.03 * n_p,
        ),
        EtapaProducao(nome="Fita de borda", info=f"{fmt(fita, 1)} m na coladeira", horas=fita / 8),
        EtapaProducao(
            nome="Usinagem e furação",
            info=usinagem,
            horas=0.05 * n_dob + 0.2 + (0.5 if curvas else 0),
        ),
        EtapaProducao(
            nome="Pré-montagem e conferência",
            info="Montar a caixa, testar portas e gavetas, conferir etiquetas",
            horas=0.5 * len(_sem_aparelho(projeto)) + 0.2,
        ),
        EtapaProducao(
            nome="Embalagem",
            info="Peças soltas com etiqueta para fora, ferragens no saco do móvel",
            horas=0.3,
        ),
    ]


def _giro(el: Elemento):
    """Configuração das portas de giro do elemento (caixa ou porta avulsa)."""
    if isinstance(el, Caixa) and el.abertura == "giro":
        return configs_portas(el.config_portas, el.portas, el)
    if isinstance(el, Porta):
        return configs_portas(el.config_portas, 1, el)
    return []


def _miolo_nome(miolo: str) -> str:
    """Nome do material do miolo da moldura."""
    return MIOLO.get(miolo, MIOLO_PERFURADO)


def usinagem(el: Elemento, p: Peca) -> str:
    """O que a peça leva de usinagem e furação (caneco, sistema 32, moldura, recortes...)."""
    if p.g in ("quadro-porta", "quadro-frente") and hasattr(el, "miolo"):
        regua = "travessa: " if p.regua == "travessa" else "montante: "
        return (
            f"{regua}rebaixo 10 × 8 mm por trás para o miolo de "
            f"{_miolo_nome(el.miolo).lower()} · cavilha 8 mm nas pontas"
        )
    shaker = _shaker(el, p)
    if p.g == "porta" and p.porta:
        if isinstance(el, Caixa) and el.abertura == "correr":
            return "roldanas da porta de correr"
        c = _giro(el)[p.porta - 1]
        base = "sem dobradiça"
        if isinstance(el, Caixa) and el.embutido:
            base = "furação pelo gabarito da lava-louças"
        if c.dobradicas:
            base = f"{c.dobradicas} furos de caneco 35 mm" + (
                " · base do pistão" if c.lado == "cima" else ""
            )
        return base + (f" · {shaker}" if shaker else "")
    if shaker:
        return f"{shaker} · furação do puxador · trilho a 37 mm da base"
    return _usinagem_simples(el, p)


def descrever_moldura(m: ModeloMoldura) -> str:
    """Moldura do cadastro em texto para a etiqueta: nome, medidas que a CNC precisa e se pinta."""
    n = numero_js
    if m.desenho == "canais":
        sentido = "horizontais" if m.sentido == "horizontal" else "verticais"
        margem = f", margem {n(m.margem)} mm" if m.margem else ""
        desenho = f"canais de {n(m.canal)} mm a cada {n(m.passo)} mm ({sentido}){margem}"
    else:
        filete = f" + filete {n(m.filete)} mm a {n(m.vao)} mm" if m.desenho == "duplo" else ""
        cantos = {"arco": ", arco no topo", "redondos": f", cantos raio {n(m.raio)} mm"}
        desenho = f"quadro {n(m.larg)} mm{filete}{cantos.get(m.cantos, '')}, perfil {m.perfil}"
    pintar = " · pintar" if m.pintar else ""
    return f"{m.nome}: {desenho}, rebaixo {n(m.prof)} mm{pintar}"


def _shaker(el: Elemento, p: Peca) -> str:
    """Texto da moldura fresada, quando a frente ou a porta de chapa leva."""
    if not isinstance(el, Caixa | Porta | Gaveteiro | Gavetas) or not p.moldura:
        return ""
    if el.moldura_modelo is None:
        return (
            f"moldura shaker {el.moldura_largura} mm, rebaixo {el.moldura_rebaixo} mm "
            f"{el.moldura_perfil} · pintar"
        )
    return f"moldura {descrever_moldura(modelo_moldura(el))}"


DICA_BANDEJAS = (
    "Parafuse os calços nas laterais, na mesma altura dos dois lados, e fixe as corrediças neles. "
    "Encaixe as prateleiras e confira: com a porta aberta a 90 graus elas precisam sair sem raspar "
    "na dobradiça."
)
CANAL_DO_FUNDO = f" · canal do fundo de {FUNDO_CANAL} mm a {FUNDO_RECUO} mm da traseira"


def _tem_fundo(el: Elemento) -> bool:
    """A caixa leva fundo no canal."""
    return isinstance(el, CaixaBase) and bool(el.fundo)


def _canal_da_gaveta(el: Elemento, p: Peca) -> str:
    """Canal da base da gaveta nas laterais, traseira e frente interna, ou como a base entra."""
    f = fundo_do_elemento(el)
    if p.g == "gav-fundo":
        return "entra no canal das laterais" if f["canal"] else "parafusada entre as laterais"
    if not f["canal"]:
        return "base da gaveta parafusada entre as laterais"
    return f"canal da base de {f['esp']} × {f['canal']} mm a {f['base']} mm da borda de baixo"


def _chapa_do_x(el: Elemento) -> bool:
    """Uma das duas chapas cruzadas do nicho em X."""
    return isinstance(el, Painel) and el.orient == "inclinada" and el.xis


def _usinagem_simples(el: Elemento, p: Peca) -> str:
    """Usinagem das peças de corpo, fundo, canto e tampo."""
    bandeja = isinstance(el, Gavetas) and el.bandeja
    if bandeja and p.g == "calco":
        return "2 furos escareados para fixar na lateral"
    if p.g in ("gav-lateral", "gav-traseira", "gav-fundo") or (bandeja and p.g == "gav-frente"):
        return _canal_da_gaveta(el, p)
    raio = el.raio if isinstance(el, CaixaBase | Painel) else 0
    if p.g == "lateral":
        portas = isinstance(el, Caixa) and el.portas > 0 and el.abertura != "correr"
        return (
            "furação sistema 32 para prateleiras"
            + (" · calços das dobradiças" if portas else "")
            + (CANAL_DO_FUNDO if _tem_fundo(el) else "")
        )
    if p.g == "canto":
        return f"MDF flexível: colar no gabarito do raio {numero_js(raio)} mm"
    if p.g == "frente":
        return "furação do puxador · trilho a 37 mm da base"
    if p.g == "fundo":
        return "recorte com o raio dos cantos · entra no canal" if raio > 0 else "entra no canal"
    if p.g == "painel" and isinstance(el, Painel) and el.orient == "horizontal" and not raio:
        return " · ".join(
            f"{r.nome}: recorte {numero_js(r.w)} × {numero_js(r.d)} mm" for r in recortes_tampo(el)
        )
    if _chapa_do_x(el):
        rasgo = f"{numero_js(el.espessura)} × {ceil(el.profundidade / 2)}"
        return f"encaixe a meia madeira no meio: rasgo de {rasgo} mm"
    if p.g == "basetampo":
        corpo = "cantos arredondados na CNC" if raio > 0 else "cavilhas e minifix"
        return corpo + (CANAL_DO_FUNDO if _tem_fundo(el) else "")
    return ""


def _lados_fita(p: PecaCorte) -> list[str]:
    """Lados com fita na miniatura da etiqueta: cima, direita, baixo e esquerda."""
    if not p.fita:
        return []
    if p.fita_txt == "4 lados":
        return ["t", "r", "b", "l"]
    return ["t", "b"] if p.fita_txt.startswith("2 lados") else ["t"]


def _chapas_de(calc: Calculo) -> dict[int, str]:
    """Chapa de origem de cada peça (MDF 18 · chapa 2 · girada)."""
    por_n = {p.n: p for p in calc.pecas}
    saida = {}
    for g in calc.plano:
        ordem = sorted(g.chapas, key=lambda c: -c.largura * c.altura)
        for i, c in enumerate(ordem, 1):
            for q in c.pos:
                girada = " · girada" if q.w != por_n[q.n].c else ""
                saida[q.n] = f"{NOME_MATERIAL[g.mat]} {numero_js(g.esp)} · chapa {i}{girada}"
    return saida


def _geometria(projeto: Projeto, puxadores) -> dict[str, dict[str, Peca]]:
    """Peças de cada elemento pelo id (para saber porta, régua e moldura)."""
    return {el.id: {p.id: p for p in pecas_do_elemento(el, puxadores)} for el in projeto.elementos}


def etiquetas(
    projeto: Projeto,
    calc: Calculo,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
) -> list[Etiqueta]:
    """Etiqueta de cada peça do plano de corte, na ordem dos códigos P01.."""
    geo, chapa = _geometria(projeto, puxadores), _chapas_de(calc)
    els = {el.id: el for el in projeto.elementos}
    nomes = {t.id: t.nome for t in texturas} | {"padrao": "branco"}
    saida = []
    for p in calc.pecas:
        el, g = els[p.el], geo[p.el][p.id]
        tex = nomes.get(p.tex, p.tex)
        saida.append(
            Etiqueta(
                n=p.n,
                cod=cod(p.n),
                id=p.id,
                el=p.el,
                nome=p.nome,
                el_nome=p.el_nome,
                medidas=f"{fmt(p.c)} × {fmt(p.l)} × {numero_js(p.esp)}",
                material=f"{NOME_MATERIAL[p.mat]} {tex}",
                chapa=chapa.get(p.n, ""),
                fita=p.fita_txt + ("" if p.girar else " · veio ↔"),
                lados_fita=_lados_fita(p),
                usinagem=usinagem(el, g),
            )
        )
    return saida


def pedidos_marmoraria(projeto: Projeto) -> list[PedidoPedra]:
    """Pedido de cada tampo de pedra para a marmoraria parceira (gabarito na obra)."""
    amb = projeto.ambiente
    saida = []
    for el in projeto.elementos:
        if not (isinstance(el, Painel) and el.mat == "pedra"):
            continue
        nome = PEDRAS_PADRAO.get(el.pedra or "", PEDRAS_PADRAO["carrara"])[0]
        esq = amb is not None and el.x <= 2
        dir_ = amb is not None and el.x + el.largura >= amb.largura - 2
        recs = recortes_tampo(el)
        linhas = [
            (
                "Medida",
                f"{fmt(el.largura)} × {fmt(el.profundidade)} mm (confirmar por gabarito na obra)",
            ),
            ("Borda", BORDAS[el.borda]),
            (
                "Rodabanca",
                f"{numero_js(el.rodabanca)} mm na parede do fundo" if el.rodabanca else "sem",
            ),
        ]
        for r in recs:
            cuba = r.tipo == "cuba"
            linhas.append(
                (
                    "Recorte cuba" if cuba else "Recorte cooktop",
                    f"{numero_js(r.w)} × {numero_js(r.d)} mm, centro a {fmt(r.cx)} mm da esquerda "
                    f"e {fmt(r.cz)} mm da parede" + ("; cuba sob a pedra, colada" if cuba else ""),
                )
            )
        saida.append(
            PedidoPedra(
                el=el.id,
                titulo=f"{nome_elemento(projeto, el)} · {nome} {numero_js(el.espessura)} mm",
                largura=el.largura,
                profundidade=el.profundidade,
                espessura=el.espessura,
                borda=el.borda,
                rodabanca=el.rodabanca,
                ponta_esquerda_na_parede=esq,
                ponta_direita_na_parede=dir_,
                recortes=[Recorte(tipo=r.tipo, w=r.w, d=r.d, cx=r.cx, cz=r.cz) for r in recs],
                linhas=linhas,
                notas=_notas_pedra(nome, el, esq, dir_, any(r.tipo == "cuba" for r in recs)),
            )
        )
    return saida


def _notas_pedra(nome: str, el: Painel, esq: bool, dir_: bool, cuba: bool) -> list[str]:
    """Observações do desenho do tampo: acabamento das pontas, cuba e gabarito."""
    if esq or dir_:
        lados = " e ".join(t for t, sim in (("esquerda", esq), ("direita", dir_)) if sim)
        resto = (
            "nenhuma ponta livre."
            if esq and dir_
            else "a outra ponta com o mesmo acabamento da frente."
        )
        pontas = f"Ponta {lados} encostada na parede, sem acabamento; {resto}"
    else:
        pontas = "Pontas livres com o mesmo acabamento da frente."
    notas = [f"{nome}, {numero_js(el.espessura)} mm, polido.", pontas]
    if cuba:
        notas.append("Cuba fixada por baixo da pedra (sob a pedra), com silicone e suporte.")
    notas.append("Medidas em mm, vista de cima. Conferir com gabarito na obra antes de cortar.")
    return notas


def _etapa(p: Peca) -> str:
    """Passo da montagem em que a peça entra."""
    if p.g in PECAS_DA_MAQUINA:
        return "aparelho"
    if p.g in ("prateleira", "prat-met"):
        return "prateleiras"
    if p.g == "fundo":
        return "fundo"
    if p.gaveta and p.g not in ("puxador", "recorte"):
        return "gavetas"
    if p.g in G_PORTAS:
        return "portas"
    if p.g in ("puxador", "recorte", "led", "rodape"):
        return "acabamento"
    return "estrutura"


def plano_montagem(
    projeto: Projeto, calc: Calculo, puxadores: dict[str, ModeloPuxador] | None = None
) -> list[PassoMontagem]:
    """Passos por elemento (estrutura, prateleiras, fundo, gavetas, portas, acabamento)."""
    corte = {(p.el, p.id): p for p in calc.pecas}
    passos = []
    for el in _sem_aparelho(projeto):
        if isinstance(el, Painel) and el.mat == "pedra":
            continue
        pecas = pecas_do_elemento(el, puxadores)
        for k, titulo in ETAPAS_MONTAGEM:
            ps = [p for p in pecas if _etapa(p) == k]
            if not ps:
                continue
            dica, ferr, ferramentas = _instrucoes(k, el, ps)
            passos.append(
                PassoMontagem(
                    k=k,
                    titulo=titulo,
                    el=el.id,
                    el_nome=nome_elemento(projeto, el),
                    ids=[p.id for p in ps],
                    pecas=[
                        _peca_passo(el, corte[(el.id, p.id)]) for p in ps if (el.id, p.id) in corte
                    ],
                    dica=dica,
                    ferragens=ferr,
                    ferramentas=ferramentas,
                )
            )
    return passos


def _peca_passo(el: Elemento, p: PecaCorte) -> PecaPasso:
    """Peça do passo com código e medidas (o canto curvo mostra o raio)."""
    raio = el.raio if isinstance(el, CaixaBase) else 0
    med = (
        f"curva no raio {numero_js(raio)} mm"
        if p.g == "canto"
        else f"{fmt(p.c)} × {fmt(p.l)} × {numero_js(p.esp)} mm"
    )
    return PecaPasso(n=p.n, cod=cod(p.n), id=p.id, nome=p.nome, medidas=med)


def _instrucoes(k: str, el: Elemento, ps: list[Peca]) -> tuple[str, list[str], str]:
    """Dica, ferragens (quantidade × item) e ferramentas do passo."""
    conta = lambda g: sum(1 for p in ps if p.g == g)  # noqa: E731
    ferr: list[str] = []

    def f(q: int, t: str) -> None:
        """Acrescenta a ferragem quando a quantidade é maior que zero."""
        if q > 0:
            ferr.append(f"{q} × {t}")

    ferramentas = "Parafusadeira, esquadro e trena"
    raio = el.raio if isinstance(el, CaixaBase) else 0
    if k == "estrutura":
        if isinstance(el, Metalon):
            f(4 * conta("montante"), "ponto de solda por nó")
            return (
                "Ponteie os montantes nas travessas no gabarito, confira o esquadro na diagonal "
                "e só então solde tudo.",
                ferr,
                "Máquina de solda, esquadro magnético e esmerilhadeira",
            )
        if isinstance(el, Barra):
            f(2, "ponto de solda nas pontas")
            return (
                f"Corte o tubo de {el.tubo} mm em {numero_js(el.largura)} mm no esquadro, ponteie "
                "nas barras vizinhas e confira o prumo antes de soldar.",
                ferr,
                "Policorte, máquina de solda e esquadro magnético",
            )
        if isinstance(el, Pes):
            f(4 * len(ps), "parafuso 4 × 25")
            return (
                "Vire o móvel de lado, marque os pés a 50 mm das bordas e parafuse. Confira o "
                "nível antes de apoiar o tampo.",
                ferr,
                ferramentas,
            )
        if _chapa_do_x(el):
            return (
                "Encaixe as duas chapas do X a meia madeira e corra o X pronto para dentro do vão.",
                ferr,
                "Esquadro e martelo de borracha",
            )
        if isinstance(el, Painel):
            f(4, "cantoneira oculta")
            f(8, "parafuso 4 × 40")
            return (
                "Marque a posição na parede ou no móvel vizinho e fixe com cantoneira oculta.",
                ferr,
                ferramentas,
            )
        juntas = 2 * (conta("lateral") + conta("divisoria"))
        f(juntas * 2, "minifix com tambor")
        f(juntas * 2, "cavilha 8 × 30")
        if raio > 0:
            f(conta("canto"), "canto em MDF flexível colado")
            dica = (
                "Cole os cantos de MDF flexível no gabarito do raio antes de unir laterais, base "
                "e tampo. Deixe a cola curar 30 min."
            )
        else:
            dica = (
                "Deite a lateral no chão, encaixe base e tampo nas cavilhas e aperte os minifix. "
                "Confira o esquadro nas diagonais."
            )
        return dica, ferr, ferramentas
    if k == "prateleiras":
        f(4 * conta("prateleira") + 4 * conta("prat-met"), "suporte de prateleira")
        return (
            "Prateleiras apoiadas em suportes no sistema 32. Use a mesma altura dos dois lados.",
            ferr,
            ferramentas,
        )
    if k == "fundo":
        dica = (
            "Solte o tampo, corra o fundo recortado no raio pelos canais e feche o tampo de novo."
            if raio > 0
            else "Solte o tampo, corra o fundo pelos canais das laterais e da base e feche o tampo "
            "de novo. Confira o esquadro nas diagonais."
        )
        return dica, ferr, "Martelo de borracha"
    if k == "gavetas":
        g = el.gavetas if isinstance(el, Gaveteiro | Gavetas) else 0
        oculto = isinstance(el, Gaveteiro | Gavetas) and el.trilho == "oculto"
        f(g, "par de corrediças " + ("ocultas" if oculto else "telescópicas"))
        f(8 * g, "parafuso 3,5 × 16")
        if isinstance(el, Gavetas) and el.bandeja:
            f(4 * g, "parafuso 3,5 × 30")
            return DICA_BANDEJAS, ferr, ferramentas
        return (
            "Fixe os trilhos na lateral pela linha de 37 mm, monte as caixas e encaixe. Regule a "
            "frente pelos parafusos excêntricos.",
            ferr,
            ferramentas,
        )
    if k == "portas":
        return _instrucoes_portas(el, conta, ferr, f)
    f(conta("puxador"), "puxador")
    f(1 if conta("led") else 0, "fonte 12 V")
    f(conta("rodape"), "rodapé com sapata regulável")
    return (
        "Puxadores pela furação da fábrica. A fita de LED vai no perfil e a fonte fica escondida "
        "atrás do fundo.",
        ferr,
        ferramentas,
    )


def _instrucoes_portas(el: Elemento, conta, ferr: list[str], f) -> tuple[str, list[str], str]:
    """Dica e ferragens do passo das portas (de giro ou de correr)."""
    correr = isinstance(el, Caixa) and el.abertura == "correr"
    if isinstance(el, Caixa) and el.embutido:
        f(1, "kit de fixação da frente (vem com a lava-louças)")
        dica = (
            "Nivele a lava-louças pelos pés e prenda no tampo. Marque a frente com o gabarito do "
            "fabricante, fixe na porta da máquina e regule a mola pelo peso da frente."
        )
    elif correr:
        f(1, "kit de porta de correr")
        dica = (
            "Fixe o trilho de cima, depois o de baixo, e encaixe as portas de trás para a frente. "
            "Regule as roldanas."
        )
    else:
        f(conta("dobradica"), "dobradiça de caneco 35 mm")
        dica = (
            "Fixe as calças na lateral, encaixe as portas e regule a folga de 3 mm pelos "
            "parafusos da dobradiça."
        )
    f(sum(2 for c in _giro(el) if c.lado == "cima" and c.pistao), "pistão a gás")
    f(conta("perfil-porta"), "porta de vidro no perfil")
    return dica, ferr, "Parafusadeira e chave Philips para a regulagem"


def producao(
    projeto: Projeto,
    calc: Calculo,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
) -> Producao:
    """Ordem de produção, etiquetas, pedidos da marmoraria e plano de montagem do projeto."""
    etapas = etapas_producao(projeto, calc)
    horas = 0.0
    for e in etapas:
        horas += e.horas
    return Producao(
        etapas=etapas,
        horas=horas,
        etiquetas=etiquetas(projeto, calc, puxadores, texturas),
        marmoraria=pedidos_marmoraria(projeto),
        montagem=plano_montagem(projeto, calc, puxadores),
    )
