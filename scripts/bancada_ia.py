"""Bancada da geração com IA: roda arranjo e móveis de verdade e mede tempo, tokens e custo.

Uso (com a chave em PPLANEJADOS_IA_CHAVE no ambiente; gasta crédito de API). Na nuvem do Claude
Code o ANTHROPIC_API_KEY é retirado do ambiente, por isso o nome próprio; ele só vale como reserva:

    PYTHONPATH=. uv run python scripts/bancada_ia.py \
        --arranjo claude-sonnet-5-5 --movel claude-haiku-5-5

Usa os mesmos textos, esquemas e conferências do serviço, sem banco: os cômodos de teste ficam
aqui embaixo. Nada do pedido é gravado; o resultado vai para a saída e, com --json, para um arquivo.
"""

import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

from anthropic import Anthropic, APIError
from pydantic import ValidationError

from app.modules.montador.dtos.ambientes import Estilo
from app.modules.montador.dtos.geracao_ia import (
    ArranjoIa,
    ComposicaoCompactaIa,
    ComposicaoIa,
    PedidoArranjo,
    PedidoComposicao,
)
from app.modules.montador.services import geracao_ia as ia
from app.modules.montador.services.compacto_ia import expandir
from app.modules.montador.services.conferencia_ia import (
    ao_nivel,
    conferir_arranjo,
    conferir_movel,
    conferir_riqueza,
    conferir_tv,
    itens_faltando,
)
from scripts.qualidade_arranjo import avaliar

API_OFICIAL = "https://api.anthropic.com"  # ignora ANTHROPIC_BASE_URL do ambiente
PRECOS = {  # US$ por milhão de tokens (entrada, saída)
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5-5": (4.0, 20.0),
}
ESTILO = Estilo(
    id="claro", nome="Claro monocromático", frente="carvalho-claro", interno="carvalho-claro",
    tampo="branco-dallas", puxador="perfil-al", base="pes", personalidade="vidro",
    contexto="Visual leve, frentes lisas, vidro canelado nos módulos de destaque e LED quente.",
)  # fmt: skip
ESTILOS = {
    "claro": ESTILO,
    "industrial": Estilo(
        id="industrial", nome="Industrial", frente="grafite", interno="freijo", tampo="concreto",
        puxador="alca-preta", base="pes", personalidade="metalon", metalon=True,
        contexto="Grafite e freijó, metalon preto aparente, vidro em quadro de tubo.",
    ),
}  # fmt: skip
ESCOLHA = {"estilo": ESTILO, "nivel": "intermediario"}


def _parede(letra: str, comprimento: int, **extra: object) -> dict:
    """Parede reta, livre de ponta a ponta, salvo o que vier em extra."""
    livre = [[0, comprimento]]
    return {
        "letra": letra, "comprimento": comprimento, "diagonal": False,
        "livre_baixo": livre, "livre_alto": livre, **extra,
    }  # fmt: skip


