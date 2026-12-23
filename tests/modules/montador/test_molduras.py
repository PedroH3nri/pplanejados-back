"""Modelos de moldura: contrato, cadastro, custo, miolo e etiqueta iguais aos do front."""

import pytest
from pydantic import ValidationError

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.catalogo import MOLDURAS_PADRAO, com_molduras, molduras_por_id
from app.modules.montador.services.geometria import pecas_do_elemento
from app.modules.montador.services.producao import descrever_moldura, usinagem

MOLDURA = {
    "id": "palito-40",
    "nome": "Palito 40",
    "desenho": "quadro",
    "larg": 40,
    "prof": 3,
    "usinagem": 44,
    "pintar": False,
    "codigo": "MD-P40",
}


def caixa(**o):
    """Caixa 800 × 700 × 350 com duas portas de chapa e moldura."""
    base = {"id": "e1", "tipo": "caixa", "L": 800, "A": 700, "P": 350, "e": 18, "N": 1, "n": 2,
            "cfgPortas": [{"dob": 2}, {"dob": 2}], "frente": "shaker"}  # fmt: skip
    return base | o


def projeto(*elementos):
    """Projeto de teste com os elementos dados."""
    return Projeto.model_validate({"nome": "Teste", "elementos": list(elementos)})


def linhas(p, molduras=None):
    """Nomes e preços unitários das linhas de custo."""
    c = calcular(PedidoCalculo(projeto=p, usarEstoque=False), molduras=molduras)
    return {ln.nome: ln.unit for ln in c.linhas}


def test_projeto_aceita_campos_do_montador_novo():
    """Papéis do Montar móvel, componente, bloco e modelo de moldura passam no contrato."""
    chapas = [
        {
            "id": f"e{i}",
            "tipo": "painel",
            "orient": o,
            "L": 600,
            "A": 700,
            "P": 500,
            "e": 18,
            "papel": p,
            "comp": "c1",
            "bloco": "be1",
        }  # fmt: skip
        for i, (p, o) in enumerate(
            [("lateral", "lateral"), ("base", "horizontal"), ("tampo", "horizontal")], 2
        )
    ]
    rodape = chapas[0] | {"id": "e9", "papel": "rodape", "orient": "vertical"}
    p = projeto(caixa(molModelo="arco"), *chapas, rodape)
    assert p.elementos[0].moldura_modelo == "arco"
    assert p.elementos[1].componente == "c1" and p.elementos[1].bloco == "be1"


@pytest.mark.parametrize("campo", [{"comp": "C 1"}, {"molModelo": "<b>"}, {"bloco": ""}])
def test_projeto_recusa_identificador_invalido(campo):
    """Componente, bloco e modelo seguem o formato curto de identificador."""
    with pytest.raises(ValidationError):
        projeto(caixa(**campo))


def test_custo_usa_a_usinagem_do_modelo_e_so_pinta_se_o_modelo_pinta():
    """Ripado cobra 70 por frente e pinta; modelo sem pintura não leva a linha de pintura."""
    rip = linhas(projeto(caixa(molModelo="ripado-vertical")))
    assert rip["Moldura Ripado vertical fresada (Caixa em chapa)"] == 70
    assert "Pintura PU das frentes com moldura (2 faces e bordas)" in rip
    proprio = {**molduras_por_id(), "palito-40": MOLDURAS_PADRAO[0].model_validate(MOLDURA)}
    sem = linhas(projeto(caixa(molModelo="palito-40")), proprio)
    assert sem["Moldura Palito 40 fresada (Caixa em chapa)"] == 44
    assert "Pintura PU das frentes com moldura (2 faces e bordas)" not in sem


def test_frente_sem_modelo_continua_no_shaker_antigo():
    """Móvel antigo: usinagem de 38 com a largura guardada no próprio móvel."""
    antigo = linhas(projeto(caixa(molLarg=80)))
    assert antigo["Moldura shaker 80 mm fresada (Caixa em chapa)"] == 38


def test_miolo_so_quando_o_modelo_aceita_e_na_largura_do_modelo():
    """Quadro duplo não leva miolo; shaker fino monta as réguas com 35 mm."""
    duplo = projeto(caixa(molModelo="quadro-duplo", molMiolo="palhinha")).elementos[0]
    assert not [p for p in pecas_do_elemento(duplo) if p.miolo]
    fino = projeto(caixa(molModelo="shaker-fino", molMiolo="palhinha")).elementos[0]
    reguas = [p for p in pecas_do_elemento(fino) if p.g == "quadro-porta"]
    assert reguas and min(p.x1 - p.x0 for p in reguas) == 35


def test_copia_do_modelo_congela_e_o_cadastro_atualiza():
    """Sem cadastro a cópia guardada vale; com o cadastro, o modelo de hoje entra no lugar."""
    hoje = MOLDURAS_PADRAO[0].model_validate(MOLDURA)
    velho = hoje.model_copy(update={"usinagem": 10})
    p = projeto(caixa(molModelo="palito-40"))
    congelado = com_molduras(p, {"palito-40": velho})
    assert com_molduras(congelado, None).elementos[0].modelo_moldura.usinagem == 10
    assert com_molduras(congelado, {"palito-40": hoje}).elementos[0].modelo_moldura.usinagem == 44


def test_etiqueta_descreve_a_moldura_como_o_front():
    """Mesmo texto do descreverMoldura do front."""
    por_id = molduras_por_id()
    assert descrever_moldura(por_id["arco"]) == (
        "Moldura em arco: quadro 60 mm, arco no topo, perfil reto, rebaixo 4 mm · pintar"
    )
    assert descrever_moldura(por_id["frisos-horizontais"]) == (
        "Frisos horizontais: canais de 6 mm a cada 120 mm (horizontais), rebaixo 3 mm · pintar"
    )
    el = projeto(caixa(molModelo="quadro-duplo")).elementos[0]
    porta = next(p for p in pecas_do_elemento(el) if p.g == "porta")
    assert "moldura Quadro duplo com filete: quadro 55 mm + filete 10 mm a 25 mm" in usinagem(
        el, porta
    )


def test_marceneiro_cadastra_moldura_e_vendas_so_le(client, auth):
    """Quem edita cadastros grava; vendas só lista."""
    r = client.put(
        "/montador/cadastros/molduras/palito-40", json=MOLDURA, headers=auth("marceneiro")
    )
    assert r.status_code == 200, r.text
    assert r.json()["usinagem"] == 44 and r.json()["ativo"]
    h = auth("vendas")
    ids = {m["id"] for m in client.get("/montador/cadastros/molduras", headers=h).json()}
    assert "palito-40" in ids
    r = client.put("/montador/cadastros/molduras/palito-40", json=MOLDURA, headers=h)
    assert r.status_code == 403


@pytest.mark.parametrize(
    ("rota", "mudanca"),
    [
        ("palito-40", {"codigo": "<script>"}),
        ("palito-40", {"desenho": "estrela"}),
        ("palito-40", {"larg": 900}),
        ("palito-40", {"extra": 1}),
        ("outra", {}),
    ],
)
def test_moldura_invalida_nao_entra(client, auth, rota, mudanca):
    """Código com tags, desenho desconhecido, medida fora do limite, campo a mais ou id trocado."""
    corpo = MOLDURA | mudanca
    r = client.put(f"/montador/cadastros/molduras/{rota}", json=corpo, headers=auth("gerente"))
    assert r.status_code == 422
