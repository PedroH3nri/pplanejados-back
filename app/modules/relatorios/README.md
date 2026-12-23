# Módulo relatorios

**Para que serve:** os relatórios do app interno (menu Relatórios), calculados na hora a partir das vendas, versões enviadas dos orçamentos, negociações, auditoria, montagens, ordens de produção, estoque e compras. Não tem tabela própria.

**Milestone:** App interno, fase 8 (Painel, relatórios, agenda e ajustes). Protótipo aprovado: Main.dc.html, tela Relatórios.

## Rotas

- `GET /relatorios` (`ver_relatorios`: gerente e marceneiro): relatórios que o usuário pode abrir (chave, título, grupo).
- `GET /relatorios/{chave}?periodo=30|90|ano&vendedor_id=`: o relatório pronto para a tela (indicadores, blocos de barras, colunas ou tabela, nota). Números já vêm escritos no formato brasileiro; o CSV da tela sai das tabelas.

| Chave | Grupo | Ações | O que mostra |
|---|---|---|---|
| `vendas` | Comercial | `negociar` + `ver_todas_carteiras` | fechado, vendas, ticket, desconto médio; fechado por mês (6 meses), por vendedor, lista das vendas |
| `funil` | Comercial | idem | quantas negociações abertas no período chegaram a cada etapa; tempo médio em cada etapa (pela auditoria) |
| `conversao` | Comercial | idem | orçamentos com primeiro envio no período, aprovados, dias até aprovar, versões; conversão por ambiente e por faixa de valor |
| `vendedores` | Comercial | idem | negociações, orçamentos, fechado, conversão, ticket e desconto por vendedor |
| `origem` | Comercial | idem | negociações abertas e fechado por origem do cliente |
| `previsao` | Comercial | idem | retrato de hoje: fechado no mês, em negociação, previsão ponderada pela chance da etapa |
| `perdas` | Comercial | idem | motivos e lista das negociações perdidas no período |
| `mapa` | Montagens | idem + `ver_montagens` | montagens entregues no período e em andamento por bairro do endereço do orçamento: quantas, vendido, nota média |
| `obras` | Montagens | `ver_montagens` | entregues no período, no prazo (contra a entrega prevista da OP), atraso médio, nota do cliente |
| `marcenaria` | Produção | `editar_producao` | ordens concluídas, horas previstas pelo montador, horas por móvel, fila por etapa |
| `aproveitamento` | Produção | `editar_producao` | chapas baixadas, retalhos gerados e reaproveitados (material, espessura e textura) |
| `estoque` | Inventário e margem | `editar_inventario` | valor pelo custo médio, giro anualizado, parados há 90 dias, abaixo do mínimo, consumo |
| `compras` | Inventário e margem | `editar_inventario` | comprado por fornecedor (notas não estornadas), pedidos, atrasados, prazo prometido x real |
| `margem` | Inventário e margem | idem + `ver_custos` | margem média, abaixo da mínima, desconto, indicações pagas; margem por ambiente |

## Regras

- Período: últimos 30 ou 90 dias contando hoje, ou do 1º de janeiro até hoje; comparação com o período anterior de mesmo tamanho. Dias no horário de Brasília.
- Venda conta no dia em que foi fechada; desconto, ambientes e margem vêm da versão enviada que virou venda.
- Chance da previsão: possível cliente 5%, medição 15%, projeto 3D 35%, proposta enviada 50%.
- Relatório fora das ações do usuário responde 404 (não revela que existe).
- Nenhum dado de cliente vai para log.

## Pendências

Produtividade da montagem (não há apontamento de móveis por montador e dia); mapa desenhado (a tela mostra a tabela por bairro, sem mapa); horas reais por etapa da marcenaria (só o previsto); Site (Google Analytics 4 e mapa de calor) depende das credenciais do GA4 e da coleta no site. Meta de vendas do mês (prevista para Ajustes).

## Dependências

`vendas`, `orcamentos`, `negociacoes`, `clientes`, `auditoria`, `montador` (margem mínima e desconto máximo), `montagens`, `avaliacoes`, `producao`, `catalogo`, `estoque`, `compras`.
