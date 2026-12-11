"""Avaliação de design da IA: 12 cômodos pelo serviço de verdade, com nota, tempo e custo.

Roda o mesmo caminho do sistema (conceito, arranjo com correções, cada móvel com correções e a
rubrica de design), num banco SQLite temporário, e grava um JSON por modo e um resumo. Gasta
crédito de API: a chave vem de PPLANEJADOS_IA_CHAVE.

    PYTHONPATH=. uv run python scripts/avaliacao_design.py --modo sem_conceito --saida pasta/
    PYTHONPATH=. uv run python scripts/avaliacao_design.py --modo conceito \
        --modelo-conceito claude-opus-5-5 --saida pasta/
    PYTHONPATH=. uv run python scripts/avaliacao_design.py --resumo pasta/

Um modo por processo, porque o modo troca configurações globais do serviço.
"""

import argparse
import json
import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from anthropic import Anthropic
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.modules.registro_modelos  # noqa: F401
from app.core.banco import Base
from app.core.config import settings
from app.modules.montador.dtos.geracao_ia import PedidoArranjo, PedidoComposicao
from app.modules.montador.models.geracao_ia import MontadorLicaoEstilo
from app.modules.montador.services import geracao_ia as ia
from app.modules.usuarios.models import Perfil, Usuario

