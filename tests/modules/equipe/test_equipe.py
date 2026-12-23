from app.modules.auditoria.models import RegistroAuditoria
from app.modules.equipe.models import Funcionario
from app.modules.usuarios.models import Usuario

SENHA = "senha-inicial-1"


def _funcionario(client, cab, nome, funcao="montador", **extra):
    """Cadastra um funcionário e devolve a resposta em JSON."""
    r = client.post(
        "/equipe/funcionarios", json={"nome": nome, "funcao": funcao, **extra}, headers=cab
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_funcionario_sem_acesso_nao_ganha_login(client, auth, sessao):
    admin = auth("gerente")
    joao = _funcionario(client, admin, "João Ferreira", telefone="(11) 95412-7730")
    assert joao["acesso"] is None
    assert joao["telefone"] == "11954127730"
    assert joao["de_montagem"] is True
    assert sessao.query(Usuario).filter_by(nome="João Ferreira").count() == 0
    nomes = [f["nome"] for f in client.get("/equipe/funcionarios", headers=auth("gerente")).json()]
    assert "João Ferreira" in nomes


def test_so_gerente_cadastra_e_acesso_cria_login_auditado(client, auth, sessao):
    novo = {
        "nome": "Nova Pessoa",
        "funcao": "vendedor",
        "acesso": {
            "email": "Nova@RealPlanejados.com.br",
            "perfil": "vendas",
            "senha_inicial": SENHA,
        },
    }
    for perfil in ("marceneiro", "vendas"):
        r = client.post("/equipe/funcionarios", json=novo, headers=auth(perfil))
        assert r.status_code == 403
    r = client.post("/equipe/funcionarios", json=novo, headers=auth("gerente"))
    assert r.status_code == 201, r.text
    assert r.json()["acesso"]["email"] == "nova@realplanejados.com.br"
    repetido = client.post("/equipe/funcionarios", json=novo, headers=auth("gerente"))
    assert repetido.status_code == 409
    assert sessao.query(RegistroAuditoria).filter_by(entidade="usuario", acao="criar").count() == 1
    entrou = client.post(
        "/auth/login", json={"email": "nova@realplanejados.com.br", "senha": SENHA}
    )
    assert entrou.status_code == 200
    assert entrou.json()["usuario"]["deve_trocar_senha"] is True


def test_acesso_sem_senha_inicial_e_recusado(client, auth):
    corpo = {
        "nome": "Sem Senha",
        "funcao": "vendedor",
        "acesso": {"email": "s@x.com", "perfil": "vendas"},
    }
    r = client.post("/equipe/funcionarios", json=corpo, headers=auth("gerente"))
    assert r.status_code == 422
    assert "senha inicial" in r.json()["detail"]


def _do_usuario(sessao, usuario, funcao="administrativo"):
    """Ficha de funcionário para um usuário criado pela fixture."""
    f = Funcionario(nome=usuario.nome, funcao=funcao, usuario=usuario)
    sessao.add(f)
    sessao.commit()
    return str(f.id)


def test_nao_deixa_sistema_sem_gerente(client, auth, sessao, usuarios):
    pedro = _do_usuario(sessao, usuarios["gerente"])
    admin = auth("gerente")
    corpo = {"acesso": {"email": usuarios["gerente"].email, "perfil": "vendas"}}
    assert (
        client.patch(f"/equipe/funcionarios/{pedro}", json=corpo, headers=admin).status_code == 409
    )
    sair = client.patch(f"/equipe/funcionarios/{pedro}", json={"ativo": False}, headers=admin)
    assert sair.status_code == 409


def test_trocar_perfil_derruba_e_desativar_bloqueia_login(client, auth, sessao, usuarios):
    juliana = _do_usuario(sessao, usuarios["vendas"], "vendedor")
    sessao_dela = auth("vendas")
    admin = auth("gerente")
    corpo = {"acesso": {"email": usuarios["vendas"].email, "perfil": "gerente"}}
    assert (
        client.patch(f"/equipe/funcionarios/{juliana}", json=corpo, headers=admin).status_code
        == 200
    )
    assert client.get("/auth/me", headers=sessao_dela).status_code == 401
    r = client.patch(f"/equipe/funcionarios/{juliana}", json={"ativo": False}, headers=admin)
    assert r.json()["ativo"] is False
    assert r.json()["acesso"]["ativo"] is False
    login = client.post(
        "/auth/login", json={"email": usuarios["vendas"].email, "senha": "senha-forte-123"}
    )
    assert login.status_code == 401


def test_nome_do_perfil_aparece_no_funcionario(client, auth, sessao, usuarios):
    ivo = _do_usuario(sessao, usuarios["marceneiro"], "marceneiro")
    client.patch("/perfil", json={"nome": "Ivo Lima Souza"}, headers=auth("marceneiro"))
    f = client.get(f"/equipe/funcionarios/{ivo}", headers=auth("gerente")).json()
    assert f["nome"] == "Ivo Lima Souza"


def test_equipe_move_pessoas_e_lider_precisa_estar_nela(client, auth):
    admin, gerente = auth("gerente"), auth("marceneiro")
    joao = _funcionario(client, admin, "João Ferreira")["id"]
    diego = _funcionario(client, admin, "Diego Santos", "ajudante")["id"]
    juliana = _funcionario(client, admin, "Juliana Rocha", "vendedor")["id"]
    fora = {"nome": "Equipe Marcos", "membros": [joao], "lider_id": diego}
    assert client.post("/equipe/equipes", json=fora, headers=gerente).status_code == 422
    vendedora = {"nome": "Equipe Marcos", "membros": [juliana]}
    assert client.post("/equipe/equipes", json=vendedora, headers=gerente).status_code == 422
    a = client.post(
        "/equipe/equipes",
        json={"nome": "Equipe Marcos", "membros": [joao, diego], "lider_id": joao},
        headers=gerente,
    ).json()
    assert [m["nome"] for m in a["membros"]] == ["Diego Santos", "João Ferreira"]
    assert a["lider"]["id"] == joao
    repetida = client.post(
        "/equipe/equipes", json={"nome": "equipe marcos", "membros": [diego]}, headers=gerente
    )
    assert repetida.status_code == 409
    b = client.post(
        "/equipe/equipes", json={"nome": "Equipe Rafael", "membros": [joao]}, headers=gerente
    )
    assert b.status_code == 201
    equipes = {e["nome"]: e for e in client.get("/equipe/equipes", headers=gerente).json()}
    assert [m["nome"] for m in equipes["Equipe Marcos"]["membros"]] == ["Diego Santos"]
    assert equipes["Equipe Marcos"]["lider"] is None
    assert (
        client.get(f"/equipe/funcionarios/{joao}", headers=admin).json()["equipe"]["nome"]
        == "Equipe Rafael"
    )


def test_quem_nao_e_de_montagem_sai_da_equipe(client, auth):
    admin = auth("gerente")
    joao = _funcionario(client, admin, "João Ferreira")["id"]
    eq = client.post(
        "/equipe/equipes", json={"nome": "Equipe A", "membros": [joao]}, headers=auth("gerente")
    ).json()
    r = client.patch(f"/equipe/funcionarios/{joao}", json={"funcao": "vendedor"}, headers=admin)
    assert r.json()["equipe"] is None
    volta = client.patch(
        f"/equipe/funcionarios/{joao}", json={"equipe_id": eq["id"]}, headers=admin
    )
    assert volta.status_code == 422


def test_vendas_nao_monta_equipe_nem_ve_funcionarios(client, auth):
    cab = auth("vendas")
    assert client.get("/equipe/equipes", headers=cab).status_code == 403
    assert client.get("/equipe/funcionarios", headers=cab).status_code == 403
