# Módulo empresa

**Para que serve:** dados fiscais da própria empresa (razão social, CNPJ, IE, UF e regime tributário). O regime decide se o ICMS dos produtos usa CSOSN (Simples) ou CST (Presumido e Real) e quais alíquotas de PIS e COFINS valem.

**Milestone:** App interno, fase 5 (Inventário).

## Entidades

- `configuracao_empresa`: uma linha só, criada na primeira leitura; regime `simples`, `simples_excesso`, `presumido` ou `real` (padrão Simples, UF padrão PR).

## Rotas

- `GET /empresa/fiscal`: `ver_inventario`; devolve também `icms_por` (`csosn` ou `cst`), `pis` e `cofins`.
- `PUT /empresa/fiscal`: `editar_dados_fiscais` (só gerente).

## Regras

- PIS e COFINS: Presumido 0,65% e 3%, Real 1,65% e 7,6%; no Simples ficam vazios (vão no DAS).
- Trocar o regime não apaga nada do produto: muda só o que é calculado (`fiscal_completo`, PIS e COFINS).
- Toda alteração fica na auditoria.

## Dependências

`auditoria`, `usuarios`, `shared/campos`.
