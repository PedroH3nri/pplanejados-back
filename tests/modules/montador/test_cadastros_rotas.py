"""Rotas dos Cadastros do montador: quem edita o quê, fotos, valores e o efeito no preço."""

from tests.modules.orcamentos.test_moveis import CAIXA

FOTO = "data:image/png;base64,iVBORw0KGgo="
TEXTURA = {
    "id": "louro-freijo",
    "nome": "Louro freijó",
    "grupo": "Madeirado",
    "tipo": "madeira",
    "base": "#b98a5a",
    "veio": "#976a3e",
    "adicional": 18,
    "espessuras": [18, 15],
}
VALORES = {
    "hora_marcenaria": 90,
    "hora_instalacao": 100,
    "usinagem_recorte": 40,
    "frete": 250,
    "margem_padrao": 40,
    "margem_minima": 28,
    "desconto_maximo": 5,
}


def _preco(client, h):
    corpo = {"nome": "Aéreo", "projeto": {"nome": "Aéreo", "elementos": [CAIXA]}}
    return client.post("/montador/moveis-salvos", json=corpo, headers=h).json()["preco"]


def test_marceneiro_cadastra_textura_e_vendas_so_le(client, auth):
    r = client.put(
        "/montador/cadastros/texturas/louro-freijo", json=TEXTURA, headers=auth("marceneiro")
    )
    assert r.status_code == 200, r.text
    assert r.json()["espessuras"] == [15, 18] and r.json()["ativo"]
    h = auth("vendas")
    lista = client.get("/montador/cadastros/texturas", headers=h).json()
    assert "louro-freijo" in {t["id"] for t in lista}
    r = client.put("/montador/cadastros/texturas/louro-freijo", json=TEXTURA, headers=h)
    assert r.status_code == 403


def test_veio_da_madeira_no_render_e_lamina_fina_ou_marcada(client, auth):
    h = auth("gerente")
    url = "/montador/cadastros/texturas/louro-freijo"
    assert client.put(url, json=TEXTURA, headers=h).json()["lamina"] == "fina"
    r = client.put(url, json=TEXTURA | {"lamina": "marcada"}, headers=h)
    assert r.status_code == 200 and r.json()["lamina"] == "marcada"
    assert client.put(url, json=TEXTURA | {"lamina": "catedral"}, headers=h).status_code == 422


def test_id_da_rota_precisa_bater_com_o_corpo(client, auth):
    r = client.put("/montador/cadastros/texturas/outra", json=TEXTURA, headers=auth("gerente"))
    assert r.status_code == 422


def test_pedra_fora_de_linha_continua_no_cadastro(client, auth):
    h = auth("gerente")
    pedra = {
        "id": "verde-ubatuba",
        "nome": "Granito verde Ubatuba",
        "preco_m2": 480,
        "ativo": False,
    }
    assert (
        client.put("/montador/cadastros/pedras/verde-ubatuba", json=pedra, headers=h).status_code
        == 200
    )
    lista = client.get("/montador/cadastros/pedras", headers=h).json()
    ubatuba = next(p for p in lista if p["id"] == "verde-ubatuba")
    assert ubatuba["ativo"] is False and ubatuba["recorte"] == 120


def test_foto_do_cadastro_so_aceita_imagem(client, auth):
    h = auth("marceneiro")
    client.put("/montador/cadastros/texturas/louro-freijo", json=TEXTURA, headers=h)
    url = "/montador/cadastros/texturas/louro-freijo/foto"
    assert client.put(url, json={"foto": "javascript:alert(1)"}, headers=h).status_code == 422
    assert client.put(url, json={"foto": FOTO}, headers=h).status_code == 204
    assert client.get(url, headers=auth("vendas")).json() == {"foto": FOTO}
    lista = client.get("/montador/cadastros/texturas", headers=h).json()
    assert next(t for t in lista if t["id"] == "louro-freijo")["tem_foto"]
    assert client.put(url, json={"foto": None}, headers=auth("vendas")).status_code == 403
    r = client.get("/montador/cadastros/pedras/nao-existe/foto", headers=h)
    assert r.status_code == 404


def test_valores_so_o_gerente_altera_e_vendas_nao_ve(client, auth):
    assert client.get("/montador/cadastros/valores", headers=auth("vendas")).status_code == 403
    assert client.get("/montador/cadastros/valores", headers=auth("marceneiro")).status_code == 200
    r = client.put("/montador/cadastros/valores", json=VALORES, headers=auth("marceneiro"))
    assert r.status_code == 403
    r = client.put("/montador/cadastros/valores", json=VALORES, headers=auth("gerente"))
    assert r.status_code == 200 and r.json()["frete"] == 250


def test_mudar_valores_muda_o_preco_de_moveis_novos(client, auth):
    h = auth("vendas")
    antes = _preco(client, h)
    client.put("/montador/cadastros/valores", json=VALORES, headers=auth("gerente"))
    assert _preco(client, h) > antes


def test_regras_e_permissoes_sao_so_leitura(client, auth):
    h = auth("vendas")
    regras = client.get("/montador/cadastros/regras", headers=h).json()
    assert any(r["regra"] == "Serra e refilo" for r in regras)
    linhas = client.get("/montador/cadastros/permissoes", headers=h).json()
    custos = next(p for p in linhas if p["pode"].startswith("Editar valores"))
    assert custos == {"pode": custos["pode"], "gerente": True, "marceneiro": False, "vendas": False}
