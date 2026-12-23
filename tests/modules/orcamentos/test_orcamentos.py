from app.modules.auditoria.models import RegistroAuditoria
from app.shared.datas import hoje

ENDERECO = {
    "apelido": "Casa nova",
    "cep": "85851-000",
    "logradouro": "Rua Almirante Barroso",
    "numero": "120",
    "bairro": "Centro",
    "cidade": "Foz do Iguaçu",
    "uf": "PR",
}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _cliente_com_endereco(client, h):
    corpo = {"nome": "Ana Paula Ribeiro", "telefone": "45998123301", "origem": "indicacao"}
    cliente = client.post("/clientes", json=corpo, headers=h).json()
    endereco = client.post(f"/clientes/{cliente['id']}/enderecos", json=ENDERECO, headers=h).json()
    return cliente, endereco


def _orcamento(client, h):
    cliente, endereco = _cliente_com_endereco(client, h)
    corpo = {"cliente_id": cliente["id"], "endereco_id": endereco["id"]}
    r = client.post("/orcamentos", json=corpo, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_orcamento_nasce_rascunho_com_codigo_do_ano(client, auth):
    h = auth("vendas")
    primeiro = _orcamento(client, h)
    segundo = _orcamento(client, h)
    ano = hoje().year
    assert primeiro["codigo"] == f"ORC-{ano}-001"
    assert segundo["codigo"] == f"ORC-{ano}-002"
    assert primeiro["situacao"] == "rascunho"
    assert primeiro["endereco"]["apelido"] == "Casa nova"
    assert primeiro["comodos"] == []


def test_endereco_precisa_ser_do_cliente(client, auth):
    h = auth("vendas")
    cliente, _ = _cliente_com_endereco(client, h)
    _, de_outro = _cliente_com_endereco(client, h)
    corpo = {"cliente_id": cliente["id"], "endereco_id": de_outro["id"]}
    assert client.post("/orcamentos", json=corpo, headers=h).status_code == 422


def test_comodo_com_medidas_materiais_e_pedido(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    assert comodo["nome"] == "Novo cômodo"
    dados = {
        "tipo": "Quarto",
        "identificacao": "do casal",
        "pedido": "Guarda-roupa do chão ao teto",
        "materiais": {"caixa": "textura:branco-tx", "tampo": None},
        "medidas": [{"onde": "parede da janela", "largura": 3200, "altura": 2600}],
    }
    r = client.patch(f"/orcamentos/{orc['id']}/comodos/{comodo['id']}", json=dados, headers=h)
    assert r.status_code == 200, r.text
    salvo = r.json()
    assert salvo["nome"] == "Quarto do casal"
    assert salvo["materiais"]["caixa"] == "textura:branco-tx"
    assert salvo["materiais"]["portas"] is None
    assert salvo["medidas"][0]["largura"] == 3200
    detalhe = client.get(f"/orcamentos/{orc['id']}", headers=h).json()
    assert detalhe["comodos"][0]["pedido"] == "Guarda-roupa do chão ao teto"
    lista = client.get("/orcamentos", headers=h).json()
    assert lista["itens"][0]["comodos"] == ["Quarto do casal"]


def test_material_fora_do_cadastro_e_medida_invalida_sao_recusados(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    url = f"/orcamentos/{orc['id']}/comodos/{comodo['id']}"
    assert client.patch(url, json={"materiais": {"caixa": "ouro"}}, headers=h).status_code == 422
    assert client.patch(url, json={"medidas": [{"largura": 0}]}, headers=h).status_code == 422
    assert client.patch(url, json={"tipo": "Garagem"}, headers=h).status_code == 422


def test_foto_do_comodo_entra_sai_e_so_aceita_imagem(client, auth, sessao):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    url = f"/orcamentos/{orc['id']}/comodos/{comodo['id']}/fotos"
    falsa = client.post(url, files={"foto": ("x.png", b"<script>", "image/png")}, headers=h)
    assert falsa.status_code == 422
    foto = client.post(url, files={"foto": ("x.png", PNG, "image/png")}, headers=h).json()
    arquivo = client.get(f"/orcamentos/{orc['id']}/fotos/{foto['id']}", headers=h)
    assert arquivo.status_code == 200
    assert arquivo.headers["content-type"] == "image/png"
    assert (
        client.delete(f"/orcamentos/{orc['id']}/fotos/{foto['id']}", headers=h).status_code == 204
    )
    assert client.get(f"/orcamentos/{orc['id']}", headers=h).json()["comodos"][0]["fotos"] == []
    acoes = {r.acao for r in sessao.query(RegistroAuditoria).filter_by(entidade="foto_comodo")}
    assert acoes == {"criar", "remover"}


def test_remover_comodo_tira_do_rascunho(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    url = f"/orcamentos/{orc['id']}/comodos/{comodo['id']}"
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(f"/orcamentos/{orc['id']}", headers=h).json()["comodos"] == []
    assert client.patch(url, json={"tipo": "Sala"}, headers=h).status_code == 404


def test_vendedor_nao_ve_orcamento_de_outro_e_gerente_ve(client, auth):
    orc = _orcamento(client, auth("vendas"))
    outro = auth("outro_vendedor")
    assert client.get(f"/orcamentos/{orc['id']}", headers=outro).status_code == 404
    assert client.get("/orcamentos", headers=outro).json()["total"] == 0
    assert client.get(f"/orcamentos/{orc['id']}", headers=auth("gerente")).status_code == 200


def test_marceneiro_nao_abre_orcamento(client, auth):
    assert client.get("/orcamentos", headers=auth("marceneiro")).status_code == 403


def test_opcoes_trazem_comodos_e_materiais(client, auth):
    opcoes = client.get("/orcamentos/opcoes", headers=auth("vendas")).json()
    assert "Área gourmet" in opcoes["tipos_comodo"]
    assert any(o["rotulo"] == "MDF Freijó" for o in opcoes["materiais"]["portas"])
    assert any(o["valor"] == "tampo:sem" for o in opcoes["materiais"]["tampo"])


def test_busca_por_cliente_ou_codigo(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    assert client.get("/orcamentos?busca=ana paula", headers=h).json()["total"] == 1
    assert client.get(f"/orcamentos?busca={orc['codigo']}", headers=h).json()["total"] == 1
    assert client.get("/orcamentos?busca=ninguem", headers=h).json()["total"] == 0


PLANTA = {
    "cantos": [[0, 0], [3600, 0], [3600, 2800], [0, 2800]],
    "alturas": {"1": 2400},
    "aberturas": [
        {
            "id": "a1",
            "parede": 0,
            "tipo": "janela",
            "x": 1500,
            "largura": 1200,
            "altura": 1000,
            "peitoril": 1100,
        }
    ],
    "pontos": [{"id": "q1", "parede": 0, "tipo": "agua", "x": 2050, "y": 600}],
}


def test_planta_do_comodo_e_gravada_e_volta_no_detalhe(client, auth, sessao):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    url = f"/orcamentos/{orc['id']}/comodos/{comodo['id']}/planta"
    r = client.put(url, json=PLANTA, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["planta"]["alturas"] == {"1": 2400.0}
    detalhe = client.get(f"/orcamentos/{orc['id']}", headers=h).json()
    assert detalhe["comodos"][0]["planta"]["pontos"][0]["tipo"] == "agua"
    assert sessao.query(RegistroAuditoria).filter_by(acao="planta").count() == 1


def test_planta_invalida_e_recusada_e_pede_login(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    url = f"/orcamentos/{orc['id']}/comodos/{comodo['id']}/planta"
    invertida = {"cantos": [[0, 0], [0, 2800], [3600, 2800], [3600, 0]]}
    assert client.put(url, json=invertida, headers=h).status_code == 422
    assert client.put(url, json=PLANTA).status_code == 401
