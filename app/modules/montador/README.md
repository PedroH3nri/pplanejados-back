# Módulo montador

**Para que serve:** o cálculo oficial do montador paramétrico de móveis: geometria das peças, plano de corte com o estoque, custo e preço, etiquetas, plano de montagem, pedido de tampo para a marmoraria, exportação para AR e a biblioteca de móveis salvos. O front repete só a geometria para a prévia; os mesmos casos JSON (`tests/modules/montador/casos/`) são testados nos dois lados.

**Milestone:** Montador 3D (fases 1 a 9) e App interno, fase 6 (Fábrica: Móveis salvos).

## Entidades

- `montador_retrato`: versão congelada de um móvel salvo no orçamento (pedido de cálculo, cálculo, preço, custo, margem, foto).
- `montador_movel_salvo`: móvel da biblioteca (projeto, nome, ambiente, medidas, preço sugerido no dia em que foi salvo, quantas vezes foi usado, foto, autor).
- `montador_foto_obra`: foto da obra ligada a um item do orçamento.

## Rotas

- `GET /montador/moveis-salvos?busca=&ambiente=` (paginada), `POST /montador/moveis-salvos`, `GET /montador/moveis-salvos/{id}`, `POST /montador/moveis-salvos/{id}/usar`, `GET /montador/moveis-salvos/{id}/foto`: `usar_montador` (gerente, marceneiro e vendas).
- O cálculo e os retratos são usados pelas rotas de `orcamentos` (móveis do orçamento) e de `producao` (plano da ordem).

## Regras

- Móvel salvo é uma cópia: usar ou abrir não muda o original. "Usar" conta um uso.
- Medidas do móvel salvo = caixa que envolve todos os elementos (elemento girado 90° troca largura e profundidade).
- Preço do móvel salvo é o sugerido no dia, com o estoque do banco; serve de referência, o orçamento recalcula.
- Nome sem `<`, `>` ou caracteres de controle; foto só como data URL de imagem.

## Dependências

`estoque` (chapas livres para o plano de corte), `usuarios`.
