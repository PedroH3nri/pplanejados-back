"""Proposta: desconto, indicação, pagamento, aprovação do gerente, envio e versões."""

from decimal import Decimal

import pytest

from app.modules.vendas.models import FormaPagamento
from tests.modules.orcamentos.test_moveis import _comodo, _salvar
from tests.modules.orcamentos.test_orcamentos import _orcamento


@pytest.fixture
def formas(sessao):
    pix = FormaPagamento(nome="Pix", frase="no Pix", ordem=0, parcelas_max=1, taxa=Decimal(0))
    credito = FormaPagamento(
        nome="Cartão de crédito", frase="no cartão", ordem=1, parcelas_max=12, taxa=Decimal("4.5")
    )
    cheque = FormaPagamento(nome="Cheque", frase="em cheque", ordem=2, ativa=False)
    sessao.add_all([pix, credito, cheque])
    sessao.commit()
    return {"pix": str(pix.id), "credito": str(credito.id), "cheque": str(cheque.id)}


def _com_movel(client, h):
    orc = _orcamento(client, h)
    _salvar(client, h, orc, _comodo(client, h, orc))
    return orc


def _proposta(client, h, orc, **corpo):
    url = f"/orcamentos/{orc['id']}/proposta"
    if corpo:
        return client.patch(url, json=corpo, headers=h)
    return client.get(url, headers=h)


