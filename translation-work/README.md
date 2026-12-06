# Área de localização

**Projeto** The Crimson Diamond 1.10v6, build 24742677 para Windows, AGS 3.6.1.25. O catálogo inclui chamadas de exibição e anotações externas e locais reconhecidas pela auditoria. Consulte [formato e limites](docs/formato-localizacao.md).

## Preparação e handoff

Use CPython 3.10 ou superior. A rotina usa a biblioteca padrão. Não exige Mono, .NET, DLL externa, pacote de sistema ou instalação do jogo para traduzir e compilar um catálogo já importado. O Windows foi usado para desenvolver e testar. A execução em Ubuntu Server 24.04 ARM64 fica pendente do primeiro preflight.

Após clonar ou atualizar pelo Git, execute na máquina ARM64:

```sh
python3 -B translation-work/toolkit.py doctor
```

O comando lê os recibos, verifica arquitetura e ambiente, confere as fontes aceitas e executa uma leitura CLIB/SCOM seguida de reconstrução TRA numa fixture sintética em memória. Se falhar, encaminhe o erro exato à manutenção antes de editar os lotes. Em Windows, use `doctor --windows-development`.

Leia o [briefing de jogo](docs/briefing-do-jogo.md), já pesquisado e preparado no desenvolvimento da toolkit, e o [fluxo de tradução](docs/fluxo-de-traducao.md). O tradutor mantém o [glossário](docs/glossario-ptbr.md) e as [diretrizes](docs/diretrizes-de-traducao.md). Esses arquivos recebem decisões linguísticas durante o trabalho.

## Comandos

Todos aceitam a execução a partir de outro diretório se o caminho para o script estiver correto. Os exemplos abaixo partem da raiz do projeto.

| Comando depois de `python -B translation-work/toolkit.py` | Efeito |
| --- | --- |
| `extract --game-root "F:/caminho com espaços/jogo"` | Gera a primeira fonte EN e lotes de 500. Use `--batch-size` para alterar o tamanho na extração inicial. |
| `update-sources --game-root "F:/caminho com espaços/jogo"` | Importa e sincroniza a instalação identificada. Para checar antes, acrescente `--dry-run`. |
| `update-sources` | Usa `CRIMSON_GAME_ROOT` ou a biblioteca Steam detectada com AppID 1098770. Exige um único executável verificado. |
| `sync` | Valida e aceita o catálogo candidato que já está em EN. |
| `sync --source-file "caminho/crimson-english.json"` | Usa um catálogo extraído de outra localização. `--source-root` aceita sua pasta. |
| `diff` | Exibe o último relatório de uma atualização aceita. Com `--source-file` ou `--source-root`, pré-visualiza uma comparação sem gravar. |
| `status` e `resume` | Contam pendências e mostram o próximo grupo de IDs. |
| `pending` | Lista IDs, textos em inglês e contexto dos lotes do clone, com contagem por categoria. Exemplo: `pending --category dialogue --limit 20`. |
| `pending-graphics` | Lista textos incorporados aos sprites, separados do TRA. Use `--game-root CAMINHO` para conferir o hash do pacote original. |
| `check` | Confere dados, fonte vigente, snapshot e estrutura de entradas, inclusive em projetos parciais. |
| `apply caminho/payload.json` | Aceita propostas manuais nos IDs indicados. `--replace` é explícito para revisar uma tradução existente. |
| `build` | Gera `PTBR/PTBR.tra` e o recibo externo somente com todas as entradas prontas. |
| `verify-release` | Confere o pacote e exige que todas as chaves do inventário da build original estejam traduzidas antes de publicar. |
| `verify-output` | Confere o estado atual, recibo de build e inventário PTBR sem reconstruir o arquivo. |
| `audit-display --game-root CAMINHO` | Compara as chamadas diretas e os wrappers verificados com o TRA. A saída traz somente hashes e âncoras das chaves ausentes, com código de saída 1 se houver alguma. Não altera o catálogo. |
| `recover` e `rollback` | Recuperam uma gravação interrompida ou revertem a última operação de dados. |
| `gc --dry-run` e `gc` | Mostram ou removem snapshots concluídos que ultrapassam os limites. |

Quando a instalação estiver em outro computador, transfira apenas o catálogo extraído autorizado e execute `sync --source-file`. A autodetecção é local. Uma nova edição com hash desconhecido precisa ser validada e incorporada ao perfil técnico antes da importação. Um executável modificado ou a cópia do teste visual anterior é rejeitado.

## Estado, diffs e recuperação

`EN/crimson-english.json` conserva chaves em inglês e coordenadas do jogo compilado. A versão aceita também é preservada, em forma compactada, em `translation-work/translations/source-catalog.json.zlib`. O catálogo anterior permite recuperar a origem mesmo se EN for substituído antes de `sync`. Alterações de contexto ou texto ficam sem PTBR e mantêm a versão anterior em `translation-work/reports/latest-sync.json`. O campo `to` indica o catálogo a que o relatório se refere. Uma falha de sincronização conserva o último relatório bem-sucedido.

Os comandos de gravação usam trava, preparação no mesmo volume e recibo com hashes das trocas. Uma execução interrompida bloqueia operações até `recover`. Se houver mensagem de edição externa, guarde separadamente a edição e preserve os recibos para revisão. `rollback` restaura a última operação admissível. Para recuperar uma build anterior, use o commit correspondente no Git.

O histórico local guarda até **10 snapshots completos ou 512 MiB**, respeitando o último snapshot recuperável. Ajuste os limites, se necessário, por `CRIMSON_TXN_MAX_COUNT` e `CRIMSON_TXN_MAX_MIB`. Só arquivos alterados são copiados. Uma alteração de tradução em um lote preserva os outros arquivos e seus horários. O espaço mínimo livre inclui as cópias necessárias e 16 MiB de reserva. Rode `gc --dry-run` para consultar a limpeza antes de usar `gc`. O histórico de longo prazo é o Git. Os recibos locais ignorados não acompanham um clone.

