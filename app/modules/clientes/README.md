# Clientes

Pessoas e empresas atendidas, do primeiro contato à montagem concluída. A carteira de cada vendedor é dele; o gerente vê todas.

**Fase:** 1 (Clientes e negociação)

## Entidades

- `Cliente`: tipo (PF/PJ), nome, CPF/CNPJ (só dígitos, único), telefone, e-mail, origem (`configurador`, `indicacao`, `instagram`, `google`, `whatsapp`, `loja`, `outro`), vendedor e consentimento de contato.
- `Endereco`: endereços de obra do cliente.

## Rotas

- `GET /clientes`, `GET /clientes/{id}`, `GET /clientes/{id}/historico`: ação `ver_clientes` (gerente e vendas)
- `POST /clientes`, `PATCH /clientes/{id}`, `POST /clientes/{id}/enderecos`, `PATCH` e `DELETE /clientes/{id}/enderecos/{endereco_id}`: ação `editar_clientes`
- Filtros de `GET /clientes`: `busca`, `vendedor_id` (só gerente), `tipo` (`PF`/`PJ`) e `situacao` (`sem_negociacao`, `em_negociacao`, `venda_fechada`, `negociacao_perdida`)

## Regras de negócio

- A ficha (`GET /clientes/{id}`) traz CPF/CNPJ completo, endereços de obra e negociações do cliente (decisão do Pedro em 08/12/2026: não mascarar). Toda alteração de cliente e endereço fica na auditoria só com os nomes dos campos.
- Endereço removido é desativado, não apagado. `consentimento_contato` no PATCH marca a data do aceite ou limpa.
- Vendedor vê os clientes dele e os das negociações que atende; quem tem `ver_todas_carteiras` (gerente) vê todos e escolhe o vendedor.
- Situação na lista vem das negociações: Em negociação, Venda fechada, Negociação perdida ou Sem negociação. Último contato é o contato mais recente registrado.
- Lista paginada de 10 em 10, busca por nome, telefone (4+ dígitos), bairro ou cidade.
