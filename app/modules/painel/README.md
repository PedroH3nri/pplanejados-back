# Módulo painel

**Para que serve:** a primeira tela do app interno. Junta, na hora, os números do mês, o funil de conversão, o financeiro, a produção, o que pede atenção e a agenda da semana. Não tem tabela própria: lê vendas, negociações, parcelas, ordens, montagens, estoque e avaliações.

**Milestone:** App interno, fase 8 (Painel, relatórios, agenda e ajustes).

## Rotas

- `GET /painel`: qualquer usuário logado. Cada bloco só vem para quem tem a ação dele; o resto vem `null`.

| Bloco | Ação | O que traz |
|---|---|---|
| `comercial` | `negociar` | vendas do mês (contra os mesmos dias do mês anterior), ticket médio e tempo de venda (90 dias contra os 90 anteriores), conversão de proposta em venda, valor em negociação, vendas por mês do ano, funil e origens (90 dias). Margem só com `ver_custos`; tabela de vendedores só com `ver_todas_carteiras`. |
| `financeiro` | `ver_pagamentos` | recebido no mês, a receber em 30 dias, em atraso e as 4 semanas à frente. |
| `producao` | `ver_producao` | ordens abertas e horas na fila; com `ver_montagens`, montagens abertas, prazo médio da venda à entrega, entregas no prazo (90 dias) e nota média dos clientes. |
| `atencao` | conforme a ação | parcela atrasada, proposta parada há mais de 7 dias, estoque abaixo do mínimo, montagem com compromisso vencido, avaliação para aprovar. |
| `agenda` | `ver_montagens` / `negociar` | próximo passo das montagens e retornos combinados com clientes, de hoje a 6 dias à frente. |

## Regras

- Vendedor vê só a própria carteira (vendas, negociações, parcelas, ordens e montagens das suas vendas), como nas outras telas.
- Dias contam no horário de Brasília (`app/shared/datas.py`).
- Conversão = das negociações abertas no período que chegaram a Proposta enviada, quantas viraram venda (`etapa_maxima` da negociação).
- Margem é a da versão enviada que virou venda (parte interna da proposta); a mínima vem dos cadastros do montador.
- Entrega no prazo = montagem entregue até a data prevista da ordem de produção.
- Textos de alerta levam nome de cliente só na resposta da API; nada vai para log.

## Dependências

`vendas`, `negociacoes`, `clientes`, `orcamentos`, `producao`, `montagens`, `catalogo`, `avaliacoes`, `montador` (margem mínima).
