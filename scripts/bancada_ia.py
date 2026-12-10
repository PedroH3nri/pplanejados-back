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

from anthropic import Anthropic, APIError
from pydantic import ValidationError

from app.modules.montador.dtos.ambientes import Estilo
from app.modules.montador.dtos.geracao_ia import (
    ArranjoIa,
    ComposicaoCompactaIa,
    PedidoArranjo,
    PedidoComposicao,
)
from app.modules.montador.services import geracao_ia as ia
from app.modules.montador.services.compacto_ia import expandir
from app.modules.montador.services.conferencia_ia import conferir_arranjo, conferir_movel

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
    try:
        saida, erro = ia._chamar(cliente, instrucoes, texto, formato, reg, tokens), ""
    except (APIError, ValidationError, ValueError) as falha:
        saida, erro = None, ia.motivo_da_falha(falha)
    segundos = time.monotonic() - inicio
    custo = _custo(modelo, reg.tokens_entrada, reg.tokens_saida)
    return saida, {
        "segundos": round(segundos, 1), "entrada": reg.tokens_entrada,
        "saida": reg.tokens_saida, "custo": round(custo, 4), "erro": erro,
    }  # fmt: skip


def rodar(cliente: Anthropic, tipo: str, modelo_arranjo: str, modelo_movel: str) -> dict:
    """Arranjo de um cômodo de teste e todos os móveis em paralelo, como o front faz."""
    base = {"tipo": tipo, "estilo": ESTILO, **COMODOS[tipo]}
    pedido = PedidoArranjo.model_validate(base)
    texto = ia.mensagem_arranjo(pedido, ESTILO.contexto, "")
    arranjo, medida = _medir(
        cliente, modelo_arranjo, ia.INSTRUCOES_ARRANJO, texto, ArranjoIa, ia.TOKENS_ARRANJO
    )
    resultado = {"tipo": tipo, "arranjo": medida, "moveis": []}
    if arranjo is None:
        return resultado
    arranjo, descartados = conferir_arranjo(pedido.planta, arranjo)
    resultado["descartados"] = descartados
    pedido_movel = PedidoComposicao.model_validate(base)

    def montar(indice: int) -> dict:
        """Monta um móvel e confere."""
        movel = arranjo.moveis[indice]
        texto = ia.mensagem_movel(pedido_movel, arranjo, indice, ESTILO.contexto, "")
        comp, med = _medir(
            cliente, modelo_movel, ia.INSTRUCOES_MOVEL, texto, ComposicaoCompactaIa, ia.TOKENS_MOVEL
        )
        if comp is not None:
            med["compacta"] = comp.model_dump(mode="json")
            comp, descartados = expandir(comp)
            elementos, problemas = conferir_movel(movel, comp, ESTILO)
            problemas = descartados + problemas
            med |= {"elementos": len(elementos), "problemas": problemas}
            med["composicao"] = comp.model_dump(mode="json")
        return {"nome": movel.nome, "volume": movel.model_dump(mode="json"), **med}

    with ThreadPoolExecutor(max_workers=len(arranjo.moveis) or 1) as grupo:
        resultado["moveis"] = list(grupo.map(montar, range(len(arranjo.moveis))))
    return resultado


def _resumo(r: dict) -> None:
    """Imprime uma linha por chamada."""
    a = r["arranjo"]
    cabeca = f"{a['segundos']} s, {a['saida']} tok, US$ {a['custo']} {a['erro']}"
    print(f"\n== {r['tipo']}: arranjo {cabeca}")
    for m in r["moveis"]:
        ok = f"{m.get('elementos', 0)} el., {len(m.get('problemas', []))} problemas"
        print(f"   {m['nome'][:30]:30} {m['segundos']:5} s {m['saida']:6} tok  {ok}  {m['erro']}")
    total = a["custo"] + sum(m["custo"] for m in r["moveis"])
    pior = a["segundos"] + max((m["segundos"] for m in r["moveis"]), default=0)
    print(f"   total US$ {total:.4f}; tempo do pedido (arranjo + móvel mais lento) {pior:.1f} s")


def main() -> None:
    """Lê os argumentos, roda os cômodos pedidos e imprime (e grava) o resultado."""
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--arranjo", default="claude-sonnet-5-5")
    args.add_argument("--movel", default="claude-sonnet-5-5")
    args.add_argument("--comodos", nargs="*", default=list(COMODOS))
    args.add_argument("--timeout", type=float, default=120.0)
    args.add_argument("--json", default="")
    opcoes = args.parse_args()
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
