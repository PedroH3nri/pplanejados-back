# Módulo estoque

**Para que serve:** saldo dos produtos movido só por movimentos, entrada por nota fiscal de compra (com custo médio e frete rateado), ajustes de inventário e as chapas livres que o plano de corte do montador usa.

**Milestone:** App interno, fase 5 (Inventário); retalhos e baixa na fase 6 (Fábrica).

## Entidades

- `movimento_estoque`: produto, tipo (`entrada`, `estorno`, `ajuste`, `baixa`), quantidade, saldo depois, nota de origem, referência ou motivo, autor. `baixa` é a saída no corte de uma ordem de produção (referência = código da OP).
- `retalho`: código R-NNNN, material, espessura, textura, largura × altura, origem (OP que gerou), local, situação (`livre`, `reservado`, `usado`) e a ordem que o reservou.
- `nota_entrada`: fornecedor, número, série, chave de acesso (opcional), emissão, frete, totais, pedido de compra ligado (opcional), estorno com motivo.
- `nota_entrada_item`: produto, quantidade, custo unitário da nota, frete rateado e custo efetivo (custo + frete por unidade).

## Rotas

- `GET /estoque/resumo`, `GET /estoque/movimentos?produto_id=&tipo=&busca=` (10 por página), `GET /estoque/notas?fornecedor_id=&produto_id=&busca=` (10 por página), `GET /estoque/notas/{id}`, `GET /estoque/produtos/{id}/fornecedores`, `GET /estoque/chapas`, `GET /estoque/retalhos?situacao=` (10 por página): `ver_inventario`.
- `POST /estoque/ajustes`, `POST /estoque/notas`, `POST /estoque/notas/{id}/estorno`: `editar_inventario` (gerente e marceneiro).

## Regras

- O saldo só muda por movimento, com a linha do produto travada, e nunca fica negativo (regra no serviço e CHECK no banco).
- Toda entrada de compra é por nota de um fornecedor ativo. A mesma nota (fornecedor, número e série, ou chave) não entra duas vezes; emissão não pode ser futura.
- Frete rateado pelo valor de cada item (pela quantidade se a nota vier zerada); o centavo que sobra vai para o último item.
- Custo médio ponderado: (saldo × custo atual + quantidade × custo efetivo) ÷ (saldo + quantidade). Sem saldo, vale o custo efetivo da nota.
- Nota não se edita, se estorna: o estorno tira a quantidade, devolve o custo médio de antes e é bloqueado se parte do material já saiu ou está reservada.
- Ajuste sempre com motivo e diferente de zero.
- `GET /estoque/chapas`: produtos em chapa com material, espessura e tamanho, com o livre (saldo − reservado) arredondado para baixo. O montador usa essa lista no plano de corte, e o orçamento sempre calcula com ela (o estoque enviado pelo navegador é ignorado).
- `GET /estoque/chapas` traz também os retalhos livres (`tipo: retalho`, id `r<hex>`), que o plano de corte usa antes de abrir chapa nova.
- Retalho nasce da sobra do corte (300 × 200 mm ou mais) quando a ordem conclui a etapa Corte; vira reservado quando outra ordem o usa e usado quando essa ordem corta.
- Toda nota, estorno e ajuste fica na auditoria.

## Dependências

`catalogo`, `fornecedores`, `compras` (só o modelo do pedido), `montador` (formato do estoque do plano de corte), `auditoria`, `usuarios`; `producao` reserva e dá baixa.
