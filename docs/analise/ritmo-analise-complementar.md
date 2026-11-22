# Ritmo — análise complementar e backlog para o Codex

Referência: commit `7678183` (origem `main`), 228 testes de backend aprovados, `tsc` limpo.
Base: `estado-atual.md`, apresentação de novembro/2026 e leitura do código.

## 1. Contexto para o Codex

O Ritmo é um PWA em Next.js/TypeScript com API FastAPI, PostgreSQL 17 e Docker Compose. Público-alvo declarado: pessoas com dificuldade para começar ou retomar tarefas, com atenção especial a TDAH. Princípios de produto: poucas escolhas por vez, uma próxima ação visível, a IA prepara e a pessoa confirma, e nada é alterado sem ação explícita.

Regras que não devem ser quebradas por nenhuma mudança:
- A IA de organização só lê dados e propõe; toda escrita passa por confirmação explícita com expiração.
- Conteúdo da conversa a dois não vai para a IA externa de organização.
- Captura de áudio exige ação explícita e autorização das duas contas.
- Migrações são aditivas e preservam dados existentes.

## 2. Correções de backend (prioridade alta)

### 2.1 Limite de tentativas compartilhado por todos (bug)
- Onde: `main.py`, função `throttle`, chaveada por `request.client.host`.
- Problema: a API roda com `--no-proxy-headers` e recebe as chamadas do container `web` (rewrite do Next). Todos os usuários caem no mesmo balde: 20 cadastros/logins a cada 10 minutos para o servidor inteiro, além de 60 chamadas ao assistente e 12 checagens de conexão.
- Correção sugerida: manter o `--no-proxy-headers`. Aplicar limite por par (IP do cliente reportado pelo proxy confiável, e-mail normalizado) no login e por `user_id` no assistente. Só confiar em `X-Forwarded-For` quando a origem for o container `web`, configurado por variável de ambiente.
- Aceite: teste com dois "clientes" distintos atrás do mesmo proxy não se bloqueiam; teste de força bruta ao mesmo e-mail continua recebendo 429.

### 2.2 Isolar a API da rede de borda
- Em `compose.yaml`, `api` está em `private` e `edge`. Mover `api` só para `private` e colocar `web` nas duas redes.
- Aceite: `web` alcança `api:8000`; o container `tunnel` não alcança `api`.

### 2.3 Cabeçalhos de segurança no Next
- Adicionar `Content-Security-Policy` (default-src 'self', connect-src limitado, sem inline script de terceiros) e `Strict-Transport-Security` quando `COOKIE_SECURE=true`.
- Aceite: navegação e PWA funcionam sem erros de CSP no console.

### 2.4 Produção
- Confirmar `COOKIE_SECURE=true` no `.env` do servidor (o `.env.example` traz `false`).
- Definir número de workers. O ledger de consumo do STT exige processo único; hoje o Dockerfile não fixa workers, então documentar `--workers 1` explicitamente.

## 3. Qualidade e manutenção

- **CI:** não existe `.github`. Criar workflow com `pytest`, `ruff check`, `tsc --noEmit` e `next build` em cada PR.
- **Lint:** ~12 imports não usados em `main.py`, `conversation_transcripts.py`, `assistant_context.py` e `local_speech.py`; sombreamento de `event` (F402). Corrigir com `ruff --fix` e revisar.
- **Quebra de `main.py` (1.399 linhas):** separar em `routers/` (auth, tasks, timer, projects, ideas, conversations, assistant). Fazer em PRs pequenos, um domínio por vez, sem mudar comportamento.
- **Frontend sem testes:** adicionar Vitest + Testing Library nos componentes de decisão (confirmação de propostas, timer, controle de rolagem) e Playwright para o fluxo principal (cadastro → atividade → foco → confirmação).
- **Componentes densos:** `page.tsx` tem 323 linhas, mas linhas de até ~3.300 caracteres em outros arquivos. Reformatar com Prettier e extrair hooks (`useTimer`, `useSync`, `useAssistant`).
- **Adaptadores de transcrição:** `local_speech.py` e `transcription.py` têm contratos diferentes. Unificar em um `Transcript` único antes de integrar o cortex-stt. O guarda de loopback em `transcription.py` precisa virar allowlist de host interno.
- **Erros do speech:** `RuntimeError('invalid_audio')` escapa do `except` local; padronizar com exceções próprias.
- **Documentação:** README mistura integração OpenAI antiga com Groq atual e cita caminho Windows; mover `VALIDACAO.md` (52 KB) para `docs/historico/`.

## 4. Usabilidade (web e PWA)

Itens de maior retorno, com base no estado atual e no código:

1. **Alvos de toque pequenos.** Há botões com altura de 24 a 38 px no CSS. Mínimo de 44 px nos controles de foco, pausa e conclusão, que são usados com o polegar.
2. **Confirmações nativas.** Há 8 chamadas a `confirm()`. Substituir por diálogos da aplicação com foco inicial no botão seguro, rótulo que descreve a ação ("Excluir atividade") e texto do que será perdido.
3. **Primeira ação visível.** Para quem está travado, a tela inicial deve mostrar uma única ação: "Escolher um próximo passo". Esconder o restante da agenda até essa escolha.
4. **Estados de carregamento e erro.** Há 30 regiões ARIA, mas nem todo estado assíncrono informa o usuário. Padronizar: carregando, sincronizado às HH:MM, erro com botão de tentar de novo.
5. **Campos de entrada.** Há apenas uma ocorrência de `autoComplete` ou `inputMode` em 24 campos. Adicionar `inputMode="numeric"` nas durações, `autoComplete` nos campos de e-mail e senha e `enterKeyHint` nos campos de texto do chat.
6. **Manifesto PWA.** Os ícones usam `purpose: "any maskable"` juntos. Separar em dois ícones: um `any` e um `maskable` com margem de segurança.
7. **Reduzir movimento.** Já há `prefers-reduced-motion`. Verificar também as transições do timer e das barras de progresso.
8. **Linguagem.** Revisar se os textos da IA evitam tom de cobrança. O slide 16 já define isso; transformar em checklist de revisão por tela.
9. **Teste com usuários.** O próprio material pede validação. Sugestão de roteiro de 30 minutos com 5 pessoas: "Quero começar algo que venho adiando" e observar se encontram a primeira ação em menos de um minuto.

## 5. Evolução para aplicativo móvel

Recomendação em duas etapas, sem reescrever o produto:

**Etapa A: empacotar o PWA.**
- Android: Trusted Web Activity (Bubblewrap ou PWABuilder) para publicar na Google Play sem reescrever a interface. Exige o `assetlinks.json` no domínio.
- iOS: se for necessário, Capacitor ou um app em Web wrapper; o PWA já cobre instalação na tela inicial.
- Pré-requisito: manifesto com ícones e `start_url` estáveis (item 6 acima).

**Etapa B: recursos nativos que o PWA não entrega bem.**
- **Notificações e lembretes com o app fechado.** Web Push cobre parte; no Android nativo, usar FCM com agendamento no servidor (o slide 17 já admite que não há push garantido hoje).
- **Microfone em segundo plano.** Este é o principal bloqueio, já registrado no `estado-atual.md`. Um serviço em primeiro plano nativo (Capacitor com plugin de gravação ou módulo Kotlin) é o caminho provável. Validar isso em teste de dispositivo antes de prometer.
- **Tela ativa durante o foco.** `WakeLock` funciona no navegador quando permitido; no app nativo, manter a tela ligada de forma previsível.
- **Armazenamento local e sincronização.** Hoje a sincronização é a cada 8 s. No app, considerar fila offline com reenvio idempotente (o backend já usa idempotência em propostas e blocos de áudio).

**O que não fazer agora:** reescrever em React Native ou Flutter. O custo é alto e o Next/PWA atende o uso atual. Reavaliar só se a etapa B exigir recursos que nenhum plugin cubra.

**Ordem sugerida:** correção do throttle (2.1) → CI (3) → testes de fluxo (3) → alvos de toque e confirmações (4.1, 4.2) → TWA no Android → plano de notificações com FCM → teste de microfone em segundo plano.

## 6. Revisão da apresentação (`ritmo-apresentacao.pptx`)

Consistências verificadas: os 140 minutos do slide 12 batem com 4 blocos de 30, 3 pausas de 5 e a recuperação final de 5. Os limites de IA dos slides 5, 10 e 11 batem com o `estado-atual.md`.

Pontos a ajustar:
- **Slide 2, "com foco especial na organização para pessoas com TDAH":** é uma afirmação de público, não de eficácia. Para divulgação, evitar que pareça indicação clínica. Sugestão: "pensado para quem tem dificuldade de começar ou retomar tarefas, incluindo pessoas com TDAH"; e incluir na última página que o app não substitui acompanhamento profissional.
- **Slide 10, "Áudio e texto são processados localmente":** o texto de consentimento precisa dizer exatamente o que é local (Whisper.cpp no servidor próprio) e que a transcrição não sai do servidor. Se o cortex-stt entrar, esse texto muda e exige nova versão da política.
- **Slide 17, "Sem push garantido com app fechado":** deixar explícito na divulgação para não prometer lembretes que o app não entrega.
- **Slide 15:** o post curto "Não precisa resolver tudo hoje" é bom; cuidar para não sugerir que o app resolve dificuldades de saúde.

## 7. Riscos abertos

- Throttle global (2.1): risco de bloqueio do login para todos.
- Microfone em segundo plano no Android: pode inviabilizar a promessa de conversa a dois fora da tela.
- Dependência do Groq para o assistente, sem plano B local ainda (o provedor `local` existe, mas só para comandos).
- Qualidade da transcrição: ainda não medida em pt-BR com ruído ou sobreposição.
- Ausência de CI e de testes de frontend: regressões de rolagem e de confirmação só são pegas em QA manual.
