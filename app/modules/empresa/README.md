# Módulo empresa

**Para que serve:** os Ajustes da empresa: unidade de medida da equipe, lembrete padrão da agenda, meta de vendas do mês e os dados fiscais da própria empresa (razão social, CNPJ, IE, UF e regime tributário). O regime decide se o ICMS dos produtos usa CSOSN (Simples) ou CST (Presumido e Real) e quais alíquotas de PIS e COFINS valem.

**Milestone:** App interno, fase 5 (Inventário); ajustes da equipe na fase 8.

## Entidades

- `configuracao_empresa`: uma linha só, criada na primeira leitura; regime `simples`, `simples_excesso`, `presumido` ou `real` (padrão Simples, UF padrão PR); `unidade_medida` `mm` ou `cm` (padrão mm), `lembrete_agenda_min` 30, 60, 90 ou vazio (não avisar; padrão 60) e `meta_mensal` (vazia = sem meta).

## Rotas

- `GET /empresa/fiscal`: `ver_inventario`; devolve também `icms_por` (`csosn` ou `cst`), `pis` e `cofins`.
- `PUT /empresa/fiscal`: `editar_dados_fiscais` (só gerente).
- `GET /empresa/ajustes`: qualquer usuário logado (o front usa a unidade e o lembrete padrão).
- `PUT /empresa/ajustes`: `editar_ajustes` (só gerente).

## Regras

- PIS e COFINS: Presumido 0,65% e 3%, Real 1,65% e 7,6%; no Simples ficam vazios (vão no DAS).
- Trocar o regime não apaga nada do produto: muda só o que é calculado (`fiscal_completo`, PIS e COFINS).
- O sistema guarda medidas sempre em mm; a unidade muda só como a tela mostra e recebe.
- A meta do mês aparece no relatório Previsão de fechamento (quanto falta).
- Toda alteração fica na auditoria.

## Dependências

`auditoria`, `usuarios`, `shared/campos`.
