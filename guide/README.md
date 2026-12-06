# Caderno de Crimson

Guia estático e não oficial de *The Crimson Diamond* em português brasileiro. O site acompanha uma rota pelos sete capítulos, com pistas antes das soluções, um índice de comandos PT/EN e um gabarito opcional. Não é um catálogo exaustivo de todas as frases que o jogo entende. O teste de uma palavra isolada, uma tradução de dicionário ou uma resposta em outra cena não validam uma frase.

## Build e prévia

Requisitos: Python 3.10+ e Node.js 24. A primeira compilação requer acesso ao GitHub para baixar a folha de estilo original do YuTheme e seus avisos legais. O lockfile do npm fixa as fontes e as ferramentas de teste. O site gerado serve todos os recursos localmente, sem analytics ou chamadas a CDNs em tempo de execução.

```sh
cd guide
npm ci --ignore-scripts
npm run build
npm test
npx --no-install playwright install chromium --only-shell
npm run test:browser
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Em runners Linux novos, o Playwright também pode precisar das bibliotecas de sistema: siga a instalação oficial `playwright install --with-deps chromium --only-shell` em um ambiente apropriado. No teste, o servidor escuta somente na interface de loopback e usa uma porta livre. Para salvar capturas, defina `GUIDE_SCREENSHOTS` com um diretório fora da árvore publicada.

Todos os links internos são relativos. Os testes servem o site em um subdiretório com o nome do repositório, como no GitHub Pages. O caminho de produção é `/the-crimson-diamond-portugues-brasileiro/`.

## Conteúdo e evidência

- `data/chapters.json`: objetivos ordenados por capítulo, cena, pista, solução e palavras de busca. Evite expor a resposta no título.
- `data/answers.json`: 11 tópicos do caderno de Nancy e 9 da entrevista com Murdoch. As escolhas finais do professor e os epílogos são descritos à parte.
- `data/commands.json`: identificador estável, `chapter`, `goal`, `scene`, `objective`, forma em inglês (`en`, nula quando não documentada), alternativas em inglês (`en_alternates`, opcional) e variantes em português (`pt_br`). Cada entrada tem `text`, `status` e `evidence`. As observações da v1.0.12 também trazem `build` e `result`. Não renumere IDs já publicados.
- `gameplay` significa que o jogo aceitou a entrada exata naquela cena e build. `rejected` registra uma recusa da forma digitada, não de todos os sinônimos. `structural` significa que a regra existe no código, mas a frase não foi testada naquela cena. `reference` indica uso descrito pela fonte ou texto de ajuda; `candidate`, uma sugestão ainda sem teste naquela cena. Registre controles em inglês separadamente.
- `data/chapter-2-observations.json`: registro das entradas confirmadas na versão 1.0.11. Alterar o estado de um comando sozinho não cria evidência. Outras builds devem ter registro próprio e teste que confronte o registro com as etiquetas públicas.
- `data/campaign-v1012.json`: registro público e sanitizado da campanha que chegou aos créditos na v1.0.12, separado por capítulo e por entrada exata. O build cruza as etiquetas do índice com o registro para evitar que uma sugestão, uma frase recusada ou um texto de ajuda apareçam como comandos aceitos. A sessão cobriu uma rota, sem testar todos os finais.
- `data/retests-v1013.json`: retestes dirigidos em cenas específicas, com registros de tela e limites separados dos comandos aceitos. O campo `testedOn` distingue o reteste na candidata equivalente do reteste do lavabo com o instalador publicado. Ao gerar `dados/comandos.json`, o campo opcional `retests` acrescenta esses resultados sem reescrever os campos históricos. Os resultados anteriores ficam numa seção recolhida quando existe um reteste.
- A busca do índice usa apenas títulos, cenas e palavras-chave. As respostas do capítulo final não entram nos resultados. O índice de comandos tem a própria busca e avisa sobre spoilers.
- A saída inclui a mesma matriz em `dados/comandos.json` para consulta e integração.

Fontes: [livro de pistas de Julia Minamata](https://www.thecrimsondiamond.com/The-Crimson-Diamond-Hintbook.html), [roteiro de The Walkthrough King](https://www.walkthroughking.com/text/crimsondiamond.aspx) e [QA da tradução](../translation-work/reports/gameplay-qa-20261205.md). Os textos e a ilustração são próprios; não há mapas, imagens, diálogos ou outros recursos extraídos do jogo.

## Tema e verificação

O [YuTheme](https://github.com/isyuricunha/yutheme) define o contrato visual 2.8.1; isso **não** é o número da versão npm. A compilação obtém o CSS original, contrato, verificador e avisos do commit registrado em `data/theme-lock.json`, verifica o SHA-256 de cada arquivo e mantém os originais separados em `_site/yutheme/`. O cache fica em `.cache/`. O fundo usa o Starfield Depth original do mesmo commit, sem ajustes na quantidade, no tamanho, na cor, no ritmo ou na opacidade das estrelas. O TypeScript é verificado pelo SHA-256, compilado para módulo ES e distribuído com o código-fonte e os avisos AGPL-3.0-only do upstream. A camada fixa fica atrás do conteúdo e não recebe cliques; com movimento reduzido, o motor oficial mantém um quadro estático. O [site pessoal de Yuri](https://github.com/isyuricunha/website/blob/31d50e5608398b190298643508702de426d59a22/packages/ui/effects/vendor/starfield-depth.ts) usa o mesmo código do efeito, mas as cores do guia continuam sendo as do YuTheme Dark 2.8.1 original. As fontes Geist são redistribuídas com a SIL Open Font License. O texto e a ilustração originais seguem a licença do repositório; ela não substitui as licenças de terceiros.

O teste em Chromium usa o verificador oficial do tema nas superfícies visíveis, verifica navegação por teclado, spoilers, busca com e sem acentos, ausência de resultados, links internos, layout responsivo, preferência de movimento reduzido e leitura sem JavaScript. O teste também compara quadro a quadro com o código oficial do Starfield Depth, comprova que o fundo está visível atrás do texto e verifica o contraste nos painéis de leitura. O axe-core verifica regras automáticas WCAG selecionadas, sem substituir revisão manual.

## Publicação e reversão

`.github/workflows/guide-pages.yml` testa PRs que alteram `guide/**` ou o próprio workflow. Na `main` ele testa, cria o artefato só com `guide/_site` e publica via GitHub Pages. O repositório precisa estar configurado com **Settings → Pages → Source: GitHub Actions**. Nenhum token pessoal, domínio personalizado ou branch de publicação é necessário. O workflow da tradução permanece separado.

Para reverter, reverta somente os commits do guia na `main` por uma alteração autorizada e acompanhe o novo deploy. Se for preciso restaurar rapidamente uma versão anterior que ainda tenha um artefato válido, utilize o histórico de deployments do Pages conforme as permissões do repositório. Não remova nem substitua a tradução ao reverter o site.
