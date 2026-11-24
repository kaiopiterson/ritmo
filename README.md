# Ritmo · Assistente Inteligente de Rotinas

[Estado confirmado do projeto](docs/estado-atual.md) · [Conferir alinhamento entre Git e ambiente](docs/alinhamento-de-versoes.md). Antes dos próximos incrementos, confirme a main no GitHub e a fonte executada em API/web; uma publicação de teste não implica merge.

Para atualizar manualmente no servidor Windows a partir da `main`, consulte [Atualização pelo GitHub](docs/atualizacao-manual.md). O procedimento preserva configurações e volumes e atualiza somente API e frontend.

## Experiência para começar e retomar

Meu dia mostra a próxima atividade antes do timer, permite escolher outra sem alterar a agenda e recolhe os indicadores em “Seu dia até aqui”. Buscas sem resultado têm recuperação própria, e falhas de sincronização oferecem tentar novamente sem perder o formulário. [Revisão de UX, decisões e próximos testes](docs/revisao-ux.md).

## Uso no celular e testes de navegador

Controles com área mínima de 44 × 44, teclados adequados aos campos e confirmações do app com Cancelar em foco, Escape e navegação por teclado. Os fluxos principais passam a ser testados no CI em Android emulado e desktop, sem consumir a Groq ou usar dados reais. [Uso, validação e execução dos testes](docs/uso-no-celular.md).

## Revisão complementar

Correção dos limites de autenticação/assistente e workflow de validação automática, a partir da análise externa recebida na `develop`. [Decisões, correções e sequência de entregas](docs/analise/resposta-codex.md). A proposta de isolamento de rede está documentada separadamente e não é carregada pelo Compose de produção.

## Contextos por área e material de apresentação

A IA acompanha o menu aberto e o projeto/rotina selecionados, com históricos separados e propostas adequadas à função. Atualizações e respostas não rolam a página automaticamente. [Menus, contexto e comunicação](docs/contextos-e-comunicacao.md) · [Apresentação editável de 18 slides](docs/divulgacao/ritmo-apresentacao.pptx) · [Fontes para futuras alterações](docs/divulgacao/README.md) · [Estado atual e limites](docs/estado-atual.md).

## Foco de até 30 minutos e pausas tranquilas

Uma atividade de 2h é organizada em **quatro blocos de 30 minutos**, com **pausas de pelo menos cinco minutos**. A duração total fica preservada e o próximo bloco começa por clique. Cadastro manual e sugestões da IA mostram a divisão antes de confirmar. A pausa orienta respirar, descansar e beber água; o tempo dedicado não conclui a entrega automaticamente. [Regras, continuidade e exemplos](docs/foco-em-blocos.md).

## Registrar o que foi combinado com a IA

Descreva atividades ou uma rotina no chat. A IA prepara uma proposta editável; **Confirmar registro** salva os itens, e **Descartar proposta** cancela. O rascunho continua disponível na conta por dez minutos. Não há registro automático só por conversar nem início de timer na confirmação. [Exemplos, revisão e limites](docs/registro-pela-ia.md).

## Conversa a dois

Módulo separado das tarefas e do foco. Termos de uso aceitos no cadastro (ou uma única vez para contas existentes), com autorização individual de áudio para cada conversa junto ao vínculo. Nenhum aceite inicia o microfone.

Após autorização dos dois, **Iniciar com áudio e transcrição** inicia o turno e solicita o microfone no aparelho escolhido. Texto provisório aparece para ambas as contas enquanto a captura continua, com atualizações periódicas e atraso do processamento local Whisper.cpp/base. Pausar e continuar o turno controlam também o áudio e a transcrição, inclusive pela barra de continuidade, sem botão separado de gravação. Passar a vez inicia o próximo trecho pelo mesmo clique. Ao parar, a transcrição é finalizada automaticamente e permite correções, identificação manual do falante e revisão pelas duas contas. Sem API paga de transcrição, envio da conversa à IA externa, identificação automática de falantes ou resumo por IA.

Capturas de até 10 minutos, áudio por sete dias e texto por trinta dias, com exclusão para ambas as contas. Fechar/recarregar interrompe o microfone; reabrir recupera os blocos confirmados sem reiniciar a gravação. No Android PWA, a captura em segundo plano depende do navegador e pode ser interrompida.

