"""Lava-louças de embutir: frente de MDF no corte, no custo e na produção, sem corpo de chapa."""

import pytest
from pydantic import ValidationError

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.exportacao import malhas
from app.modules.montador.services.producao import producao


def projeto(*extras, **o):
    """Projeto com a lava-louças de 600 × 860 × 600 e rodapé de 100, mais outros elementos."""
    base = {
        "id": "e1",
        "tipo": "caixa",
        "embutido": "lavalouca",
        "medidaTotal": True,
        "L": 600,
        "A": 860,
        "P": 600,
        "e": 18,
        "R": 100,
        "n": 1,
    }
    dados = {"nome": "Teste", "elementos": [base | o, *extras]}
    return Projeto.model_validate(dados)


def calculo(p):
    """Calcula o projeto com os parâmetros padrão."""
    return calcular(PedidoCalculo(projeto=p))


def test_so_a_frente_e_o_rodape_vao_para_o_corte():
    """A máquina é comprada pronta: a marcenaria corta a frente e o rodapé."""
    c = calculo(projeto())
    assert [(p.nome, p.c, p.l) for p in c.pecas] == [("Rodapé 1", 600, 100), ("Porta 1", 756, 596)]
    assert {p.el_nome for p in c.pecas} == {"Lava-louças embutida"}


def test_custo_sem_ferragem_de_caixa():
    """Leva puxador, mas nem dobradiça, nem parafuso de estrutura, nem grampo de fundo."""
    nomes = " ".join(f.nome for f in calculo(projeto()).ferragens)
    assert "Puxador" in nomes
    assert not any(t in nomes for t in ("Dobradiça", "estrutura", "Grampo", "Suporte"))


def test_producao_diz_como_prender_a_frente():
    """A etiqueta da frente pede o gabarito e a montagem não lista a máquina."""
    p = projeto()
    s = producao(p, calculo(p))
    assert [e.usinagem for e in s.etiquetas if e.nome == "Porta 1"] == [
        "furação pelo gabarito da lava-louças"
    ]
    assert not any(i.startswith("ap-") for m in s.montagem for i in m.ids)


def test_nome_nao_entra_na_conta_das_caixas():
    """Uma caixa ao lado continua "Caixa em chapa", sem número."""
    outra = {"id": "e2", "tipo": "caixa", "x": 600, "L": 600, "A": 860, "P": 600, "e": 18}
    assert {p.el_nome for p in calculo(projeto(outra)).pecas} == {
        "Lava-louças embutida",
        "Caixa em chapa",
    }


def test_ar_mostra_a_frente_sem_a_maquina():
    """O modelo da AR leva rodapé, frente e puxador."""
    assert sum(len(m.caixas) for m in malhas(projeto())) == 3


@pytest.mark.parametrize(
    "o", [{"n": 2}, {"L": 700}, {"A": 700}, {"N": 1}, {"P": 400}, {"raio": 50}, {"abertura": "x"}]
)
def test_medidas_que_nao_servem_sao_recusadas(o):
    """O vão precisa receber a máquina e a frente é uma só."""
    with pytest.raises(ValidationError):
        projeto(**o)