def test_cadastro_de_formas_so_gerente_altera(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    ativas = client.get("/formas-pagamento", headers=vendas).json()
    assert [f["nome"] for f in ativas] == ["Pix", "Cartão de crédito"]
    todas = client.get("/formas-pagamento?todas=true", headers=gerente).json()
    assert len(todas) == 3
    nova = {"nome": "Boleto", "parcelas_max": 12, "dias": 2}
    assert client.post("/formas-pagamento", json=nova, headers=vendas).status_code == 403
    criada = client.post("/formas-pagamento", json=nova, headers=gerente)
    assert criada.status_code == 201 and criada.json()["frase"] == "por boleto"
    assert client.post("/formas-pagamento", json=nova, headers=gerente).status_code == 409
    taxa = client.patch(
        f"/formas-pagamento/{formas['credito']}", json={"taxa": 3.9}, headers=gerente
    )
    assert taxa.json()["taxa"] == 3.9
    for forma in (formas["credito"], criada.json()["id"]):
        client.patch(f"/formas-pagamento/{forma}", json={"ativa": False}, headers=gerente)
    ultima = client.patch(
        f"/formas-pagamento/{formas['pix']}", json={"ativa": False}, headers=gerente
    )
    assert ultima.status_code == 422


def test_remover_forma_some_da_lista_e_o_nome_volta_a_valer(client, auth, formas):
    gerente, vendas = auth("gerente"), auth("vendas")
    cheque = f"/formas-pagamento/{formas['cheque']}"
    assert client.delete(cheque, headers=vendas).status_code == 403
    assert client.delete(cheque, headers=gerente).status_code == 204
    assert client.delete(cheque, headers=gerente).status_code == 404
    nomes = [f["nome"] for f in client.get("/formas-pagamento?todas=true", headers=gerente).json()]
    assert "Cheque" not in nomes
    de_volta = client.post("/formas-pagamento", json={"nome": "cheque"}, headers=gerente)
    assert de_volta.status_code == 201
    assert de_volta.json()["id"] == formas["cheque"]
    assert de_volta.json()["nome"] == "cheque"
    assert de_volta.json()["ativa"] is True


def test_nao_remove_a_ultima_forma_ativa(client, auth, formas):
    gerente = auth("gerente")
    credito = client.delete(f"/formas-pagamento/{formas['credito']}", headers=gerente)
    assert credito.status_code == 204
    assert client.delete(f"/formas-pagamento/{formas['pix']}", headers=gerente).status_code == 422


def test_resumo_desconto_indicacao_e_taxa(client, auth, formas):
    h = auth("gerente")
    orc = _com_movel(client, h)
    base = _proposta(client, h, orc).json()
    assert base["itens"] == 1 and base["subtotal"] > 0 and base["custo"] > 0
    assert base["pendencias"] == ["Escolha a forma de pagamento."]
    total = round(base["subtotal"] * 0.95, 2)
    linhas = [
        {"forma_id": formas["pix"], "valor": round(total - 1000, 2)},
        {"forma_id": formas["credito"], "valor": 1000, "parcelas": 10},
    ]
    r = _proposta(client, h, orc, desconto_pct=5, indicacao_pct=3, pagamentos=linhas)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["total"] == pytest.approx(total, abs=0.01)
    assert p["indicacao"] == pytest.approx(p["total"] * 0.03, abs=0.01)
    assert p["taxas"] == 45.0 and p["pagamentos"][1]["taxa"] == 45.0
    lucro = p["total"] - p["custo"] - p["indicacao"] - p["taxas"]
    assert p["lucro"] == pytest.approx(lucro, abs=0.01)
    assert p["falta"] == pytest.approx(0, abs=0.01)


def test_vendas_nao_ve_custo_e_valores_sao_validados(client, auth, formas):
    h = auth("vendas")
    orc = _com_movel(client, h)
    p = _proposta(client, h, orc).json()
    assert (p["custo"], p["taxas"], p["lucro"], p["margem"]) == (None, None, None, None)
    assert _proposta(client, h, orc, indicacao_pct=11).status_code == 422
    desligada = [{"forma_id": formas["cheque"], "valor": 10}]
    assert _proposta(client, h, orc, pagamentos=desligada).status_code == 422
    demais = [{"forma_id": formas["pix"], "valor": 10, "parcelas": 2}]
    assert _proposta(client, h, orc, pagamentos=demais).status_code == 422


def test_enviar_congela_versao_e_nova_versao_reabre(client, auth, formas):
    h = auth("vendas")
    orc = _com_movel(client, h)
    url = f"/orcamentos/{orc['id']}"
    assert client.post(f"{url}/enviar", headers=h).status_code == 422
    total = _proposta(client, h, orc).json()["total"]
    _proposta(client, h, orc, pagamentos=[{"forma_id": formas["pix"], "valor": total - 1}])
    assert client.post(f"{url}/enviar", headers=h).status_code == 422
    _proposta(client, h, orc, pagamentos=[{"forma_id": formas["pix"], "valor": total}])
    enviado = client.post(f"{url}/enviar", headers=h).json()
    assert enviado["situacao"] == "enviado" and enviado["versoes"][0]["numero"] == 1
    assert _proposta(client, h, orc, desconto_pct=1).status_code == 409
    v1 = client.get(f"{url}/versoes/1", headers=h).json()
    assert v1["dados"]["total"] == total and "interno" not in v1["dados"]
    gerente = client.get(f"{url}/versoes/1", headers=auth("gerente")).json()
    assert gerente["dados"]["interno"]["custo"] > 0
    assert client.get(f"{url}/versoes/2", headers=h).status_code == 404
    reaberto = client.post(f"{url}/nova-versao", headers=h).json()
    assert (reaberto["situacao"], reaberto["versao"]) == ("rascunho", 2)
    assert client.post(f"{url}/nova-versao", headers=h).status_code == 409
    lista = client.get("/orcamentos", headers=h).json()["itens"][0]
    assert (lista["versao"], lista["total"]) == (2, total)


def test_desconto_alto_precisa_do_gerente(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    orc = _com_movel(client, vendas)
    url = f"/orcamentos/{orc['id']}"
    assert client.post(f"{url}/proposta/pedir-aprovacao", headers=vendas).status_code == 409
    p = _proposta(client, vendas, orc, desconto_pct=10).json()
    _proposta(client, vendas, orc, pagamentos=[{"forma_id": formas["pix"], "valor": p["total"]}])
    p = _proposta(client, vendas, orc).json()
    assert p["desconto_alto"] and not p["aprovado"]
    assert p["pendencias"] == ["Desconto ou margem precisam de aprovação do gerente."]
    assert client.post(f"{url}/enviar", headers=vendas).status_code == 422
    pedido = client.post(f"{url}/proposta/pedir-aprovacao", headers=vendas).json()
    assert pedido["aprovacao_pedida_em"] is not None
    assert client.get("/orcamentos", headers=gerente).json()["itens"][0]["aprovacao_pedida"]
    assert client.post(f"{url}/proposta/aprovar", headers=vendas).status_code == 403
    aprovado = client.post(f"{url}/proposta/aprovar", headers=gerente).json()
    assert aprovado["aprovado"] and aprovado["aprovado_por"] == "Marcos Gerente"
    mudou = _proposta(client, vendas, orc, desconto_pct=12).json()
    assert not mudou["aprovado"] and mudou["aprovacao_pedida_em"] is None
    _proposta(client, vendas, orc, desconto_pct=10)
    assert client.post(f"{url}/enviar", headers=vendas).status_code == 200


def test_gerente_envia_com_desconto_alto_e_fica_registrado(client, auth, formas):
    h = auth("gerente")
    orc = _com_movel(client, h)
    p = _proposta(client, h, orc, desconto_pct=15).json()
    _proposta(client, h, orc, pagamentos=[{"forma_id": formas["pix"], "valor": p["total"]}])
    enviado = client.post(f"/orcamentos/{orc['id']}/enviar", headers=h).json()
    assert enviado["situacao"] == "enviado" and enviado["aprovado_por"] == "Marcos Gerente"