COMODOS = {
    "quarto_casal": {
        "planta": {
            "pe_direito": 2700,
            "paredes": [
                _parede("A", 3500, pontos=["tomada"]),
                _parede(
                    "B",
                    4000,
                    aberturas=[{"tipo": "janela", "inicio": 1400, "largura": 1200}],
                    livre_alto=[[0, 1400], [2600, 4000]],
                ),
                _parede(
                    "C",
                    3500,
                    aberturas=[{"tipo": "porta", "inicio": 200, "largura": 800}],
                    livre_baixo=[[1000, 3500]],
                    livre_alto=[[1000, 3500]],
                ),
                _parede("D", 4000),
            ],
        },  # fmt: skip
        "respostas": {
            "precisa": ["Guarda-roupa", "Cabeceira", "Criados-mudos", "Painel de TV"],
            "prioridade": "guardar",
            "preferencias": "Portas de correr no guarda-roupa.",
        },
    },
    "cozinha": {
        "planta": {
            "pe_direito": 2600,
            "paredes": [
                _parede("A", 3200, pontos=["agua", "esgoto", "tomada"]),
                _parede("B", 2800, pontos=["gas", "tomada"]),
                _parede(
                    "C",
                    3200,
                    aberturas=[{"tipo": "porta", "inicio": 1200, "largura": 900}],
                    livre_baixo=[[0, 1200], [2100, 3200]],
                    livre_alto=[[0, 1200], [2100, 3200]],
                ),
                _parede(
                    "D",
                    2800,
                    aberturas=[{"tipo": "janela", "inicio": 900, "largura": 1000}],
                    livre_alto=[[0, 900], [1900, 2800]],
                ),
            ],
        },  # fmt: skip
        "respostas": {
            "precisa": ["Balcão com pia", "Aéreos", "Torre quente (forno e micro)", "Adega"],
            "prioridade": "visual",
            "preferencias": "",
        },
    },
    "quarto_solteiro": {
        "planta": {
            "pe_direito": 2600,
            "paredes": [
                _parede("A", 3000, pontos=["tomada"]),
                _parede(
                    "B",
                    2800,
                    aberturas=[{"tipo": "janela", "inicio": 900, "largura": 1000}],
                    livre_alto=[[0, 900], [1900, 2800]],
                ),
                _parede(
                    "C",
                    3000,
                    aberturas=[{"tipo": "porta", "inicio": 2100, "largura": 800}],
                    livre_baixo=[[0, 2100]],
                    livre_alto=[[0, 2100]],
                ),
                _parede("D", 2800),
            ],
        },  # fmt: skip
        "respostas": {
            "precisa": ["Guarda-roupa", "Cama com cabeceira", "Escrivaninha", "Painel de TV"],
            "prioridade": "guardar",
            "preferencias": "",
        },
    },
    "home_office": {
        "planta": {
            "pe_direito": 2700,
            "paredes": [
                _parede("A", 3200, pontos=["tomada"]),
                _parede(
                    "B",
                    2600,
                    aberturas=[{"tipo": "janela", "inicio": 700, "largura": 1200}],
                    livre_alto=[[0, 700], [1900, 2600]],
                ),
                _parede(
                    "C",
                    3200,
                    aberturas=[{"tipo": "porta", "inicio": 200, "largura": 800}],
                    livre_baixo=[[1000, 3200]],
                    livre_alto=[[1000, 3200]],
                ),
                _parede("D", 2600),
            ],
        },  # fmt: skip
        "respostas": {
            "precisa": ["Escrivaninha", "Estante", "Armário com portas"],
            "prioridade": "visual",
            "preferencias": "Escrivaninha de frente para a janela.",
        },
    },
    "sala": {
        "planta": {
            "pe_direito": 2700,
            "paredes": [
                _parede("A", 4500, pontos=["tomada"]),
                _parede("B", 3800),
                _parede(
                    "C",
                    4500,
                    aberturas=[{"tipo": "correr", "inicio": 1000, "largura": 2000}],
                    livre_baixo=[[0, 1000], [3000, 4500]],
                    livre_alto=[[0, 1000], [3000, 4500]],
                ),
                _parede(
                    "D",
                    3800,
                    aberturas=[{"tipo": "porta", "inicio": 2800, "largura": 900}],
                    livre_baixo=[[0, 2800]],
                    livre_alto=[[0, 2800]],
                ),
            ],
        },  # fmt: skip
        "respostas": {
            "precisa": ["Painel de TV", "Rack", "Bar ou adega"],
            "prioridade": "visual",
            "preferencias": "Painel ripado.",
        },
    },
    "quarto_industrial": {
        "tipo": "quarto_solteiro",
        "planta": {
            "pe_direito": 2700,
            "paredes": [
                _parede(
                    "A",
                    3600,
                    aberturas=[{"tipo": "porta", "inicio": 150, "largura": 800}],
                    livre_baixo=[[950, 3600]],
                    livre_alto=[[950, 3600]],
                ),
                _parede(
                    "B",
                    3300,
                    aberturas=[{"tipo": "janela", "inicio": 1050, "largura": 1200}],
                    livre_alto=[[0, 1050], [2250, 3300]],
                ),
                _parede("C", 3600, pontos=["tomada"]),
                _parede("D", 3300),
            ],
        },  # fmt: skip
        "respostas": {
            "precisa": ["Guarda-roupa", "Cama com cabeceira", "Estante", "Painel de TV"],
            "prioridade": "visual",
            "preferencias": "tv de 50 polegadas, estante deve ficar na parede da porta, cama de "
            "casal, guarda roupa com as portas do meio de vidro, led amarelo",
        },
    },
}


def _registro(modelo: str) -> SimpleNamespace:
    """Registro em memória no lugar do da tabela, só para somar tokens."""
    return SimpleNamespace(modelo=modelo, tokens_entrada=0, tokens_saida=0, resultado="ok")


def _custo(modelo: str, entrada: int, saida: int) -> float:
    """Custo em dólares pela tabela de preços (0 para modelo fora dela)."""
    pe, ps = PRECOS.get(modelo, (0.0, 0.0))
    return (entrada * pe + saida * ps) / 1_000_000


