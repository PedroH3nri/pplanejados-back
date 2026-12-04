## O que muda

<!-- Resumo curto e o módulo afetado (orcamentos, clientes, obras...). -->

## Como testar

## Checklist

- [ ] Código feito a partir de `pre-develop` e segue a estrutura do módulo (MDSC no backend, `modules/<modulo>/` no frontend)
- [ ] Toda função nova tem docstring de uma linha
- [ ] Testes novos ou atualizados
- [ ] Se tem tela: protótipo aprovado (link): 

## Segurança (obrigatório)

- [ ] Nenhum segredo, senha, token ou `.env` no diff
- [ ] Entradas validadas por DTO; nada de SQL montado com string
- [ ] Rotas novas exigem autenticação e checam permissão (sem bypass)
- [ ] Dados de cliente (nome, telefone, endereço, CPF/CNPJ) não vão para logs nem respostas desnecessárias
- [ ] Sem dependência nova sem justificativa; sem código ofuscado, `eval` ou chamada de rede inesperada

### Só para PR em `main`: auditoria

- [ ] Auditoria de segurança feita (`/security-review`) e achados resolvidos
- [ ] Auditoria de código feita (`/code-review`) e achados resolvidos
- [ ] Validado em staging (`develop`)