## QA e distribuição

```sh
python -B -m unittest discover -s translation-work/tests -v
python -B translation-work/toolkit.py check
python -B translation-work/toolkit.py doctor --windows-development
```

O único arquivo nativo distribuível deste perfil é o TRA. Use o configurador para ativá-lo na pasta do jogo. Confira em execução a renderização dos glifos, os limites da interface e o contexto dos diálogos. As verificações estruturais não substituem a revisão em jogo.

A publicação exige que todas as chaves do inventário `release-coverage.json` estejam no TRA. O inventário usa hashes das chaves extraídas da build original, inclusive chamadas de exibição e anotações. Para ampliá-lo, rode `release-coverage --game-root CAMINHO` e salve a proposta em um arquivo JSON UTF-8 separado antes de substituir o inventário. O comando usa o mesmo modo de auditoria e preserva os hashes obrigatórios anteriores. `update-sources` usa somente os modos canônicos: texto encontrado apenas pela auditoria deve entrar via âncora por hash no TRA, nunca como EN extraído em um lote. Valide pacotes de teste locais com `verify-output`. A publicação usa o conteúdo de PTBR e o recibo de build no mesmo commit. A automação da branch principal publica o primeiro pacote como `v1.0.0` e incrementa a revisão quando qualquer arquivo do pacote muda. A CI compila `Jogar-PT-BR.exe` com Go, incorporando `PTBR.tra` e `crimson-windows.bsdiff`. O launcher valida os hashes da build original e da cópia localizada. O arquivo `tra-overrides.json` registra adaptações do tutorial e da interface e é validado e aplicado durante a build. Se uma tradução correspondente do catálogo mudar, revise o valor anterior na sobrescrita antes de reconstruir. O download `Jogar-PT-BR.exe` aparece nos anexos de Releases. Pushes de progresso fora de PTBR não publicam. O disparo manual existe para inicializar ou retomar a publicação de uma build completa na branch padrão. Os testes de publicação usam uma API simulada.

O README público usa o link permanente para Releases. Atualize a página pública apenas quando instruções, compatibilidade ou escopo realmente mudarem. Contagens, recibos e resultados de testes pertencem aqui ou nos relatórios técnicos.

A licença pública e a permissão adicional estão nos documentos da raiz. O catálogo registra texto de origem protegido. Confirme a autorização aplicável para a redistribuição do catálogo e de pacotes que carregam essas chaves antes de tornar o material público. A cópia de trabalho não incorpora executáveis, salas, fontes, imagens ou áudio do jogo.

## Cobertura de textos visíveis em gameplay

A auditoria inclui as duas descrições de conteúdo encaminhadas por
OpenCupboard, Open2xCupboard, Open3xCupboard e OpenCupboardRegional
em Eavesdrop_mod.asc. Os argumentos são os índices zero-based
(5,10), (6,11), (7,12) e (6,11), respectivamente. A extração
adiciona as novas chaves depois das passagens anteriores para preservar os IDs.
Os textos em gráficos estão em graphics-catalog.json: IDs de sprites,
dimensões, texto de origem, tradução pendente e evidência de exibição
em gameplay ou apenas identificação no recurso original.
A cobertura TRA não representa cobertura gráfica. Preencher PTBR no
inventário não aplica o texto ao sprite. O recibo gráfico associa o delta
verificado aos hashes dos pixels BGRA localizados; pending-graphics distingue
recursos aplicados, pendentes e observados na versão localizada.
A manutenção usa update_graphics.py com Pillow e bsdiff4, PNGs extraídos
localmente da build original e fontes instaladas localmente. Execute primeiro
sem --apply para revisar as prévias, depois com --apply para reconstruir e
verificar o delta. Nenhuma fonte, PNG original ou executável integral é
distribuído. Recompile o launcher e regenere os recibos antes de publicar.

A opção --sprite ID de update_graphics.py, repetível, permite regenerar
somente os recursos afetados. Verifique os hashes dos demais sprites antes
de atualizar o recibo gráfico. A tela de ajuda usa a fonte nativa AGS;
os oito quadros do crédito de abertura reutilizam os glifos originais
para preservar a identidade e a animação.

### Ordem natural de comandos de portas

O módulo command_normalization.py gera uma lista fechada de expressões
PT-BR para abrir e fechar portas identificadas por oeste, leste, esquerda
ou direita. A comparação é da frase completa, sem distinção entre
maiúsculas e minúsculas; não é uma reescrita global de palavras.
O comando interno continua sendo o original em inglês, sem alteração
dos padrões Said, dos grupos do dicionário ou dos dados dos saves.
Para manutenção, update_commands.py recebe os executáveis original e
localizado verificados e estende o delta existente uma única vez.
A alteração é específica à versão suportada e rejeita um ponto de
chamada divergente. Não distribua os executáveis integrais.


A mesma normalização fechada aceita comandos de deslocamento como
ir para o norte, andar ao sul e caminhar para leste, mapeados aos
comandos nativos WW. Também aceita abrir/fechar a porta do lavabo
ou do banheiro. A lista não intercepta frases de deslocamento ou
perguntas arbitrárias; os demais comandos seguem ao parser nativo.

A lista inclui também 16 variantes de abrir/fechar porta(s) de vidro,
com e sem artigo, preservando a ordem e o grupo nativos de glass-paned.
Os aliases de objetos da hospedaria distinguem vidro de copo, toalha de
mesa de toalha de banho e garrafa de cristal de garrafa comum. A validação
do dicionário não substitui testes dos comandos em cada sala.
