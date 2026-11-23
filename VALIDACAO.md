# Validação do MVP — 16/11/2026

## Identificação e alinhamento — entrega preparada em 23/11/2026

Auditoria inicial: PR #6 publicado em `e5807fc`, integrado após autorização em `cf39777`, com árvore idêntica. Comparados os 24 arquivos Python da API com a fonte normalizando CRLF/LF. Migração 12 confirmada e serviços saudáveis. Preservado o ajuste local de Cloudflare para `2026.11.1`, já presente no ambiente; nenhum conector foi reiniciado.

Identificação mínima de API/web, etiquetas OCI e auditoria somente leitura implementadas. Build/TypeScript e 40 testes de navegador aprovados localmente em uma execução; suíte de 281 testes de backend aprovada antes de acrescentar um caso adicional de auditoria vazia, e os 13 casos de identidade/auditoria passaram após esse ajuste. PowerShell validado e checkout sujo corretamente rejeitado pelo identificador de build. Evidências em `test-results/alignment-backend.log`, `alignment-build.log`, `alignment-e2e.log` e `alignment-before.json`. CI remoto e ativação nos serviços são etapas separadas. [Operação e limites](docs/alinhamento-de-versoes.md).

## Atividade criada dentro do projeto — publicada e integrada

269 testes de backend e Ruff aprovados, incluindo nove casos novos de atomicidade, escopo de conta, repetição e conflito. Build/TypeScript aprovados. A suíte completa de navegador passou com **38 casos em uma execução** (Android emulado/desktop, 1.9 minuto), incluindo seis novos casos de criação, cancelamento, resposta perdida após commit e versão desatualizada. Sem chamadas externas à IA ou abertura de microfone. Evidências privadas: `test-results/project-task-backend-full.log`, `project-task-e2e-full.log`, `project-task-build.log` e capturas em `e2e/test-results/`.

PostgreSQL 17 temporário validou a migração 11→12 sem perda de registros, reexecução e duas requisições simultâneas salvando uma atividade, um vínculo e uma próxima ação. Compose independente, rede interna, tmpfs, sem portas/volumes de produção; encerrado após o teste. Evidências em `test-results/project-task-postgres-final.log` e `project-task-postgres-final-cleanup.log`. A tabela aditiva foi aplicada na publicação autorizada, com backup integral e verificação pública. CI remoto aprovado com 269 testes de backend e 38 de navegador; PR #6 integrado em `cf39777`. [Escopo e operação](docs/atividades-no-projeto.md).

## Menu móvel e instalação sem sobreposição — 22/11/2026

Build/TypeScript local e imagem Docker aprovados. **26 casos de navegador aprovados** (13 cenários em Android emulado e desktop, 1.1 minuto). Novas verificações: sete áreas por nome, foco no título ao navegar, Escape/Tab/Shift+Tab e retorno de foco, saída da conta, redimensionamento para desktop, instalação antes/depois do login e prompt somente após clique explícito. Imagens de celular inspecionadas. Testes usam evento de instalação simulado e não instalam aplicativo real. Nenhuma tentativa de microfone nem chamada ao provedor externo.

Evidências privadas: `test-results/navigation-e2e.log`, `navigation-build.log`, `navigation-build-docker.log` e `e2e/test-results/`. Banco, API, permissões e túneis sem mudanças nesta entrega. Os resultados de CI e a publicação são verificados separadamente. [Decisões de UX](docs/revisao-ux.md).

## UX para começar e retomar — 22/11/2026

Meu dia começa pela atividade visível, com bloco/pausa e escolha explícita; não antecipa compromissos nem altera a agenda ao selecionar. Mantida a revisão de início. Conta vazia tem uma ação principal; retomada considera projeto existente/conversa em andamento. Métricas recolhidas por padrão, retiradas das áreas sem relação e mantidas no progresso. Busca vazia permite limpar filtros; falha de sincronização tem recuperação e conserva o formulário. Assistente com menos repetição e cards de projeto com próxima ação.

Build/TypeScript aprovados e imagens de desktop/celular emulado inspecionadas. **20 testes de navegador aprovados localmente em 54.9s**, incluindo escolhas futuras, cancelamento, busca, métricas, erro/recuperação e retorno da conversa sem microfone. A suíte anterior também permanece ativa; backend sem mudanças. Evidências privadas em `test-results/ux-build.log`, `ux-e2e.log`, `ux-e2e-final.log` e `e2e/test-results/`. Nenhuma alteração de schema, chaves, redes ou permissões. [Relatório de UX](docs/revisao-ux.md).

## Celular, confirmações acessíveis e fluxos no CI — 22/11/2026

Oito confirmações nativas substituídas por diálogo do aplicativo com nome/descrição, foco inicial em Cancelar, ciclo de Tab/Shift+Tab, Escape e retorno do foco sem rolar. Confirmação pendente cancelada ao perder/trocar a conta e sair da página. Cartões de revisão e início explícito mantidos sem confirmações redundantes. Duração com teclado numérico, e-mail/senha com autofill adequado e chat com tecla Enviar. Botões com alvo mínimo de 44 × 44, incluindo continuidade; formulários com nome acessível.

Build/TypeScript e 14 casos Playwright aprovados localmente em Android emulado e desktop (46.1s, incluindo erros JavaScript e contador de microfone persistente entre recargas). Cobertura de cadastro, atividade, confirmação/início, timer após recarga, proposta da IA simulada/persistida/editável, confirmação aninhada com cancelamento/exclusão, rolagem durante sincronização, conversa sem microfone, tela de 320 px e perda de autenticação. Imagens mobile/desktop inspecionadas visualmente. Evidências locais em `test-results/mobile-e2e.log` e `e2e/test-results/`, fora do Git. Os primeiros testes detectaram estilos ainda menores que 44 e escape do ciclo de Tab; ambos corrigidos antes da publicação.

O CI agora inclui esses fluxos com API real em SQLite temporário, Next em loopback e IA simulada fora do código de produção. Sem chaves, conteúdo real, microfone, Groq ou modelos baixados. Nenhum arquivo de dados/Compose/túnel de produção alterado. A suíte de 235 testes de backend continua no check separado. Emulação não substitui validação física com Android/TalkBack. [Uso e reprodução](docs/uso-no-celular.md).

O CI detectou overflow horizontal no desktop Linux a 320 px. O diagnóstico identificou o seletor de rotina ao lado das abas da agenda; a barra agora permite quebra de linha, preservando os alvos de 44 px. Teste compacto reforçado com reserva de espaço de scrollbar e diagnóstico dos elementos excedentes. O PR permaneceu sem integração durante a correção.

## Revisão externa e throttle por conta — 22/11/2026

Análise/patch originais do commit `089739f` preservados na `develop`; patch aplicado com `git apply`. Login usa hash do e-mail normalizado, tetos globais de login/cadastro separados e limitação do assistente/checagem por conta. Sem confiar em cabeçalhos de IP. O teto global de login precede a criação de chaves de e-mail. API declara um worker; cookie seguro já estava ativo em produção. Limpeza de lint restrita ao código de produção, sem refatoração geral.

**235 testes aprovados** no Windows (55.56s) e Linux (60.17s). Casos adicionais: contas diferentes atrás do mesmo proxy, normalização, cabeçalhos falsos, cadastro separado de falhas de login, teto global sem alocar novos baldes, assistente/checagem por conta, expiração e concorrência. Ruff `F` aprovado em `backend/app`; build da API aprovado. Nenhuma migração ou envio de conteúdo real à IA. Evidências locais privadas: `test-results/revisao-externa-windows.log`, `revisao-externa-linux.log` e `revisao-externa-build-api.log`.

CI adicionado para pytest, Ruff, TypeScript e build do Next. A execução remota é conferida no PR, separadamente destes resultados locais. Proposta alternativa de redes validada com `docker compose ... config --quiet`, sem aplicar ao servidor; retirar a única rede com saída quebraria a Groq. [Resposta completa e próximos incrementos](docs/analise/resposta-codex.md).

QA com PostgreSQL temporário e requisições através do proxy real Next.js aprovado: décima primeira tentativa da conta normalizada retorna 429, cabeçalho de IP falso não contorna, outra conta entra com 200 e cadastro continua disponível. Somente contas sintéticas; nenhuma chamada à IA ou microfone. Script reproduzível: `scripts/testar-throttle-proxy.mjs`; evidências privadas em `test-results/throttle-proxy.json` e `.log`.