[Uso, privacidade, limites e ativação](docs/gravacao-transcricao-local.md) · [Turnos](docs/conversa-turnos.md) · [Convites e acesso](docs/conversa-acesso.md) · [Avaliação do Wispr Flow](docs/decisao-wispr-flow.md) · [Avaliação do VoiceStudio](docs/avaliacao-voicestudio.md).

## Ideias, entregas e avanços

**Minhas ideias** guarda possibilidades sem compromisso. Nos projetos, **Marcos e entregas** calcula o percentual por marcos verificáveis; **Histórico e avanços** registra ações/decisões mesmo sem timer. [Como usar e como o percentual funciona](docs/ideias-marcos-avancos.md). A IA prepara cadastros mediante confirmação; ideias e histórico manual não são enviados ao fornecedor.

## Projetos e continuidade

Nova área **Meus projetos**: resultado esperado, início/prazo, atividades vinculadas, próxima ação e dedicação separada do calendário. Timer acessível entre telas e recuperável ao reabrir. A IA lê, responde e prepara atividades/rotinas para confirmação; as operações sobre registros existentes ficam nos controles próprios. [Uso, migração e teste de transcrição local](docs/projetos-e-continuidade.md).

## IA atual: Groq compartilhada

A integração atual usa uma chave central para todos os usuários, sem conta ChatGPT ou chave pessoal. Preencha .env.groq e execute scripts/ativar-groq.ps1. Consulte [configuração, limites e privacidade](docs/groq.md). As seções antigas sobre OpenAI abaixo descrevem a integração anterior e não se aplicam quando AI_PROVIDER=groq.

MVP responsivo em Next.js/TypeScript, FastAPI/Python e PostgreSQL, instalável como PWA. Projeto independente dos demais serviços deste servidor.

