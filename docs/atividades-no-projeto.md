# Atividades criadas dentro do projeto

Incremento de UX preparado após lembretes/timer. A pessoa retoma um projeto e escolhe **Nova atividade no projeto**, sem precisar sair para Meu dia e voltar para vincular. A atividade continua disponível na agenda normal.

## Experiência

O formulário é compartilhado com Meu dia: título, categoria/rotina opcionais, dedicação total, pausa mínima de cinco minutos, horário opcional, prioridade e observação. A prévia continua dividindo a dedicação em blocos de até 30 minutos; duas horas reservam 140 minutos de calendário com as pausas. Salvar não inicia foco, microfone ou marca entrega como concluída.

**Definir como próxima ação** começa desmarcado e informa que substituirá a ação atual. A escolha é salva junto com a criação; sem ela, a ação anterior permanece. Se ainda não houver uma atividade pendente, o seletor de próxima ação oferece um caminho para criá-la. Vincular uma atividade existente continua disponível.

Cancelar não cria registros. Falha de rede ou conflito mantém os campos no formulário. Uma versão antiga do projeto exige atualizar e reabrir para revisar. Durante o salvamento, fechar/Cancelar ficam indisponíveis; após erro voltam a funcionar. O início continua usando a confirmação existente.

## Consistência

`POST /projects/{project_id}/tasks` valida propriedade do projeto, categoria e rotina, versão e conflitos da agenda. Cria atividade, vínculo, opção de próxima ação e recibo na mesma transação. Erro reverte todos esses registros.

Cada abertura do formulário gera um identificador UUID, mantido nas novas tentativas. A migração **12** acrescenta apenas `projecttaskcreation`, que guarda conta, projeto, atividade e hash do pedido, sem duplicar texto/áudio. Repetir exatamente o pedido devolve a atividade já salva sem incrementar versões ou duplicar registros. Reusar a chave com outros dados recebe 409, orientando conferir o projeto. Um recibo não ressuscita uma atividade concluída nem reverte uma próxima ação alterada depois. O recibo fica pelo tempo de existência dos registros relacionados, para preservar essa proteção.

As escritas continuam serializadas pela trava de conta no PostgreSQL. A proteção não promete recuperar um rascunho após fechar ou recarregar a página: a chave deste formulário pertence à abertura atual. Quando a resposta é incerta, repetir pelo mesmo formulário é seguro; fechar e criar outra atividade é um novo pedido.

## Validação

- Testes de API para criação/vínculo/próxima ação, plano 30/5, ausência de início automático, repetição sem nova revisão, conflito com rollback, projeto desatualizado, isolamento entre contas e reutilização inválida de chave.
- Testes de navegador em Android emulado e desktop: cancelar, criar com duas horas, escolher próxima ação, recuperar após recarga, simular resposta perdida após commit e salvar novamente sem duplicar, manter rascunho em conflito e reabrir atualizado.
- PostgreSQL temporário: migração de 11 para 12 preservando registros anteriores, repetição da migração e duas requisições simultâneas com um único resultado.
- Testes existentes de timer, propostas, confirmações, navegação, instalação e conversa sem microfone continuam na suíte. Emulação não comprova uso físico com TalkBack.

QA PostgreSQL reproduzível, sem portas publicadas, banco real, chave de IA ou túnel:

```powershell
$qaProjeto = 'ritmo-project-task-qa-' + (Get-Date -Format yyyyMMddHHmmss)
# Antes de executar, confira que não há contêiner com esse nome de projeto.
docker ps -a --filter "label=com.docker.compose.project=$qaProjeto"
docker compose -p $qaProjeto -f compose.project-task-qa.yaml up --build --abort-on-container-exit --exit-code-from check
docker compose -p $qaProjeto -f compose.project-task-qa.yaml down
```

O Compose de QA usa rede interna e PostgreSQL em tmpfs; o encerramento descarta somente os dados sintéticos desse projeto. A imagem da API usa os arquivos locais do Whisper já necessários ao build, sem baixar modelos novos. O script recusa execução sem a flag de QA e o nome do banco isolado.

## Publicação e retorno

A entrega foi publicada para teste a partir de `e5807fc` e integrada na main pelo PR #6 em `cf39777`. Migração 12 e fluxo público foram conferidos, incluindo repetição sem duplicação e ausência de início automático. Antes de novas publicações: backup privado integral do banco e chaves, conferir captura ativa, construir API/web, aplicar somente esses serviços e conferir login, registros anteriores e o fluxo pelo endereço público. Nenhuma alteração de portas, volumes de produção ou túnel é necessária. Não há novo serviço pago ou chamada externa para salvar atividades.

O frontend depende da nova rota: publicar a API antes/junto com web. O backend anterior ignora a tabela adicional, permitindo retorno das imagens sem apagar registros. Preservar o banco durante o retorno; não remover a tabela ou editar a numeração da migração em produção. Remoções futuras de conta/projeto precisam considerar os recibos vinculados, assim como as demais tabelas pessoais.