## Contextos por menu, rolagem e apresentação — 22/11/2026

**228 testes aprovados** no Windows (57.24s) e Linux (48.56s). Build/TypeScript aprovados. QA de navegador passou sem rolagem automática na carga, sincronização ou resposta; botão explícito move somente o chat. Troca de menu durante resposta não mistura históricos. Dois acessos reais à Groq, somente com dados sintéticos, validaram exploração de ideias sem cadastro e proposta confirmada vinculada ao projeto selecionado. Cobertos ainda rotina, progresso, categorias, áreas inválidas, propriedade e conversa a dois bloqueada antes de chamar o fornecedor. Evidências privadas: `test-results/contextos-rolagem.json` e `.log`.

Schema 10 aditivo mantém mensagens antigas em Meu dia e separa novas por área/projeto/rotina. Backup `backups/ritmo-20261122-014758.dump` restaurado em PostgreSQL temporário; migração executada duas vezes sem alterar contagens/hashes das colunas preexistentes. Concorrência de acesso, áudio, quota e confirmação de registro aprovadas (`test-results/migracao-contextos.log`). Nenhum dado real foi enviado à IA nos testes. Apresentação editável com 18 slides: validação estrutural/geometria/fontes, reimportação e inspeção visual de todos os slides aprovadas.

Publicação restrita à API/web concluída. Conferência pública HTTPS passou em perfis, escopos, propriedade, menus e estabilidade da página, sem chamadas à IA ou microfone (`test-results/publico-contextos.json`). Schema 10 confirmado e serviços saudáveis, sem recriar banco ou túnel. [Menus e comunicação](docs/contextos-e-comunicacao.md) · [Estado atual](docs/estado-atual.md) · [Apresentação](docs/divulgacao/ritmo-apresentacao.pptx).

## Blocos de até 30 minutos e recuperação mínima — 22/11/2026

Atividades preservam a dedicação total planejada. O timer executa blocos de até 30 minutos, com pausas de no mínimo cinco; o último bloco usa o restante da dedicação prevista. Duas horas são quatro blocos de trinta, e a agenda reserva 140 minutos com a recuperação final. Os formulários e o cartão da IA mostram a divisão. Contexto/instruções da IA seguem esse padrão; cadastro não inicia foco automaticamente.

Após cada bloco, pausa automática e retorno manual. Mensagens orientam respirar, descansar e beber água, sem cobrança. A recuperação permanece ao fechar/recarregar ou encerrar o timer: outro início não pode ignorar uma pausa pendente. Pausa dentro de um mesmo bloco mantém o tempo restante. Interrupções preservam a dedicação registrada e um novo bloco pode completar a parte ainda pendente. Tempo dedicado não conclui atividade/marco; depois da dedicação prevista, blocos extras exigem clique explícito.

**220 testes aprovados** no Windows (`49.42s`) e Linux (`46.54s`). Casos novos cobrem quatro ciclos, pausas reais, não reinício automático, último bloco parcial, interrupção e retomada, persistência da recuperação entre login/aparelhos, agenda incluindo todas as pausas, reserva dos blocos restantes da atividade ativa, recuperação mesmo após encerrar o timer, dados antigos e contexto da IA. Testes existentes de retomada foram ajustados para cumprir a recuperação antes do próximo foco. Build/TypeScript aprovados.

QA isolado com uma chamada real à Groq e somente dados sintéticos. A IA propôs uma atividade única de 120 minutos; o cartão exibiu quatro blocos e 140 minutos de janela. Relógio do banco temporário foi manipulado exclusivamente nessa conta de teste para percorrer quatro focos e pausas sem esperar duas horas. Foram registrados exatamente 7200 segundos, sem duplicação, microfone, erro JavaScript ou conclusão automática. Recarga preservou a pausa e cada retorno exigiu clique. Evidências: `test-results/foco-blocos.json`, `test-results/foco-2h-proposta-mobile.png` e `test-results/foco-pausa-mobile.png`.

Migração aditiva 9: `focusrecovery`. Backup pré-publicação: `backups/ritmo-20261122-010241.dump`. Cópia restaurada/migrada duas vezes preservou contagens/hashes e passou em concorrência de acesso, áudio e registro. Atividades, horários salvos, histórico e sessões já em execução não foram reescritos. Publicação restrita à API/web; banco/volumes/túneis/chaves preservados. Conferência pública confirmou 4×30, janela de 140 minutos, contexto 30/5 e recusa de pausa menor que cinco, sem iniciar foco ou chamar a IA; serviços saudáveis e QA encerrado (`test-results/publico-foco-blocos.json`). [Uso e regras](docs/foco-em-blocos.md).

## Atividades e rotinas pelo chat com confirmação — 22/11/2026

O assistente pode preparar até oito atividades e uma rotina nova/existente a partir de uma conversa concreta. Um cartão editável permite revisar nomes, duração, pausa, prioridade, horários e rotina, retirar itens, confirmar ou descartar. O rascunho persiste na conta por dez minutos; uma nova proposta substitui a anterior. Só o endpoint autenticado de confirmação grava os itens, em uma transação. Escrever “sim” ou apenas receber resposta não salva nem inicia timer. Confirmar não chama o provedor novamente.

Rotinas de mesmo nome e atividades pendentes equivalentes são reaproveitadas; conflitos de horário recusam tudo. Verificação de revisão impede aplicar sobre agenda alterada e o sinalizador de uso impede repetição. Campos/IDs são validados na conta, e propostas de cadastros não podem passar pelo endpoint manual de ações. Os valores efetivamente revisados e IDs resultantes ficam no registro da proposta confirmada. Limpar mensagens remove também rascunhos não confirmados. Material da conversa a dois continua fora desse contexto.

**211 testes aprovados** no Windows (`51.14s`) e Linux (`52.54s`). Os 16 casos do novo fluxo também passaram após concluir o registro dos valores revisados (`4.51s`/`3.70s`). Cobrem confirmação, revisão, descarte, substituição, expiração, agenda desatualizada, duplicatas, isolamento, payloads inválidos, horários com fuso, rollback de conflitos e preservação do timer. PostgreSQL temporário comprovou duas confirmações simultâneas com resultados 200/409 e apenas uma rotina/duas atividades.

QA separado com banco temporário: **uma chamada real à Groq, exclusivamente com contexto sintético**. A proposta apareceu no navegador, permaneceu após recarga, permitiu editar e foi salva somente ao confirmar. Reenvio da confirmação recusado, sem novo acesso à IA, microfone ou erros JavaScript. Evidências: `test-results/registro-ia.json`, `test-results/registro-ia-mobile.png` e `test-results/registro-ia.log`. Build e TypeScript aprovados.

Backup pré-publicação: `backups/ritmo-20261122-004152.dump`. Cópia restaurada preservou hashes/contagens existentes. Reaproveitada a tabela de propostas: nenhuma migração nova, schema 8 preservado. Publicação restrita à API/web, sem alterar banco, volumes, túneis ou chaves. Conferência pública aprovada com conta sintética e nenhuma chamada adicional à IA; serviços saudáveis e QA temporário encerrado. Evidência: `test-results/publico-registro-ia.json`. [Uso e limites](docs/registro-pela-ia.md).

## Pausa, retomada e troca com áudio integrado — 21/11/2026

Controles unificados na tela da conversa, barra de continuidade e faixa do microfone: iniciar, continuar e passar a vez acionam timer, captura e transcrição pelo mesmo clique quando ambos autorizaram. Pausar turno/conversa ou Pausar tudo desligam o microfone, confirmam os blocos locais e finalizam o texto. Encerrar turno/conversa interrompe o áudio; o próximo trecho depende de continuar ou passar a vez explicitamente. Removido o botão separado de gravação. Recuperar áudio de um turno já em execução usa Continuar conversa com áudio e transcrição, sem reiniciar o timer. Reabrir a página não liga o microfone.

Pausa, fim e encerramento pela outra conta interrompem a captura no servidor e solicitam a finalização dos blocos confirmados. A página gravadora percebe a interrupção pela sincronização/resposta de envio; trechos ainda não confirmados podem se perder e são sinalizados. Ao expirar o turno, a captura também é interrompida, sem iniciar o próximo turno ou microfone. Novas capturas são recusadas em turno pausado. Chaves, schema 8, contas e consentimentos preservados.

