from tests.conftest import SENHA, entrar


def test_login_devolve_token_e_cookie_httponly(client, usuarios):
    r = client.post("/auth/login", json={"email": "vendas@realplanejados.com.br", "senha": SENHA})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["usuario"]["perfil"] == "vendas"
    assert "senha_hash" not in corpo["usuario"]
    cookie = r.headers["set-cookie"]
    assert "pplanejados_refresh=" in cookie
    assert "HttpOnly" in cookie
    assert "samesite=strict" in cookie.lower()
    assert "Path=/api/auth" in cookie


def test_login_com_senha_errada_e_email_inexistente_tem_mesma_mensagem(client, usuarios):
    a = client.post(
        "/auth/login", json={"email": "vendas@realplanejados.com.br", "senha": "errada"}
    )
    b = client.post(
        "/auth/login", json={"email": "ninguem@realplanejados.com.br", "senha": "errada"}
    )
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_login_bloqueia_depois_de_5_erros(client, usuarios):
    restantes = []
    for _ in range(5):
        r = client.post(
            "/auth/login", json={"email": "vendas@realplanejados.com.br", "senha": "errada"}
        )
        restantes.append(r.headers["X-Tentativas-Restantes"])
    assert restantes == ["4", "3", "2", "1", "0"]
    r = client.post("/auth/login", json={"email": "vendas@realplanejados.com.br", "senha": SENHA})
    assert r.status_code == 429
    assert 0 < int(r.headers["Retry-After"]) <= 15 * 60 + 1


def test_usuario_inativo_nao_entra(client, usuarios, sessao):
    usuarios["vendas"].ativo = False
    sessao.commit()
    r = client.post("/auth/login", json={"email": "vendas@realplanejados.com.br", "senha": SENHA})
    assert r.status_code == 401


def test_rota_protegida_sem_token_da_401(client, usuarios):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auditoria").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer lixo"}).status_code == 401


def test_refresh_token_nao_serve_como_acesso(client, usuarios):
    client.post("/auth/login", json={"email": "vendas@realplanejados.com.br", "senha": SENHA})
    refresh = client.cookies.get("pplanejados_refresh")
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {refresh}"})
    assert r.status_code == 401


def test_refresh_e_logout_revogam_sessao(client, usuarios):
    cabecalho = entrar(client, "vendas@realplanejados.com.br")
    client.cookies.set("pplanejados_refresh", client.cookies.get("pplanejados_refresh"), path="/")
    r = client.post("/auth/refresh")
    assert r.status_code == 200
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me", headers=cabecalho).status_code == 401


def test_trocar_senha_exige_senha_atual_e_tira_so_os_outros_aparelhos(client, usuarios):
    outro_aparelho = entrar(client, "vendas@realplanejados.com.br")
    cabecalho = entrar(client, "vendas@realplanejados.com.br")
    r = client.post(
        "/auth/senha",
        json={"senha_atual": "errada", "nova_senha": "nova-senha-forte-1"},
        headers=cabecalho,
    )
    assert r.status_code == 400
    r = client.post(
        "/auth/senha",
        json={"senha_atual": SENHA, "nova_senha": "nova-senha-forte-1"},
        headers=cabecalho,
    )
    assert r.status_code == 204
    assert client.get("/auth/me", headers=cabecalho).status_code == 200
    assert client.get("/auth/me", headers=outro_aparelho).status_code == 401
    entrar(client, "vendas@realplanejados.com.br", "nova-senha-forte-1")


def test_gerente_redefine_senha_e_derruba_sessoes(client, auth, usuarios):
    cab_vendedor = auth("vendas")
    alvo = str(usuarios["vendas"].id)
    corpo = {"nova_senha": "senha-nova-dada-1"}
    for perfil in ("marceneiro", "outro_vendedor"):
        r = client.post(f"/usuarios/{alvo}/senha", json=corpo, headers=auth(perfil))
        assert r.status_code == 403
    r = client.post(f"/usuarios/{alvo}/senha", json=corpo, headers=auth("gerente"))
    assert r.status_code == 204
    assert client.get("/auth/me", headers=cab_vendedor).status_code == 401
    entrar(client, usuarios["vendas"].email, "senha-nova-dada-1")
    cab = entrar(client, usuarios["vendas"].email, "senha-nova-dada-1")
    assert client.get("/auth/me", headers=cab).json()["deve_trocar_senha"] is True


def test_me_traz_as_acoes_do_perfil(client, auth):
    gerente = client.get("/auth/me", headers=auth("gerente")).json()
    vendas = client.get("/auth/me", headers=auth("vendas")).json()
    assert "ver_auditoria" in gerente["acoes"]
    assert "listar_usuarios" in vendas["acoes"]
    assert "ver_todas_carteiras" not in vendas["acoes"]
    assert "ver_auditoria" not in vendas["acoes"]


def test_trocar_a_propria_senha_tira_o_aviso_de_primeiro_acesso(client, usuarios, sessao):
    usuarios["vendas"].deve_trocar_senha = True
    sessao.commit()
    cab = entrar(client, "vendas@realplanejados.com.br")
    assert client.get("/auth/me", headers=cab).json()["deve_trocar_senha"] is True
    r = client.post(
        "/auth/senha",
        json={"senha_atual": SENHA, "nova_senha": "minha-senha-2026"},
        headers=cab,
    )
    assert r.status_code == 204
    assert client.get("/auth/me", headers=cab).json()["deve_trocar_senha"] is False


def test_senha_nova_precisa_de_letras_e_numeros(client, usuarios):
    cab = entrar(client, "vendas@realplanejados.com.br")
    for fraca in ("so-letras-aqui", "1234567890123"):
        r = client.post(
            "/auth/senha", json={"senha_atual": SENHA, "nova_senha": fraca}, headers=cab
        )
        assert r.status_code == 422