def _medir(cliente: Anthropic, modelo: str, instrucoes: str, texto: str, formato, tokens: int):
    """Uma chamada com o tempo, os tokens e o erro, se houver."""
    reg, inicio = _registro(modelo), time.monotonic()
    esforco = ia.ESFORCO_ARRANJO if formato is ArranjoIa else ia.ESFORCO_MOVEL
    try:
        saida, erro = ia._chamar(cliente, instrucoes, texto, formato, reg, tokens, esforco), ""
    except (APIError, ValidationError, ValueError) as falha:
        saida, erro = None, f"{ia.motivo_da_falha(falha)} {str(falha)[:300]}"
    segundos = time.monotonic() - inicio
    custo = _custo(modelo, reg.tokens_entrada, reg.tokens_saida)
    return saida, {
        "segundos": round(segundos, 1), "entrada": reg.tokens_entrada,
        "saida": reg.tokens_saida, "custo": round(custo, 4), "erro": erro,
    }  # fmt: skip


def _arranjo(cliente: Anthropic, modelo: str, base: dict) -> tuple[Any, dict, list[str]]:
    """Arranjo como o front pede: uma tentativa e, com avisos, uma correção."""
    pedido = PedidoArranjo.model_validate(base)
    texto = ia.mensagem_arranjo(pedido, ESTILO.contexto, "")
    arranjo, medida = _medir(
        cliente, modelo, ia.INSTRUCOES_ARRANJO, texto, ArranjoIa, ia.TOKENS_ARRANJO
    )
    if arranjo is None:
        return None, medida, []
    arranjo, descartados = conferir_arranjo(pedido.planta, arranjo)
    descartados += itens_faltando(pedido.respostas.precisa, arranjo)
    avisos = descartados + avaliar(base["planta"], _volumes(arranjo))["avisos"]
    medida["avisos_1a"] = avisos
    if not avisos:
        return arranjo, medida, []
    pedido = PedidoArranjo.model_validate(base | {"anterior": arranjo, "avisos": avisos[:20]})
    texto = ia.mensagem_arranjo(pedido, ESTILO.contexto, "")
    corrigido, med2 = _medir(
        cliente, modelo, ia.INSTRUCOES_ARRANJO, texto, ArranjoIa, ia.TOKENS_ARRANJO
    )
    medida |= {k: round(medida[k] + med2[k], 4) for k in ("segundos", "entrada", "saida", "custo")}
    medida["correcao_s"] = med2["segundos"]
    if corrigido is None:
        return arranjo, medida, descartados
    corrigido, descartados = conferir_arranjo(pedido.planta, corrigido)
    descartados += itens_faltando(pedido.respostas.precisa, corrigido)
    return corrigido, medida, descartados


def _volumes(arranjo: ArranjoIa) -> list[dict]:
    """Móveis do arranjo como dicionários, para a conferência das regras gerais."""
    return [m.model_dump(mode="json") for m in arranjo.moveis]


def rodar(cliente: Anthropic, tipo: str, modelo_arranjo: str, modelo_movel: str) -> dict:
    """Arranjo de um cômodo de teste e todos os móveis em paralelo, como o front faz."""
    estilo, comodo = ESCOLHA["estilo"], COMODOS[tipo]
    respostas = comodo["respostas"] | {"nivel": ESCOLHA["nivel"]}
    base = {"tipo": tipo, "estilo": estilo, **comodo, "respostas": respostas}
    arranjo, medida, descartados = _arranjo(cliente, modelo_arranjo, base)
    resultado = {"tipo": tipo, "arranjo": medida, "moveis": [], "descartados": descartados}
    if arranjo is None:
        return resultado
    resultado["qualidade"] = avaliar(base["planta"], _volumes(arranjo))
    pedido_movel = PedidoComposicao.model_validate(base)

    def montar(indice: int) -> dict:
        """Monta um móvel e confere; com problemas, pede até 2 correções, como o front."""
        movel, anterior, avisos, total = arranjo.moveis[indice], None, [], {}
        for _ in range(ia.COMPOSICOES_POR_MOVEL):
            pedido = pedido_movel.model_copy(update={"anterior": anterior, "avisos": avisos})
            texto = ia.mensagem_movel(pedido, arranjo, indice, estilo.contexto, "")
            comp, med = _medir(
                cliente, modelo_movel, ia.INSTRUCOES_MOVEL, texto, ComposicaoCompactaIa,
                ia.TOKENS_MOVEL,
            )  # fmt: skip
            for k in ("segundos", "entrada", "saida", "custo"):
                total[k] = round(total.get(k, 0) + med[k], 4)
            total["erro"], total["rodadas"] = med["erro"], total.get("rodadas", 0) + 1
            if comp is None:
                break
            total["compacta"] = comp.model_dump(mode="json")
            comp, descartados = expandir(comp)
            comp, cortes = ao_nivel(comp, ESCOLHA["nivel"])
            elementos, problemas = conferir_movel(movel, comp, estilo)
            problemas += conferir_tv(movel, comp, ia._polegadas(pedido_movel))
            problemas += conferir_riqueza(movel, comp, ESCOLHA["nivel"])
            problemas = descartados + cortes + problemas
            total["acabamentos"] = _caros(comp)
            total |= {"elementos": len(elementos), "problemas": problemas}
            total["composicao"] = comp.model_dump(mode="json")
            if not problemas:
                break
            anterior, avisos = comp, [p[:200] for p in problemas[:20]]
        return {"nome": movel.nome, "volume": movel.model_dump(mode="json"), **total}

    with ThreadPoolExecutor(max_workers=len(arranjo.moveis) or 1) as grupo:
        resultado["moveis"] = list(grupo.map(montar, range(len(arranjo.moveis))))
    return resultado