**195 testes aprovados** no Windows (`41.76s`) e Linux final (`45.45s`). Novos casos cobrem controles por outro participante, finalização após interrupção, recusa de envio/início em pausa e expiração sem novo início. Build e TypeScript aprovados. QA com duas contas e dispositivo falso confirmou texto real durante captura, pausa/retomada pela tela e barra, Pausar tudo, troca de turno iniciando áudio no aparelho de quem clicou, pausa remota desligando microfone, retirada e recarga sem reinício. Sem microfone físico, IA externa ou erros JavaScript. Evidência: `test-results/conversa-controles-unificados.log` e `test-results/conversa-simultanea.json`.

Backup pré-publicação: `backups/ritmo-20261121-194807.dump`. Restauração temporária preservou hashes e contagens e passou em concorrência PostgreSQL de acesso/armazenamento. Nenhuma captura ativa antes da publicação de API/web; banco, volumes e túneis não foram recriados. Regressão no endereço público aprovada sem microfone/IA externa (`test-results/acesso-controles-unificados.log`); HTTP 200 e API/web/banco saudáveis. Ambiente QA temporário encerrado após a validação.

## Início conjunto e transcrição durante a captura — 21/11/2026

Publicado o fluxo solicitado: termos no cadastro, aceite único para contas anteriores e autorização individual de áudio junto ao vínculo ou por botão na própria conversa, sem repetir janela de termos. Após autorização bilateral, **Iniciar com áudio e transcrição** solicita o microfone no aparelho que recebeu o clique e inicia o turno e a captura. Aceites não iniciam gravação; negar microfone mantém a conversa preparada, sem iniciar o timer.

A confirmação de blocos agenda transcrição local automaticamente. Prévias são visíveis às duas contas durante a captura, com novas solicitações limitadas a aproximadamente 25 segundos entre versões prontas e atraso adicional da fila/inferência. Texto provisório não pode ser corrigido nem marcado como revisado. Ao parar, os últimos blocos são reconciliados automaticamente; a versão final pode ser revisada e suas correções não são substituídas por inferência posterior. Permanecem os limites de dez minutos por captura, retenção, cotas, retirada e exclusão.

Migração aditiva 8: `accountterms`, sem preencher aceites de contas anteriores. **191 testes aprovados** no Windows (`40.35s`) e Linux final (`40.24s`). Casos novos validam termos obrigatórios/versionados, conta anterior sem aceite inferido, autorização individual no convite, prévia bloqueada para edição/revisão, versão final e blocos recebidos durante inferência. Build de API/web e TypeScript aprovados. Regressão no endereço público aprovada para cadastro, vínculo, autorização inline sem janela repetida, retirada e revogação, com microfone bloqueado e sem IA externa (`test-results/acesso-termos-continuo.log`). QA temporário encerrado após os testes.

QA final com dispositivo falso e WAV sintético: cadastro real, opções inicialmente desmarcadas, apresentação de termos para conta anterior, autorização das duas contas no vínculo, clique único iniciando timer/microfone, texto real local para ambos durante gravação, finalização automática, retirada desligando microfone, recarga sem reinício e microfone negado sem iniciar timer. Sem microfone físico, IA externa ou erros JavaScript. Evidências: `test-results/conversa-simultanea.json`, `test-results/conversa-simultanea-mobile.png` e `test-results/termos-conta-mobile.png`. O ensaio não comprova qualidade de conversa real com ruído ou sobreposição.

Backup anterior à publicação: `backups/ritmo-20261121-185152.dump`. Cópia restaurada e migrada duas vezes preservou contagens/hashes existentes e passou nos testes PostgreSQL de acesso e armazenamento concorrentes. Restauração do backup QA excluiu áudio/texto/metadados e preservou tarefa/consentimentos. Publicação restrita à API/web; banco, volumes, chaves e túneis preservados. Site respondeu HTTP 200, schema 8 e runtime de áudio habilitado confirmados.

## Permissões de gravação visíveis — 21/11/2026

Após relato de botão desabilitado mesmo com convite aceito, a inspeção confirmou runtime ativo e ausência dos aceites bilaterais de gravação nas sessões vinculadas. O frontend agora mostra as pendências da própria pessoa e da outra conta, oferece atalho para escolhas individuais e explica os bloqueios por turno ainda não iniciado, conversa encerrada ou captura anterior em andamento. Não altera consentimentos nem inicia microfone automaticamente.

Publicado somente o frontend. Build e TypeScript aprovados; teste público com duas contas comprovou mensagem de pendência, abertura do formulário pelo atalho sem aceites prévios, gravação habilitada depois dos dois consentimentos e início do turno, transcrição aceita pelos dois, retirada e revogação. Microfone bloqueado no teste; sem chamadas à IA ou erros JavaScript. Evidência: `test-results/acesso-permissoes-audio.log` e `test-results/conversa-duas-contas.json`.

## Gravação e transcrição local — 21/11/2026

Publicados API e frontend do Ritmo; captura e manutenção habilitadas com chave separada em arquivo privado. Migração aditiva 7 para transcrições e revisões. Runtime Whisper.cpp/base e FFmpeg verificados, site público respondeu HTTP 200 e API/web/banco ficaram saudáveis. Nenhum serviço, porta, volume ou túnel novo em produção; banco e túnel não foram recriados.

**187 testes de backend aprovados**, tanto no Windows quanto na imagem Linux. Incluem criptografia, deduplicação, cotas, concorrência, isolamento, retenção, correção/revisão e descarte de resultados após retirada, exclusão ou mudança de política. Build de API/web concluído. Backup anterior à publicação: `backups/ritmo-20261121-181125.dump`. A cópia foi restaurada e migrada duas vezes: contagens e hashes dos dados de negócio preservados, testes PostgreSQL de concorrência/acesso/armazenamento aprovados.

QA em projeto Compose separado, banco temporário sem volume de produção, chave efêmera e frontend apenas em loopback. Chrome com dispositivo falso alimentado por WAV sintético em português; nenhum microfone físico ou conversa real foi usado. O fluxo completo validou: início explícito separado do turno, continuidade entre áreas, bloqueio do ditado do assistente durante captura, oito blocos confirmados, reprodução com duração finita, transcrição real, falante inicialmente desconhecido, correção preservando original, revisão pelas duas contas invalidada após edição, recarga sem religar microfone e recuperação explícita, retirada desligando microfone, exclusão para ambas, tarefas preservadas e limpeza de conteúdos de vínculos anteriores. Sem chamadas à IA externa ou erros JavaScript. Evidência: `test-results/gravacao-transcricao.json` e `test-results/transcricao-local-mobile.png`.

Teste separado de recuperação comprovou que respostas antigas de sincronização não substituem estado recente e não restauram uma sessão após logout; expiração do lease libera um novo início explícito. Backup QA com áudio/texto reais sintéticos foi restaurado sem gravações, transcrições, revisões ou metadados; tarefas e consentimentos preservados e quota vazia recriada.

Conferência pelo endereço público também aprovada: convite entre duas contas, consentimentos separados/opcionais, retirada, isolamento e revogação de acesso, com microfone bloqueado e sem chamadas à IA. Chave de áudio com acesso restrito ao usuário operador e SYSTEM no Windows. QA temporário encerrado após a validação.

Limites: transcrição após parar cada captura, até dez minutos por captura, identificação manual de falantes, áudio sete dias/texto trinta dias. O ensaio sintético valida integração e controles, não qualidade de conversa com ruído/sobreposição. PWA Android pode perder o microfone em segundo plano; não há APK, legenda ao vivo, resumo por IA ou exportação nesta entrega. [Operação e privacidade](docs/gravacao-transcricao-local.md).


## Base interna de armazenamento de áudio — 19/11/2026

Publicada somente a API com migração aditiva 6: `conversationrecording`, `conversationaudioblock`, `conversationaudiogap` e `audiostoragequota`. A base interna ainda não possui rotas de captura/upload/reprodução ou integração com microfone/transcritor. Nenhum segredo de áudio foi criado em produção; nenhum serviço/volume/porta foi acrescentado. Captura permanece desativada mesmo por variável de ambiente; a política de preparação versão 1 não pode abrir capturas internas.

