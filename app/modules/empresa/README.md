# Módulo empresa

**Para que serve:** os Ajustes da empresa: unidade de medida da equipe, lembrete padrão da agenda, meta de vendas do mês e os dados fiscais da própria empresa (razão social, CNPJ, IE, UF e regime tributário), e a chave, o modelo e o limite da IA do montador. O regime decide se o ICMS dos produtos usa CSOSN (Simples) ou CST (Presumido e Real) e quais alíquotas de PIS e COFINS valem.

**Milestone:** App interno, fase 5 (Inventário); ajustes da equipe na fase 8.

## Entidades

- `configuracao_empresa`: uma linha só, criada na primeira leitura; regime `simples`, `simples_excesso`, `presumido` ou `real` (padrão Simples, UF padrão PR); `unidade_medida` `mm` ou `cm` (padrão mm), `lembrete_agenda_min` 30, 60, 90 ou vazio (não avisar; padrão 60) e `meta_mensal` (vazia = sem meta).
- `configuracao_ia`: uma linha só; `chave_cifrada` (AES-256-GCM com a chave mestra do secret `cifra_chave`), `chave_final` (4 últimos caracteres), quem e quando cadastrou, `modelo` e `limite_dia` (vazios = padrão do servidor).

## Rotas

- `GET /empresa/fiscal`: `ver_inventario`; devolve também `icms_por` (`csosn` ou `cst`), `pis` e `cofins`.
- `PUT /empresa/fiscal`: `editar_dados_fiscais` (só gerente).
- `GET /empresa/ajustes`: qualquer usuário logado (o front usa a unidade e o lembrete padrão).
- `PUT /empresa/ajustes`: `editar_ajustes` (só gerente).
- `GET /empresa/ia`, `GET /empresa/ia/modelos`, `PUT /empresa/ia` (modelo e limite), `PUT /empresa/ia/chave` (testa na Anthropic e guarda cifrada; 400 recusada, 503 sem chave mestra ou Anthropic fora), `DELETE /empresa/ia/chave`: `configurar_ia` (só gerente).

## Regras

- PIS e COFINS: Presumido 0,65% e 3%, Real 1,65% e 7,6%; no Simples ficam vazios (vão no DAS).
- Trocar o regime não apaga nada do produto: muda só o que é calculado (`fiscal_completo`, PIS e COFINS).
- O sistema guarda medidas sempre em mm; a unidade muda só como a tela mostra e recebe.
- A meta do mês aparece no relatório Previsão de fechamento (quanto falta).
- Toda alteração fica na auditoria.
- IA: chave do app > chave do servidor (`PPLANEJADOS_IA_CHAVE` ou arquivo) > desligada. A chave nunca sai da API: só o final. Sem `PPLANEJADOS_CIFRA_CHAVE`/`_ARQUIVO` (32 bytes em base64) não dá para cadastrar pela tela. Trocar a chave mestra torna a chave do app ilegível (volta para a do servidor até recadastrar). Remover no app não revoga na Anthropic.

## Dependências

`auditoria`, `usuarios`, `shared/campos`, `core/cifra`, `montador` (só o registro de gerações, para o uso de hoje).
