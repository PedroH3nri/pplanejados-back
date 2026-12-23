"""Fechar venda da versão enviada, parcelas, recebimento com comprovante e indicação."""

from datetime import timedelta

from app.modules.vendas.services.venda_service import _seguro
from app.shared.datas import hoje
from tests.modules.orcamentos.test_moveis import _comodo, _salvar
from tests.modules.orcamentos.test_orcamentos import _orcamento


def _enviado(client, h, formas, **proposta):
    orc = _orcamento(client, h)
    _salvar(client, h, orc, _comodo(client, h, orc))
    url = f"/orcamentos/{orc['id']}"
    p = client.patch(f"{url}/proposta", json=proposta, headers=h).json() if proposta else None
    total = (p or client.get(f"{url}/proposta", headers=h).json())["total"]
    pix = [{"forma_id": formas["pix"], "valor": total}]
    client.patch(f"{url}/proposta", json={"pagamentos": pix}, headers=h)
    assert client.post(f"{url}/enviar", headers=h).status_code == 200
    return orc, total


def _fechar(client, h, orc, linhas, **extra):
    return client.post(
        f"/orcamentos/{orc['id']}/fechar-venda", json={"linhas": linhas, **extra}, headers=h
    )


def test_fechar_venda_gera_parcelas_e_ganha_negociacao(client, auth, formas):
    h = auth("vendas")
    orc, total = _enviado(client, h, formas)
    corpo = {"cliente_id": orc["cliente"]["id"], "ambientes": "Cozinha"}
    neg = client.post("/negociacoes", json=corpo, headers=h).json()
    dia = hoje()
    entrada = round(total - 1000, 2)
    linhas = [
        {"forma_id": formas["pix"], "valor": entrada, "vencimento": dia.isoformat()},
        {
            "forma_id": formas["credito"],
            "valor": 1000,
            "parcelas": 3,
            "vencimento": dia.isoformat(),
        },
    ]
    assert _fechar(client, h, orc, linhas[:1]).status_code == 422
    r = _fechar(client, h, orc, linhas)
    assert r.status_code == 201, r.text
    venda = r.json()
    assert venda["codigo"] == f"VEN-{dia.year}-001" and venda["valor"] == total
    assert venda["situacao"] == "aguardando_entrada" and venda["pago"] == 0
    assert "em 3x no cartão" in venda["condicao"]
    parcelas = client.get("/pagamentos", headers=h).json()
    assert parcelas["total"] == 4
    valores = sorted(p["valor"] for p in parcelas["itens"] if p["forma"] != "Pix")
    assert valores == [333.33, 333.33, 333.34]
    assert parcelas["itens"][-1]["descricao"] == "Cartão de crédito · 3 de 3"
    assert client.get(f"/orcamentos/{orc['id']}", headers=h).json()["situacao"] == "aprovado"
    funil = client.get("/negociacoes?vista=ganhas", headers=h).json()
    assert [n["id"] for n in funil] == [neg["id"]]
    assert _fechar(client, h, orc, linhas).status_code == 409
    assert (
        client.get(f"/orcamentos/{orc['id']}/venda", headers=h).json()["codigo"] == venda["codigo"]
    )


def test_so_fecha_orcamento_enviado_e_com_forma_valida(client, auth, formas):
    h = auth("vendas")
    rascunho = _orcamento(client, h)
    linha = {"forma_id": formas["pix"], "valor": 10, "vencimento": hoje().isoformat()}
    assert _fechar(client, h, rascunho, [linha]).status_code == 409
    orc, total = _enviado(client, h, formas)
    cheque = {"forma_id": formas["cheque"], "valor": total, "vencimento": hoje().isoformat()}
    assert _fechar(client, h, orc, [cheque]).status_code == 422
    longe = (hoje() + timedelta(days=2000)).isoformat()
    assert (
        _fechar(
            client, h, orc, [{**cheque, "forma_id": formas["pix"], "vencimento": longe}]
        ).status_code
        == 422
    )
    assert _fechar(client, auth("marceneiro"), orc, [linha]).status_code == 403


def test_receber_com_comprovante_e_indicacao(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    orc, total = _enviado(client, vendas, formas, indicacao_pct=5)
    linha = {"forma_id": formas["pix"], "valor": total, "vencimento": hoje().isoformat()}
    venda = _fechar(client, vendas, orc, [linha], indicador="Arquiteta Paula").json()
    assert venda["indicador"] == "Arquiteta Paula"
    assert venda["indicacao_situacao"] == "espera_entrada"
    indicacoes = client.get("/vendas?indicacoes=true", headers=vendas).json()["itens"]
    assert [v["indicacao"] for v in indicacoes] == [round(total * 0.05, 2)]
    url_ind = f"/vendas/{venda['id']}/indicacao/paga"
    assert client.post(url_ind, headers=gerente).status_code == 409
    parcela = client.get("/pagamentos", headers=vendas).json()["itens"][0]
    assert parcela["situacao"] == "vence_hoje"
    url = f"/pagamentos/{parcela['id']}/receber"
    dados = {"recebida_em": hoje().isoformat()}
    assert client.post(url, data=dados, headers=vendas).status_code == 403
    futuro = {"recebida_em": (hoje() + timedelta(days=1)).isoformat()}
    assert client.post(url, data=futuro, headers=gerente).status_code == 422
    ruim = {"comprovante": ("c.txt", b"texto", "text/plain")}
    assert client.post(url, data=dados, files=ruim, headers=gerente).status_code == 422
    pdf = {"comprovante": ("c.pdf", b"%PDF-1.4 teste", "application/pdf")}
    r = client.post(url, data=dados, files=pdf, headers=gerente)
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "recebida" and r.json()["tem_comprovante"]
    assert client.post(url, data=dados, headers=gerente).status_code == 409
    arquivo = client.get(f"/pagamentos/{parcela['id']}/comprovante", headers=vendas)
    assert arquivo.headers["content-type"] == "application/pdf"
    recebidos = client.get("/pagamentos?aba=recebidos", headers=vendas).json()
    assert recebidos["total"] == 1
    paga = client.post(url_ind, headers=gerente).json()
    assert paga["indicacao_situacao"] == "paga" and paga["situacao"] == "quitada"
    resumo = client.get("/pagamentos/resumo", headers=gerente).json()
    assert resumo["recebido_mes"] == total and resumo["entradas_aguardando"] == 0


def test_carteira_resumo_e_csv(client, auth, formas):
    vendas = auth("vendas")
    orc, total = _enviado(client, vendas, formas)
    ontem = (hoje() - timedelta(days=1)).isoformat()
    _fechar(client, vendas, orc, [{"forma_id": formas["pix"], "valor": total, "vencimento": ontem}])
    assert client.get("/pagamentos", headers=auth("outro_vendedor")).json()["total"] == 0
    assert client.get("/pagamentos", headers=auth("marceneiro")).status_code == 403
    resumo = client.get("/pagamentos/resumo", headers=vendas).json()
    assert resumo["atrasado"] == total and resumo["atrasado_qtd"] == 1
    assert resumo["entradas_aguardando"] == 1
    item = client.get("/pagamentos", headers=vendas).json()["itens"][0]
    assert item["situacao"] == "atrasada"
    csv = client.get("/pagamentos/csv", headers=vendas)
    assert csv.headers["content-type"].startswith("text/csv")
    assert "Ana Paula Ribeiro" in csv.text and "Pix · à vista" in csv.text


def test_csv_nao_deixa_texto_virar_formula():
    assert _seguro("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert _seguro("@soma") == "'@soma"
    assert _seguro("Ana") == "Ana"