Blocos cifrados com chave separada e contexto autenticado, idempotência por captura/sequência, rejeição de conteúdo alterado ou intervalos sobrepostos, um gravador por sessão com segredo armazenado como hash, cotas transacionais, lease de 60 segundos, limite absoluto de 10 minutos e manifesto de blocos confirmados/ausentes. Tempos observados não são convertidos em áudio. Retirada, desvinculação e encerramento interrompem gravações existentes na base; novo vínculo não herda áudio anterior. Exclusão libera quota, pode ser feita sem chave e não permite ressuscitar blocos apagados. Uma rotina interna de expiração em lotes foi preparada, mas o agendamento não foi ativado; leitura de áudio expirado é negada antes da limpeza.

**173 testes aprovados** no Windows (`173 passed in 31.28s`) e na imagem Linux final (`173 passed in 40.89s`), sem rede. Os 32 novos casos usam bytes opacos sintéticos sem voz, chaves efêmeras e política operacional simulada exclusivamente no processo de teste. Validam também troca de ciphertext entre linhas, perda de chave, restauração com blocos ausentes, exclusão e isolamento de terceiros. Não afirmam validade de WebM/Ogg real ou qualidade de transcrição. O primeiro ensaio ajustou dois cenários de teste para respeitar encerramento antes de novo convite e ausência da chave; nenhuma ativação de áudio resultou desses ajustes.

Backup privado anterior à publicação: `backups/ritmo-20261119-151305.dump`. Cópia restaurada em PostgreSQL temporário sem portas, migração repetida preservando hashes e contagens de todas as tabelas de negócio anteriores. Concorrência real aprovada: um único gravador vencedor, reenvio simultâneo contabilizado uma vez, disputa de quota global entre pares de contas independentes e retirada versus upload. Também passaram os testes anteriores de acesso/consentimento. A imagem final acrescentou a proteção de duração absoluta, validada na suíte final. Container e volume temporários removidos.

Após publicação, PostgreSQL confirmou schema 6, **zero capturas, zero blocos e zero bytes de áudio**. O teste móvel público com duas contas (`scripts/testar-conversa-acesso.mjs`) passou novamente: convites, isolamento, escolhas de áudio, retirada, desvinculação e turnos, sem microfone ou IA. Apenas API recriada; web/banco/túnel mantidos, serviços saudáveis. Não houve alteração do script de backup, expurgo de backups antigos ou mudança na política de preparação.

Documentação em `docs/armazenamento-audio.md`, incluindo limites reais, ausência de agendamento, preservação da chave, tratamento de backups e transporte/MediaRecorder ainda pendentes. Consulta sobre Wispr Flow registrada em `docs/decisao-wispr-flow.md`: API oficial com acesso condicionado à aprovação, nuvem e ditado com edição; recomendação de manter o caminho local neste momento, sem teste de qualidade Wispr ou integração externa.

## Consentimentos individuais de áudio em preparação — 19/11/2026

Publicada seção recolhida **Privacidade de áudio** exclusivamente na conversa a dois. Cada conta vinculada pode registrar sua escolha de gravação e, opcionalmente, transcrição local, após ler a política de preparação. Nada marcado no primeiro acesso; confirmação de leitura sempre desmarcada ao abrir. Apenas a conta atual é alterada. Retirada imediata, sem confirmação redundante, preserva turnos e a escolha da outra conta. Vínculo desfeito invalida ambas; novo vínculo não recupera aceites. A janela conserva as versões que foram revisadas para impedir sobrescrita de formulário antigo.

Captura permanece desativada no servidor (`capture_available=false`, `audio_authorized=false`), mesmo com ambos os aceites e com variável de ambiente tentando ativar. Sem rota de captura/upload, microfone, transcrição ou resumo. A interface e a política exigem revisão e aceites novos antes da ativação. Retenção de 7 dias para áudio e 30 para texto descreve a proposta futura, sem rotina ativada ou arquivos existentes; política de expiração de backups ainda deve ser definida. Resumo por IA, exportação e compartilhamento externo não são autorizados.

Migração aditiva 5 cria `conversationaudioconsent` e `conversationaudioevent`. Histórico de escolhas é filtrado por versão do vínculo/política para não revelar escolhas antigas a novos participantes. Consentimentos ficam fora do contexto da IA. Exclusão confirmada de rascunho ou conversa encerrada também remove essas duas categorias de registros ativos. Retirada e invalidação mantêm versões crescentes para rejeitar formulários antigos.

**141 testes aprovados** localmente (`141 passed in 20.59s`) e na imagem Linux final (`141 passed in 24.00s`), sem rede. Treze novos casos de preparação privada/convite pendente, política e aceite obrigatórios, escolhas independentes, transcrição opcional, repetição sem duplicar eventos, versões antigas, retirada após mudança de turno, troca de vínculo/participante, política nova, isolamento de terceiros/IA, exclusão e captura permanentemente desativada. Build/TypeScript de produção aprovados.

Backup privado pré-publicação `backups/ritmo-20261119-145645.dump`. Restauração/migração repetida em PostgreSQL temporário sem portas preservou contagens e hashes de todas as tabelas de negócio anteriores. Testes concorrentes reais passaram: retirada versus alteração da escolha, desvinculação versus novo aceite, além dos casos existentes de início/foco/turnos. Container/volume temporários removidos. Somente API/web do Ritmo foram recriadas; banco, túnel e demais projetos preservados; VoiceStudio não foi iniciado nesta etapa.

`scripts/testar-conversa-acesso.mjs` ampliado e aprovado em dois contextos Chrome isolados de 390×844: convites, isolamento, campos inicialmente desmarcados, transcrição opcional, escolhas visíveis separadamente, salvar sem iniciar turno/captura, retirar sem alterar o outro, turnos de ambas as contas e invalidação por desvinculação. Primeiro ensaio detectou GET indevido no botão de retirada: o helper web interpreta corpo ausente como consulta. Corrigido para enviar DELETE com corpo vazio; build final e fluxo completo repetidos e aprovados. Sem erros JavaScript ou pedidos de microfone. Nenhuma interação com IA no teste. Evidência visual revisada em `test-results/consentimentos-audio-mobile.png`, relatório `test-results/conversa-duas-contas.json`.

Uso e limites em `docs/consentimentos-audio.md`. Próxima entrega exige persistência privada em blocos, interrupções, idempotência, retenção/exclusão e revisão da política antes de habilitar captura. Não foi declarada gravação contínua em navegador fechado nem entrega Android nativa.

## Avaliação VoiceStudio autorizada e concluída — 19/11/2026

Após autorização explícita do usuário, backend instalado iniciado temporariamente em loopback `127.0.0.1:3900`, porta verificada livre, dados de runtime isolados em `test-results/voicestudio/runtime`. Sem mudanças nos dados/configurações normais do VoiceStudio. Processo temporário selecionou faster-whisper/large-v3 já presente no cache, CPU/int8, offline Hugging Face/Transformers, LLM/refinamento/telemetria desabilitados. Inicialização adiada retornou inicialmente 503; depois descoberta e catálogo confirmaram prontidão.

Duas transcrições sintéticas reais concluídas: WAV de 26,73 s, tempos HTTP totais 40,219 s e 47,603 s, fatores 1,505/1,781. Logs mostraram carregamento de modelo nas duas chamadas; não apresentar a segunda como inferência com pesos mantidos carregados. Texto preservou o conteúdo com normalização “dez” → “10”; timestamps retornados dentro da duração, falantes desconhecidos. Nenhum áudio pessoal, microfone ou pedido de refinamento remoto.

Comparação reexecutou Whisper.cpp/base no mesmo WAV (hash conferido entre relatórios), CPU/2 threads, modelo com hash de proveniência conferido: 4,421 s, fator 0,165, palavras coincidentes com referência após ignorar caixa/pontuação. Modelos diferentes, uma única voz sintética; sem conclusões de qualidade em conversas reais ou capacidade concorrente. Script `scripts/comparar-transcricao.py`; evidências privadas em `test-results/voicestudio/comparison.json` e relatórios individuais. Não houve mudança do backend de produção; os 128 testes anteriores continuam referência da última alteração de backend.

