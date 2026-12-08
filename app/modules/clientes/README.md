# Clientes

Pessoas e empresas atendidas, do primeiro contato à montagem concluída. A carteira de cada vendedor é dele; o gerente vê todas.

**Fase:** 1 (Clientes e negociação)

## Entidades

- `Cliente`: tipo (PF/PJ), nome, CPF/CNPJ (só dígitos, único), telefone, e-mail, origem (`configurador`, `indicacao`, `instagram`, `google`, `whatsapp`, `loja`, `outro`), vendedor e consentimento de contato.
- `Endereco`: endereços de obra do cliente.

## Rotas

- `GET /clientes`, `GET /clientes/{id}`, `GET /clientes/{id}/historico`: ação `ver_clientes` (gerente e vendas)
- `POST /clientes`, `PATCH /clientes/{id}`, `POST /clientes/{id}/enderecos`: ação `editar_clientes`
- `GET /clientes/{id}/dados-pessoais`: ação `ver_documento_cliente`; cada consulta grava `ver_dados_pessoais` na auditoria

## Regras de negócio

- CPF/CNPJ sai sempre mascarado (`***.482.***-07`); o completo e o endereço inteiro só pela rota de dados pessoais, que fica auditada.
- Vendedor vê os clientes dele e os das negociações que atende; quem tem `ver_todas_carteiras` (gerente) vê todos e escolhe o vendedor.
- Situação na lista vem das negociações: Em negociação, Venda fechada, Negociação perdida ou Sem negociação. Último contato é o contato mais recente registrado.
- Lista paginada de 10 em 10, busca por nome, telefone (4+ dígitos), bairro ou cidade.
