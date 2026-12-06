# Formato de localização

O executável Windows reconhecido contém um arquivo CLIB v30 anexado. O importador lê o inventário sem executá-lo. O catálogo deriva de `game28.dta` e salas `room*.crm`. A leitura valida limites, colisões, versão de scripts SCOM, referências de strings/imports e associações da GUI v119 e blocos de sala v33. A geração de TRA usa assinatura, UID e título do jogo, blocos de dicionário e texto, ordenação determinística e verificação de ida e volta. A página de código detectada nos dados é Windows-1252. A codificação de trabalho dos lotes é UTF-8.

## Identidade e cobertura

Um controle usa o nome nativo da GUI e do controle. Nomes de áreas e objetos usam o identificador de script quando disponível. O inventário usa o ID numérico da tabela nativa. Uma ocorrência de script usa recurso, seção, linha compilada, API visível e ocorrência naquela linha. O valor EN exato é a chave efetiva do dicionário em execução. A posição do bytecode serve como localizador, sem ser identidade primária. O AGS usa uma única tradução para a mesma chave EN em todas as ocorrências, portanto o build exige traduções idênticas nesse caso. Os registros repetidos continuam disponíveis para revisão contextual.

Uma mudança no deslocamento de uma ocorrência com âncora estável conserva PTBR. Renumeração do código-fonte ou perda de âncoras em nova edição pode aparecer como remoção e adição. Não reaproveite PTBR por semelhança textual ou posição física quando a ligação for ambígua.

O analisador atual inclui os controles estáticos identificados, diálogos literais e outros argumentos literais passados diretamente às APIs de exibição conhecidas. O catálogo inclui nomes de inventário e nomes de áreas interativas e objetos quando o motor consulta a tradução. A auditoria de exibição é independente do inventário editável: os wrappers adicionais de ampliação da imagem enviam texto ao TRA, mas não criam linhas de fonte na extração ou migração. Use `audit-display` para lacunas por hash e âncora. Ficam fora do catálogo os comandos do parser, texto de imagens, argumentos calculados cuja procedência não possa ser provada, material do guia externo e partes do jogo sem regra de extração verificada. O menu gráfico anterior em uma cópia experimental utilizava sprites modificados e não compõe o TRA. Não há fonte, executável ou imagem proprietária no ZIP.

## Proteções e revisão gramatical

Conserve a ordem dos marcadores de formatação, tags e quebras de linha. Preserve referências operacionais, URLs e comandos identificados. O compilador limita strings à capacidade do buffer e rejeita caracteres fora do Windows-1252. Valide em jogo se a fonte ativa exibe os glifos usados. Os comandos podem aparecer citados dentro de instruções. A tradução da frase instrucional não muda o vocabulário do parser.

Em diálogo, confira o receptor da chamada de fala, os registros de personagens e o [briefing](briefing-do-jogo.md). Quando o receptor é `player` ou `cEgo`, a edição identifica Nancy. Um módulo chamado `Kimi_mod.asc` situa a interação, porém não define o falante. Falante, interlocutor e referente são gerados separadamente e os papéis sem prova permanecem desconhecidos.

[A referência do formato TRA](https://github.com/adventuregamestudio/ags/blob/v3.6.1.25/Common/game/tra_file.cpp) e [a tabela do bytecode AGS](https://github.com/adventuregamestudio/ags/blob/v3.6.1.25/Engine/script/cc_instance.cpp) esclarecem o caminho de leitura e as regras nativas.

## Vocabulário de comandos em português

O perfil Windows também possui um dicionário bilíngue no patch executável, mantido em
parser-vocabulary.json. Os aliases compartilham os grupos nativos do AGS e não substituem
os comandos ingleses. As formas acentuadas e sem acento são preservadas em Windows-1252.
Exemplo: olhar o armário e olhar o armario. Não confunda a cobertura do TRA com a
cobertura de todos os comandos ou caminhos de gameplay.

Para manutenção, em uma cópia de teste, instale bsdiff4 1.4.4 no ambiente Python dedicado
e execute update_parser.py informando o executável original e a cópia localizada
correspondente ao SHA-256 atual do launcher. A ferramenta verifica ambos os hashes,
reconstrói somente o dicionário e a tabela CLIB, preserva os outros recursos e testa
o delta contra o original antes de atualizar os artefatos. Em seguida, execute build,
verify-release e os testes de regressão; recompile e teste o launcher em uma nova cópia.
Não execute a manutenção sobre a instalação original.

Expressões compostas que exigem inversão de ordem usam compound_commands:
a frase original e as variantes PT-BR recebem um grupo novo, livre e abaixo
dos grupos reservados ANYWORD/RESTOFLINE. Não altere grupos de palavras
originais nem utilize grupos já ocupados. Para SIZE CHECK, o grupo 10000
aceita VER TAMANHOS, VERIFICAR TAMANHOS, CONFERIR TAMANHOS e CONSULTAR
TAMANHOS (com ou sem artigo). O padrão Said original foi preservado.