Árvore temporária encerrada após validar PID, início e executável. Diferença de conversão de datas inicialmente impediu a limpeza; comparação corrigida para ticks antes de encerrar somente a árvore identificada. Nenhum container recriado; API/web/banco do Ritmo saudáveis, túnel ativo. VoiceStudio não permanece ligado. Documentação registra a configuração leve como candidata inicial e VoiceStudio opcional, ainda sem gravação/transcrição de usuários em produção.

## Preparação da avaliação VoiceStudio — 19/11/2026

Adicionado `backend/app/transcription.py`, adaptador exclusivamente de avaliação, sem importação nas rotas ou vínculo com dados de conversas. Diagnóstico manual no host em `scripts/avaliar-voicestudio.py`. Nenhuma migração, serviço, porta, configuração de produção, modelo ou container foi alterado nesta etapa. A aplicação publicada continua na versão de duas contas descrita abaixo.

Inspeção somente leitura encontrou backend configurado na porta 3900, sem listener. Consulta de descoberta local retornou `service_unavailable`; relatório privado ignorado pelo Git em `test-results/voicestudio/assessment.json`. Nenhum áudio enviado, transcrição executada ou microfone usado. Pastas de cache de modelos foram encontradas, mas integridade, motor selecionado e desempenho continuam sem validação. Não há benchmark VoiceStudio e não foi afirmado que será mais rápido ou mais preciso que Whisper.cpp.

**128 testes aprovados em 17.13s**, incluindo 34 novos casos do adaptador: loopback obrigatório, rejeição de URL ambígua/porta inválida/redirecionamento, descoberta sem upload ou health de motores, revisão explícita antes de enviar amostra, multipart sem refinamento, ausência de retry/fallback, limites de resposta, erros sem detalhes privados e normalização de texto/tempos. Falantes continuam desconhecidos; sem inferência a partir do turno. As requisições dos testes usam transporte simulado, sem chamar VoiceStudio, Groq ou OpenAI.

Modo de transcrição do diagnóstico usa somente o WAV sintético do ensaio anterior, verifica seu relatório, lê duração WAV real e registra hash e tempo da requisição. Depende de serviço autorizado em execução e revisão do motor local/offline; ainda não foi executado. Chave opcional apenas por ambiente, sem leitura de segredos do VoiceStudio. Iniciar o serviço existente foi submetido à autorização do usuário conforme a regra de infraestrutura; continua pendente.

Uso e limites em `docs/avaliacao-voicestudio.md`. Sequência da captura, consentimentos separados, lacunas, idempotência, revisão, exclusão e dependências de rede/armazenamento em `docs/proxima-entrega-audio.md`. Esses controles futuros não foram apresentados como funcionalidades já disponíveis.

## Conversa com duas contas — 19/11/2026

Publicado acesso opcional por convite, com aceite explícito das duas contas para nomes, assunto, turnos anteriores, controles compartilhados e exclusão por qualquer participante após encerrar. Esse aceite não autoriza áudio, transcrição ou IA. Convite de uso único, validade de 24 horas e somente hash no banco; token em fragmento removido ao abrir e em corpo de POST autenticado, nunca na URL de API. Conta convidada deve ser conferida por nome/código curto; não há comprovação de identidade civil. Não há envio automático de convites.

Convite pendente impede início. Aceite não inicia sessão. Controles compartilhados respeitam versão de turno; retirada usa versão do vínculo, pausa turno em execução e retira acesso imediatamente. Dados anteriores permanecem na conta original após retirada; a UI informa que, para apagá-los, é necessário encerrar/excluir antes de desfazer o vínculo. Exclusão remove conversa/turnos/vínculo/eventos para ambos, com confirmação; backups anteriores seguem retenção operacional. Preparação privada e dados anteriores continuam compatíveis. Tarefas, projetos, foco e outras conversas não são compartilhados nem incluídos no convite. O módulo continua fora do contexto da IA.

**94 testes aprovados** no ambiente local (`94 passed in 17.14s`) e na imagem Linux final (`94 passed in 17.29s`). Build de produção/TypeScript aprovados. Cobertura adicional de aceite obrigatório, token/hash, expiração/regeneração, isolamento, conflitos com foco e outra conversa de qualquer participante, exclusão e retirada apesar de mudança recente de turno.

Migração aditiva 4 cria `conversationaccess` e `conversationaccessevent`. Backup privado antes da publicação: `backups/ritmo-20261119-121406.dump`. Restauração em PostgreSQL temporário sem portas e migração repetida preservaram contagens e hashes de todas as tabelas de negócio anteriores. Ensaio real de concorrência PostgreSQL (`backend/tests/check_access_postgres.py`, via `scripts/testar-migracao.ps1 -TestarAcesso`) passou: inícios concorrentes com proprietários alternados, foco versus conversa compartilhada e retirada versus pausa. Sem deadlocks, apenas um início vencedor, retirada sempre efetiva. Container e volume temporários removidos.

Teste público `scripts/testar-conversa-acesso.mjs` passou em dois contextos Chrome isolados de 390×844: convite/cópia, abertura sem login, remoção do fragmento, criação da segunda conta, aceite inicialmente desmarcado, preservação do rascunho, isolamento de dados privados, controles de ambos, retirada com pausa e recusa de acesso posterior. Sem token em URLs de rede, pedidos de microfone, chamadas de IA ou erros JavaScript. Evidências em `test-results/conversa-duas-contas.json`, `convite-aceito-mobile.png` e `conversa-acesso-revogado-mobile.png`; apresentação móvel revisada. Um seletor ambíguo do teste foi delimitado ao diálogo antes da execução aprovada.

Somente API/web do Ritmo recriadas; ambas saudáveis, banco e túnel mantidos. Nenhuma mudança em outros projetos, portas ou serviços de áudio. Avaliação somente leitura do VoiceStudio instalado documentada em `docs/avaliacao-voicestudio.md`; integração, modelos e desempenho ainda não validados. Uso do acesso em `docs/conversa-acesso.md`.

## Conversa a dois — turnos sem áudio, 19/11/2026

Publicado módulo separado de conversa presencial no mesmo aparelho: dois nomes/apelidos, assunto, tempos individuais de 1 a 60 minutos (padrão 15/15) e escolha de quem começa. Preparação não inicia sessão. Início, troca de vez, pausa/continuação, encerramento antecipado de turno e encerramento da conversa são explícitos. Ao vencer, o turno aguarda clique; não há troca automática. A contagem usa horário persistido, exclui pausas e limita turnos vencidos à duração prevista, sem acrescentar períodos em que o aplicativo ficou fechado.

Painel compacto entre áreas, recuperação ao recarregar, controle de tela acordada reaproveitado e avisos visuais distintos do foco. Notificação de fim de turno usa tag própria e mensagem sem nomes/assunto quando o app estiver aberto e lembretes autorizados. Nenhuma garantia de push/app fechado nesta entrega. Sessões de conversa não entram em logs de foco ou entregas de projetos; foco e conversa ativa/pausada/aguardando troca não podem iniciar um sobre o outro. A UI recusa foco antes de abrir uma confirmação redundante, e o backend protege o mesmo caso.

Sem captura: não há getUserMedia/MediaRecorder/SpeechRecognition no módulo. A área oculta o assistente/microfone e encerra ditado/leitura da área anterior ao entrar. Conversas não são incluídas no contexto da IA de organização. Só a conta proprietária acessa nomes, assunto e turnos; não há identidade da segunda pessoa verificada, convite ou consentimento bilateral autenticado. Não foi implementada gravação, transcrição, resumo, compartilhamento ou APK.

Controles usam versão contra requisições antigas; turnos têm número único por sessão. Preparações podem ser ajustadas até iniciar; dados de sessões iniciadas são preservados. Histórico mostra 20 turnos recentes, com totais de todos os turnos encerrados (tempo concedido, não fala detectada). Há limite de 200 turnos por sessão. Exclusão confirmada permite apagar rascunho ou conversa encerrada e seus turnos do banco ativo, sem alterar tarefas/foco; backups privados anteriores não são apagados pela interface.

**83 testes aprovados** localmente (`83 passed in 13.62s`) e na imagem Linux final (`83 passed in 13.23s`), sem rede. Build de produção e TypeScript aprovados. Cobertura de preparação idempotente, validação, primeiro participante, duração personalizada, pausa de um dia sem tempo extra, fechamento após vencimento com registro único, troca explicitamente solicitada, versões antigas, conflitos com foco/outra conversa, isolamento entre contas/IA e exclusão limitada ao módulo.

