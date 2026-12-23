"""Lista de corte, ferragens, custo e preço do montador."""

import json
from pathlib import Path

import pytest

from app.modules.montador.dtos.calculo import ParametrosCusto, PedidoCalculo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.corte import ESTOQUE_EXEMPLO, lista_de_corte
from app.modules.montador.services.exemplos import exemplos

CASOS = json.loads((Path(__file__).parent / "casos" / "calculo.json").read_text())


def projeto(*elementos, ov=None):
    """Projeto de teste com os elementos dados."""
    return Projeto.model_validate({"nome": "Teste", "elementos": list(elementos), "ov": ov or {}})


def caixa(**o):
    """Caixa 800 × 700 × 500 com uma prateleira e fundo, sem portas."""
    base = {"id": "e1", "tipo": "caixa", "L": 800, "A": 700, "P": 500, "e": 18, "N": 1, "n": 0}
    return base | o


def calc(p, **par):
    """Calcula sem estoque, com os parâmetros dados."""
    return calcular(PedidoCalculo(projeto=p, usarEstoque=False, parametros=par))


def linha(c, nome):
    """Linha do custo pelo começo do nome."""
    return next(ln for ln in c.linhas if ln.nome.startswith(nome))


@pytest.mark.parametrize("caso", CASOS["casos"], ids=[c["nome"] for c in CASOS["casos"]])
def test_calculo_igual_ao_caso_compartilhado(caso):
    """O mesmo projeto dá o mesmo plano e o mesmo custo (o front confere o mesmo arquivo)."""
    p = exemplos()[caso["exemplo"]] if "exemplo" in caso else caso["projeto"]
    pedido = PedidoCalculo(
        projeto=p,
        estoque=CASOS["estoque"],
        usarEstoque=caso["usarEstoque"],
        parametros=caso["parametros"],
    )
    saida = json.loads(json.dumps(calcular(pedido).model_dump(by_alias=True)))
    assert saida == caso["saida"]


def test_lista_de_corte_da_caixa():
    """Caixa simples: 2 laterais, base, tampo, prateleira na frente do fundo e fundo no canal."""
    pecas = lista_de_corte(projeto(caixa()))
    assert [(p.nome, p.c, p.l, p.esp, p.mat) for p in pecas] == [
        ("Lateral 1", 700, 500, 18, "mdf"),
        ("Lateral 2", 700, 500, 18, "mdf"),
        ("Base", 764, 500, 18, "mdf"),
        ("Tampo", 764, 500, 18, "mdf"),
        ("Prateleira 1", 762, 467, 18, "mdf"),
        ("Fundo 1", 780, 680, 3, "hdf"),
    ]
    assert [p.n for p in pecas] == [1, 2, 3, 4, 5, 6]
    assert pecas[0].fita == 700 and pecas[-1].fita == 0


def test_madeirado_nao_gira_no_plano():
    """Peça com textura madeirada não gira (veio); a lisa pode girar."""
    pecas = lista_de_corte(projeto(caixa(), ov={"e1/lateral-1": {"tex": "freijo"}}))
    assert pecas[0].tex == "freijo" and not pecas[0].girar
    assert pecas[1].girar


def test_vidro_metalon_e_ferragem_ficam_fora_do_corte():
    """Só peças em chapa entram na lista de corte."""
    p = projeto(
        caixa(n=1, cfgPortas=[{"lado": "esquerda", "dob": 2, "folha": "vidro"}]),
        {"id": "e2", "tipo": "metalon", "x": 900, "L": 600, "A": 800, "P": 400, "e": 18},
    )
    grupos = {pc.g for pc in lista_de_corte(p)}
    assert "porta" not in grupos and "dobradica" not in grupos and "montante" not in grupos
    assert "prat-met" in grupos


def test_preco_com_margem_e_indicacao_saindo_do_lucro():
    """Preço = custo / (1 − margem); indicação desconta do lucro e baixa a margem final."""
    c = calc(projeto(caixa()), margem=35, indicacao=10)
    assert c.preco.preco == pytest.approx(c.preco.custo / 0.65)
    assert c.preco.indicacao == pytest.approx(c.preco.preco * 0.10)
    assert c.preco.margem_final == pytest.approx(25)
    assert not c.preco.abaixo_minima
    assert calc(projeto(caixa()), margem=30, indicacao=10).preco.abaixo_minima