**Instância deste servidor: [https://ritmo.cortexlab.software](https://ritmo.cortexlab.software).** Túnel Cloudflare exclusivo `ritmo`, executado pelo serviço Compose `tunnel`, perfil `external`. Os túneis anteriores não são alterados nem reiniciados para publicar o Ritmo. A origem configurada nesta instalação é HTTPS; use o endereço público para autenticação. A porta local permanece apenas para diagnóstico e origem interna.

## Começar no Windows

Abra PowerShell na pasta `E:\gestao-de-tempo\assistente-rotinas`, com Docker Desktop em execução:

```powershell
./scripts/setup.ps1
./scripts/start.ps1
```

Em uma instalação local nova, abra **http://localhost:3210**, clique em **Criar conta** e escolha uma senha de pelo menos 10 caracteres. Neste servidor, use **https://ritmo.cortexlab.software**. Não há conta ou senha padrão. O script gera uma senha aleatória para PostgreSQL em `.env`, que é ignorado pelo Git. Se a porta estiver ocupada, o script interrompe sem parar nenhum serviço; altere juntos `APP_PORT` e `APP_ORIGIN`.

Para um projeto já ativo, use `docker compose ps`. `start.ps1` recusa portas ocupadas, inclusive pela própria aplicação, para não confundir um conflito com um serviço seguro para substituir.

## O que funciona neste MVP

- Contas independentes com senha Argon2, sessão revogável em cookie HttpOnly/SameSite e dados separados por usuário.
- Criação e edição de categorias, rotinas e atividades; foco e pausa personalizados por atividade, inicialmente 30/5 minutos.
- Rotinas como grupos de atividades. Categorias como áreas da vida.
- Agenda manual e organização automática por prioridade (alta primeiro), duração e pausas, sem sobreposições.
- Alterações de atividades, início, conclusão, adiamento, exclusão e planejamento mediante proposta revisável e confirmação explícita.
- Propostas de uso único com expiração em 10 minutos e controle de revisão para impedir alterações sobre uma agenda modificada.
- Timer persistido no servidor, pausar/retomar/encerrar, transição automática do foco para pausa, registro sem duplicação. Ao terminar a pausa o próximo foco é iniciado explicitamente. O tempo excedente após a pausa não vira foco fictício.
- Histórico, total de concentração e gráfico semanal. O timer continua baseado no relógio do servidor mesmo se a aba fechar; a transição é reconciliada no próximo acesso.
- Sincronização entre sessões/dispositivos conectados ao mesmo servidor a cada 8 segundos e ao voltar à aba.
- Assistente por texto, ditado de voz quando suportado pelo navegador e leitura de respostas. O ditado preenche o campo para revisão; não executa comandos sozinho.
- Notificações de atividades e fim de blocos enquanto o app está aberto, mediante permissão. A suspensão de abas pelo sistema pode atrasar avisos.
- Manifesto PWA, ícones, instalação em navegadores compatíveis e tela offline pública. Nenhum dado privado ou resposta autenticada é armazenado pelo service worker.

## Usar

1. Crie categorias e rotinas nas seções da barra lateral.
2. Adicione atividades, escolha foco, pausa, prioridade e horário opcional. Atividades sem horário aparecem em Hoje.
3. Use **Organizar dia** para revisar uma proposta que encaixa as pendentes a partir de agora, incluindo pausas. A atividade com timer ativo fica fora da reorganização.
4. Inicie pelo botão de foco da atividade. Confirme a proposta. Pause ou retome quando precisar.
5. Conclua pelo círculo à esquerda. O tempo em andamento será registrado. A exclusão remove a atividade da agenda, preservando o histórico.
6. Em **Meu progresso**, acompanhe as sessões. Datas e limites do dia usam o fuso do dispositivo. A visão recente é limitada a 500 sessões; o total inclui todo o histórico.

Exemplos do assistente local, sem chave nem custos de API:

```text
iniciar Ler um livro
concluir Ler um livro
adiar Ler um livro
organizar meu dia
```

Use o título completo e único. O comando local `adiar` propõe 30 minutos. A OpenAI permite linguagem livre e outros intervalos. Títulos iguais causam pedido de esclarecimento no modo local.

## OpenAI

### Usar sua conta do ChatGPT

**Entrar diretamente com a conta/assinatura do ChatGPT ainda não está habilitado no Ritmo.** O aplicativo não possui um cliente OAuth OpenAI registrado nem habilitação para uso do plano ChatGPT no site hospedado. A integração de sites e uso de plano em apps hospedados tem requisitos próprios da OpenAI: [login no site](https://developers.openai.com/siwc/website), [uso de plano](https://developers.openai.com/siwc/token-sharing-open-source) e [solicitação de acesso](https://developers.openai.com/siwc/request-client-id). Esta pendência pertence à integração do aplicativo; o usuário não a resolve digitando a senha do ChatGPT no Ritmo.

O caminho disponível agora é **manual**:

1. No painel Seu assistente, toque no botão visível **Minha IA**.
2. Em **Usar minha conta do ChatGPT**, toque em **Copiar mensagem pronta**.
3. Toque em **Abrir meu ChatGPT**, entre na sua conta, cole e envie a mensagem.

O objetivo, estilo de ajuda e primeira pergunta já vêm sugeridos. Se ainda não houver objetivo/preferências pessoais salvos, o contexto usa as sugestões gerais do Ritmo; configurações pessoais existentes são preservadas. A mensagem pronta inclui as rotinas/tarefas atuais e uma primeira pergunta editável em **Primeira pergunta sugerida**. Para personalizar, revise os campos preenchidos e use **Salvar contexto**.

O link abre apenas `https://chatgpt.com/`, sem contexto, chaves ou outros dados na URL. O envio à conversa depende da ação de colar e enviar. Se o navegador não permitir a cópia automática, a tela oferece um campo para selecionar e copiar manualmente. Esse caminho não vincula contas, não importa conversas de volta e não atualiza a agenda automaticamente. O contexto copiado usa os dados salvos da conta atual.

O pedido de habilitação e os dados técnicos para o próximo passo estão preparados em [Conectar a conta ChatGPT](docs/integracao-conta-chatgpt.md). Não foi enviado um pedido à OpenAI nem configurado um cliente sem registro.

### Conexão própria por pessoa

Para usar uma chave de **API**, no painel **Seu assistente**, toque em **Minha IA** e abra **Conectar API OpenAI — opção avançada**. Essa modalidade é diferente de entrar com sua conta do ChatGPT. Cada conta pode:

1. Salvar seu objetivo, preferências de resposta e fuso horário.
2. Cadastrar sua própria chave de API OpenAI. O modelo vem sugerido; você pode escolher outro disponível na sua conta com suporte a Responses API e saída estruturada.
3. Revisar o contexto compartilhado antes de autorizar seu envio no chat.
4. Desconectar e voltar a comandos locais, sem usar automaticamente a chave do servidor.

A conexão salva é uma configuração, não uma validação de saldo/modelo. Depois de **Salvar chave e modelo**, use **Testar acesso API** para verificar a configuração salva. Esse teste pode consumir créditos e não envia suas tarefas, preferências ou conversa. Ele não modifica a agenda nem acrescenta uma mensagem ao histórico. O sucesso se refere ao teste desta sessão, não a uma garantia permanente de saldo/disponibilidade. Chamadas reais também ocorrem ao enviar mensagens com autorização no chat. O consumo usa os créditos e limites da conta de API de quem cadastrou a chave. Nunca envie chaves nesta conversa ou coloque-as em notas de tarefas.

Erros agora distinguem acesso ainda não configurado, chave recusada, permissões, modelo indisponível/incompatível, saldo/cota/limites de gasto, excesso temporário de chamadas, indisponibilidade de rede, timeout e resposta inválida. As explicações não reproduzem mensagens brutas da OpenAI nem chaves. No chat, **Revisar minha IA** leva diretamente à configuração após uma falha. Nos logs, somente códigos internos predefinidos e status HTTP são registrados. A montagem da chamada não faz tentativas automáticas adicionais em falhas de API.

O contexto é reconstruído no servidor em cada interação: objetivo, preferências, nome usado no app, fuso e horário atual, categorias, nomes/descrições de rotinas, atividades, duração de foco e pausa, estado do timer, resumo dos últimos sete dias e até 20 mensagens recentes. Há limites de 150 atividades e 100 rotinas/categorias por contexto, com indicação de truncamento. Notas de tarefas, e-mail, senha e credenciais não entram nesse contexto. O assistente continua sujeito à confirmação explícita antes de mudanças na agenda.

As conversas são salvas por conta para continuar no computador ou celular. Mantêm-se até 200 mensagens por pessoa; o estado da interface traz as 40 mais recentes e a IA recebe as 20 mais recentes. O histórico do navegador enviado pelo cliente não é usado como fonte de memória. **Limpar conversa** remove as mensagens da conta atual, preservando tarefas e as conversas de outras contas.

A chave é criptografada com Fernet, vinculada à conta local e armazenada cifrada no PostgreSQL. A API devolve somente uma máscara dos últimos quatro caracteres. Não se usa localStorage/sessionStorage para credenciais. O operador do servidor mantém a chave de proteção no `.env` privado; esta modalidade pressupõe confiança nesse operador. Desconectar remove a credencial ativa do Ritmo e não revoga a chave na OpenAI nem apaga cópias antigas em backups.

**Preserve `AI_ENCRYPTION_KEY` junto dos backups privados do banco.** Sua perda impede recuperar as conexões salvas, e sua troca sem rotação torna as chaves antigas ilegíveis. O script `scripts/configurar-criptografia.py` cria a chave somente quando ausente e preserva a existente, sem imprimi-la. Instalações novas pelo `setup.ps1` já geram essa proteção. Nas atualizações de uma instalação anterior:

```powershell
./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
./.venv/Scripts/python.exe scripts/configurar-criptografia.py
docker compose up -d --build --no-deps api web
```

Essa conexão utiliza **API OpenAI por usuário**, sem entrar automaticamente com a assinatura do ChatGPT ou importar conversas/memórias pessoais de lá. O login com ChatGPT tem um fluxo de registro, autorização e elegibilidade próprio, conforme a [documentação oficial](https://developers.openai.com/siwc/quickstart). Ele não foi ativado nesta versão. A opção **Copiar mensagem pronta** é manual e não sincroniza alterações de volta à agenda.

### Configuração compartilhada opcional do servidor

Para manter uma configuração padrão do servidor, edite apenas o `.env` local:

```dotenv
AI_PROVIDER=openai
OPENAI_API_KEY=<sua-chave>
OPENAI_MODEL=gpt-4.1-mini
```

Escolha um modelo disponível na sua conta que aceite Responses API e saídas estruturadas. O exemplo é configurável, não exige esse modelo específico. A chave fica exclusivamente no backend; não use prefixo `NEXT_PUBLIC_`.

```powershell
docker compose up -d --no-deps api
```

No chat, autorize explicitamente o envio do contexto descrito acima. Usa-se `store=False`; isso não substitui as políticas de retenção/processamento da OpenAI. A conexão pessoal, quando escolhida, tem prioridade. Erros em uma chave pessoal não causam uso da credencial de outra conta ou da configuração compartilhada.

Implementação baseada na [documentação oficial de saídas estruturadas da OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs). A intenção é validada por Pydantic; o modelo nunca escreve diretamente no banco. Falhas de conexão ou de chave não alteram tarefas.

A integração real com a OpenAI exige sua chave e saldo/limite da conta; os testes automatizados não consomem a API. `AssistantProvider` em `backend/app/ai.py` é a interface para um futuro adaptador Ollama. Ollama ainda não está implementado e nenhum servidor Ollama existente é alterado.

## Voz, PWA e celular

No computador local, use `http://localhost:3210`. Microfone e instalação exigem contexto seguro (localhost ou HTTPS), suporte e permissão do navegador. O reconhecimento usa Web Speech API; áudio pode ser processado pelo fornecedor do navegador. Há um aviso antes do botão de voz. Respostas são lidas por `speechSynthesis`, com vozes do dispositivo.

Para acessar pelo celular e sincronizar, abra **https://ritmo.cortexlab.software**. O túnel exclusivo `ritmo` encaminha para `http://web:3000` pela rede `edge` do Compose. A porta Windows continua vinculada somente a `127.0.0.1`; PostgreSQL e API continuam sem portas publicadas. **Os túneis existentes não foram modificados.**

Configuração desta instalação:

```dotenv
APP_ORIGIN=https://ritmo.cortexlab.software
COOKIE_SECURE=true
CLOUDFLARED_CREDENTIALS_FILE=C:/Users/Kaio/.cloudflared/3b7937a9-5e81-4dd8-a04d-79bd3060e097.json
```

O arquivo JSON contém credenciais e fica fora do repositório, montado somente para leitura no conector. `infra/cloudflared.yml` contém apenas UUID e regras de roteamento. O perfil `external` é opcional em instalações novas; `scripts/start.ps1` o habilita quando o caminho de credenciais está configurado. Não copie o JSON para o Git.

```powershell
docker compose --profile external ps
docker compose --profile external logs --tail 50 tunnel
./scripts/recuperar-ritmo.ps1
./scripts/recuperar-ritmo.ps1 -Diagnostico
```

O recuperador principal **E:\cortexlab\recuperar.ps1** chama esse auxiliar na etapa 4/5. Ele inicia somente os contêineres existentes deste projeto, sem build, pull, recriação ou remoção de volumes, verifica a porta antes de iniciar o frontend e testa as URLs local e pública. O parâmetro `-Diagnostico` só consulta os serviços. O conector tem `restart: unless-stopped`, acompanhando o Docker Desktop após reinício. Não depende do serviço Windows compartilhado `cloudflared`.

Comando principal de recuperação já existente:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "E:\cortexlab\recuperar.ps1"
```

Para alterar a exposição em outra instalação, revise os pontos abaixo antes de aplicar mudanças à infraestrutura:

- Hostname escolhido para esta aplicação, sem substituir entradas atuais.
- Origem `http://localhost:3210` se `cloudflared` roda no Windows. Se roda em contêiner, revisar a rede/origem e a segurança antes de conectar; `localhost` dentro dele não aponta ao Windows.
- `APP_ORIGIN=https://seu-hostname` e `COOKIE_SECURE=true` no `.env`.
- Criar as contas necessárias e ajustar `ALLOW_REGISTRATION=false` antes da publicação. Cadastros não têm verificação de e-mail nem recuperação de senha neste MVP.
- Recriar apenas `api` após alterar essas variáveis. Não alterar bind de PostgreSQL nem criar publicação de porta para ele.

O APK Android inicial é uma Trusted Web Activity assinada. O botão **Baixar app Android** fica em **Meu dia**, na navegação lateral e no **Menu** do celular; a tela de acesso também exibe um QR para o download. Na primeira instalação, o Android pode pedir permissão para instalar apps baixados pelo navegador. Acesse com a conta Ritmo de sempre. Confira [instalação, assinatura, checksum e limites do app Android](docs/android-apk.md). O app depende do site e não torna a gravação de conversa confiável em segundo plano.

O controle separado **Instalar versão web (PWA)** continua disponível na tela de acesso, na lateral do desktop e no **Menu** do celular para quem prefere a instalação do navegador. No iOS, use Safari → Compartilhar → Adicionar à Tela de Início. Offline mostra apenas a tela de reconexão; edição offline e sincronização de fila não fazem parte desta versão.

## Arquitetura e isolamento

```text
Navegador/PWA → 127.0.0.1:3210 → Next.js web:3000
                                    ↓ /api/* (mesma origem)
                                 FastAPI api:8000 → Groq (assistente de organização)
                                    ↓ rede privada interna
                                 PostgreSQL db:5432
```

- Compose: `assistente-rotinas`.
- Redes exclusivas: `assistente-rotinas_private` (interna) e `assistente-rotinas_edge`.
- Volume exclusivo: `assistente-rotinas_postgres_data`.
- Única porta publicada: `127.0.0.1:3210`. API e PostgreSQL não publicam portas.
- Aplicação e API executam como usuários não root. Nenhum socket Docker é montado.
- Sem montagens de projetos, volumes ou redes de outros serviços.
- Backend serializa operações por usuário com bloqueio de linha PostgreSQL, revisão da agenda e versão do timer.
- Migrações aditivas versionadas em `backend/app/migrations.py`, atualmente schema 10, com backup e ensaio em cópia PostgreSQL antes de mudanças de dados. `create_all` sozinho não migra bancos existentes; Alembic continua como evolução possível.

O diretório contém frontend, backend, testes, Compose, scripts e documentação. `.env` e backups são privados e ignorados. `.env.example` contém apenas marcadores.

## Operação

Execute os comandos nesta pasta para manter o escopo no projeto:

```powershell
docker compose ps
docker compose logs --tail 100 web api db
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').status)"
```

Parar apenas este projeto preservando dados: `docker compose stop`. Retomar sem reconstrução: `docker compose start`. Reconstruir somente um serviço depois de uma alteração: `docker compose up -d --build --no-deps web` (ou `api`). A mudança de senha de PostgreSQL no `.env` não altera automaticamente a senha já gravada no volume: não a troque sem um procedimento de rotação.

**Nunca execute limpeza global ou remoção de volume para corrigir um problema de inicialização.** Não use `docker system prune`, `docker volume prune` nem `docker compose down -v`. Nenhuma dessas ações é necessária para operar o MVP.

Backup do banco exclusivo deste projeto:

```powershell
./scripts/backup.ps1
```

O arquivo `.dump` contém dados pessoais e deve ter cópia segura fora do disco do servidor, com controle de acesso. O script não imprime senhas. Valide a restauração em um banco descartável isolado antes de confiar no backup; restauração sobre um banco usado precisa de aprovação e plano de recuperação.

Sessões expiram em 7 dias e são revogadas no logout. Login: dez tentativas por e-mail normalizado em dez minutos, além do teto global deliberado de 300. Cadastro: teto separado de 60. Assistente local/OpenAI: 60 por conta; checagem de conexão: 12 por conta. A Groq conserva também seu ledger de quotas globais/individuais. Não há confiança em IP encaminhado. Contadores ficam na memória de um único processo e são limpos ao reiniciar; o Dockerfile fixa `--workers 1`. Não aumentar processos ou réplicas sem compartilhar os limitadores e controles do STT. Não há MFA, recuperação por e-mail ou gestão administrativa de contas neste MVP.

## Testes e desenvolvimento

Teste isolado no contêiner, sem o banco real:

```powershell
docker compose run --rm --no-deps api python -m pytest -q
```

Os testes substituem o engine por SQLite em memória. PostgreSQL e fluxo HTTP real são validados separadamente pelo smoke test, que utiliza uma conta de teste.

Desenvolvimento Python local (opcional):

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
./.venv/Scripts/python.exe -m pytest -q
```

Frontend: Node.js 22 e npm, `npm ci`, `npm run typecheck` e `npm run build` na pasta frontend. O lockfile fixa dependências. A geração dos ícones é feita no build por `scripts/icons.mjs`. Para executar fora do Docker, configure `API_URL` na execução/build do Next e `DATABASE_URL` no backend; mantenha o Compose como caminho principal.

Para executar o lint de correção: instale `backend/requirements-dev.txt` no ambiente de desenvolvimento e execute `python -m ruff check backend/app`. O CI executa esse comando, toda a suíte pytest, TypeScript e build em PRs/pushes de `main` e `develop`, sem segredos ou deploy automático. Testes de navegador existentes seguem no QA isolado; sua integração ao CI é o próximo incremento.

## Próximos incrementos

Recorrência de rotinas, notificações Web Push com app fechado, adaptador Ollama, migrações Alembic, recuperação de senha, paginação do histórico e calendário com janelas de disponibilidade. Publicação externa concluída no túnel exclusivo `ritmo`.

Consulte [VALIDACAO.md](VALIDACAO.md) para o resultado efetivo desta execução e limitações de teste.