Migração aditiva 3: `conversation` e `conversationturn`; dados/colunas anteriores preservados. Backup pré-publicação `backups/ritmo-20261119-093528.dump`. Restaurado em PostgreSQL temporário isolado, sem portas, com aplicação repetida da migração e comparação de contagens/hashes de todas as tabelas de negócio anteriores. Resultado aprovado; container/volume temporários removidos. Só API e frontend do Ritmo foram recriados; banco/volume, túnel e demais projetos permaneceram ativos.

Teste público `scripts/testar-conversa-turnos.mjs` passou em 390×844: padrão 15/15, preparo sem início, durações 1/2, segundo participante primeiro, início explícito, saída de tela/recarga, pausa/continuação, término antecipado, espera e troca por clique, recuperação da espera após nova recarga, encerramento e exclusão sem afetar atividade/foco. Testou também foco comum após encerrar a conversa e o fluxo de Wake Lock simulado. Zero pedidos de microfone, gravador ou ditado; zero chamadas externas de IA; sem erros de JavaScript. Evidências: `test-results/conversa-turnos.json`, `conversa-preparada-mobile.png`, `conversa-turno-mobile.png`, `conversa-encerrada-mobile.png`, `conversa-desktop.png`. Saúde pública ok. Uso e limites em `docs/conversa-turnos.md`.

## Ideias, marcos e avanços — segunda entrega, 19/11/2026

Publicado: **Minhas ideias**, com captura sem prazo/atividade, edição, arquivamento, restauração e promoção explícita para projeto após definir resultado, datas e fuso. A promoção preserva a ideia original, é atômica e não cria tarefas nem inicia sessões.

**Marcos e entregas**: título e critério observável, conclusão/reabertura explícita, todos com peso igual. Percentual = concluídos/ativos × 100, arredondado ao inteiro mais próximo com metade para cima; sem ativos, indefinido. Incluir, retirar e restaurar altera o denominador com registro de antes/depois no histórico. Retirar/restaurar apresenta confirmação com a prévia do cálculo. Marcos não são apagados, e o estado de conclusão é preservado. Critério de marco concluído só muda após reabertura. Limite de 100 ativos por projeto.

**Histórico e avanços**: ações, decisões e notas manuais sem timer, sem criar tarefas ou alterar o percentual; paginação de 20 registros. Identificadores únicos tornam reenvios de criação idempotentes. Ideias e textos do histórico ficam fora do contexto da IA, que permanece somente leitura/resposta e recebe apenas os totais/percentual dos marcos do projeto.

**72 testes aprovados** localmente (`72 passed in 11.05s`) e na imagem Linux final (`72 passed in 10.48s`), sem rede. Build de produção/TypeScript aprovados. Cobertura de promoção atômica, privacidade entre contas e diante da IA, pesos iguais, arredondamento coerente com a interface, histórico das mudanças de escopo, reenvios sem duplicação, ausência de efeitos em timer/dedicação, paginação e migrações repetíveis.

Migração aditiva 2: `idea`, `milestone`, `projectentry`; nenhuma coluna anterior foi removida ou modificada. Backup anterior `backups/ritmo-20261119-024848.dump`. Restaurado em PostgreSQL temporário sem portas/rede externa; migração aplicada duas vezes. Contagens/hashes de todas as tabelas de negócio existentes preservados; o registro de versões em `schemamigration` avança intencionalmente. Container/volume de teste removidos ao final. Túnel, banco/volume de produção e outros projetos permaneceram ativos; somente API/frontend do Ritmo foram recriados.

Teste público `scripts/testar-ideias-marcos.mjs` passou no celular (390×844) e gerou captura desktop: guardar/arquivar/restaurar ideia, assumir como projeto, dois marcos com critério, concluir um (50%), retirar o pendente (100%), restaurar (50%), decisão manual, reenvio sem duplicação e exclusão de textos privados no contexto. Nenhuma chamada externa de IA, nenhum timer/tarefa criado. Nomes acessíveis explícitos para os campos de resultado, critério e tipo de registro. Evidências ignoradas pelo Git: `test-results/ideias-marcos.json`, `ideias-mobile.png`, `marcos-historico-mobile.png`, `marcos-historico-desktop.png`. Sem erros de JavaScript; saúde pública ok. Uso e limitações em `docs/ideias-marcos-avancos.md`.

## Projetos, continuidade e IA de leitura — 19/11/2026

Primeira entrega publicada: projetos com resultado, início/prazo/fuso, vínculo de atividades e próxima ação definida pela pessoa; calendário separado de dedicação e de entregas ainda não definidas. Tabelas novas `project`, `taskproject`, `focusproject` e registro `schemamigration`, sem alterações destrutivas nas tabelas anteriores. O vínculo do ciclo de foco é fotografado ao iniciar, sem reatribuir tempo antigo quando a atividade muda de projeto.

Timer compacto entre telas e recuperação pelo servidor. Wake Lock opcional quando suportado, com indicação de recusa/liberação. Nenhum foco ativa microfone. A IA usa schema com somente `reply`; o backend ignora campos de ação mesmo se um provedor defeituoso os devolver, e nunca cria propostas pelo chat. Os endpoints de ação manual mantêm a confirmação única existente.

**62 testes aprovados**, inclusive na imagem Linux (`62 passed in 8.27s`), sem rede. Build e TypeScript aprovados. Testes novos: autorização entre contas, vínculos e próxima ação, concorrência por versão, datas de calendário inclusivas, dedicação histórica, término após um dia fechado sem duplicação/início automático, resposta maliciosa da IA sem efeito na agenda e migração aditiva repetida.

Backup pré-publicação `backups/ritmo-20261119-000439.dump`. Restaurado em PostgreSQL temporário isolado, sem portas e sem rede externa, usando `scripts/testar-migracao.ps1`. Migração aplicada duas vezes; contagens e SHA256 de conteúdo de todas as tabelas anteriores idênticos. Container/volume temporários removidos automaticamente. Banco de produção não utilizado pelo teste.

Teste público `scripts/testar-projetos.mjs`: conta isolada de QA, criação/vínculo/próxima ação, início explícito confirmado, navegação e recarga com timer preservado, pausa/continuação/encerramento com um único registro, métricas independentes, zero chamadas ao microfone e resposta **real da Groq** sem mudança de tarefas/timer/revisão. Wake Lock simulado no navegador para validar seu fluxo; a compatibilidade de cada aparelho não é presumida. Evidências em `test-results/projetos.json`, `projetos-mobile.png`, `projetos-com-foco-mobile.png` e `projetos-desktop.png`.

Prova local de transcrição, não integrada ao app: whisper.cpp v1.9.0 CPU e modelo base multilíngue oficiais com SHA256 verificado, armazenados apenas em `.local-tools/` ignorado pelo Git. Sem serviço, porta, GPU, alteração de PATH ou uso de microfone. Amostra sintética pt-BR: 26,73s transcritos em 4,09s, 2 threads, RTF 0,153; texto correspondente ao esperado após normalizar quebras de linha. Não mede conversa real, ruído, sobreposição ou diarização. Evidências em `test-results/transcricao-local/benchmark.json` e procedência em `.local-tools/whisper-v1.9.0/provenance.json`.

Ideias, marcos, registros manuais, notificações push, conversa a dois, transcrição dentro do app e APK Android permanecem nas entregas seguintes. Não foi criado serviço público de áudio. Apenas API e frontend do Ritmo foram recriados; túnel, volume e outros projetos permaneceram preservados. Operação e limites em `docs/projetos-e-continuidade.md`.

## IA central Groq — 18/11/2026

Publicada a substituição do fluxo ChatGPT/OpenAI por Groq central. A chave fica apenas em `.env.groq`, ignorado pelo Git e carregado somente pela API; template público `.env.groq.example`. Modelo padrão `openai/gpt-oss-20b`, aberto e hospedado pela Groq, sem API OpenAI. Conexões OpenAI anteriores não são utilizadas em modo Groq. Interface sem campos de chave ou login pessoal, com objetivo/preferências preparados e autorização explícita de contexto no chat.

