"""Conferência do que a IA devolve: arranjo contra a planta e elementos contra o volume do móvel."""

import re
from math import ceil
from typing import Any
from unicodedata import normalize

from pydantic import TypeAdapter, ValidationError

from app.modules.montador.dtos.ambientes import Estilo
from app.modules.montador.dtos.geracao_ia import (
    AparelhoIa,
    ArranjoIa,
    BarraIa,
    CaixaIa,
    ComposicaoIa,
    GavetasIa,
    GaveteiroIa,
    MetalonIa,
    MovelArranjo,
    NichoIa,
    PainelIa,
    PesIa,
    PortaIa,
    ResumoPlanta,
)
from app.modules.montador.dtos.projeto import Elemento
from app.modules.montador.services.geometria import dobradicas_recomendadas as dob_recomendadas
from app.modules.montador.services.programa_ia import posicionar_cuba_e_cooktop

FOLGA = 2
ALTURA_BAIXA = 1100
ESPESSURA = 18
SOFA_DE_FRENTE = 180  # o desenho do sofá tem o encosto na frente: virado, olha para o cômodo
SOBREPOE = {"cuba", "cubadupla", "tapete", "pendente"}
_elemento = TypeAdapter(Elemento)


def conferir_arranjo(planta: ResumoPlanta, arranjo: ArranjoIa) -> tuple[ArranjoIa, list[str]]:
    """Tira os móveis fora da parede, do pé-direito, dos trechos livres ou em cima de outro."""
    paredes = {p.letra: p for p in planta.paredes}
    bons: list[MovelArranjo] = []
    descartados: list[str] = []
    for movel in arranjo.moveis:
        motivo = _problema_do_movel(planta, paredes.get(movel.parede), movel, bons)
        if motivo:
            descartados.append(f"{movel.nome}: {motivo}")
        else:
            bons.append(movel)
    return arranjo.model_copy(update={"moveis": bons}), descartados


def _problema_do_movel(planta, parede, movel: MovelArranjo, aceitos: list[MovelArranjo]) -> str:
    """Primeiro motivo para recusar o móvel na planta; vazio quando ele cabe."""
    if parede is None:
        return f"a parede {movel.parede} não existe."
    if parede.diagonal:
        return f"a parede {movel.parede} é diagonal."
    fim, topo = movel.inicio_mm + movel.largura_mm, movel.altura_do_chao_mm + movel.altura_mm
    if fim > parede.comprimento:
        return f"passa do fim da parede {movel.parede} ({fim} de {parede.comprimento} mm)."
    if topo > planta.pe_direito:
        return f"passa do pé-direito ({topo} de {planta.pe_direito} mm)."
    if not _dentro(movel.inicio_mm, fim, parede.livre_baixo):
        return f"o trecho de {movel.inicio_mm} a {fim} mm tem porta, coluna ou falta passagem."
    if topo > ALTURA_BAIXA and not _dentro(movel.inicio_mm, fim, parede.livre_alto):
        return f"é alto e o trecho de {movel.inicio_mm} a {fim} mm tem janela."
    for outro in aceitos:
        if outro.parede == movel.parede and _cruza_arranjo(outro, movel):
            return f"fica em cima de {outro.nome}."
    return ""


def _dentro(inicio: int, fim: int, trechos: list[tuple[int, int]]) -> bool:
    """O intervalo cabe inteiro em algum trecho livre (com folga de arredondamento)."""
    return any(a - FOLGA <= inicio and fim <= b + FOLGA for a, b in trechos)


def _cruza_arranjo(a: MovelArranjo, b: MovelArranjo) -> bool:
    """Dois móveis da mesma parede ocupam o mesmo pedaço de parede na mesma altura."""
    xa, xb = (a.inicio_mm, a.inicio_mm + a.largura_mm), (b.inicio_mm, b.inicio_mm + b.largura_mm)
    ya = (a.altura_do_chao_mm, a.altura_do_chao_mm + a.altura_mm)
    yb = (b.altura_do_chao_mm, b.altura_do_chao_mm + b.altura_mm)
    return _cruza(xa, xb) and _cruza(ya, yb)


