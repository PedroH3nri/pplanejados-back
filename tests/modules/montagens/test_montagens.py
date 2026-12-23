"""Montagens: abre quando a produção termina, passos, agenda da equipe, fotos e avaliação."""

from datetime import timedelta
from urllib.parse import unquote

from app.shared.datas import hoje
from tests.modules.equipe.test_equipe import _funcionario
from tests.modules.orcamentos.test_moveis import CAIXA
from tests.modules.producao.test_producao import TAMPO, _enviar, _receber_entrada, _venda

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def montagem_pronta(client, auth, formas, elementos=(CAIXA,)):
    """Venda com entrada paga, enviada à marcenaria e levada até Pronto para entrega."""
    vendas, gerente, marceneiro = auth("vendas"), auth("gerente"), auth("marceneiro")
    venda = _venda(client, vendas, formas, elementos)
    _receber_entrada(client, gerente, venda)
    ordem = _enviar(client, marceneiro, venda).json()
    for _ in range(6):
        r = client.post(f"/producao/ordens/{ordem['id']}/avancar", headers=marceneiro)
        assert r.status_code == 200, r.text
    (montagem,) = client.get("/montagens", headers=gerente).json()["itens"]
    return montagem


def entregar(client, h, montagem):
    """Conclui os quatro passos até Entregue."""
    for _ in range(4):
        r = client.post(f"/montagens/{montagem['id']}/avancar", headers=h)
        assert r.status_code == 200, r.text
    return r.json()


def test_montagem_abre_quando_a_ordem_fica_pronta(client, auth, formas):
    gerente, marceneiro, vendas = auth("gerente"), auth("marceneiro"), auth("vendas")
    montagem = montagem_pronta(client, auth, formas)
    assert montagem["codigo"] == f"MT-{hoje().year}-001"
    assert montagem["etapa_nome"] == "Entrega" and montagem["proximo_passo"] == "Entrega"
    assert montagem["ambientes"] and montagem["bairro"]
    assert montagem["moveis"] == ["Aéreo da pia"]
    assert montagem["avaliacao"] is None and montagem["fotos"] == []
    assert client.get("/montagens", headers=vendas).json()["total"] == 1
    assert client.get("/montagens", headers=auth("outro_vendedor")).json()["total"] == 0

    url = f"/montagens/{montagem['id']}/avancar"
    assert client.post(url, headers=vendas).status_code == 403
    passo = client.post(url, headers=marceneiro).json()
    assert passo["etapa_nome"] == "Montagem" and "0" in passo["passos"]
    for nome in ("Ajustes", "Vistoria", "Entregue"):
        assert client.post(url, headers=marceneiro).json()["etapa_nome"] == nome
    assert client.post(url, headers=marceneiro).status_code == 422
    assert client.get("/montagens", headers=gerente).json()["total"] == 0
    feitas = client.get("/montagens", params={"entregues": True}, headers=gerente).json()
    assert feitas["itens"][0]["concluida_em"]


def test_pendencia_do_tampo_da_marmoraria(client, auth, formas):
    montagem = montagem_pronta(client, auth, formas, (CAIXA, TAMPO))
    (pendencia,) = montagem["pendencias"]
    assert pendencia["codigo"].startswith("MAR-") and pendencia["etapa_nome"] == "Projeto enviado"
    marceneiro = auth("marceneiro")
    (pedido,) = client.get("/producao/marmoraria", headers=marceneiro).json()["itens"]
    for _ in range(4):
        client.post(f"/producao/marmoraria/{pedido['id']}/avancar", headers=marceneiro)
    atual = client.get(f"/montagens/{montagem['id']}", headers=marceneiro).json()
    assert atual["pendencias"] == []


def test_agenda_da_equipe(client, auth, formas):
    gerente, marceneiro = auth("gerente"), auth("marceneiro")
    montagem = montagem_pronta(client, auth, formas)
    maicon = _funcionario(client, gerente, "Maicon Souza")["id"]
    jean = _funcionario(client, gerente, "Jean Lima", "ajudante")["id"]
    corpo = {"nome": "Equipe Maicon", "membros": [maicon, jean]}
    equipe = client.post("/equipe/equipes", json=corpo, headers=gerente).json()

    url = f"/montagens/{montagem['id']}/agenda"
    dia = (hoje() + timedelta(days=2)).isoformat()
    agenda = {"equipe_id": equipe["id"], "proximo_em": dia, "proximo_nota": "  às 08:00 "}
    assert client.put(url, json=agenda, headers=auth("vendas")).status_code == 403
    r = client.put(url, json=agenda, headers=marceneiro)
    assert r.status_code == 200, r.text
    assert r.json()["equipe"] == "Jean e Maicon" and r.json()["proximo_nota"] == "às 08:00"
    assert r.json()["atrasada"] is False

    ontem = {"equipe_id": equipe["id"], "proximo_em": (hoje() - timedelta(days=1)).isoformat()}
    assert client.put(url, json=ontem, headers=marceneiro).json()["atrasada"] is True
    sem = {"equipe_id": "00000000-0000-0000-0000-000000000009"}
    assert client.put(url, json=sem, headers=marceneiro).status_code == 404
    assert client.put(url, json={"outro": 1}, headers=marceneiro).status_code == 422

    avancou = client.post(f"/montagens/{montagem['id']}/avancar", headers=marceneiro).json()
    assert avancou["proximo_em"] is None and avancou["equipe"] == "Jean e Maicon"


def test_fotos_da_montagem(client, auth, formas):
    marceneiro, vendas = auth("marceneiro"), auth("vendas")
    montagem = montagem_pronta(client, auth, formas)
    url = f"/montagens/{montagem['id']}/fotos"
    falsa = {"foto": ("a.png", b"nao e imagem", "image/png")}
    assert client.post(url, files=falsa, headers=marceneiro).status_code == 422
    assert client.post(url, files={"foto": ("a.png", PNG)}, headers=vendas).status_code == 403
    foto = client.post(url, files={"foto": ("a.png", PNG)}, headers=marceneiro).json()
    r = client.get(f"{url}/{foto['id']}", headers=vendas)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    outro = auth("outro_vendedor")
    assert client.get(f"{url}/{foto['id']}", headers=outro).status_code == 404
    assert client.delete(f"{url}/{foto['id']}", headers=marceneiro).status_code == 204
    assert client.get(f"/montagens/{montagem['id']}", headers=vendas).json()["fotos"] == []


def test_pedir_avaliacao_so_depois_de_entregue(client, auth, formas):
    gerente, vendas = auth("gerente"), auth("vendas")
    montagem = montagem_pronta(client, auth, formas)
    url = f"/montagens/{montagem['id']}/avaliacao"
    r = client.post(url, headers=vendas)
    assert r.status_code == 422 and "entregue" in r.json()["detail"]
    entregar(client, gerente, montagem)
    assert client.post(url, headers=auth("marceneiro")).status_code == 403
    assert client.post(url, headers=auth("outro_vendedor")).status_code == 404

    pedido = client.post(url, headers=vendas).json()
    assert "/avaliar/" in pedido["link"] and pedido["whatsapp"].startswith("https://wa.me/55")
    assert pedido["link"] in unquote(pedido["whatsapp"])
    atual = client.get(f"/montagens/{montagem['id']}", headers=vendas).json()
    assert atual["avaliacao"] == "aguardando"

    de_novo = client.post(url, headers=vendas).json()
    assert de_novo["link"] != pedido["link"]
    token_antigo = pedido["link"].rsplit("/", 1)[1]
    assert client.get(f"/avaliacoes/link/{token_antigo}").status_code == 404