**53 testes aprovados** localmente e na imagem Linux final (`53 passed in 7.40s`), sem rede. Build de produção e TypeScript aprovados. Cobertura adicional de transporte fixo Groq, saída estruturada/validação, respostas inválidas, isolamento de contas, consentimento, ausência de fallback OpenAI, erros seguros e limites persistentes individuais/globais. A tabela adicional `assistantbudget` usa contadores atômicos e reservas confirmadas mesmo em chamadas que falham.

Depois que o administrador preencheu a chave, `scripts/ativar-groq.ps1` aplicou o arquivo privado. O teste público `scripts/testar-groq.mjs` passou em 390×844: **teste real mínimo e conversa real na Groq**, sem mostrar a chave, recusa sem consentimento, ausência de solicitação de chave pessoal, contexto inicial, sincronização da resposta e nenhuma alteração de tarefa/timer. O teste real também exercitou os contadores no PostgreSQL. Evidências ignoradas pelo Git: `test-results/groq.json`, `test-results/groq-config-mobile.png`, `test-results/groq-chat-mobile.png`.

Backup anterior: `backups/ritmo-20261118-142352.dump`. Somente API e frontend do Ritmo foram recriados; banco/túnel permaneceram ativos. Saúde pública `/api/health`: ok. A cota Free deve ser conferida na conta Groq; limites de tokens podem ser atingidos antes dos limites locais de requisições. Não foi verificado o plano de cobrança no painel do fornecedor. Instruções de instalação, ativação, limites e privacidade em `docs/groq.md`.

## Contexto inicial pronto e teste de conexão — 17/11/2026

Publicado: sugestões iniciais de objetivo e preferências quando esses campos ainda estiverem vazios, modelo sugerido, primeira pergunta editável e **Copiar mensagem pronta** com contexto atual e pergunta já incluídos. Os valores pessoais existentes são preservados. O backend identifica o objetivo padrão como sugestão do Ritmo; os campos não são sobrescritos no banco apenas ao consultar a configuração.

Adicionado **Testar acesso API**, disponível depois de salvar uma chave/modelo. A chamada exige confirmação explícita no corpo da requisição, pode consumir créditos e envia somente dados públicos mínimos do aplicativo, sem tarefas, nome, preferências ou histórico. O resultado não muda a agenda nem o histórico. Nenhuma conta é marcada como conectada só por salvar uma chave. O login direto ChatGPT continua sem habilitação externa.

A explicação genérica de falha foi substituída por mensagens distintas para falta de configuração, impossibilidade de abrir credenciais, chave recusada, acesso negado, modelo não disponível/incompatível, créditos, cota, limites de gasto, rate limit, rede, timeout, falha temporária e resposta inválida. Há **Revisar minha IA** no aviso do chat. Erros retornam um código interno predefinido no cabeçalho `X-Ritmo-AI-Error`; logs não incluem texto de exceção, corpo da OpenAI, chaves ou dados pessoais.

**40 testes aprovados**, incluindo a imagem Linux final (`40 passed in 5.91s`). Build e TypeScript aprovados. Erros da OpenAI foram simulados com exceções do SDK; os testes verificam que chaves não aparecem em respostas/logs e que o teste de acesso não envia contexto pessoal ou altera tarefas.

O teste público `scripts/testar-configuracao-pronta.mjs` passou em 390×844: campos preenchidos, mensagem pronta com tarefa real da conta de QA e pergunta inicial, exclusão de notas privadas, modelo sugerido, distinção entre salvar e testar, acionamento explícito de teste, mensagem de chave recusada e botão de revisão após erro de créditos. As requisições pagas foram interceptadas/simuladas no navegador; **não houve chamadas reais à OpenAI**. A chave de QA era fictícia e foi removida ao final. Evidências: `test-results/configuracao-pronta.json`, `test-results/contexto-pronto-mobile.png` e `test-results/teste-api-erro-claro.png`.

Backup anterior à publicação: `backups/ritmo-20261117-084656.dump`. Somente API e frontend foram recriados; banco, credenciais pessoais, túneis e demais projetos foram preservados. A causa exata da falha relatada antes desta atualização não pôde ser recuperada dos logs antigos, que não distinguiam erros. Uma consulta real com a chave do usuário não foi executada automaticamente.

## Clareza sobre conta ChatGPT e API

O usuário esclareceu que deseja entrar com a conta ChatGPT. A implementação anterior era de chave de API por pessoa, e não atendia a esse objetivo de login integrado. Conferida a documentação oficial de Sign in with ChatGPT para sites e apps hospedados e confirmada a ausência de um cliente OAuth configurado no projeto. O login direto permanece indisponível; não foi simulado nem declarado conectado.

Publicada a correção da interface: botão visível **Minha IA**, guia inicial **Usar minha conta do ChatGPT**, indicação de indisponibilidade de login direto, passos para copiar contexto e abrir `https://chatgpt.com/`, e modalidade de chave de API separada e recolhida como opção avançada. O modo manual não vincula contas e não sincroniza respostas para a agenda.

Build de produção e TypeScript aprovados. O teste público `scripts/testar-guia-chatgpt.mjs` verificou em 390×844 a descoberta do botão, mensagem honesta sobre o login, separação da API, cópia do objetivo/tarefa da conta autenticada, exclusão das notas privadas, link sem dados na URL e seleção manual quando a área de transferência é bloqueada. A área de transferência foi simulada no navegador de QA, preservando a área de transferência do computador. Evidências: `test-results/chatgpt-guia.json` e `test-results/chatgpt-guia-mobile.png`. O fluxo de API individual foi novamente testado após abrir explicitamente a opção avançada, sem chamadas pagas. Apenas o frontend foi atualizado; API, banco, túneis e configurações de credenciais foram preservados.

## IA por usuário e contexto do aplicativo

Publicado em https://ritmo.cortexlab.software: configuração pessoal de objetivo, preferências, fuso horário, chave de API e modelo OpenAI. Cada conta tem seu contexto e conversa, com confirmação de agenda preservada e consentimento explícito para o envio à OpenAI.

- Adicionadas somente três tabelas: `assistantprofile`, `openaiconnection` e `assistantmessage`, sem alterar tabelas existentes. Backup anterior à publicação em `backups/ritmo-20261116-233300.dump`; configuração anterior no diretório privado `.private-backups`.
- Chave de proteção gerada uma vez no `.env` privado. As chaves pessoais são cifradas com Fernet e associadas ao ID do usuário. A API devolve somente uma máscara. Se a proteção não permite decifrar a chave pessoal, a chamada falha sem usar outra credencial.
- Contexto inclui objetivo, preferências, rotinas, categorias, tarefas, fuso/horário, timer e resumo semanal. Notas privadas, e-mail, senhas e chaves ficam de fora. As instruções do aplicativo são separadas dos dados do usuário na requisição OpenAI.
- Conversa sincronizada por conta, com retenção de até 200 mensagens, 40 recentes na interface e 20 recentes para a IA. A memória do modelo não confia em mensagens anteriores enviadas pelo cliente.
- **23 testes aprovados** em Windows e na imagem Linux final. A suíte passou em Linux com `23 passed in 5.30s`. Os testes isolam origem/cookies/credenciais das variáveis de produção.
- Build de produção e TypeScript aprovados.
- Fluxo público em Chrome, viewport 390×844: configurações, salvamento e visualização do contexto, cadastro de chave explicitamente fictícia, exigência de consentimento, chave ausente da resposta e do formulário após reload, desconexão para modo local, persistência da conversa, separação de duas contas e sincronização entre sessões. Nenhuma chamada real à OpenAI foi feita; a chave fictícia foi removida ao final. Resultado: `test-results/ia-individual.json`.
- A montagem da requisição OpenAI e a seleção da chave de cada usuário foram testadas com cliente/respostas simulados. **Inferência real com chave válida não foi validada**, pois nenhuma chave pessoal foi fornecida.
- A modalidade publicada é chave de API por usuário. Não autentica pela assinatura do ChatGPT nem importa memórias/conversas externas. A alternativa de login ChatGPT continua dependendo do fluxo e registro próprios da OpenAI.

## Correção do acesso à instalação PWA

Após o relato de ausência de instalação no Chrome, identificou-se que o controle próprio só era renderizado após login e ficava pouco visível no celular. Foi substituído por **Usar como app**, disponível globalmente antes e depois da autenticação, com botão nativo **Instalar Ritmo** somente quando há um evento de instalação válido do navegador. O estado sem evento apresenta orientações; o cancelamento consome o evento e a instalação concluída oculta o controle.

