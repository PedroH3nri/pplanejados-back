# Módulo catalogo

**Para que serve:** categorias e produtos do inventário (chapas, fitas, ferragens, iluminação, puxadores...). A categoria guarda o padrão (unidade, perda, margem e fiscal) que os produtos herdam.

**Milestone:** App interno, fase 5 (Inventário).

## Entidades

- `categoria_produto`: chave estável tirada do nome, nome único, descrição, unidade (`ch`, `m`, `m2`, `un`, `par`), perda (0 a 50%), margem padrão e fiscal padrão (NCM, CEST, origem, unidade tributável, CFOP, ICMS, IPI). A migração cria Chapas, Fitas, Ferragens, Iluminação e Puxadores (NCM de exemplo, a confirmar com o contador).
- `produto`: código e nome únicos, categoria, unidade, tamanho da chapa (mm) ou "compra por", espessura, uso no montador, material da chapa (`mdf`, `mdp`, `compensado`, `hdf`, `flexivel`) e textura dos cadastros do montador (para o plano de corte), perda, estoque mínimo, saldo, reservado, custo médio, foto (fora do banco, em `PPLANEJADOS_ARQUIVOS_DIR/produtos`), fiscal e `campos_proprios` (campos fiscais que não seguem a categoria).

## Rotas

- `GET /catalogo/categorias` (com produtos, com fiscal próprio, abaixo do mínimo e valor em estoque), `POST /catalogo/categorias`, `PATCH /catalogo/categorias/{id}` (responde quantos produtos mudaram e quantos mantiveram campo próprio).
- `GET /catalogo/produtos?busca=&categoria_id=&abaixo_minimo=` (10 por página), `GET /catalogo/produtos/{id}`, `POST /catalogo/produtos`, `POST /catalogo/produtos/rapido`, `PATCH /catalogo/produtos/{id}`.
- `PUT /catalogo/produtos/{id}/foto` (JPEG, PNG ou WebP até 5 MB, conferido pelos primeiros bytes), `GET /catalogo/produtos/{id}/foto`.
- Leitura: `ver_inventario` (gerente, marceneiro, vendas). Escrita: `editar_inventario` (gerente e marceneiro).

## Regras

- Herança campo a campo: o campo fiscal não enviado vem da categoria; o enviado diferente da categoria vira próprio. Mudar a categoria atualiza os produtos que herdam e preserva os campos próprios.
- Categoria sem NCM não passa fiscal: o produto fica com o padrão do sistema.
- Perda vazia no produto vem da categoria. Unidade tributável vazia vem da unidade (chapa e unidade = UN, metro = M...).
- Chapa exige largura e altura (100 a 6000 mm). A textura, se informada, precisa existir nos cadastros do montador.
- Saldo, reservado e custo nunca negativos (constraint no banco); saldo e custo só mudam pelo estoque.
- `fiscal_completo`: tem NCM e o código de ICMS combina com o regime da empresa.
- Cadastro rápido (dentro da nota ou do pedido) usa unidade, perda e fiscal da categoria e fica como cadastro incompleto até a primeira edição.
- Toda criação e alteração fica na auditoria.

## Dependências

`empresa` (regime), `auditoria`, `usuarios`, `shared/arquivos`.
