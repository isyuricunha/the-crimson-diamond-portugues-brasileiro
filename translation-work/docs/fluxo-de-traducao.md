# Fluxo de tradução

1. Após o preflight, leia o [briefing já pesquisado](briefing-do-jogo.md) e o [formato](formato-localizacao.md). Registre as decisões de voz e termos nos documentos mantidos pelo tradutor.
2. Use `resume` para localizar IDs pendentes. Leia o contexto nativo e as entradas vizinhas. Se houver dúvida sobre quem está falando ou quem é descrito, revise a cena antes de escolher a concordância.
3. Aplique pequenos grupos de traduções por ID. Use o `catalog_sha256` retornado por `status` e um array `entries` com objetos que contêm unicamente `id` e `PTBR`. Textos deliberadamente mantidos em inglês devem ser preenchidos com a própria redação de origem.
4. Revise os IDs rejeitados e envie de novo apenas os que precisam de ajuste. Mantenha os campos de origem e de contexto intactos. Rode `check` antes de registrar progresso no Git.
5. Quando houver uma origem nova, examine `update-sources --dry-run` e use `diff` após a sincronização aceita. As linhas invalidadas exibem o texto anterior e a tradução histórica no relatório.
6. Concluída a revisão humana, execute `build` e `verify-output`. Os arquivos da saída e o recibo precisam seguir juntos no commit de publicação.

Veja os [comandos e recuperação](../README.md).
