# Módulo montador

**Para que serve:** o cálculo oficial do montador paramétrico de móveis: geometria das peças, plano de corte com o estoque, custo e preço, etiquetas, plano de montagem, pedido de tampo para a marmoraria, exportação para AR e a biblioteca de móveis salvos. O front repete só a geometria para a prévia; os mesmos casos JSON (`tests/modules/montador/casos/`) são testados nos dois lados.

**Milestone:** Montador 3D (fases 1 a 9) e App interno, fase 6 (Fábrica: Móveis salvos e Cadastros do montador).

## Entidades

- `montador_retrato`: versão congelada de um móvel salvo no orçamento (pedido de cálculo, cálculo, preço, custo, margem, foto).
- `montador_movel_salvo`: móvel da biblioteca (projeto, nome, ambiente, medidas, preço sugerido no dia em que foi salvo, quantas vezes foi usado, foto, autor).
- `montador_foto_obra`: foto da obra ligada a um item do orçamento.
- `montador_textura`, `montador_modelo_puxador`, `montador_pedra`: catálogo do montador (com foto e situação ativa/fora de linha). Textura tem espessuras e adicional sobre o preço da chapa.
- `montador_valor`: mão de obra e margem da empresa (hora da marcenaria, hora de instalação, recorte, frete, margem padrão, margem mínima, desconto sem aprovação).

## Rotas

- `GET /montador/moveis-salvos?busca=&ambiente=` (paginada), `POST /montador/moveis-salvos`, `GET /montador/moveis-salvos/{id}`, `POST /montador/moveis-salvos/{id}/usar`, `GET /montador/moveis-salvos/{id}/foto`: `usar_montador` (gerente, marceneiro e vendas).
- `GET /montador/cadastros/{texturas|puxadores|pedras}`, `GET /montador/cadastros/{tipo}/{id}/foto`, `GET /montador/cadastros/regras`, `GET /montador/cadastros/permissoes`: `usar_montador`.
- `PUT /montador/cadastros/{texturas|puxadores|pedras}/{id}` e `PUT /montador/cadastros/{tipo}/{id}/foto`: `editar_cadastros` (gerente e marceneiro).
- `GET /montador/cadastros/valores`: `ver_custos` (gerente e marceneiro); `PUT`: `editar_custos` (só gerente).
- O cálculo e os retratos são usados pelas rotas de `orcamentos` (móveis do orçamento) e de `producao` (plano da ordem).

## Regras

- Móvel salvo é uma cópia: usar ou abrir não muda o original. "Usar" conta um uso.
- Medidas do móvel salvo = caixa que envolve todos os elementos (elemento girado 90° troca largura e profundidade).
- Preço do móvel salvo é o sugerido no dia, com o estoque do banco; serve de referência, o orçamento recalcula.
- Nome sem `<`, `>` ou caracteres de controle; foto só como data URL de imagem.
- Móvel novo no orçamento e na biblioteca usa o catálogo ativo e os valores do banco; o que já foi salvo fica congelado. "Recalcular com preços atuais" usa o catálogo e os valores de hoje, mantendo a margem escolhida.
- Margem mínima e desconto sem aprovação da proposta vêm de `montador_valor`.
- Regras construtivas e permissões são só leitura (mudam no código, com testes).
- Toda alteração de cadastro vai para a auditoria.

## Dependências

`estoque` (chapas livres para o plano de corte), `usuarios`.
