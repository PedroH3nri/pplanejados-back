# Casos de teste do montador

`geometria.json` é a referência de geometria do montador: cada caso traz um elemento no formato do
projeto e as peças esperadas (caixas em mm, já giradas). Os valores foram gerados a partir do
protótipo aprovado do montador.

O mesmo arquivo é usado pelo `pplanejados-front-app` (`src/modules/montador/nucleo/casos/`). O back é a
origem: ao mudar um caso aqui, copie o arquivo para o front no mesmo par de PRs. Por enquanto a
igualdade das cópias é conferida na revisão; um job de CI que compara as duas está na issue da fase 1.

Na fase 5 entraram mais dois arquivos, com a mesma regra de cópia:

- `linhas.json`: entrada da linha de cozinha e os elementos, móveis e texturas esperados, gerados pelo
  protótipo. Uma correção: no protótipo o balcão com rodapé ficava abaixo do chão; aqui ele começa no chão.
- `conexoes.json`: projetos pequenos e dois exemplos, com a conferência esperada (gerada pelo back).
