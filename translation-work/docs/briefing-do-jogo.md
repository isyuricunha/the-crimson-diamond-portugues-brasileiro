# Briefing de The Crimson Diamond

## A investigação

The Crimson Diamond é uma aventura de investigação de Julia Minamata, que também publicou o jogo em 15 de agosto de 2024. A história se passa em Crimson, no norte de Ontário. A sequência de abertura da versão 1.10v6 situa o prólogo em 1914. Nancy Maple parte de Toronto para examinar uma notícia sobre um possível diamante. O Royal Canadian Museum é o ponto de partida profissional de Nancy, que trabalha como funcionária e quer desenvolver sua carreira em mineralogia. Chegar ao Crimson Lodge põe essa visita em contato com interesses econômicos, familiares e institucionais que não coincidem. [Steam](https://store.steampowered.com/app/1098770/The_Crimson_Diamond/) · [Manual oficial, contexto e mapa](https://www.thecrimsondiamond.com/The%20Crimson%20Diamond%20MANUAL%20v4.pdf#page=6)

O ambiente é uma propriedade isolada com hospedaria, dependências, caminhos e pontos de acesso à água. O guia oficial organiza pistas por capítulos. Entrar em um ambiente, observar um objeto, examiná-lo e ouvir uma conversa podem fornecer informações diferentes. A etapa de avaliação da investigação e seus desenlaces tornam importante preservar em cada linha o grau de certeza de Nancy. A hipótese de uma personagem, suas observações e o que outra pessoa afirma não são evidência equivalente. [Guia oficial, com spoilers](https://www.thecrimsondiamond.com/hintbook.html) · [Diário da desenvolvedora](https://www.thecrimsondiamond.com/CrimsonDevBlog.html)

## Pessoas e interesses

| Pessoa | Contexto útil para leitura |
| --- | --- |
| Nancy Maple | Protagonista e investigadora. Conhece mineralogia, mas sua autoridade social é limitada. A descrição oficial identifica Nancy como mulher. Nos scripts, `player` e `cEgo` apontam para a protagonista na edição analisada. |
| Kimi Kishiro | Observadora de aves que Nancy conhece no trem. Sua atenção ao ambiente traz uma perspectiva diferente da busca por minerais. |
| Albert Respa | O manual apresenta a chegada de um especialista ligado à investigação do governo de origem belga. A sinopse antiga do manual usa Arnold e a ficha usa Albert. Confirme o nome na fala da build antes de propor uma correção. |
| Evan Richards | Ligado à posse do Crimson Lodge. Seu vínculo com Jack e Margot é anterior à chegada de Nancy. |
| Nessa | Volta a Crimson após a notícia do diamante e recorre a Corvus para contestar a posição de Evan ou reivindicar participação. |
| Corvus Shaw | Advogado contratado por Nessa. Seu vocabulário pode refletir a posição jurídica e os interesses da cliente. |
| Jack | Conhece a propriedade e seus habitantes. Participa da chegada dos visitantes e faz a ponte entre atividades da casa e a investigação. |
| Margot | Já vivia no lodge antes da chegada de Nancy. O manual descreve como conheceu Evan e passou a ficar na propriedade. |
| Nathan | Já conhecia e visitava moradores da propriedade. O identificador nativo `cNathan` é mais informativo que o nome interno de exibição `Chief`. |

[Manual oficial, Nancy e Kimi](https://www.thecrimsondiamond.com/The%20Crimson%20Diamond%20MANUAL%20v4.pdf#page=7) · [Chegada e hóspedes](https://www.thecrimsondiamond.com/The%20Crimson%20Diamond%20MANUAL%20v4.pdf#page=8) · [Nessa, Margot e Nathan](https://www.thecrimsondiamond.com/The%20Crimson%20Diamond%20MANUAL%20v4.pdf#page=9) · [Corvus e mapa do elenco](https://www.thecrimsondiamond.com/The%20Crimson%20Diamond%20MANUAL%20v4.pdf#page=10)

## Como o texto orienta a ação

- `look` fornece observação geral, enquanto `examine` pode dar detalhes de uma pista. Preserve os comandos que o jogo espera digitar.
- A descoberta envolve minerais e evidência material. O texto compilado reúne referências a marcas de dedos, frascos, cera, objetos do inventário, anotações e locais como o ancoradouro. Antes de escolher um termo recorrente, confira onde ele reaparece como objeto, pista ou tópico de conversa.
- Conversas em que Nancy escuta terceiros exigem distinguir quem fala, quem recebe a fala e quem está sendo descrito. Uma fala de Nancy sobre outro personagem não torna a concordância sobre o referente feminina.
- A família de scripts de cada personagem indica um contexto de interação. Ela pode conter tanto perguntas de Nancy quanto respostas de convidados. Para atribuir voz, dê prioridade ao receptor concreto da chamada de fala e depois à cena ou às falas próximas.
- Guias anteriores ao lançamento ajudam na ambientação. Use a build correspondente e o guia oficial atual para verificar gatilhos, cenas ou comandos. O guia por capítulo revela soluções.

[Manual do jogador](https://www.thecrimsondiamond.com/The%20Crimson%20Diamond%20MANUAL%20v4.pdf) · [Guia oficial](https://www.thecrimsondiamond.com/hintbook.html) · [Entrevista da desenvolvedora](https://www.thecrimsondiamond.com/JoystickInterview.html)

## Pontos para revisão em jogo

Leia as falas próximas no mesmo módulo e separe nomes técnicos de nomes revelados ao jogador. Alguns símbolos internos são apelidos de produção, por exemplo `cSis`, `cBirder`, `cBoddy` e `cLawyer`. Esses símbolos podem ajudar a localizar uma pessoa, mas não provam que ela é o assunto de uma frase. Uma identidade ausente na extração exige consulta à cena. Confirme também o espaço em controles pequenos e a renderização de acentos nas fontes disponíveis.