def _caros(comp: ComposicaoIa) -> dict:
    """Conta os acabamentos caros da montagem: vidro, metalon, barras, LED e personalidade."""
    conta = {"vidro": 0, "metalon": 0, "barra": 0, "led": 0, "personalidade": 0}
    for el in comp.elementos:
        conta["metalon"] += el.tipo == "metalon"
        conta["barra"] += el.tipo == "barra"
        conta["led"] += bool(getattr(el, "led", False))
        conta["personalidade"] += bool(getattr(el, "personalidade", False))
        vidros = (getattr(el, "folha", ""), getattr(el, "miolo", ""))
        conta["vidro"] += "vidro" in vidros or bool(getattr(el, "prateleira_de_vidro", False))
    return conta


def _resumo(r: dict) -> None:
    """Imprime uma linha por chamada."""
    a = r["arranjo"]
    cabeca = f"{a['segundos']} s, {a['saida']} tok, US$ {a['custo']} {a['erro']}"
    print(f"\n== {r['tipo']}: arranjo {cabeca}")
    for m in r["moveis"]:
        ok = f"{m.get('elementos', 0)} el., {len(m.get('problemas', []))} problemas"
        print(f"   {m['nome'][:30]:30} {m['segundos']:5} s {m['saida']:6} tok  {ok}  {m['erro']}")
    caros = {}
    for m in r["moveis"]:
        for k, v in m.get("acabamentos", {}).items():
            caros[k] = caros.get(k, 0) + v
    print(f"   acabamentos: {caros}")
    q = r.get("qualidade", {})
    regras = sum(1 for m in r["moveis"] if not m.get("elementos"))
    avisos_1a, correcao = len(a.get("avisos_1a", [])), a.get("correcao_s", 0)
    print(f"   1a tentativa: {avisos_1a} avisos; correção {correcao} s")
    print(
        f"   final: {q.get('avisos')}; parede aproveitada {q.get('aproveitamento')}; "
        f"descartados {len(r['descartados'])}; móveis pelas regras {regras}"
    )
    total = a["custo"] + sum(m["custo"] for m in r["moveis"])
    pior = a["segundos"] + max((m["segundos"] for m in r["moveis"]), default=0)
    print(f"   total US$ {total:.4f}; tempo do pedido (arranjo + móvel mais lento) {pior:.1f} s")


def main() -> None:
    """Lê os argumentos, roda os cômodos pedidos e imprime (e grava) o resultado."""
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--arranjo", default="claude-sonnet-5-5")
    args.add_argument("--movel", default="claude-sonnet-5-5")
    args.add_argument("--comodos", nargs="*", default=list(COMODOS))
    args.add_argument("--timeout", type=float, default=300.0)
    args.add_argument("--json", default="")
    args.add_argument("--esforco-arranjo", default=ia.ESFORCO_ARRANJO)
    args.add_argument("--esforco-movel", default=ia.ESFORCO_MOVEL)
    args.add_argument("--estilo", choices=list(ESTILOS), default="claro")
    args.add_argument("--nivel", choices=list(ia.NIVEIS), default="intermediario")
    opcoes = args.parse_args()
    ESCOLHA.update(estilo=ESTILOS[opcoes.estilo], nivel=opcoes.nivel)
    ia.ESFORCO_ARRANJO, ia.ESFORCO_MOVEL = opcoes.esforco_arranjo, opcoes.esforco_movel
    chave = os.environ.get("PPLANEJADOS_IA_CHAVE") or os.environ.get("ANTHROPIC_API_KEY")
    if not chave:
        raise SystemExit("Sem chave: defina PPLANEJADOS_IA_CHAVE no ambiente.")
    cliente = Anthropic(api_key=chave, base_url=API_OFICIAL, timeout=opcoes.timeout, max_retries=0)
    resultados = []
    for tipo in opcoes.comodos:
        resultados.append(rodar(cliente, tipo, opcoes.arranjo, opcoes.movel))
        _resumo(resultados[-1])
    if opcoes.json:
        with open(opcoes.json, "w", encoding="utf-8") as arquivo:
            json.dump(resultados, arquivo, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
