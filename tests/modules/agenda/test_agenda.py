"""Agenda da equipe: marcar, choque, privacidade, relato no histórico e orçamento ligado."""

from datetime import datetime, time, timedelta

from app.shared.datas import FUSO, hoje
from tests.modules.orcamentos.test_orcamentos import _cliente_com_endereco, _orcamento


def _quando(dias=1, hora=14, minuto=0):
    return datetime.combine(hoje() + timedelta(days=dias), time(hora, minuto), FUSO).isoformat()


def _cliente(client, h):
    cliente, endereco = _cliente_com_endereco(client, h)
    return cliente["id"], endereco["id"]


def _marcar(client, h, cliente_id, responsavel_id, endereco_id=None, **extra):
    corpo = {
        "cliente_id": cliente_id,
        "endereco_id": endereco_id,
        "responsavel_id": responsavel_id,
        "tipo": "medicao",
        "inicio": _quando(),
        "duracao_min": 60,
        **extra,
    }
    return client.post("/agenda/visitas", json=corpo, headers=h)


def test_marcar_choque_e_privacidade(client, auth, usuarios):
    vendas, gerente, outro = auth("vendas"), auth("gerente"), auth("outro_vendedor")
    eu = str(usuarios["vendas"].id)
    cliente_id, endereco_id = _cliente(client, vendas)
    r = _marcar(client, vendas, cliente_id, eu, endereco_id)
    assert r.status_code == 201, r.text
    visita = r.json()
    assert visita["situacao"] == "agendada" and visita["cliente"] == "Ana Paula Ribeiro"
    assert "Almirante Barroso" in visita["endereco"] and visita["whatsapp"].startswith(
        "https://wa.me/55"
    )
    assert _marcar(client, vendas, cliente_id, eu, inicio=_quando(1, 14, 30)).status_code == 409
    assert _marcar(client, vendas, cliente_id, eu, inicio=_quando(1, 15)).status_code == 201
    gerente_id = str(usuarios["gerente"].id)
    assert _marcar(client, vendas, cliente_id, gerente_id).status_code == 403
    assert _marcar(client, vendas, cliente_id, eu, inicio=_quando(-1)).status_code == 422
    assert _marcar(client, auth("marceneiro"), cliente_id, eu).status_code == 403
    assert _marcar(client, outro, cliente_id, str(usuarios["outro_vendedor"].id)).status_code == 404

    dia = (hoje() + timedelta(days=1)).isoformat()
    params = {"de": hoje().isoformat(), "ate": dia}
    alheia = client.get("/agenda", params=params, headers=outro).json()
    assert {v["ocupado"] for v in alheia["visitas"]} == {True}
    assert all(v["cliente"] is None for v in alheia["visitas"])
    assert client.get(f"/agenda/visitas/{visita['id']}", headers=outro).status_code == 404
    todas = client.get("/agenda", params=params, headers=gerente).json()
    assert len(todas["visitas"]) == 2 and not any(v["ocupado"] for v in todas["visitas"])
    assert len(todas["pessoas"]) == 4
    longe = {"de": hoje().isoformat(), "ate": (hoje() + timedelta(days=60)).isoformat()}
    assert client.get("/agenda", params=longe, headers=gerente).status_code == 422


def test_confirmar_fazer_e_relato_no_historico(client, auth, usuarios):
    vendas = auth("vendas")
    cliente_id, _ = _cliente(client, vendas)
    neg = client.post(
        "/negociacoes", json={"cliente_id": cliente_id, "ambientes": "Cozinha"}, headers=vendas
    ).json()
    visita = _marcar(client, vendas, cliente_id, str(usuarios["vendas"].id)).json()
    url = f"/agenda/visitas/{visita['id']}"
    assert client.post(f"{url}/confirmar", headers=vendas).json()["situacao"] == "confirmada"
    assert client.post(f"{url}/confirmar", headers=vendas).status_code == 409
    assert client.post(f"{url}/feita", json={"relato": ""}, headers=vendas).status_code == 422
    relato = {"relato": "Mediu cozinha e lavanderia; cliente quer cinza fosco."}
    feita = client.post(f"{url}/feita", json=relato, headers=vendas).json()
    assert feita["situacao"] == "feita" and feita["relato"].startswith("Mediu")
    historico = client.get(f"/negociacoes/{neg['id']}", headers=vendas).json()["interacoes"]
    assert any(i["tipo"] == "visita" and "Medição feita" in i["nota"] for i in historico)
    assert client.patch(url, json={"inicio": _quando(2)}, headers=vendas).status_code == 409


def test_faltou_remarcar_e_cancelar(client, auth, usuarios):
    vendas, gerente = auth("vendas"), auth("gerente")
    cliente_id, _ = _cliente(client, vendas)
    visita = _marcar(client, vendas, cliente_id, str(usuarios["vendas"].id)).json()
    url = f"/agenda/visitas/{visita['id']}"
    assert client.post(f"{url}/faltou", headers=vendas).json()["situacao"] == "faltou"
    nova = client.patch(url, json={"inicio": _quando(3, 9)}, headers=vendas).json()
    assert nova["situacao"] == "agendada" and nova["relato"] is None
    trocar = {"responsavel_id": str(usuarios["outro_vendedor"].id)}
    assert client.patch(url, json=trocar, headers=vendas).status_code == 403
    assert client.patch(url, json=trocar, headers=gerente).status_code == 200
    assert client.post(f"{url}/cancelar", headers=gerente).json()["situacao"] == "cancelada"
    params = {"de": hoje().isoformat(), "ate": (hoje() + timedelta(days=5)).isoformat()}
    assert client.get("/agenda", params=params, headers=gerente).json()["visitas"] == []


def test_orcamento_aberto_na_visita(client, auth, usuarios):
    vendas = auth("vendas")
    orc = _orcamento(client, vendas)
    cliente_id, endereco_id = orc["cliente"]["id"], orc["endereco"]["id"]
    agora = datetime.now(FUSO).replace(second=0, microsecond=0).isoformat()
    eu = str(usuarios["vendas"].id)
    visita = _marcar(client, vendas, cliente_id, eu, endereco_id, inicio=agora).json()
    corpo = {"cliente_id": cliente_id, "endereco_id": endereco_id}
    novo = client.post("/orcamentos", json=corpo, headers=vendas).json()
    assert novo["visita"]["id"] == visita["id"]
    assert novo["visita"]["descricao"].startswith("Medição de ")
    ligados = client.get(f"/agenda/visitas/{visita['id']}", headers=vendas).json()["ligados"]
    assert [x["codigo"] for x in ligados] == [novo["codigo"]]
    url = f"/agenda/visitas/{visita['id']}/orcamentos/{novo['id']}"
    assert client.delete(url, headers=vendas).status_code == 204
    assert client.get(f"/orcamentos/{novo['id']}", headers=vendas).json()["visita"] is None
    escolhido = client.post(
        "/orcamentos", json={**corpo, "visita_id": visita["id"]}, headers=vendas
    ).json()
    assert escolhido["visita"]["id"] == visita["id"]
    estranha = {**corpo, "visita_id": "00000000-0000-0000-0000-000000000001"}
    assert client.post("/orcamentos", json=estranha, headers=vendas).status_code == 422
