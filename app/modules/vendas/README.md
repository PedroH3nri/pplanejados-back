# Módulo vendas

**Para que serve:** o que a empresa aceita como pagamento, o fechamento da venda (VEN) a partir da versão enviada do orçamento, as parcelas a receber e a indicação a pagar.

**Milestone:** App interno, fase 3 (formas de pagamento da proposta) e fase 4 (fechar venda e Pagamentos).

## Entidades

- `forma_pagamento`: nome, frase usada na condição ("no Pix"), ativa, parcelas até, taxa (%) e dias até o dinheiro cair na conta. A migração já cria Pix, Dinheiro, Transferência, Boleto, Cartão de crédito, Cartão de débito (ativas), Cheque e Financiamento bancário (desligadas).
- `venda`: código `VEN-AAAA-NNN`, orçamento (um só), cliente, vendedor, negociação ganha, versão fechada, valor, indicação (% e valor), quem indicou e quando a indicação foi paga.
- `parcela`: venda, forma, número/de, vencimento, valor, recebimento (data, quem registrou) e comprovante (arquivo fora do banco, em `PPLANEJADOS_ARQUIVOS_DIR/comprovantes`).

## Rotas

- `GET /formas-pagamento` (ativas; `?todas=true` inclui as desligadas): quem tem `ver_orcamentos`
- `POST /formas-pagamento`, `PATCH /formas-pagamento/{id}`: só `editar_formas_pagamento` (gerente)
- `POST /orcamentos/{id}/fechar-venda` (`fechar_venda`), `GET /orcamentos/{id}/venda`
- `GET /pagamentos?aba=receber|recebidos&busca=` (10 por página), `GET /pagamentos/resumo`, `GET /pagamentos/csv` (`ver_pagamentos`)
- `POST /pagamentos/{id}/receber` (formulário: `recebida_em` e `comprovante` opcional; `receber_pagamento`, só gerente), `GET /pagamentos/{id}/comprovante`
- `GET /vendas?indicacoes=true`, `POST /vendas/{id}/indicacao/paga` (`pagar_indicacao`, só gerente)

## Regras

- Só as formas ativas aparecem no orçamento; pelo menos uma fica ativa.
- Nome único (sem diferenciar maiúsculas); parcelas de 1 a 48, taxa de 0 a 30%, dias de 0 a 180.
- A taxa sai do lucro e entra na margem do orçamento.
- Fechar venda só a partir do orçamento enviado; o valor é o total da versão enviada e a soma das linhas tem que bater com ele. Cada linha gera parcelas mensais a partir do 1º vencimento; os centavos que sobram vão na última.
- Fechar a venda aprova o orçamento e move a negociação aberta mais recente do cliente para Ganho.
- Recebimento: data até hoje (no máximo um ano para trás); comprovante só PDF ou imagem até 5 MB, conferido pelos primeiros bytes. Qualquer parcela em aberto pode ser recebida.
- Situação da parcela: recebida, atrasada, vence hoje, vence em até 7 dias ou a vencer.
- A indicação fica liberada quando a primeira parcela (a entrada) é recebida; só então pode ser marcada como paga.
- Vendedor vê só a própria carteira; gerente vê tudo. O CSV usa `;`, BOM e neutraliza texto que viraria fórmula na planilha.
- Toda criação e alteração fica na auditoria.

## Dependências

`orcamentos` (proposta e versão enviada), `negociacoes` (ganho pela venda), `clientes`, `auditoria`, `usuarios`, `shared/arquivos`.
