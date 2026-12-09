# Módulo vendas

**Para que serve:** o que a empresa aceita como pagamento e, na fase 4, o fechamento da venda (VEN) e os recebimentos.

**Milestone:** App interno, fase 3 (formas de pagamento da proposta). Fechar venda e Pagamentos vêm na fase 4.

## Entidades

- `forma_pagamento`: nome, frase usada na condição ("no Pix"), ativa, parcelas até, taxa (%) e dias até o dinheiro cair na conta. A migração já cria Pix, Dinheiro, Transferência, Boleto, Cartão de crédito, Cartão de débito (ativas), Cheque e Financiamento bancário (desligadas).

## Rotas

- `GET /formas-pagamento` (ativas; `?todas=true` inclui as desligadas): quem tem `ver_orcamentos`
- `POST /formas-pagamento`, `PATCH /formas-pagamento/{id}`: só `editar_formas_pagamento` (gerente)

## Regras

- Só as formas ativas aparecem no orçamento; pelo menos uma fica ativa.
- Nome único (sem diferenciar maiúsculas); parcelas de 1 a 48, taxa de 0 a 30%, dias de 0 a 180.
- A taxa sai do lucro e entra na margem do orçamento.
- Toda criação e alteração fica na auditoria.

## Dependências

`auditoria`, `usuarios`.
