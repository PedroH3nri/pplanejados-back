# Módulo fornecedores

**Para que serve:** de quem a marcenaria compra, as categorias que cada um vende e os produtos vinculados com o código do fornecedor. Também guarda quem presta serviço sob medida (marmoraria, vidraçaria).

**Milestone:** App interno, fase 5 (Inventário).

## Entidades

- `fornecedor`: razão social, nome fantasia, CNPJ único, IE, contato, telefone, e-mail, endereço, prazo de entrega, pagamento, pedido mínimo, observações, categorias (chaves) e `servico`.
- `fornecedor_produto`: produto vinculado e o código dele no fornecedor.

## Rotas

- `GET /fornecedores?busca=&categoria=&produto_id=` (10 por página), `GET /fornecedores/{id}`, `GET /fornecedores/{id}/historico`: `ver_inventario`.
- `POST /fornecedores`, `POST /fornecedores/rapido`, `PATCH /fornecedores/{id}`, `POST /fornecedores/{id}/produtos`, `DELETE /fornecedores/{id}/produtos/{produto_id}`: `editar_inventario` (gerente e marceneiro).

## Regras

- CNPJ validado e único.
- Fornecedor de produtos precisa de pelo menos uma categoria existente; serviço sob medida dispensa.
- Cadastro rápido (dentro do pedido ou da nota) fica como cadastro incompleto até ganhar categorias.
- Desvincular um produto não mexe nas notas antigas.
- Toda criação, alteração e vínculo fica na auditoria.

## Dependências

`catalogo`, `auditoria`, `usuarios`, `shared/campos`.
