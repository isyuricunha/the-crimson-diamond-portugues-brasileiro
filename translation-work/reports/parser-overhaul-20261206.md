# Validação de comandos e respostas

Escopo reproduzível: build Windows 24742677, AGS 3.6.1.25, base v1.0.11. O inventário seleciona ações de progresso, caminhos opcionais e respostas com evidência em cada capítulo. Não representa toda frase possível do parser, todas as conversas, todos os itens ou todos os estados dos sete capítulos.

| Cap. | Cobertura estrutural selecionada | Condições a conferir em partida |
| --- | --- | --- |
| 1 | Mapa/folheto, conversa, cozinha, porta, escuta, esconderijo e chuveiro | A escuta exige a hora certa e, em certas portas fechadas, um copo. |
| 2 | Prato, gelo, ferramentas, caixa, amostras, apito e conversa com Albert | Distância, ferramentas em mãos, personagem na cena, amostras ainda não obtidas. |
| 3 | Estojo, fita, pó, cera, bilhar, chá, coleta e comparação de digitais | A impressão precisa estar disponível, e a comparação final depende das impressões coletadas. |
| 4 | Exame de Margot, chave, escuta/esconderijo e penteadeira | Há ações opcionais temporárias. Elas não contam se executadas depois de perder a cena. |
| 5 | Defumadouro, garrafa, trilha, botão, fibras, sal e documentos | Revelar/examinar uma digital não equivale a apenas recolher seu objeto. |
| 6 | Objetos da mina, rastros, esconderijo, amostra e escolha com Nessa | A escolha com cadeado só faz sentido quando o item foi coletado e Nessa foi salva. |
| 7 | Perguntas no quarto, resposta a Plummer e categorias de evidências da entrevista | Algumas perguntas não aparecem sem pistas; prove cada evidência em separado, nos estados corretos. |

A matriz de teste distingue três resultados: os grupos ou a normalização exata conferem com uma chamada nativa em um estado possível; uma ação teve resposta efetiva no executável Windows; ou a ação ainda está pendente. A equivalência lexical não demonstra que o personagem, a posição, o capítulo ou os pré-requisitos estarão corretos. A verificação de tela inclui a grafia que realmente chegou ao jogo, não só o texto enviado pelo teclado.

## Decisões de vocabulário

- As grafias em português não substituem as inglesas. Em especial, `NO` continua sendo uma resposta negativa. Formas como `DESPEJAR ÁGUA NO GELO` são comparadas como frases completas em vez de dar um novo sentido global a `NO`.
- Alguns itens exigem grupos separados, por exemplo, papel mata-moscas e sua caixa, copo e vidro, corda e fibras de corda, e o comando para passar a pergunta em comparação com `NÃO`.
- Aceite a grafia vista no jogo, como `BIGUÁS-DE-ORELHAS` no contexto das aves, com opções sem acento e equivalentes naturais como `CORVOS-MARINHOS`. O caderno pode mostrar um nome mais curto que um diálogo.
- Cada caso da entrevista mantém seus pré-requisitos nativos. Uma mesma palavra, como `PEGADAS`, tem resultados diferentes conforme a pergunta e os registros da investigação.
- Arquivos de save, executáveis originais, texto bruto extraído e capturas de tela ficam fora do Git.

