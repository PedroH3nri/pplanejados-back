import pytest

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.usuarios.services.aparelho import nome_do_aparelho
from tests.conftest import entrar

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
CHROME_WINDOWS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
SAFARI_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
)


@pytest.fixture(autouse=True)
def _pasta_de_arquivos(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.arquivos_dir", str(tmp_path))


def _entrar_com(client, email, user_agent):
    client.headers["User-Agent"] = user_agent
    try:
        return entrar(client, email)
    finally:
        client.headers.pop("User-Agent")


def test_nome_do_aparelho_resume_o_user_agent():
    assert nome_do_aparelho(CHROME_WINDOWS) == "Chrome no Windows"
    assert nome_do_aparelho(SAFARI_IPHONE) == "Safari no iPhone"
    assert nome_do_aparelho(None) == "Navegador"


def test_perfil_mostra_e_atualiza_so_os_proprios_dados(client, usuarios, sessao):
    cab = entrar(client, usuarios["vendas"].email)
    r = client.get("/perfil", headers=cab)
    assert r.status_code == 200
    assert r.json()["email"] == usuarios["vendas"].email
    assert "senha_hash" not in r.json()
    r = client.patch(
        "/perfil",
        json={
            "nome": "Juliana R.",
            "telefone": "(11) 99214-0087",
        },
        headers=cab,
    )
    assert r.status_code == 200
    assert r.json()["telefone"] == "11992140087"
    registro = sessao.query(RegistroAuditoria).filter_by(acao="atualizar_perfil").one()
    assert registro.usuario_id == usuarios["vendas"].id


def test_perfil_salva_so_o_telefone_sem_mandar_o_nome(client, usuarios):
    cab = entrar(client, usuarios["vendas"].email)
    r = client.patch("/perfil", json={"telefone": "45999140087"}, headers=cab)
    assert r.status_code == 200
    assert r.json()["nome"] == usuarios["vendas"].nome


@pytest.mark.parametrize(
    "corpo",
    [
        {"nome": "Ju"},
        {"nome": "Juliana", "telefone": "123"},
        {"nome": "Juliana", "perfil": "gerente"},
        {"nome": "Juliana", "email": "outro@x.com"},
        {"nome": None},
    ],
)
def test_perfil_recusa_dados_invalidos_e_campos_do_admin(client, usuarios, corpo):
    cab = entrar(client, usuarios["vendas"].email)
    assert client.patch("/perfil", json=corpo, headers=cab).status_code == 422


def test_foto_do_perfil_troca_baixa_e_remove(client, usuarios):
    cab = entrar(client, usuarios["vendas"].email)
    assert client.get("/perfil/foto", headers=cab).status_code == 404
    r = client.put("/perfil/foto", files={"foto": ("eu.png", PNG, "image/png")}, headers=cab)
    assert r.status_code == 200
    assert r.json()["tem_foto"] is True
    baixada = client.get("/perfil/foto", headers=cab)
    assert baixada.status_code == 200
    assert baixada.content == PNG
    assert baixada.headers["cache-control"].startswith("private")
    assert client.get("/perfil/foto").status_code == 401
    r = client.delete("/perfil/foto", headers=cab)
    assert r.json()["tem_foto"] is False
    assert client.get("/perfil/foto", headers=cab).status_code == 404


def test_foto_recusa_arquivo_que_nao_e_imagem(client, usuarios):
    cab = entrar(client, usuarios["vendas"].email)
    r = client.put("/perfil/foto", files={"foto": ("x.png", b"<script>", "image/png")}, headers=cab)
    assert r.status_code == 422


def test_aparelhos_lista_marca_o_atual_e_tira_um(client, usuarios):
    email = usuarios["vendas"].email
    iphone = _entrar_com(client, email, SAFARI_IPHONE)
    pc = _entrar_com(client, email, CHROME_WINDOWS)
    lista = client.get("/perfil/aparelhos", headers=pc).json()
    assert {a["aparelho"] for a in lista} == {"Safari no iPhone", "Chrome no Windows"}
    atual = [a for a in lista if a["atual"]]
    assert [a["aparelho"] for a in atual] == ["Chrome no Windows"]
    do_iphone = next(a["id"] for a in lista if not a["atual"])
    assert client.delete(f"/perfil/aparelhos/{do_iphone}", headers=pc).status_code == 204
    assert client.get("/perfil", headers=iphone).status_code == 401
    assert client.get("/perfil", headers=pc).status_code == 200


def test_nao_tira_aparelho_de_outra_pessoa(client, usuarios):
    cab_outro = entrar(client, usuarios["outro_vendedor"].email)
    do_outro = client.get("/perfil/aparelhos", headers=cab_outro).json()[0]["id"]
    cab = entrar(client, usuarios["vendas"].email)
    assert client.delete(f"/perfil/aparelhos/{do_outro}", headers=cab).status_code == 404
    assert client.get("/perfil", headers=cab_outro).status_code == 200


def test_sair_dos_outros_mantem_so_este_aparelho(client, usuarios):
    email = usuarios["vendas"].email
    a = entrar(client, email)
    b = entrar(client, email)
    este = entrar(client, email)
    assert client.post("/perfil/aparelhos/sair-dos-outros", headers=este).status_code == 204
    assert client.get("/perfil", headers=a).status_code == 401
    assert client.get("/perfil", headers=b).status_code == 401
    assert len(client.get("/perfil/aparelhos", headers=este).json()) == 1


def test_logout_tira_so_este_aparelho(client, usuarios):
    email = usuarios["vendas"].email
    outro = entrar(client, email)
    entrar(client, email)
    client.cookies.set("pplanejados_refresh", client.cookies.get("pplanejados_refresh"), path="/")
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/perfil", headers=outro).status_code == 200


def test_historico_mostra_so_o_que_a_pessoa_fez_sem_ip(client, usuarios):
    cab = entrar(client, usuarios["vendas"].email)
    client.patch("/perfil", json={"nome": "Juliana Rocha"}, headers=cab)
    cab_outro = entrar(client, usuarios["outro_vendedor"].email)
    client.patch("/perfil", json={"nome": "Outro Nome"}, headers=cab_outro)
    itens = client.get("/perfil/historico", headers=cab).json()
    assert len(itens) == 1
    assert itens[0]["acao"] == "atualizar_perfil"
    assert "ip" not in itens[0]


def test_admin_redefinir_senha_encerra_os_aparelhos_da_pessoa(client, auth, usuarios):
    cab = entrar(client, usuarios["vendas"].email)
    alvo = str(usuarios["vendas"].id)
    corpo = {"nova_senha": "senha-nova-dada-1"}
    client.post(f"/usuarios/{alvo}/senha", json=corpo, headers=auth("gerente"))
    nova = entrar(client, usuarios["vendas"].email, "senha-nova-dada-1")
    assert client.get("/perfil", headers=cab).status_code == 401
    assert len(client.get("/perfil/aparelhos", headers=nova).json()) == 1