def test_chapa_nova_e_do_estoque():
    """Sem estoque compra chapa; com estoque paga só a área usada das chapas e retalhos."""
    sem = calc(projeto(caixa()))
    assert linha(sem, "MDF 18 mm · branco (padrão) · chapa nova").qtd == 1
    com = calcular(PedidoCalculo(projeto=projeto(caixa()), estoque=list(ESTOQUE_EXEMPLO)))
    assert not any("chapa nova" in ln.nome and ln.nome.startswith("MDF") for ln in com.linhas)
    assert 0 < linha(com, "MDF 18 mm · branco (padrão) · do estoque").qtd < 1


def test_ferragens_de_portas_e_gavetas():
    """Dobradiças pela configuração, corrediça por gaveta e parafusos estimados."""
    p = projeto(
        caixa(n=2, cfgPortas=[{"dob": 2}, {"dob": 3, "amort": False}]),
        {"id": "e2", "tipo": "gaveteiro", "x": 900, "L": 600, "A": 880, "P": 560, "e": 18,
         "R": 100, "G": 4, "trilho": "oculto"},
    )  # fmt: skip
    c = calc(p)
    f = {i.nome: i.qtd for i in c.ferragens}
    assert f["Dobradiça de caneco 35 mm"] == 5
    assert f["Corrediça oculta com amortecedor 550 mm (par)"] == 4
    assert linha(c, "Dobradiça de caneco com amortecedor").qtd == 2
    assert linha(c, "Dobradiça de caneco sem amortecedor").qtd == 3
    assert linha(c, "Par de trilhos ocultos").total == 4 * 95


def test_porta_sem_dobradica_escolhida_leva_as_da_altura():
    """Caixa de 2.000 mm com rodapé de 100: cada porta de 1.900 leva 4 dobradiças."""
    c = calc(projeto(caixa(A=2000, R=100, n=2)))
    f = {i.nome: i.qtd for i in c.ferragens}
    assert f["Dobradiça de caneco 35 mm"] == 8


def test_cabideiro_avulso_entra_no_corte_das_ferragens_e_no_custo():
    """Tubo oval cortado na medida, 2 suportes e a barra de 3 m no custo."""
    cab = {"id": "e2", "tipo": "cabideiro", "x": 18, "y": 500, "L": 600, "P": 480}
    c = calc(projeto(caixa(), cab))
    f = {i.nome: i.qtd for i in c.ferragens}
    assert f["Tubo oval cromado 30 × 15 mm, corte de 594 mm"] == 1
    assert f["Suporte de tubo oval (flange)"] == 2
    assert linha(c, "Tubo oval cromado 30 × 15 mm (barra de 3 m)").qtd == 1
    assert linha(c, "Suporte de tubo oval (par)").qtd == 1


def test_pedra_com_saia_e_rodabanca():
    """Área da pedra soma rodabanca e saia de 40 mm; espessura 30 custa 30% a mais."""
    tampo = {"id": "e1", "tipo": "painel", "L": 1000, "A": 600, "P": 600, "e": 30,
             "orient": "horizontal", "mat": "pedra", "pedra": "carrara", "borda": "saia",
             "rodabanca": 100}  # fmt: skip
    c = calc(projeto(tampo))
    pedra = linha(c, "Mármore Carrara 30 mm, com rodabanca e saia")
    assert pedra.qtd == pytest.approx(0.6 + 0.1 + 0.04)
    assert pedra.unit == pytest.approx(1400 * 1.3)
    assert linha(c, "Acabamento meia-esquadria").qtd == 2.2
    assert c.pecas == []


def test_linhas_iguais_se_somam():
    """O mesmo puxador em dois elementos vira uma linha só."""
    p = projeto(caixa(n=1, puxModelo="alca-160"), caixa(id="e2", x=900, n=2, puxModelo="alca-160"))
    puxadores = [ln for ln in calc(p).linhas if ln.nome.startswith("Alça")]
    assert len(puxadores) == 1 and puxadores[0].qtd == 3


def test_parametros_validados():
    """Margem acima de 90% e valores negativos são recusados."""
    with pytest.raises(ValueError):
        ParametrosCusto(margem=95)
    with pytest.raises(ValueError):
        ParametrosCusto(frete=-1)