API_OFICIAL = "https://api.anthropic.com"
PRECOS = {  # US$ por milhão: entrada, saída, cache lido; gravar no cache custa 1,25x a entrada
    "claude-sonnet-5-5": (2.0, 10.0, 0.10),
    "claude-opus-5-5": (4.0, 20.0, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}


def _parede(letra: str, comprimento: int, aberturas: list, pontos: list, geo: tuple) -> dict:
    """Parede com trechos livres descontando as aberturas e a geometria do front."""
    baixo = [a for a in aberturas if a[0] in {"porta", "correr", "vao"}]
    origem, direcao, dentro = geo
    return {
        "letra": letra, "comprimento": comprimento, "diagonal": False, "pontos": pontos,
        "aberturas": [{"tipo": t, "inicio": i, "largura": w} for t, i, w in aberturas],
        "livre_baixo": _livre(comprimento, baixo), "livre_alto": _livre(comprimento, aberturas),
        "origem": origem, "direcao": direcao, "para_dentro": dentro,
    }  # fmt: skip


def _livre(comprimento: int, aberturas: list) -> list[list[int]]:
    """Trechos da parede fora das aberturas dadas."""
    faixas, inicio = [], 0
    for _, i, w in sorted(aberturas, key=lambda a: a[1]):
        if i > inicio:
            faixas.append([inicio, i])
        inicio = max(inicio, i + w)
    if inicio < comprimento:
        faixas.append([inicio, comprimento])
    return faixas


def planta(largura: int, fundo: int, pe: int = 2700, aberturas=None, pontos=None) -> dict:
    """Cômodo retangular A-B-C-D no sentido anti-horário, como o front desenha."""
    aberturas, pontos = aberturas or {}, pontos or {}
    geos = {
        "A": ((0, 0), (1, 0), (0, 1)),
        "B": ((largura, 0), (0, 1), (-1, 0)),
        "C": ((largura, fundo), (-1, 0), (0, -1)),
        "D": ((0, fundo), (0, -1), (1, 0)),
    }
    medidas = {"A": largura, "B": fundo, "C": largura, "D": fundo}
    paredes = [
        _parede(p, medidas[p], aberturas.get(p, []), pontos.get(p, []), geos[p]) for p in "ABCD"
    ]
    return {"pe_direito": pe, "paredes": paredes}


def _caso(nome, tipo, estilo, nivel, plant, precisa, prioridade="visual", pref="") -> dict:
    """Um cômodo de teste com estilo, nível e respostas."""
    return {
        "nome": nome, "tipo": tipo, "estilo": estilo, "nivel": nivel, "planta": plant,
        "respostas": {"precisa": precisa, "prioridade": prioridade, "preferencias": pref,
                      "nivel": nivel},
    }  # fmt: skip


PORTA = "porta"
CASOS = [
    _caso("quarto_casal", "quarto_casal", "claro", "intermediario",
          planta(3500, 4000, aberturas={"B": [("janela", 1400, 1200)], "C": [(PORTA, 200, 800)]},
                 pontos={"A": ["tomada"]}),
          ["Guarda-roupa", "Cabeceira", "Criados-mudos", "Painel de TV"], "guardar",
          "Portas de correr no guarda-roupa."),
    _caso("cozinha", "cozinha", "claro", "alto",
          planta(3200, 2800, 2600, {"C": [(PORTA, 1200, 900)], "D": [("janela", 900, 1000)]},
                 {"A": ["agua", "esgoto", "tomada"], "B": ["gas", "tomada"]}),
          ["Balcão com pia", "Aéreos", "Torre quente (forno e micro)", "Adega"]),
    _caso("quarto_solteiro", "quarto_solteiro", "claro", "economico",
          planta(3000, 2800, 2600, {"B": [("janela", 900, 1000)], "C": [(PORTA, 2100, 800)]},
                 {"A": ["tomada"]}),
          ["Guarda-roupa", "Cama com cabeceira", "Escrivaninha", "Painel de TV"], "guardar"),
    _caso("home_office", "home_office", "industrial", "intermediario",
          planta(3200, 2600, aberturas={"B": [("janela", 700, 1200)], "C": [(PORTA, 200, 800)]},
                 pontos={"A": ["tomada"]}),
          ["Escrivaninha", "Estante", "Armário com portas"], "visual",
          "Escrivaninha de frente para a janela."),
    _caso("sala_industrial", "sala", "industrial", "alto",
          planta(4500, 3800, aberturas={"C": [("correr", 1000, 2000)], "D": [(PORTA, 2800, 900)]},
                 pontos={"A": ["tomada"]}),
          ["Painel de TV", "Rack", "Bar ou adega"], "visual", "Painel ripado."),
    _caso("quarto_industrial", "quarto_solteiro", "industrial", "intermediario",
          planta(3600, 3300, aberturas={"A": [(PORTA, 150, 800)], "B": [("janela", 1050, 1200)]},
                 pontos={"C": ["tomada"]}),
          ["Guarda-roupa", "Cama com cabeceira", "Estante", "Painel de TV"], "visual",
          "tv de 50 polegadas, cama de casal, guarda roupa com as portas do meio de vidro, "
          "led amarelo"),
    _caso("quarto_infantil", "quarto_infantil", "claro", "intermediario",
          planta(3000, 3000, aberturas={"B": [("janela", 1000, 1000)], "C": [(PORTA, 200, 800)]},
                 pontos={"A": ["tomada"]}),
          ["Cama com cabeceira", "Guarda-roupa", "Escrivaninha", "Nichos para brinquedos"],
          "guardar"),
    _caso("closet", "closet", "claro", "alto",
          planta(2400, 2800, aberturas={"A": [(PORTA, 100, 800)]}),
          ["Cabideiros", "Gaveteiro", "Sapateira", "Espelho"], "guardar"),
    _caso("banheiro", "banheiro", "claro", "intermediario",
          planta(2000, 2600, 2600, {"D": [(PORTA, 200, 700)], "C": [("janela", 800, 600)]},
                 {"B": ["agua", "esgoto", "tomada"]}),
          ["Gabinete com cuba", "Espelheira", "Nicho"]),
    _caso("lavanderia", "lavanderia", "industrial", "economico",
          planta(1800, 2400, 2600, {"C": [(PORTA, 1000, 800)]}, {"A": ["agua", "esgoto"]}),
          ["Tanque com gabinete", "Armário de limpeza", "Espaço para máquina de lavar"],
          "guardar"),
    _caso("area_gourmet", "area_gourmet", "industrial", "alto",
          planta(4000, 3000, aberturas={"C": [("correr", 1500, 1800)]},
                 pontos={"A": ["agua", "esgoto", "gas", "tomada"]}),
          ["Bancada com pia e cooktop", "Aéreos", "Adega", "Ilha com banquetas"]),
    _caso("sala_clara", "sala", "claro", "intermediario",
          planta(4200, 3500, aberturas={"B": [("janela", 1200, 1600)], "D": [(PORTA, 200, 900)]},
                 pontos={"A": ["tomada"]}),
          ["Painel de TV", "Rack", "Estante"], "visual", "TV de 65 polegadas."),
]  # fmt: skip


class Medidor:
    """Cliente que repassa as chamadas ao Claude e anota modelo, etapa, tempo e uso."""

    def __init__(self, cliente: Anthropic):
        """Guarda o cliente real e começa sem chamadas."""
        self.cliente, self.chamadas, self.etapa = cliente, [], ""
        self.messages = self

    def parse(self, **kw):
        """Faz a chamada de verdade e anota o que ela gastou."""
        inicio = time.monotonic()
        try:
            resposta = self.cliente.messages.parse(**kw)
        except Exception as erro:
            self.chamadas.append(self._nota(kw, inicio, None, f"{type(erro).__name__}: {erro}"))
            raise
        self.chamadas.append(self._nota(kw, inicio, resposta.usage, resposta.stop_reason))
        return resposta

    def _nota(self, kw: dict, inicio: float, uso, fim: str) -> dict:
        """Uma linha de gasto da chamada."""

        def ler(campo: str) -> int:
            """Campo do uso, zero quando não veio."""
            return getattr(uso, campo, 0) or 0

        return {
            "etapa": self.etapa, "formato": kw["output_format"].__name__, "modelo": kw["model"],
            "segundos": round(time.monotonic() - inicio, 1), "entrada": ler("input_tokens"),
            "cache_lido": ler("cache_read_input_tokens"),
            "cache_gravado": ler("cache_creation_input_tokens"), "saida": ler("output_tokens"),
            "fim": str(fim)[:300],
        }  # fmt: skip


def custo(chamada: dict) -> float:
    """Custo em dólares de uma chamada pela tabela de preços."""
    pe, ps, pl = PRECOS.get(chamada["modelo"], (0.0, 0.0, 0.0))
    entrada = chamada["entrada"] * pe + chamada["cache_gravado"] * pe * 1.25
    return (entrada + chamada["cache_lido"] * pl + chamada["saida"] * ps) / 1_000_000


CADERNO: list[dict] = []


def _licoes_do_caderno(estilo: str) -> list[MontadorLicaoEstilo]:
    """Lições ativas do caderno da rodada anterior para o estilo, como no banco do sistema."""
    return [
        MontadorLicaoEstilo(estilo_id=estilo, texto=li["texto"], estado="ativa", vezes=li["vezes"])
        for li in CADERNO
        if li["estilo"] == estilo and li["estado"] == "ativa"
    ]


def rodar_caso(caso: dict, chave: str, pasta_banco: str) -> dict:
    """Um cômodo de ponta a ponta pelo serviço, móveis em sequência, com tempos por etapa."""
    engine = create_engine(f"sqlite:///{pasta_banco}/{caso['nome']}.db")
    Base.metadata.create_all(engine)
    sessao = sessionmaker(engine, expire_on_commit=False)()
    usuario = Usuario(nome="Bancada", email=f"{caso['nome']}@bancada.local",
                      perfil=Perfil.GERENTE, senha_hash="-")  # fmt: skip
    sessao.add(usuario)
    sessao.add_all(_licoes_do_caderno(caso["estilo"]))
    sessao.commit()
    medidor = Medidor(Anthropic(api_key=chave, base_url=API_OFICIAL,
                                timeout=float(settings.ia_timeout), max_retries=2))  # fmt: skip
    base = {k: caso[k] for k in ("tipo", "planta", "respostas")} | {"estilo": _estilo(caso)}
    pedido = PedidoArranjo.model_validate(base)
    saida = {"caso": caso["nome"], "estilo": caso["estilo"], "nivel": caso["nivel"], "erro": ""}
    inicio = time.monotonic()
    try:
        registro = ia._registro_do_arranjo(sessao, usuario, pedido)
        sessao.commit()
        medidor.etapa = "arranjo"
        resposta = ia.pensar_arranjo(sessao, medidor, usuario, registro, pedido)
        saida["tempo_arranjo"] = round(time.monotonic() - inicio, 1)
        tempos = []
        for indice in range(len(resposta.arranjo.moveis)):
            medidor.etapa, comeco = f"movel_{indice}", time.monotonic()
            try:
                ia.montar_movel(sessao, medidor, usuario, registro.id, indice,
                                PedidoComposicao.model_validate(base))  # fmt: skip
            except ia.IaIndisponivel as erro:
                saida.setdefault("falhas", []).append(str(erro))
            tempos.append(round(time.monotonic() - comeco, 1))
        sessao.refresh(registro)
        saida |= _resultado(registro.plano, tempos)
    except Exception as erro:  # a bancada registra e segue para o próximo cômodo
        saida["erro"] = f"{type(erro).__name__}: {str(erro)[:300]}"
    for chamada in medidor.chamadas:
        chamada["custo"] = round(custo(chamada), 5)
    saida["chamadas"] = medidor.chamadas
    saida["custo"] = round(sum(c["custo"] for c in medidor.chamadas), 4)
    sessao.close()
    return saida


def _estilo(caso: dict):
    """Estilo padrão do sistema pelo id do caso."""
    from app.modules.montador.services.ambientes import ESTILOS_PADRAO

    return next(e for e in ESTILOS_PADRAO if e.id == caso["estilo"]).model_dump(mode="json")


def _resultado(plano: dict, tempos: list[float]) -> dict:
    """O que guardar do pedido: conceito, arranjo, montagens, rubrica e tempo de parede."""
    moveis = plano.get("moveis") or []
    conceito_s = (plano.get("conceito_gasto") or {}).get("segundos", 0)
    return {
        "conceito": plano.get("conceito"),
        "conceito_gasto": plano.get("conceito_gasto"),
        "arranjo": plano.get("arranjo"),
        "avisos_arranjo": plano.get("avisos", []),
        "descartados_arranjo": plano.get("descartados", []),
        "montagens": [
            {
                "estado": m.get("estado"),
                "composicoes": m.get("composicoes"),
                "problemas": (m.get("resposta") or {}).get("problemas", []),
                "composicao": (m.get("resposta") or {}).get("composicao"),
            }
            for m in moveis
        ],  # fmt: skip
        "rubrica": plano.get("rubrica"),
        "tempos_moveis": tempos,
        "tempo_conceito": conceito_s,
    }


def tempo_de_parede(r: dict) -> float:
    """Tempo que o vendedor espera: conceito e arranjo, mais o móvel mais lento (em paralelo)."""
    return round(r.get("tempo_arranjo", 0) + max(r.get("tempos_moveis") or [0]), 1)


def rodar_modo(modo: str, modelo_conceito: str, pasta: Path, casos: list[str], grupos: int):
    """Configura o modo, roda os cômodos em paralelo e grava o JSON do modo."""
    chave = os.environ.get("PPLANEJADOS_IA_CHAVE")
    if not chave:
        raise SystemExit("Sem chave: defina PPLANEJADOS_IA_CHAVE no ambiente.")
    settings.ia_limite_dia = 1000
    settings.ia_modelo_conceito = modelo_conceito
    if modo == "sem_conceito":
        ia._conceito_do_pedido = lambda *a, **k: None
    escolhidos = [c for c in CASOS if not casos or c["nome"] in casos]
    trava, feitos = threading.Lock(), []
    with tempfile.TemporaryDirectory() as banco, ThreadPoolExecutor(grupos) as grupo:

        def um(caso: dict) -> dict:
            """Roda um cômodo e mostra a linha dele assim que termina."""
            r = rodar_caso(caso, chave, banco)
            with trava:
                feitos.append(r)
                nota = (r.get("rubrica") or {}).get("nota")
                print(f"[{modo}] {r['caso']}: nota {nota}, {tempo_de_parede(r)} s, "
                      f"US$ {r['custo']} {r['erro']}", flush=True)  # fmt: skip
            return r

        resultados = list(grupo.map(um, escolhidos))
    rotulo = f"{modo}-{modelo_conceito or settings.ia_modelo}" if modo == "conceito" else modo
    destino = pasta / f"{rotulo}.json"
    destino.write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Gravado {destino}")


def resumo(pasta: Path) -> str:
    """Tabela em Markdown comparando os modos gravados na pasta."""
    modos = {
        p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(pasta.glob("*.json"))
    }
    linhas = ["| Cômodo | " + " | ".join(modos) + " |", "|---" * (len(modos) + 1) + "|"]
    casos = [c["nome"] for c in CASOS]
    por_caso = {m: {r["caso"]: r for r in rs} for m, rs in modos.items()}
    for caso in casos:
        celulas = []
        for modo in modos:
            r = por_caso[modo].get(caso)
            nota = ((r or {}).get("rubrica") or {}).get("nota", "–")
            celulas.append(
                f"{nota} · {tempo_de_parede(r or {})} s · US$ {(r or {}).get('custo', 0)}"
            )
        linhas.append(f"| {caso} | " + " | ".join(celulas) + " |")
    linhas.append("")
    for modo, rs in modos.items():
        notas = [r["rubrica"]["nota"] for r in rs if r.get("rubrica")]
        tempos = [tempo_de_parede(r) for r in rs]
        custos = [r.get("custo", 0) for r in rs]
        crit = {}
        for r in rs:
            for nome, c in ((r.get("rubrica") or {}).get("criterios") or {}).items():
                crit.setdefault(nome, []).append(c["nota"])
        medias = ", ".join(f"{n} {sum(v) / len(v):.0f}" for n, v in crit.items())
        linhas.append(
            f"- **{modo}**: nota média {sum(notas) / max(len(notas), 1):.1f} "
            f"({len(notas)}/{len(rs)} completos), tempo médio {sum(tempos) / len(tempos):.0f} s "
            f"(máx {max(tempos):.0f}), custo médio US$ {sum(custos) / len(custos):.3f}. {medias}"
        )
    return "\n".join(linhas)


def main() -> None:
    """Lê os argumentos e roda um modo ou monta o resumo."""
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--modo", choices=["sem_conceito", "conceito"])
    args.add_argument("--modelo-conceito", default="")
    args.add_argument("--saida", default="avaliacao-design")
    args.add_argument("--casos", nargs="*", default=[])
    args.add_argument("--grupos", type=int, default=6)
    args.add_argument("--resumo", default="")
    args.add_argument("--caderno", default="", help="JSON com as lições da rodada anterior")
    opcoes = args.parse_args()
    if opcoes.caderno:
        CADERNO.extend(json.loads(Path(opcoes.caderno).read_text(encoding="utf-8")))
    if opcoes.resumo:
        print(resumo(Path(opcoes.resumo)))
        return
    pasta = Path(opcoes.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    rodar_modo(opcoes.modo, opcoes.modelo_conceito, pasta, opcoes.casos, opcoes.grupos)


if __name__ == "__main__":
    main()
