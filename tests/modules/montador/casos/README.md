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

Na fase 6 (produção e preço) entraram mais dois, com a mesma regra de cópia:

- `corte.json`: listas de peças e o estoque de exemplo, com o plano de corte esperado (chapas, posições,
  aproveitamento e sobras), gerado pelo protótipo.
- `calculo.json`: projetos pequenos e dois exemplos com lista de corte, plano, ferragens, custo e preço
  (gerado pelo back). Diferenças do protótipo corrigidas: ripas, miolo e fundo do metalon entram no corte;
  a saia de pedra soma 40 mm × comprimento (no protótipo a conta saía em mm × m); caixa sem portas não
  conta porta nas horas; puxador por metro em gavetas usa a largura; vidro do metalon e prateleira de vidro
  8 mm entram no custo; linhas iguais (o mesmo puxador em vários elementos) viram uma linha só.

Na fase 7 (marcenaria, marmoraria e montagem):

- `producao.json`: projetos construídos e dois exemplos com a ordem de produção (etapas e horas), as
  etiquetas das peças (código, medidas, material, chapa de origem, fita e usinagem), os pedidos da
  marmoraria e os passos do plano de montagem (gerado pelo back). Diferenças do protótipo: pistão contado
  pelas portas que abrem para cima (a geometria não desenha o pistão); montagem pula eletrodomésticos e
  tampos de pedra; a nota da cuba só aparece quando o tampo tem cuba.

Na fase 9 (AR na obra):

- `exportacao.json`: as malhas do modelo 3D da AR (uma por cor, caixas em metros, chão em y = 0 e móvel
  centrado), geradas pelo back. Eletrodomésticos, recortes, LED e peças ocultas ficam fora.

Na planta do cômodo:

- `planta.json`: plantas (retangular com janela, porta, pilar e viga; teto inclinado; em L; parede fora
  de esquadro) com comprimentos, ângulos dos cantos, área, tetos, trechos livres para balcão e aéreo,
  pontos dentro ou fora, e o resultado de mudar comprimento e ângulo (gerado pelo back).
- `conexoes.json` ganhou quatro casos "planta: ..." com as conferências contra a planta (porta, janela,
  pilar, viga, tomada atrás do móvel, cuba longe da água e do esgoto, afastado e fora do ambiente).

No interno do guarda-roupa:

- `geometria.json` ganhou dois casos "guarda-roupa com interno: ..." (cabideiros, gaveteiro interno e
  sapateira) e `calculo.json` um caso com os dois juntos (tubo oval, suportes e corrediças), gerados pelo back.

Nos pontos da parede com tamanho:

- `conexoes.json` ganhou o caso "planta: pontos com tamanho e zona morta" (recorte da tomada com a medida,
  zona morta do interruptor e da luz, frente livre do quadro), e o detalhe de cada ponto agora diz onde ele
  está na parede.

No fundo no canal (decisão do Pedro, 16/12):

- O fundo da caixa (HDF 3 mm) entra num canal de 8 mm nas laterais, na base e no tampo, a 10 mm da traseira;
  divisórias, prateleiras e o interno começam na frente dele. `geometria.json`, `calculo.json`, `producao.json`
  e `exportacao.json` foram regerados pelo back; o exemplo `sala` encosta a cozinha na parede (era 5 mm).

Na lava-louças embutida (22/12):

- `geometria.json`, `calculo.json` e `producao.json` ganharam o caso "lava-louças embutida com frente de MDF":
  uma caixa com `embutido: "lavalouca"`, sem corpo de chapa. Só a frente e o rodapé vão para o corte; a
  máquina (`ap-corpo`, `ap-porta` e `ap-cesto`) aparece no 3D e fica fora do custo, da montagem e da AR.

No espaço das dobradiças (23/12):

- O calço das gavetas atrás da porta (interno do roupeiro, prateleiras deslizantes e gavetas internas no vão) tem
  30 mm e termina 62 mm antes da porta, para nada bater na dobradiça. `geometria.json` ganhou o caso "gavetas
  internas atrás da porta"; os casos com gaveta interna ou prateleira deslizante foram regerados pelo back.
