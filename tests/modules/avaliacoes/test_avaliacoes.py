"""Avaliações: link privado de uso único, resposta do cliente, aprovação e site público."""

from datetime import timedelta

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.avaliacoes.models import Avaliacao
from tests.modules.montagens.test_montagens import PNG, entregar, montagem_pronta

RESPOSTA = {"nota": 5, "texto": "Ficou exatamente como no projeto 3D.", "autoriza_publicar": True}


def _link(client, auth, formas, foto=True):
    """Montagem entregue (com foto) e o token do link de avaliação."""
    gerente = auth("gerente")
    montagem = montagem_pronta(client, auth, formas)
    if foto:
        url = f"/montagens/{montagem['id']}/fotos"
        client.post(url, files={"foto": ("a.png", PNG)}, headers=auth("marceneiro"))
    entregar(client, gerente, montagem)
    pedido = client.post(f"/montagens/{montagem['id']}/avaliacao", headers=gerente).json()
    return montagem, pedido["link"].rsplit("/", 1)[1]


def test_cliente_responde_uma_vez_pelo_link(client, auth, formas, sessao):
    _, token = _link(client, auth, formas)
    convite = client.get(f"/avaliacoes/link/{token}")
    assert convite.status_code == 200
    assert set(convite.json()) == {"primeiro_nome", "ambientes", "expira_em"}
    assert client.get("/avaliacoes/link/curto").status_code == 422
    assert (
        client.post(f"/avaliacoes/link/{token}", json={"nota": 6, "texto": "x"}).status_code == 422
    )

    assert client.post(f"/avaliacoes/link/{token}", json=RESPOSTA).status_code == 204
    assert client.get(f"/avaliacoes/link/{token}").status_code == 404
    assert client.post(f"/avaliacoes/link/{token}", json=RESPOSTA).status_code == 404
    salvo = sessao.query(Avaliacao).one()
    assert salvo.token_hash is None and salvo.situacao == "aprovar"
    assert token not in str([r.depois for r in sessao.query(RegistroAuditoria)])


def test_link_vencido_nao_vale(client, auth, formas, sessao):
    _, token = _link(client, auth, formas, foto=False)
    avaliacao = sessao.query(Avaliacao).one()
    avaliacao.expira_em = avaliacao.enviado_em - timedelta(seconds=1)
    sessao.commit()
    assert client.get(f"/avaliacoes/link/{token}").status_code == 404


def test_aprovar_publica_e_site_le_so_o_autorizado(client, auth, formas):
    gerente, marceneiro = auth("gerente"), auth("marceneiro")
    montagem, token = _link(client, auth, formas)
    client.post(f"/avaliacoes/link/{token}", json=RESPOSTA)
    resumo = client.get("/avaliacoes/resumo", headers=marceneiro).json()
    assert resumo == {"aprovar": 1, "aguardando": 0, "publicada": 0, "nota_media": 5.0}
    (item,) = client.get("/avaliacoes", headers=marceneiro).json()["itens"]
    assert item["nome_publico"].endswith(".") and item["foto_id"]
    assert client.get(f"/avaliacoes/{item['id']}/foto", headers=marceneiro).status_code == 200
    assert client.get("/publico/avaliacoes").json()["total"] == 0

    assert client.post(f"/avaliacoes/{item['id']}/aprovar", headers=marceneiro).status_code == 403
    r = client.post(f"/avaliacoes/{item['id']}/aprovar", headers=auth("vendas"))
    assert r.status_code == 200 and r.json()["situacao"] == "publicada"
    assert client.post(f"/avaliacoes/{item['id']}/aprovar", headers=gerente).status_code == 422
    assert client.post(f"/montagens/{montagem['id']}/avaliacao", headers=gerente).status_code == 422

    site = client.get("/publico/avaliacoes").json()
    (publica,) = site["itens"]
    assert set(publica) == {
        "id", "nome", "bairro", "nota", "texto", "ambientes", "tem_foto", "publicada_em"
    }  # fmt: skip
    assert publica["nota"] == 5 and publica["tem_foto"] is True
    cliente = client.get("/montagens", params={"entregues": True}, headers=gerente).json()
    assert cliente["itens"][0]["cliente"] not in str(site)
    foto = client.get(f"/publico/avaliacoes/{publica['id']}/foto")
    assert foto.status_code == 200 and "public" in foto.headers["cache-control"]

    assert client.post(f"/avaliacoes/{item['id']}/arquivar", headers=gerente).status_code == 200
    assert client.get("/publico/avaliacoes").json()["total"] == 0
    assert client.get(f"/publico/avaliacoes/{publica['id']}/foto").status_code == 404


def test_sem_autorizacao_nao_publica(client, auth, formas):
    gerente = auth("gerente")
    _, token = _link(client, auth, formas, foto=False)
    client.post(f"/avaliacoes/link/{token}", json={**RESPOSTA, "autoriza_publicar": False})
    (item,) = client.get("/avaliacoes", headers=gerente).json()["itens"]
    r = client.post(f"/avaliacoes/{item['id']}/aprovar", headers=gerente)
    assert r.status_code == 422 and "autorizou" in r.json()["detail"]
    assert client.post(f"/avaliacoes/{item['id']}/arquivar", headers=gerente).status_code == 200
    abas = {
        s: client.get("/avaliacoes", params={"situacao": s}, headers=gerente).json()["total"]
        for s in ("aprovar", "aguardando", "publicada", "arquivada")
    }
    assert abas == {"aprovar": 0, "aguardando": 0, "publicada": 0, "arquivada": 1}


def test_publico_so_aceita_leitura(client):
    assert client.post("/publico/avaliacoes").status_code == 405
    assert client.post("/publico/portfolio").status_code == 405
