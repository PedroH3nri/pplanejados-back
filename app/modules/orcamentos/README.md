# Módulo orcamentos

**Para que serve:** orçamento de móveis planejados aberto para um endereço do cliente (fluxo: cadastrar cliente → adicionar endereço → abrir orçamento → definir cômodos → móveis do montador → proposta).

**Milestone:** App interno, fase 3 (orçamentos com o montador). Cobre o rascunho por cômodos, os móveis do montador em cada cômodo e a proposta (desconto, indicação, formas de pagamento, aprovação do gerente, envio e versões). Fechar a venda (fase 4) fica no módulo `vendas`.

## Entidades

- `orcamento`: código `ORC-AAAA-NNN` (sequência do ano), cliente, endereço, vendedor e situação (rascunho, enviado, aprovado, recusado, cancelado).
- `comodo_orcamento`: tipo (lista fixa, igual ao protótipo), identificação, o que o cliente pediu, combinação e um material por parte (caixa, portas, puxador, tampo). Vazio = "cliente ainda não escolheu".
- `medida_comodo`: onde, largura, altura e profundidade, sempre em milímetros (cm é só exibição).
- `montador_retrato` (do módulo montador): cada versão congelada de um móvel, agora ligada ao cômodo (`comodo_id`) e com `removido_em` quando o item sai do rascunho.
- `pagamento_orcamento`: linhas da condição de pagamento (forma, valor, parcelas).
- `versao_orcamento`: proposta congelada a cada envio (itens, valores, pagamento; custo e margem numa parte interna).
- No `orcamento`: `versao`, `desconto_pct`, `indicacao_pct`, `prazo_dias`, `validade_dias`, `enviado_em` e a aprovação (`aprovacao_pedida_em`, `aprovado_por_id`, `aprovado_em`, `aprovacao_assinatura`).
- `foto_comodo`: arquivo fora do banco, nome aleatório, em `PPLANEJADOS_ARQUIVOS_DIR/orcamentos`.

## Rotas

- `GET /orcamentos` (busca por cliente ou código, situação, vendedor, cliente; 10 por página)
- `GET /orcamentos/opcoes`: tipos de cômodo e materiais de cada parte (dos cadastros do montador)
- `POST /orcamentos` (`cliente_id`, `endereco_id`), `GET /orcamentos/{id}`
- `POST /orcamentos/{id}/comodos`, `PATCH|DELETE /orcamentos/{id}/comodos/{comodo_id}`
- `POST /orcamentos/{id}/comodos/{comodo_id}/fotos`, `GET|DELETE /orcamentos/{id}/fotos/{foto_id}`

- `GET /orcamentos/{id}/moveis`: última versão de cada item
- `POST /orcamentos/{id}/comodos/{comodo_id}/moveis`: salva o móvel do montador (sem `item` = item novo; com `item` = versão seguinte)
- `GET /orcamentos/{id}/moveis/{item}/versoes`, `DELETE /orcamentos/{id}/moveis/{item}`
- `POST|GET /orcamentos/{id}/moveis/{item}/fotos-obra`: fotos da obra tiradas pela AR (em qualquer situação)
- `GET /orcamentos/{id}/versoes/{retrato_id}/projeto` (reabrir no montador), `POST .../recalcular` (preço com os valores de hoje, nada muda)

- `GET|PATCH /orcamentos/{id}/proposta`: resumo (subtotal, desconto, total, indicação, pagamentos, pendências) e alteração do rascunho
- `POST /orcamentos/{id}/proposta/pedir-aprovacao` (vendas), `POST .../proposta/aprovar` (`aprovar_orcamento`, só gerente)
- `POST /orcamentos/{id}/enviar` (congela a versão), `POST /orcamentos/{id}/nova-versao`, `GET /orcamentos/{id}/versoes/{numero}`

## Regras

- O endereço precisa ser ativo e do próprio cliente.
- Só o rascunho muda; depois de enviado, a mudança vira nova versão (409).
- Material só entra se existir nos cadastros; medida entre 1 e 100.000 mm; até 30 medidas e 20 fotos por cômodo.
- Foto só JPEG, PNG ou WebP até 5 MB, conferida pelos primeiros bytes.
- Vendedor vê só os próprios orçamentos; gerente vê todos (`ver_orcamentos`); criar e editar pede `salvar_orcamento`.
- Preço do móvel é sempre calculado no back, com as chapas livres do estoque (`GET /estoque/chapas`); o estoque enviado pelo navegador é ignorado. Quem não tem `editar_custos` não manda parâmetros de custo (valem os da empresa); a margem mínima é sempre 25% e a indicação só entra na proposta.
- Custo e margem só saem para quem tem `ver_custos` (vendas vê o preço e o aviso de margem abaixo da mínima).
- Remover o cômodo tira os móveis dele do rascunho.
- Proposta: total = subtotal dos móveis − desconto; indicação (até 10% do total) e taxas de cartão saem do lucro; margem = lucro ÷ total, no orçamento inteiro.
- Desconto acima de 8% ou margem abaixo de 25% precisam de aprovação do gerente. A aprovação guarda a assinatura dos valores (desconto, indicação, total, custo, taxas) e deixa de valer se algum mudar. Gerente que envia aprova na hora (fica na auditoria).
- Enviar exige pelo menos um móvel, formas ativas, parcelas dentro do limite da forma e a soma dos pagamentos igual ao total. A validade conta do dia do envio.
- "Cliente aprovou: fechar venda" (`POST /orcamentos/{id}/fechar-venda`, módulo `vendas`) leva o enviado a aprovado.
- Nova versão só a partir do enviado: volta a rascunho com `versao + 1`; as versões enviadas ficam guardadas.
- Toda criação, alteração e remoção fica na auditoria.

## Dependências

`clientes` (cliente e endereço), `vendas` (formas de pagamento), `montador` (texturas, puxadores e pedras para os materiais), `auditoria`, `shared/arquivos`.
