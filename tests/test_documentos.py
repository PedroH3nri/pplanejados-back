from app.shared.documentos import cnpj_valido, cpf_valido
from app.shared.formatos import formatar_documento, formatar_telefone


def test_cpf():
    assert cpf_valido("52998224725")
    assert not cpf_valido("52998224724")
    assert not cpf_valido("11111111111")


def test_cnpj():
    assert cnpj_valido("11222333000181")
    assert not cnpj_valido("11222333000180")


def test_formatos():
    assert formatar_documento("11222333000181") == "11.222.333/0001-81"
    assert formatar_telefone("1133338800") == "(11) 3333-8800"
    assert formatar_telefone(None) is None
