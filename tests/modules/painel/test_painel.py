"""Painel: blocos por ação, números do mês, funil, alertas e agenda da semana."""

import uuid
from datetime import date, timedelta

from sqlalchemy import select

from app.modules.negociacoes.models import Negociacao
from app.modules.painel.services.painel_service import Periodos, brl
from app.modules.vendas.models import Parcela
from app.shared.datas import hoje
from tests.modules.montagens.test_montagens import montagem_pronta
from tests.modules.vendas.test_vendas import _enviado, _fechar


def _negociacao(client, h, cliente_id, valor=None):
    corpo = {"cliente_id": cliente_id, "ambientes": "Cozinha", "valor_estimado": valor}
    r = client.post("/negociacoes", json=corpo, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _levar(client, h, negociacao, *etapas):
    for etapa in etapas:
        r = client.post(f"/negociacoes/{negociacao['id']}/etapa", json={"etapa": etapa}, headers=h)
        assert r.status_code == 200, r.text


def _venda_do_funil(client, h, formas, vencimento=None):
    """Negociação levada até a proposta e venda fechada à vista no Pix."""
    orc, total = _enviado(client, h, formas)
    neg = _negociacao(client, h, orc["cliente"]["id"], 1000)
    _levar(client, h, neg, "medicao", "projeto_3d", "proposta_enviada")
    dia = (vencimento or hoje()).isoformat()
    r = _fechar(client, h, orc, [{"forma_id": formas["pix"], "valor": total, "vencimento": dia}])
    assert r.status_code == 201, r.text
    return r.json(), orc["cliente"]["id"]


def test_painel_do_gerente_com_uma_venda(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    venda, cliente_id = _venda_do_funil(client, vendas, formas)
    aberta = _negociacao(client, vendas, cliente_id, 5000)
    _levar(client, vendas, aberta, "medicao")

    p = client.get("/painel", headers=gerente).json()
    c = p["comercial"]
    assert c["vendas_mes"] == {"valor": venda["valor"], "anterior": 0.0, "quantidade": 1}
    assert c["ticket_medio"]["valor"] == venda["valor"]
    assert c["conversao"]["valor"] == 1.0 and c["conversao"]["quantidade"] == 1
    assert c["em_negociacao"] == {"valor": 5000.0, "anterior": None, "quantidade": 1}
    assert c["tempo_de_venda"]["valor"] == 0
    assert [f["quantidade"] for f in c["funil"]] == [2, 2, 1, 1, 1]
    assert c["meses"][-1] == {"mes": hoje().month, "valor": venda["valor"], "quantidade": 1}
    assert len(c["meses"]) == hoje().month
    assert c["origens"][0]["percentual"] == 1.0
    assert c["margem"]["media"] is not None and c["margem"]["minima"] == 25
    (linha,) = c["vendedores"]
    assert linha["nome"] == "Juliana Rocha" and linha["vendido_mes"] == venda["valor"]
    assert linha["margem"] is not None
    f = p["financeiro"]
    assert f["a_receber_30"]["valor"] == venda["valor"] and f["atrasado"]["quantidade"] == 0
    assert len(f["semanas"]) == 4 and f["semanas"][0]["inicio"] == hoje().isoformat()
    assert p["producao"]["ordens_abertas"] == 0


def test_vendedor_ve_so_a_sua_carteira_e_sem_custos(client, auth, formas):
    vendas, outro = auth("vendas"), auth("outro_vendedor")
    venda, _ = _venda_do_funil(client, vendas, formas)
    p = client.get("/painel", headers=vendas).json()
    assert p["comercial"]["margem"] is None and p["comercial"]["vendedores"] is None
    assert p["comercial"]["vendas_mes"]["valor"] == venda["valor"]
    alheio = client.get("/painel", headers=outro).json()
    assert alheio["comercial"]["vendas_mes"]["valor"] == 0
    assert alheio["financeiro"]["a_receber_30"]["valor"] == 0


def test_marceneiro_ve_producao_e_nao_ve_vendas(client, auth, formas):
    montagem_pronta(client, auth, formas)
    p = client.get("/painel", headers=auth("marceneiro")).json()
    assert p["comercial"] is None and p["financeiro"] is None
    assert p["producao"]["montagens_abertas"] == 1 and p["producao"]["ordens_abertas"] == 0
    assert client.get("/painel").status_code == 401


def test_pede_atencao(client, auth, formas, sessao):
    vendas, gerente = auth("vendas"), auth("gerente")
    _, cliente_id = _venda_do_funil(client, vendas, formas)
    parcela = sessao.scalar(select(Parcela))
    parcela.vencimento = hoje() - timedelta(days=3)
    parada = _negociacao(client, vendas, cliente_id)
    _levar(client, vendas, parada, "medicao", "projeto_3d", "proposta_enviada")
    registro = sessao.get(Negociacao, uuid.UUID(parada["id"]))
    registro.etapa_desde = registro.etapa_desde - timedelta(days=10)
    sessao.commit()

    alertas = client.get("/painel", headers=gerente).json()["atencao"]
    tipos = {a["tipo"]: a for a in alertas}
    assert tipos["atraso"]["destino"] == "/pagamentos"
    assert "venceu em" in tipos["atraso"]["texto"]
    assert "sem resposta há 10 dias" in tipos["parada"]["texto"]
    marceneiro = client.get("/painel", headers=auth("marceneiro")).json()["atencao"]
    assert "atraso" not in {a["tipo"] for a in marceneiro}


def test_agenda_da_semana(client, auth, formas):
    vendas, gerente, marceneiro = auth("vendas"), auth("gerente"), auth("marceneiro")
    montagem = montagem_pronta(client, auth, formas)
    dia = hoje() + timedelta(days=2)
    agenda = {"proximo_em": dia.isoformat(), "proximo_nota": "às 08:00"}
    url = f"/montagens/{montagem['id']}/agenda"
    assert client.put(url, json=agenda, headers=marceneiro).status_code == 200
    cliente_id = client.get("/clientes", headers=vendas).json()["itens"][0]["id"]
    neg = _negociacao(client, vendas, cliente_id)
    amanha = (hoje() + timedelta(days=1)).isoformat()
    contato = {"tipo": "whatsapp", "nota": "Pediu para ligar", "proximo_retorno": amanha}
    r = client.post(f"/negociacoes/{neg['id']}/interacoes", json=contato, headers=vendas)
    assert r.status_code == 201, r.text

    itens = client.get("/painel", headers=gerente).json()["agenda"]
    assert [i["tipo"] for i in itens] == ["retorno", "montagem"]
    assert itens[1]["detalhe"] == "às 08:00" and itens[1]["titulo"].startswith("Entrega · ")
    so_montagem = client.get("/painel", headers=marceneiro).json()["agenda"]
    assert [i["tipo"] for i in so_montagem] == ["montagem"]


def test_periodos_e_reais():
    per = Periodos(date(2026, 3, 31))
    assert per.mes_anterior == (date(2026, 2, 1), date(2026, 2, 28))
    assert per.janela == (date(2026, 1, 1), date(2026, 3, 31))
    assert per.janela_anterior == (date(2025, 10, 3), date(2025, 12, 31))
    assert brl(4800) == "R$ 4.800,00" and brl(1234567.5) == "R$ 1.234.567,50"