def _cruza(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Dois intervalos se sobrepõem mais que a folga."""
    return min(a[1], b[1]) - max(a[0], b[0]) > FOLGA


_SEM_LUXO = {
    "folha": "chapa",
    "miolo": "chapa",
    "led": False,
    "personalidade": False,
    "prateleira_de_vidro": False,
}


def ao_nivel(composicao: ComposicaoIa, nivel: str) -> tuple[ComposicaoIa, list[str]]:
    """No nível econômico tira vidro, espelho, palhinha, LED e metalon; nos outros não muda."""
    if nivel != "economico":
        return composicao, []
    elementos, cortes = [], []
    for i, el in enumerate(composicao.elementos, start=1):
        if el.tipo == "metalon":
            cortes.append(f"Elemento {i} (metalon) descartado: o nível econômico não leva metalon.")
            continue
        trocas = {k: v for k, v in _SEM_LUXO.items() if k in type(el).model_fields}
        elementos.append(el.model_copy(update=trocas))
    return composicao.model_copy(update={"elementos": elementos}), cortes


def so_metalon_do_estilo(
    composicao: ComposicaoIa, estilo: Estilo
) -> tuple[ComposicaoIa, list[str]]:
    """Estrutura de metalon só entra em estilo com metalon (o industrial); nos outros sai."""
    if estilo.metalon or estilo.personalidade == "metalon":
        return composicao, []
    fora = [i for i, el in enumerate(composicao.elementos, start=1) if el.tipo == "metalon"]
    elementos = [el for el in composicao.elementos if el.tipo != "metalon"]
    cortes = [f"Elemento {i} (metalon) descartado: este estilo não leva metalon." for i in fora]
    return composicao.model_copy(update={"elementos": elementos}), cortes


def conferir_movel(
    movel: MovelArranjo, composicao: ComposicaoIa, estilo: Estilo
) -> tuple[list[dict[str, Any]], list[str]]:
    """Converte e confere cada elemento; devolve os aceitos (formato do projeto) e os problemas."""
    aceitos: list[tuple[Any, dict[str, Any]]] = []
    problemas: list[str] = []
    for i, el_ia in enumerate(composicao.elementos, start=1):
        el = portas_nas_colunas(el_ia) if isinstance(el_ia, CaixaIa) else el_ia
        nome = f"Elemento {i} ({el.tipo})"
        anteriores = [a for a, _ in aceitos]
        motivo = (
            _fora_do_movel(movel, el)
            or _gaveta_alta(movel, el)
            or _porta_alta(movel, el)
            or _sem_vao(el, anteriores)
            or _dobradica_no_ar(el, anteriores)
            or _sobreposto(el, anteriores)
        )
        if motivo:
            problemas.append(f"{nome}: {motivo}")
            continue
        try:
            convertido = converter(el, estilo, f"e{len(aceitos) + 1}")
        except (ValidationError, ValueError) as erro:
            problemas.append(f"{nome}: {_erro_curto(erro)}")
            continue
        aceitos.append((el, convertido))
    return [c for _, c in aceitos], problemas


ALCANCE_DA_GAVETA = 1500


def _gaveta_alta(movel: MovelArranjo, el: Any) -> str:
    """Gaveta com o topo acima do alcance de uma pessoa de estatura média (1.500 mm do chão)."""
    if el.tipo == "caixa" and "cabideiro_gaveteiro" in el.interno.lower():
        itens = _interno_seguro(el.interno)
        gav = [i.get("gavetas", 3) for i in itens if i["tipo"] == "cabideiro_gaveteiro"]
        gavetas = max(gav, default=0)
        topo = movel.altura_do_chao_mm + el.y + el.rodape + ESPESSURA + gavetas * 183
    elif el.tipo not in {"gavetas", "gaveteiro"}:
        return ""
    else:
        topo = movel.altura_do_chao_mm + el.y + el.A
    if topo <= ALCANCE_DA_GAVETA + FOLGA:
        return ""
    return (
        f"gaveta até {topo} mm do chão: acima de {ALCANCE_DA_GAVETA} mm uma pessoa de estatura "
        "média não alcança; use porta, basculante ou maleiro no alto."
    )


ALCANCE_DA_PORTA = 1900


def _porta_alta(movel: MovelArranjo, el: Any) -> str:
    """Porta ou basculante começando acima de 1.900 mm do chão (puxador fora do alcance)."""
    if isinstance(el, CaixaIa) and el.portas:
        baixo = movel.altura_do_chao_mm + el.y + el.rodape
    elif isinstance(el, PortaIa):
        baixo = movel.altura_do_chao_mm + el.y
    else:
        return ""
    if baixo <= ALCANCE_DA_PORTA + FOLGA:
        return ""
    return (
        f"porta começando a {baixo} mm do chão: acima de {ALCANCE_DA_PORTA} mm não se alcança o "
        "puxador; suba a porta de baixo inteira até o topo, ou use testeira ou nicho aberto."
    )


def _interno_seguro(texto: str) -> list[dict[str, Any]]:
    """Interno lido sem erro (o erro aparece depois, na conversão)."""
    try:
        return interno_da_ia(texto)
    except ValueError:
        return []


def _fora_do_movel(movel: MovelArranjo, el: Any) -> str:
    """Diz em que eixo o elemento passa do volume do móvel; vazio quando cabe."""
    if el.x + el.L > movel.largura_mm + FOLGA:
        return f"passa da largura do móvel ({el.x + el.L} de {movel.largura_mm} mm)."
    if el.y + el.A > movel.altura_mm + FOLGA:
        return f"passa da altura do móvel ({el.y + el.A} de {movel.altura_mm} mm)."
    if el.z + el.P > movel.profundidade_mm + FOLGA:
        return f"passa da profundidade do móvel ({el.z + el.P} de {movel.profundidade_mm} mm)."
    return ""


def _sem_vao(el: Any, aceitos: list[Any]) -> str:
    """Gavetas precisam de um nicho aceito em volta; porta, de um nicho aceito logo atrás."""
    if isinstance(el, GavetasIa) and not any(_contem(n, el) for n in _nichos(aceitos)):
        return "gavetas precisam ficar dentro do vão de um nicho já montado."
    if isinstance(el, PortaIa) and not any(_na_frente(n, el) for n in _nichos(aceitos)):
        return "porta precisa ficar na frente do vão de um nicho já montado."
    return ""


def portas_nas_colunas(el: CaixaIa) -> CaixaIa:
    """Mais de 2 portas de giro: 1 ou 2 por coluna, cada dobradiça com lateral ou divisória."""
    if el.abertura != "giro" or el.abre_para_cima or el.portas <= 2:
        return el
    colunas = max(el.divisorias + 1, ceil(el.portas / 2))
    por_coluna = min(2, max(1, round(el.portas / colunas)))
    return el.model_copy(update={"divisorias": colunas - 1, "portas": por_coluna * colunas})


def _dobradica_no_ar(el: Any, aceitos: list[Any]) -> str:
    """Porta avulsa de giro com a dobradiça no meio do vão, sem lateral nem divisória atrás."""
    if not isinstance(el, PortaIa) or el.lado == "cima":
        return ""
    nichos = [n for n in _nichos(aceitos) if _na_frente(n, el)]
    x = el.x if el.lado == "esquerda" else el.x + el.L
    if any(_sobre_montante(n, x) for n in nichos):
        return ""
    return (
        "a dobradiça da porta cai no meio do vão, sem lateral nem divisória atrás; "
        "alinhe a porta com uma divisória do nicho ou ponha uma divisória ali."
    )


def _sobre_montante(nicho: NichoIa, x: float) -> bool:
    """Diz se a borda x da porta fica sobre uma lateral ou divisória do nicho."""
    vao = (nicho.L - 2 * ESPESSURA - nicho.divisorias * ESPESSURA) / (nicho.divisorias + 1)
    inicios = [nicho.x + k * (vao + ESPESSURA) for k in range(nicho.divisorias + 2)]
    return any(i - 3 <= x <= i + ESPESSURA + 3 for i in inicios)


def _nichos(aceitos: list[Any]) -> list[NichoIa]:
    """Nichos já aceitos, que formam vãos para gavetas e portas avulsas."""
    return [a for a in aceitos if isinstance(a, NichoIa)]


def _contem(fora: Any, dentro: Any) -> bool:
    """Diz se o bloco de dentro cabe no de fora, nos três eixos."""
    pares = zip(_eixos(fora), _eixos(dentro), strict=True)
    return all(f0 - FOLGA <= d0 and d1 <= f1 + FOLGA for (f0, f1), (d0, d1) in pares)


def _na_frente(nicho: NichoIa, porta: PortaIa) -> bool:
    """Diz se a porta cobre parte do vão do nicho e encosta na frente dele."""
    (nx0, nx1), (ny0, ny1), (_, nz1) = _eixos(nicho)
    dentro_x = nx0 - FOLGA <= porta.x and porta.x + porta.L <= nx1 + FOLGA
    dentro_y = ny0 - FOLGA <= porta.y and porta.y + porta.A <= ny1 + FOLGA
    return dentro_x and dentro_y and abs(porta.z - nz1) <= FOLGA


def _pode_sobrepor(el: Any, outro: Any) -> bool:
    """Cubas, tapete e pendente; gavetas e aparelho no nicho; cabideiro; emenda de tubos."""
    if any(isinstance(x, AparelhoIa) and x.ap in SOBREPOE for x in (el, outro)):
        return True
    if isinstance(el, BarraIa) and isinstance(outro, BarraIa):
        return True
    if isinstance(el, BarraIa) and isinstance(outro, CaixaIa | NichoIa):
        return _contem(outro, el)
    no_vao = isinstance(el, GavetasIa | AparelhoIa)
    return no_vao and isinstance(outro, NichoIa) and _contem(outro, el)


def _sobreposto(el: Any, aceitos: list[Any]) -> str:
    """Diz com qual elemento aceito este se sobrepõe (fora as exceções de _pode_sobrepor)."""
    for i, outro in enumerate(aceitos, start=1):
        if _pode_sobrepor(el, outro):
            continue
        if all(_cruza(a, b) for a, b in zip(_eixos(el), _eixos(outro), strict=True)):
            return f"fica dentro do elemento {i} ({outro.tipo}) já aceito."
    return ""


def _eixos(el: Any) -> list[tuple[int, int]]:
    """Intervalos do elemento em x, y e z."""
    return [(el.x, el.x + el.L), (el.y, el.y + el.A), (el.z, el.z + el.P)]


def _erro_curto(erro: Exception) -> str:
    """Primeira mensagem do erro de validação, em uma linha."""
    if isinstance(erro, ValidationError):
        msg = erro.errors()[0]["msg"]
        return msg.removeprefix("Value error, ")[:180]
    return str(erro)[:180]


def converter(el: Any, estilo: Estilo, id_: str) -> dict[str, Any]:
    """Leva o elemento da IA para o contrato do projeto e valida; devolve com os nomes curtos."""
    base = {"id": id_, "x": el.x, "y": el.y, "z": el.z, "L": el.L, "A": el.A, "P": el.P}
    campos = _CONVERSORES[type(el)](el, estilo) | _personalidade(el, estilo)
    validado = _elemento.validate_python(base | campos)
    saida = validado.model_dump(mode="json", by_alias=True, exclude_none=True)
    cor = getattr(el, "cor", None)
    return saida | ({"cor": cor} if cor and cor != "interno" else {})


def _personalidade(el: Any, estilo: Estilo) -> dict[str, Any]:
    """Ponto de personalidade do estilo no elemento que a IA marcou (vidro, palhinha, ripado)."""
    if not getattr(el, "personalidade", False):
        return {}
    tipo, ponto = el.tipo, estilo.personalidade
    if ponto == "palhinha" and tipo in {"caixa", "porta"}:
        return {"frente": "shaker", "molMiolo": "palhinha"}
    if (
        ponto == "vidro"
        and tipo in {"caixa", "porta"}
        and getattr(el, "abertura", "giro") == "giro"
    ):
        return {"cfgPortas": [c | {"folha": "vidro"} for c in _portas_de(el)]}
    if ponto == "nicho" and tipo == "nicho":
        return {"nichoEscuro": True, "led": "prateleiras"}
    if ponto == "ripado" and tipo == "painel" and not el.pedra and _ripavel(el):
        return {"e": ESPESSURA, "ripado": True, "ripaP": min(el.P - ESPESSURA, 100)}
    return {}


def _ripavel(el: PainelIa) -> bool:
    """Painel de frente com profundidade para a ripa (18 mm de base + pelo menos 5 mm)."""
    return el.orient == "vertical" and el.P >= ESPESSURA + 5


def _portas_de(el: Any) -> list[dict[str, Any]]:
    """Configuração das portas de giro do elemento (caixa ou porta avulsa)."""
    if isinstance(el, PortaIa):
        return [_config_porta_avulsa(el)]
    altura = el.A - el.rodape
    return [_porta(i, el.portas, altura, el) for i in range(el.portas)]


TIPOS_INTERNO = {
    "cabideiro_longo",
    "cabideiro_curto",
    "cabideiro_duplo",
    "cabideiro_gaveteiro",
    "prateleiras",
    "sapateira",
}


def interno_da_ia(texto: str) -> list[dict[str, Any]]:
    """Lê 'cabideiro_gaveteiro:3/cabideiro_longo/prateleiras:4' no interno das colunas."""
    itens = []
    for parte in filter(None, (p.strip() for p in texto.lower().split("/"))):
        tipo, _, numero = parte.partition(":")
        tipo = tipo.strip()
        if tipo not in TIPOS_INTERNO:
            raise ValueError(f"interno '{tipo[:30]}' não existe")
        item: dict[str, Any] = {"tipo": tipo}
        if numero.strip().isdigit():
            item["gavetas" if tipo == "cabideiro_gaveteiro" else "n"] = int(numero)
        itens.append(item)
    return itens


def _caixa(el: CaixaIa, estilo: Estilo) -> dict[str, Any]:
    """Caixa com portas de giro (lado e dobradiças pela altura) ou de correr."""
    campos = {
        "tipo": "caixa",
        "e": ESPESSURA,
        "D": el.divisorias,
        "N": el.prateleiras,
        "R": el.rodape,
        "n": el.portas,
        "abertura": el.abertura,
        "frente": el.frente,
        "molMiolo": el.miolo if el.frente == "shaker" else "chapa",
        "puxModelo": estilo.puxador,
    }
    if el.led:
        campos["led"] = "prateleiras"
    if el.abertura == "giro" and el.portas:
        campos["cfgPortas"] = _portas_de(el)
    if el.interno:
        campos["interno"] = interno_da_ia(el.interno)[: el.divisorias + 1]
    return campos


def _porta(i: int, n: int, altura: float, el: CaixaIa) -> dict[str, Any]:
    """Porta de giro: 2 por coluna abrem uma para cada lado; basculante abre para cima."""
    if el.abre_para_cima:
        return {"lado": "cima", "dob": 2, "folha": el.folha}
    colunas = el.divisorias + 1 if n > 2 else 1
    por_coluna = max(1, n // colunas)
    if por_coluna == 2:
        lado = "esquerda" if i % 2 == 0 else "direita"
    else:
        lado = "direita" if n == 1 else ("esquerda" if i < n / 2 else "direita")
    return {"lado": lado, "dob": dob_recomendadas(altura), "folha": el.folha}


def _nicho(el: NichoIa, _: Estilo) -> dict[str, Any]:
    """Nicho aberto, com fundo escuro e LED opcionais."""
    campos = {"tipo": "nicho", "e": ESPESSURA, "D": el.divisorias, "N": el.prateleiras}
    campos["nichoEscuro"] = el.fundo_escuro
    return campos | ({"led": "prateleiras"} if el.led else {})


def _gaveteiro(el: GaveteiroIa, estilo: Estilo) -> dict[str, Any]:
    """Gaveteiro com trilho telescópico e o puxador do estilo."""
    return {
        "tipo": "gaveteiro",
        "e": ESPESSURA,
        "G": el.gavetas,
        "R": el.rodape,
        "trilho": el.trilho,
        "frente": el.frente,
        "puxModelo": estilo.puxador,
    }


def _gavetas(el: GavetasIa, estilo: Estilo) -> dict[str, Any]:
    """Gavetas no vão do nicho, com a frente do tamanho do vão."""
    return {
        "tipo": "gavetas",
        "e": ESPESSURA,
        "G": el.gavetas,
        "trilho": el.trilho,
        "frente": el.frente,
        "puxModelo": estilo.puxador,
        "fx0": 0,
        "fx1": el.L,
        "fy0": 0,
        "fy1": el.A,
    }


def _porta_avulsa(el: PortaIa, estilo: Estilo) -> dict[str, Any]:
    """Porta avulsa de 18 mm na frente do vão, com o puxador do estilo."""
    return {
        "tipo": "porta",
        "P": None,
        "e": ESPESSURA,
        "frente": el.frente,
        "molMiolo": el.miolo if el.frente == "shaker" else "chapa",
        "puxModelo": estilo.puxador,
        "cfgPortas": [_config_porta_avulsa(el)],
    }


def _config_porta_avulsa(el: PortaIa) -> dict[str, Any]:
    """Lado, dobradiças (pelo lado que gira) e folha da porta avulsa."""
    giro = el.L if el.lado == "cima" else el.A
    return {"lado": el.lado, "dob": dob_recomendadas(giro), "folha": el.folha}


def _painel(el: PainelIa, estilo: Estilo) -> dict[str, Any]:
    """Chapa com a espessura no eixo da orientação; ripada usa o resto como ripa; ou pedra."""
    espessura = {"lateral": el.L, "horizontal": el.A, "vertical": el.P}[el.orient]
    campos: dict[str, Any] = {"tipo": "painel", "orient": el.orient, "cuba": el.cuba}
    campos["cooktop"] = el.cooktop
    if el.pedra:
        campos = posicionar_cuba_e_cooktop(el, campos)
        return campos | {"mat": "pedra", "pedra": estilo.tampo, "e": espessura}
    if el.ripado:
        if not _ripavel(el):
            raise ValueError("ripado só em painel de frente com 23 mm ou mais de profundidade")
        return campos | {"e": ESPESSURA, "ripado": True, "ripaP": min(espessura - ESPESSURA, 100)}
    return campos | {"e": espessura}


def _metalon(el: MetalonIa, _: Estilo) -> dict[str, Any]:
    """Estrutura de metalon: de piso conta prateleiras em N; suspensa em níveis com vão."""
    campos = {
        "tipo": "metalon",
        "e": ESPESSURA,
        "tubo": 30,
        "matPrat": "vidro" if el.prateleira_de_vidro else "mdf",
        "portasMet": el.portas,
        "suspenso": el.suspenso,
    }
    if el.suspenso:
        return campos | {"prats": el.prateleiras, "vaoPrat": max(el.A // el.prateleiras, 1)}
    return campos | {"N": el.prateleiras}


def _barra(el: BarraIa, _: Estilo) -> dict[str, Any]:
    """Tubo solto: o comprimento vai em L e a seção é a do tubo."""
    return {
        "tipo": "barra",
        "L": el.comprimento,
        "A": None,
        "P": None,
        "orient": el.orient,
        "tubo": el.tubo,
    }


def _pes(_: PesIa, __: Estilo) -> dict[str, Any]:
    """Pés palito de 30 mm."""
    return {"tipo": "pes", "diam": 30}


def _aparelho(el: AparelhoIa, _: Estilo) -> dict[str, Any]:
    """Aparelho ou objeto, só volume de referência."""
    if el.ap != "sofa":
        return {"tipo": "aparelho", "ap": el.ap}
    chaise = {"chaise": el.chaise} if el.chaise != "nenhuma" else {}
    return {"tipo": "aparelho", "ap": el.ap, "rot": SOFA_DE_FRENTE} | chaise


_CONVERSORES = {
    CaixaIa: _caixa,
    NichoIa: _nicho,
    GaveteiroIa: _gaveteiro,
    GavetasIa: _gavetas,
    PortaIa: _porta_avulsa,
    BarraIa: _barra,
    PainelIa: _painel,
    MetalonIa: _metalon,
    PesIa: _pes,
    AparelhoIa: _aparelho,
}


def _sem_acento(texto: str) -> str:
    """Texto em minúsculas e sem acento, para comparar nomes."""
    return normalize("NFD", texto).encode("ascii", "ignore").decode().lower().strip()


def itens_faltando(precisa: list[str], arranjo: ArranjoIa) -> list[str]:
    """Avisos dos itens que o vendedor marcou e nenhum móvel do arranjo atende."""
    atendidos = {_sem_acento(item) for movel in arranjo.moveis for item in movel.atende}
    return [
        f"Faltou {item}: foi pedido e nenhum móvel atende. Inclua (ponha o nome em atende); "
        "se faltar parede, diminua os outros móveis, sem tirar nada do que foi pedido."
        for item in precisa
        if _sem_acento(item) not in atendidos
    ]


POLEGADAS = re.compile(r"(\d{2})\s*(?:\"|”|''|pol\b|polegadas?)", re.IGNORECASE)
MM_POR_POLEGADA_L = 22.14
MM_POR_POLEGADA_A = 12.45
FOLGA_DA_TV = 0.15


def polegadas_da_tv(texto: str) -> int | None:
    """Tamanho da TV em polegadas escrito nas preferências (32 a 100), se houver."""
    achado = POLEGADAS.search(texto or "")
    polegadas = int(achado.group(1)) if achado else 0
    return polegadas if 32 <= polegadas <= 100 else None


def medidas_da_tv(polegadas: int) -> tuple[int, int]:
    """Largura e altura (mm) de uma TV 16:9 com a moldura, pelas polegadas."""
    return round(polegadas * MM_POR_POLEGADA_L), round(polegadas * MM_POR_POLEGADA_A)


def eh_movel_da_tv(movel: MovelArranjo) -> bool:
    """O móvel é a parede, o painel ou o rack da TV (pelo que atende ou pelo nome)."""
    texto = _sem_acento(" ".join([movel.nome, *movel.atende]))
    return bool(re.search(r"\btv\b|televis|home theater", texto)) and "cama" not in texto


TV_SEM_PEDIDO = 55
TV_MINIMA = 43
FOLGA_DO_PAINEL = 200


def conferir_tv(movel: MovelArranjo, composicao: ComposicaoIa, polegadas: int | None) -> list[str]:
    """No móvel da TV, a TV está lá, no tamanho pedido ou, sem pedido, de 43 pol ou mais."""
    if not eh_movel_da_tv(movel):
        return []
    tvs = [el for el in composicao.elementos if isinstance(el, AparelhoIa) and el.ap == "tv"]
    if not tvs:
        return ["O móvel da TV ficou sem a TV: inclua um aparelho ap=tv na frente do painel."]
    tv = tvs[0]
    if polegadas is None:
        if medidas_da_tv(TV_MINIMA)[0] <= tv.L:
            return []
        largura, altura = medidas_da_tv(TV_SEM_PEDIDO)
        return [
            f"TV pequena demais (L {round(tv.L)}): sem tamanho pedido, a TV é de "
            f"{TV_SEM_PEDIDO} polegadas, L {largura} e A {altura}."
        ]
    largura, altura = medidas_da_tv(polegadas)
    if abs(tv.L - largura) <= largura * FOLGA_DA_TV and abs(tv.A - altura) <= altura * FOLGA_DA_TV:
        return []
    return [
        f"A TV pedida tem {polegadas} polegadas: o aparelho tv precisa ter L {largura} e "
        f"A {altura} (veio com L {round(tv.L)} e A {round(tv.A)})."
    ]


def painel_cabe_a_tv(arranjo: ArranjoIa, polegadas: int | None) -> list[str]:
    """O móvel da TV tem largura para a TV pedida (ou de 55 pol) com folga dos lados."""
    tamanho = polegadas or TV_SEM_PEDIDO
    largura_tv = medidas_da_tv(tamanho)[0]
    minimo = largura_tv + FOLGA_DO_PAINEL
    return [
        f"{m.nome} (parede {m.parede}) tem {m.largura_mm} mm de largura: a TV de {tamanho} "
        f"polegadas tem {largura_tv} mm, então o móvel da TV precisa de pelo menos {minimo} mm. "
        "Abra espaço nessa parede ou leve o móvel da TV para outra."
        for m in arranjo.moveis
        if eh_movel_da_tv(m) and m.largura_mm < minimo
    ]


MINIMO_DE_ELEMENTOS = {"intermediario": 3, "alto": 4}
MOVEL_GRANDE = (600, 1000)


def conferir_riqueza(movel: MovelArranjo, composicao: ComposicaoIa, nivel: str) -> list[str]:
    """Móvel grande montado com pouquíssimos elementos no nível intermediário ou alto (genérico)."""
    minimo = MINIMO_DE_ELEMENTOS.get(nivel, 0)
    grande = movel.largura_mm >= MOVEL_GRANDE[0] and movel.altura_mm >= MOVEL_GRANDE[1]
    if not grande or len(composicao.elementos) >= minimo:
        return []
    return [
        f"Móvel simples demais para o nível {nivel} ({len(composicao.elementos)} elemento(s)): "
        f"monte a intenção com pelo menos {minimo} elementos, misturando módulos fechados, "
        "nichos abertos e o destaque."
    ]


FOLHA_DA_PORTA = (250, 600)
AREAS_UMIDAS = {"cozinha", "banheiro", "lavanderia", "area_gourmet"}
NICHO_NA_AREA_UMIDA = 300


def conferir_folhas(composicao: ComposicaoIa) -> list[str]:
    """Folha de porta de abrir entre 250 e 600 mm (fora disso, divida ou junte as portas)."""
    problemas = []
    for n, el in enumerate(composicao.elementos, start=1):
        folha = _folha(el)
        if folha and not FOLHA_DA_PORTA[0] <= folha <= FOLHA_DA_PORTA[1]:
            problemas.append(
                f"Elemento {n} ({el.tipo}): folha de porta com {folha} mm; use de "
                f"{FOLHA_DA_PORTA[0]} a {FOLHA_DA_PORTA[1]} mm (mude o número de portas)."
            )
    return problemas


def _folha(el: Any) -> int:
    """Largura de cada folha de porta de abrir do elemento (0 se não tem)."""
    if isinstance(el, PortaIa):
        return 0 if el.lado == "cima" else round(el.L)
    if isinstance(el, CaixaIa) and el.portas and el.abertura == "giro" and not el.abre_para_cima:
        return round(el.L / el.portas)
    return 0


def conferir_umidade(movel: MovelArranjo, composicao: ComposicaoIa, tipo: str) -> list[str]:
    """Em área úmida (cozinha, banheiro, lavanderia, gourmet), nicho aberto a 300 mm ou mais."""
    if tipo not in AREAS_UMIDAS:
        return []
    return [
        f"Elemento {n} (nicho): nicho aberto a {movel.altura_do_chao_mm + round(el.y)} mm do chão "
        f"em área úmida; suba para {NICHO_NA_AREA_UMIDA} mm ou mais, ou feche com porta."
        for n, el in enumerate(composicao.elementos, start=1)
        if isinstance(el, NichoIa)
        and movel.altura_do_chao_mm + el.y < NICHO_NA_AREA_UMIDA
        and not _tem_frente(el, composicao)
    ]


def _tem_frente(nicho: NichoIa, composicao: ComposicaoIa) -> bool:
    """Alguma porta ou gaveta avulsa cobre o nicho (então ele não fica aberto)."""
    return any(
        isinstance(el, PortaIa | GavetasIa)
        and min(el.x + el.L, nicho.x + nicho.L) - max(el.x, nicho.x) > FOLGA
        and min(el.y + el.A, nicho.y + nicho.A) - max(el.y, nicho.y) > FOLGA
        for el in composicao.elementos
    )


def conferir_geladeira(composicao: ComposicaoIa) -> list[str]:
    """Geladeira fica à mostra: nenhuma porta, gaveta ou caixa fechada na frente dela."""
    geladeiras = [
        el for el in composicao.elementos if isinstance(el, AparelhoIa) and el.ap == "geladeira"
    ]
    return [
        f"Elemento {n} ({el.tipo}): fecha a frente da geladeira. A geladeira fica à mostra num "
        "nicho aberto; tire a porta da frente dela."
        for g in geladeiras
        for n, el in enumerate(composicao.elementos, start=1)
        if isinstance(el, PortaIa | GavetasIa | CaixaIa)
        and min(el.x + el.L, g.x + g.L) - max(el.x, g.x) > g.L / 2
        and min(el.y + el.A, g.y + g.A) - max(el.y, g.y) > g.A / 2
    ]