Referências para conferir cenários: [hintbook de Julia Minamata](https://www.thecrimsondiamond.com/The-Crimson-Diamond-Hintbook.html), [guia de rotas e desfechos](https://www.walkthroughking.com/text/crimsondiamond.aspx) e [parser da versão embarcada do AGS](https://github.com/adventuregamestudio/ags/blob/v3.6.1.25/Engine/ac/parser.cpp). O inventário de testes não incorpora narrativas ou trechos do guia de terceiros.

## Frases dinâmicas fora do catálogo

A leitura com a lupa da caixa revelou um aviso em inglês durante o teste. O TRA inclui a narração em português, além de três chaves auditadas no motor ligadas às botas, às fibras e a um aviso de inventário. Estas três últimas não foram retestadas nas cenas. O sprite da caixa continua original.

As chaves dinâmicas novas usam hash, recurso SCOM e posição do operando em `tra-overrides.json`, sem duplicar o texto inglês em arquivos-fonte. Para incluir uma dessas chaves ou regenerar do zero, execute `toolkit.py build --game-root CAMINHO` sobre a instalação original verificada. Com o TRA vigente presente, `toolkit.py build` também resolve as mesmas chaves por hash. A verificação de release exige que continuem presentes e que suas traduções batam com o perfil.

## Molduras de exame e lupa

Uma auditoria adicional da build Windows mostrou que `ExamineCloseup` exibe o segundo argumento como texto, ao lado da imagem do primeiro argumento. A rotina nativa usa `DisplayAtY`. O inventário de auditoria agora inclui esse wrapper: 223 chamadas, 156 chaves distintas, 7 já traduzidas e 149 acrescentadas por âncora de bytecode e hash. Entre elas estão resultados de amostras, identificação de digitais, evidências do ancoradouro e reconhecimento de pegadas. O executável, os sprites e a configuração do launcher permanecem iguais aos da v1.0.12; só o TRA e as fontes de localização de texto foram alterados. Todas as 156 chaves foram verificadas estruturalmente. As 149 traduções adicionais não foram retestadas em jogo nesta rodada.

## Interface narrativa do capítulo 1

A legenda do museu na abertura usa um texto posicionado, não a imagem da placa. A chave foi acrescentada por âncora verificada, sem substituir o sprite. Nas mensagens que abrem armários e relatam a escuta com o copo, a engine traduz o formato, mas não o argumento. Cinco pontos de exibição agora chamam a API nativa de tradução sobre esse argumento antes do formato. Os valores de controle, os termos do parser e os caminhos de áudio não foram alterados. Os rótulos de destino incluem o armário, a porta do toucador e a porta do banheiro privativo. A verificação desta rodada é estrutural, com fixture de saída; não houve uma nova sessão de jogo.

Para reproduzir este delta, use uma cópia do checkout imediatamente anterior a este marco, mantenha o executável original intacto e aponte a versão atual de `update_chapter1_display.py` para a cópia anterior com `--root`. O ambiente de manutenção testado usou bsdiff4 1.4.4 e Pillow 13.0.0, reutilizados pelo utilitário de delta. Em uma cópia nova, o reparo reproduziu o mesmo executável, delta e launcher. A build repetiu o TRA byte a byte; `--preparar` gerou o executável e o TRA esperados sem rodar o jogo.

### Nomes dos autosaves

Os nomes observados nas listas misturam prefixos de controle, um rótulo de capítulo e um contador gerado. O módulo de autosave consulta o prefixo `!:` nos itens brutos e passa a descrição montada a `SaveGameSlot`. A engine pode traduzir uma chave completa apenas ao desenhar um `ListBox` traduzível, sem editar o item ou o slot. As listas nativas de salvar e restaurar estão marcadas como não traduzíveis. Mesmo com a flag de exibição ativa, a API procura a descrição inteira: não traduz só o trecho do rótulo e não cobre os contadores por padrão. Não substituí o prefixo, a descrição persistida, a ordenação ou o texto dos nomes de saves existentes. A localização desses rótulos continua pendente de uma solução que cubra os nomes gerados e seja verificada com saves isolados.

## Contrastes observados no capítulo 2

A campanha na v1.0.12 confirmou duas chaves ainda em inglês: a saída da cozinha e a descrição da prateleira do galpão do jardim enquanto a pazinha ainda está pendurada. As duas falas chegam a `Display` como argumento de texto de `MyLateDisplay`, não como valor inserido depois de traduzir um formato. A variante da mesma prateleira depois de retirar a pazinha já estava em português e continua inalterada. A lupa do prato e a da amostra do rio também apareciam em inglês na v1.0.12; suas chaves já foram incluídas no marco anterior de molduras de exame e estão presentes no TRA atual, sem nova alteração.

| Cena da campanha | Comando testado | Correção no candidato |
| --- | --- | --- |
| Escada externa do galpão de barcos | `abrir porta lateral` era recusado; `open side door` abria a porta | A frase e as variantes de artigo e imperativo chegam ao comando original apenas na sala 49. |
| Caixa de pesca dentro do galpão de barcos | `abrir caixa` era recusado; `open box` abriu a caixa | Apenas na sala 49, a frase usa `open tacklebox`, alternativa da mesma condição nativa que `open box`, sem abrir a caixa de papel pega-moscas. |
| Tronco podre no píer leste | `examinar tronco` era recusado; `examine log` permitiu encontrar o apito | A frase e as variantes com artigo ou “podre” chegam ao comando original apenas na sala 45. |

A normalização compara a frase inteira e consulta somente a propriedade nativa `player.Room`, depois de um acerto. Fora da sala prevista, e nos comandos em inglês, o texto entregue ao parser permanece original. Não foram adicionadas palavras genéricas como `caixa`, `lateral` ou `tronco` ao dicionário global, nem foi alterado o fluxo de estados original. Os comandos na candidata foram verificados estruturalmente; a campanha capturou o defeito e o contraste em v1.0.12, sem reteste desta candidata em jogo.

## Impressões digitais no capítulo 3

Na v1.0.12, a campanha mostrou que `pedir digital a Nessa` era rejeitado no quarto dela, mas `ask for fingerprint` iniciava o pedido. Na candidata, essa frase, as formas de “peça” e as variantes de artigo, acento e preposição chamam `ask Nessa for fingerprint` apenas na sala 17. No script nativo, a forma com o nome e a forma sem nome convergem antes das mesmas verificações de presença, de progresso e de recolhimento. O dicionário global, os pedidos em inglês e a condição narrativa permanecem intactos; não foram adicionados pedidos para outros personagens.

As capturas da cristaleira e dos copos da Margot e do Albert confirmaram em inglês tanto a revelação com pó quanto o recolhimento com fita. A fita usa uma chave compartilhada. `ExamineCloseup2`, `ShowInvCloseup` e `ExaminePrint` enviam o segundo argumento diretamente para `DisplayAtY`, independentemente dos sprites, e não faziam parte das 149 chaves de `ExamineCloseup`. O TRA recebeu 28 chaves por hash: as quatro observadas e variantes verificadas das mesmas ações; as demais mensagens encontradas nesses três wrappers não foram alteradas. A nova candidata foi verificada de forma estrutural, sem reteste em jogo. As capturas registram exclusivamente a v1.0.12 anterior ao reparo.

## Isolamento entre catálogo e auditoria de exibição

A revisão encontrou uma regressão do toolkit: incluir `ExamineCloseup` na enumeração usada pela extração mudava o catálogo canônico. Na mesma instalação Windows 24742677, a candidata propunha 155 inclusões, uma remoção e 155 pendências. Os modos de extração e migração agora conservam a ordem e o conjunto de funções da v1.0.12. A repetição de `update-sources --dry-run` verifica as mesmas 15.604 linhas inalteradas, sem pendências, alterações de origem ou lotes a gravar. Entradas de wrapper exclusivas da auditoria são recusadas antes da gravação e ao ler lotes.

No modo de auditoria, `ExamineCloseup`, `ExamineCloseup2`, `ShowInvCloseup` e `ExaminePrint` são verificados pelo seu segundo argumento. O relatório inclui hash e âncoras, sem fontes em inglês. O inventário obrigatório de release incorpora todas as chaves do modo ampliado sem desobrigar as anteriores. Ainda faltam 41 chaves verificadas; por isso `audit-display` e `verify-release` bloqueiam a publicação. O catálogo completo e `verify-output` validam um candidato local, não cobertura integral do jogo nem autorização para lançar. Nenhum texto antigo, binário ou sprite foi alterado nesta correção do toolkit.

## Cobertura adicional de ampliações

Dos 41 retornos ainda sem português na auditoria anterior, 33 foram localizados por hash e âncora do executável original. Incluem o preparo das amostras do rio e da mina, marcas de escrita nos papéis, diferenças entre copo usado e limpo, e comparações de impressões digitais no estojo. O catálogo editável e a relação de chaves obrigatórias não mudaram. Os sprites, os ramos de estado e as chaves do parser permanecem intactos. A candidata não foi aberta em jogo.

As oito âncoras abaixo continuam sem tradução. Contêm instruções ou estados que descrevem a montagem de explosivos. A tradução não substitui essas falas por texto vago nem as retira do inventário. `audit-display` e `verify-release` continuam bloqueados.

| SHA-256 da chave | Âncora(s) |
| --- | --- |
| `05cae2d84bc37640773f32f757b53f3637046b4970929a15a18d95c8f791532e` | `room74.crm#room74.asc:904:ShowInvCloseup:1` |
| `0f9a4012008329e469e97c43a8d5c0fbf36ffeda17f6c56a642cd6e64a0ebd73` | `game28.dta#Look_Items_mod.asc:2292:ShowInvCloseup:1` |
| `134c2703f571dec5775535d5d96fba6a48c25164acdfe7c6622bcae6d4cb6aae` | `room74.crm#room74.asc:1013:ShowInvCloseup:1` |
| `2008bd2d85b78ee9eceef8bfcc614d0e9b21e32b81ee7a26cce87e8daa6255ff` | `room74.crm#room74.asc:994:ShowInvCloseup:1` |
| `8d2871811ac42fa0420c2c42dc60ac92162b1b65eadd209e9dbc0d805237995f` | `game28.dta#Look_Items_mod.asc:2297:ShowInvCloseup:1` |
| `9d785edd936f761be3c59a4c6e695f1b275f13527e27c4574af3b1145c4a59e4` | `room74.crm#room74.asc:1078:ShowInvCloseup:1` |
| `b0b674a4dd210d6facb93efda00eff7f7cb3d993d76e909bedd019e813a764e7` | `room74.crm#room74.asc:913:ShowInvCloseup:1` |
| `b6cf4b97c0ece72a5a5f9f4b6c03ffd78da9a37d95fd91c3ffd38f7d78165d19` | `game28.dta#Look_Items_mod.asc:2244:ShowInvCloseup:1` |

## Comandos dos capítulos 4 e 5

A campanha na v1.0.12 comparou o comando recusado em português com o aceito em inglês. A candidata traduz a frase inteira apenas no cenário demonstrado. O restante do comando continua sujeito ao parser original, inclusive posição, visibilidade, presença do objeto e progresso.

| Cena | Português observado | Controle original | Âncora do parser |
| --- | --- | --- | --- |
| Sótão da cocheira | `descer escada` | `climb down ladder` | `room51.asc#22599` |
| Píer leste, perto da marca de líquido | `examinar liquido` | `examine liquid` | `room45.asc#9066` |
| Exterior do defumadouro, botão de metal | `pegar botao` | `take button` | `room42.asc#44204` |
| Interior do defumadouro, símbolo da parede | `examinar parede` | `examine wall` | `room42.asc#19704` |

Foram acrescentadas 29 formas exatas, incluindo artigo, imperativo e acentuação quando aplicáveis, sem criar palavras genéricas no dicionário. As duas ações do defumadouro compartilham uma sala nativa, mas os guardas originais continuam selecionando a reação apropriada para interior e exterior. A descrição portuguesa do símbolo já existe no TRA anterior; nenhuma chave de texto foi acrescentada neste marco. A prova em jogo se refere à v1.0.12; a normalização candidata foi verificada estruturalmente. As oito chaves ausentes mantidas no inventário continuam bloqueando release.


## Campanha completa da v1.0.12 e correções dos capítulos 6 e 7

A campanha da v1.0.12 chegou aos créditos em uma rota iniciada do zero. Ela registrou três entradas `NO` no contexto: duas perguntas do quiz e a entrevista. Os resultados são do jogo publicado, não do candidato abaixo. A [matriz da campanha](qa-campaign-v1.0.12-matrix.md) cruza todos os achados e as duas falhas da revisão anterior com seus reparos, limites e evidências.

- Na sala 74, as frases para cavar normalmente com a pazinha e entrar na mina levam a `DIG WITH TROWEL` e `ENTER MINE`. O parser original continua avaliando a ferramenta, o local e o estado de progresso.
- `PULAR` e as duas formas com “pergunta” só se tornam `SKIP` no campo de resposta do quiz da sala 21. A caixa de comando comum não recebe essa regra. `PASSAR` só se torna `PASS` no campo comum da sala 60 com a entrevista ativa e que não seja a partida do trem. O dicionário continua compartilhando o grupo 746 para `NO`/`PASS`/`NÃO`/`NAO`; `DORMIR` já usava o grupo de `SLEEP`. Os testes verificam as duas entradas nativas, contextos negativos e preservação do inglês.
- O rodapé do quiz está no sprite 7929, não no TRA. O remendo altera apenas a área do rodapé (502 pixels RGB, sem mudanças de transparência). A etiqueta de evidência distingue o rodapé original observado em jogo do novo rodapé, validado no recurso. O texto do exame anuncia `SAIR`; o trem e a entrevista anunciam as opções portuguesas que o parser já aceita ou que têm regra localizada.
- A etiqueta da porta do quarto do Albert atravessa o mesmo caminho de apresentação de `EavesGlass` do capítulo 1. A chave adicional traduz só a legenda; o objeto e a seleção não mudam. Os dois retornos de porta observados no capítulo 4 usam chaves distintas e foram localizados sem alterar `OpenDoor`.
- A rota observada mostrou 18 cartões do epílogo em inglês. A auditoria de `EpiloguePortraitGUI` confirmou 140 chaves narrativas localizadas nesta família, incluindo alternativas sem prova em jogo. Uma chave de rota alternativa não foi incluída no recorte seguro. Não se afirma cobertura de todas as combinações de final.

A mesma build Windows preserva os 15.604 IDs de migração e não propõe atualizações de origem. Quatro entradas existentes receberam apenas correções da coluna PT-BR; as 143 chaves suplementares usam hashes e operandos, sem introduzir novas fontes no catálogo. O inventário de release permanece idêntico, e as mesmas oito chaves mantêm a publicação bloqueada. Nenhum save foi aberto ou modificado, e o candidato não foi testado no jogo.


## Tratamento nativo aprovado das oito mensagens pendentes

O candidato substitui somente oito mensagens de estado por textos neutros aprovados pelo mantenedor. O TRA permanece byte por byte igual ao candidato anterior: não traz as chaves de origem nem uma codificação dessas falas. A auditoria original conserva cada um dos oito hashes como requisito. Eles só contam como cobertos quando o delta entrega os oito literais neutros aprovados, completos e com preenchimento nulo, e não lê nenhum dos intervalos originais.

Em uma cópia isolada da edição 24742677, o verificador confere a identidade do executável original, vincula cada hash a um único operando de exibição e comprova que cada troca chega ao mesmo wrapper no executável reconstruído. Comparamos também o executável resultante e os blocos do delta com o candidato anterior: fora dos oito intervalos, os bytes do executável não mudam; o delta não inclui as chaves suprimidas e não usa os intervalos correspondentes como entrada. Nenhum comando, ramo, sprite ou save foi modificado. O certificado vincula o delta e o executável exatos; regravar apenas o manifesto da build não substitui essa prova. O gerador nativo pode repetir a prova sem gravação pelo modo `--inspect`. Mesmo sem o plano, o toolkit proíbe que qualquer um dos oito hashes seja coberto por uma entrada do TRA. Estes testes são de arquivo e fluxo nativo, não reteste em jogo. A versão instalada por jogadores não foi modificada.

A correção de apresentação dos autosaves ainda não é segura neste motor, e uma variante do epílogo sem observação de campo ficou fora do recorte. O candidato precisa de revisão independente e reteste dos cenários publicados antes de qualquer publicação.
