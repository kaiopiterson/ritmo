# Ideias, marcos e avanços — segunda entrega

## Ideias sem compromisso

Abra **Minhas ideias → Guardar ideia**. Nome e anotações não criam tarefas, lembretes, datas ou timer. Você pode editar, arquivar e restaurar. Ideias e suas anotações ficam fora do contexto enviado à IA.

**Assumir como projeto** abre um formulário de revisão: nome, resultado esperado, início, prazo e fuso. Somente salvar esse formulário cria o projeto. A promoção é atômica, preserva a ideia original e não cria atividades nem inicia foco. A aba **Viraram projetos** mantém acesso ao projeto correspondente. Uma ideia promovida não pode criar outro projeto por repetição do mesmo pedido.

## Marcos verificáveis

Em **Meus projetos**, abra o projeto e expanda **Marcos e entregas**. Cada marco precisa de um título e de um critério observável de conclusão. **Concluir marco** é uma ação explícita da pessoa; completar atividades, escrever um registro ou dedicar tempo não conclui marcos automaticamente.

Todos os marcos ativos têm o mesmo peso:

`percentual = marcos concluídos ÷ marcos ativos × 100`

Arredondamento ao inteiro mais próximo, com metade para cima: 1/8 = 13%. Sem marcos ativos, o percentual é indefinido e a interface mostra **Ainda não definidas**. Um projeto com 1 de 2 marcos concluídos mostra 50%, independentemente do prazo ou das horas dedicadas.

Incluir um marco altera o denominador e deixa registro. Retirar ou restaurar pede confirmação com a prévia da nova contagem/percentual. Esses movimentos preservam o marco, seu estado de conclusão e o histórico; não são exclusões. Ao retirar todos os marcos, o percentual volta a indefinido. Há limite de 100 marcos ativos por projeto.

Um marco concluído precisa ser reaberto para modificar seu critério. Mudanças de título/critério, conclusão, reabertura e composição do conjunto ficam registradas no histórico. Versões do projeto e do marco evitam sobrescrever alterações feitas em outro dispositivo.

## Ações e decisões sem timer

Expanda **Histórico e avanços → Registrar avanço**. Escolha ação realizada, decisão tomada ou nota para retomar. Exemplo: “defini o tema”, “enviei o orçamento” ou “retomar pela revisão do capítulo”.

Registros manuais não criam minutos, tarefas ou marcos e não mudam o percentual. São preservados em ordem temporal, junto das mudanças de marcos. A tela começa pelos 20 mais recentes; **Ver registros anteriores** carrega os anteriores sem apagar dados. Para corrigir uma anotação nesta entrega, acrescente um novo registro explicando a correção; não há edição destrutiva do histórico.

Pedidos de criação usam um identificador único. Reenviar a mesma ideia, marco ou anotação não duplica o registro. Reutilizar o identificador com outro conteúdo é recusado.

## IA e privacidade

A IA permanece somente de leitura/resposta, sem criar propostas ou executar ações. O contexto de projeto inclui os totais de marcos e o percentual calculado. Textos das ideias, anotações manuais e eventos do histórico **não** são enviados à IA. A aplicação não passa a gravar áudio ou ligar o microfone com estas funções. Nenhum serviço externo novo é necessário.

## Migração e operação

Migração aditiva 2: tabelas `idea`, `milestone` e `projectentry`. As tabelas e os registros anteriores são preservados; a versão é registrada em `schemamigration`. O teste em cópia de PostgreSQL compara contagens/hashes das tabelas de negócio anteriores; o registro de versões avança intencionalmente.

Faça backup com `scripts/backup.ps1`. Todos os novos registros entram no mesmo dump PostgreSQL. Não é preciso alterar portas, túneis ou volumes. A chave Groq permanece no arquivo privado existente. Publicação restrita à API e ao frontend do Ritmo.

Validação automatizada: `backend/tests/test_project_growth.py` e `scripts/testar-ideias-marcos.mjs`. O teste de navegador usa somente uma conta isolada de QA e não faz chamadas de IA.

Conversa a dois, captura/transcrição integrada, notificações fora da página e APK Android continuam em entregas próprias.