Diagnóstico real em Chrome 157.0.8103.39, perfil temporário separado do usuário: manifesto sem erros, ícones decodificados em 192×192 e 512×512, HTTPS válido, service worker controlando a página, zero erros em `Page.getInstallabilityErrors` e evento `beforeinstallprompt` recebido. O navegador de teste não disponibiliza `navigator.install()`; o fluxo usa o evento suportado.

Build/TypeScript aprovados. Teste de navegador aprovado para controle antes do login em 390×844, instruções sem evento, abertura única do prompt fornecido, cancelamento, ocultação após `appinstalled` e recebimento do evento real em perfil Chrome não anônimo. Evidências: `test-results/pwa-diagnostico.json`, `test-results/pwa-install-test.json` e `test-results/pwa-install-chrome.png`. Apenas o frontend do Ritmo foi reconstruído; os demais serviços foram preservados. A instalação física em One UI 9.0 continua dependendo do teste no aparelho do usuário; não é considerada validada por esses testes de desktop.

## Validação inicial e publicação

Resultado: aplicação servida em **http://localhost:3210**, com frontend, API e PostgreSQL saudáveis. Projeto Git inicializado na pasta exclusiva `assistente-rotinas`, branch `main`, sem commit automático.

**Atualização — acesso externo solicitado e concluído:** endereço principal **https://ritmo.cortexlab.software**. Criado túnel exclusivo `ritmo` (`3b7937a9-5e81-4dd8-a04d-79bd3060e097`) e contêiner `assistente-rotinas-tunnel-1`, perfil Compose `external`, sem portas publicadas e com credenciais somente leitura fora do Git. Nenhuma configuração de túnel anterior foi alterada.

DNS e quatro conexões do novo conector confirmados. Pelo HTTPS público foram testados página, manifesto, health, cadastro/login/logout, acesso autenticado, cookie Secure/HttpOnly/SameSite e rejeição de origem inválida. O teste `scripts/testar-acesso-externo.py` passou sem imprimir senhas ou sessões.

O script **E:\cortexlab\recuperar.ps1** foi atualizado com etapa 4/5 para o Ritmo e URLs local/pública. Sua sintaxe foi validada e o auxiliar `scripts/recuperar-ritmo.ps1` foi executado com sucesso em Windows PowerShell (`powershell.exe`), preservando contêineres já ativos. O recuperador completo não foi executado, para não acionar as etapas dos outros projetos. Cópia do original: `E:\cortexlab\backups\recuperar-antes-ritmo-20261116-205748.ps1`. As configurações anteriores do `.env` ficam em `.private-backups`, ignoradas pelo Git.

## Ambiente e isolamento

Na inspeção inicial havia um `open-webui`, saudável, com porta 3000 publicada, e seu volume `open-webui`. A porta 3210 estava livre. Foram consultados contêineres, redes, volumes e portas sem alterações.

Durante a execução o Codex reiniciou para atualização e o Docker ficou indisponível. O usuário autorizou explicitamente iniciar Docker Desktop, incluindo a possibilidade de contêineres existentes reiniciarem por suas políticas. Após a inicialização, `open-webui` foi observado novamente saudável na porta 3000. Nenhum comando de parada, remoção, atualização ou configuração foi aplicado a esse projeto. Cloudflare Tunnel e CortexLab não foram modificados.

Recursos criados exclusivamente para Ritmo:

- `assistente-rotinas-web-1`: única publicação, `127.0.0.1:3210 → 3000`.
- `assistente-rotinas-api-1`: porta 8000 apenas na rede Docker.
- `assistente-rotinas-db-1`: PostgreSQL 17, porta 5432 apenas na rede Docker.
- Redes `assistente-rotinas_private` (interna) e `assistente-rotinas_edge`.
- Volume `assistente-rotinas_postgres_data`.

`.env`, ambiente virtual, backups e resultados de testes foram confirmados como ignorados pelo Git. Não foram executadas limpezas globais nem remoções de volume.

## Testes executados

**15 testes da API aprovados** em Windows/Python 3.14 e na imagem Docker Linux/Python 3.12, incluindo a imagem final. Última execução Docker: `15 passed in 4.17s`, sem warnings.

- Autenticação, cookie de sessão, revogação pelo logout e acesso não autenticado.
- Separação de contas, referências de categorias e propostas de outro usuário.
- Nenhuma aplicação antes da confirmação; uso único, expiração e conflito de revisão.
- Planejamento por prioridade, intervalos de foco/pausa e colisão de agenda.
- Pausar/retomar/encerrar timer, versão desatualizada e ausência de duplicação de histórico.
- Transição automática para pausa e encerramento da pausa sem registrar foco fictício.
- Impedimento de dois timers ativos simultaneamente.
- Assistente local propondo conclusão sem aplicar antecipadamente.
- Consentimento para OpenAI e falha de provedor sem alterações na agenda.
- Origem inválida, cadastros desativados, validação e limite de tentativas de login.
- Exclusão com preservação do histórico e edição após revisão.

**Build de produção Next.js 16.4.6 + React 19.3.1 aprovado**, incluindo a verificação TypeScript. `npm` reportou zero vulnerabilidades nas dependências resolvidas. Isso é um resultado pontual de auditoria do npm, não garantia permanente de segurança de todas as imagens/dependências.

**Fluxo real em Edge headless aprovado**, usando o Next.js, FastAPI e PostgreSQL do Compose:

1. Cadastro de conta de QA, criação de categoria e rotina.
2. Criação de três atividades com prioridade, duração e referências.
3. Prévia de planejamento, verificação de ausência de escrita antes da confirmação, confirmação.
4. Início, pausa e encerramento do foco.
5. Segunda sessão observando o mesmo estado do timer no servidor.
6. Comando do assistente local, proposta e confirmação da conclusão.
7. Página de histórico e responsividade em 1440×1080 e 390×844, sem rolagem horizontal no celular.
8. Manifesto, ícones PWA, service worker e reconexão após navegação offline.
9. Duas confirmações simultâneas da mesma proposta no PostgreSQL: uma retornou 200 e a outra 409.
10. Logout no layout móvel.

Não houve erros JavaScript da página no fluxo final. O teste usa contas de QA com senhas aleatórias, sem dados reais. As tentativas de QA ficam apenas no banco deste projeto; não são contas padrão para uso do usuário.

Evidências locais, ignoradas pelo Git:

- `test-results/browser.json`: verificações aprovadas.
- `test-results/desktop.png` e `test-results/mobile.png`: capturas inspecionadas visualmente.
- `scripts/browser-test.mjs`: teste reproduzível com Playwright instalado e Edge disponível; configure `PLAYWRIGHT_MODULE` se o módulo não estiver no projeto e, opcionalmente, `EDGE_PATH`.

O script `scripts/backup.ps1` criou um dump PostgreSQL no diretório privado `backups`. A restauração não foi executada. O endpoint `/api/health`, acessado pela porta publicada, retornou `{"status":"ok"}`.

## Limites verificados e pendências de configuração

- **OpenAI real não acionada:** nenhuma chave foi fornecida. Modo local funciona; provedor Responses API está implementado e exige chave/modelo e consentimento no chat. Falha sem chave foi testada. Não houve cobrança de API nesta validação.
- **Voz:** ditado e leitura implementados com APIs do navegador. Não foi feito teste com microfone físico ou reprodução real de áudio. Disponibilidade depende de navegador, contexto seguro, idioma e permissões.
- **Celular físico:** layout móvel foi testado em navegador. HTTPS externo e autenticação foram validados após o pedido de publicação; não foi testado um aparelho físico.
- **Instalação PWA:** manifesto, ícones e service worker foram validados. A instalação pelo usuário no sistema operacional não foi executada.
- **Lembretes:** funcionam com app aberto e permissão; sem Web Push com o app fechado.
- **Rotinas:** agrupamentos manuais, sem geração recorrente automática.
- **Timer:** foco termina em pausa automaticamente; próximo ciclo depende de início explícito. Nenhuma sessão fictícia é criada durante ausência prolongada.
- **Operação externa:** hostname e cookie Secure configurados. Recuperação de conta, backups com restauração testada e migrações continuam como próximos incrementos; cadastros seguem a variável ALLOW_REGISTRATION existente.
