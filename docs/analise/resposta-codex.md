# Verificação da análise externa

Referência: análise e patch do commit `089739f`, recebidos pela `develop` e comparados ao código `7678183`. Esta resposta registra decisões; o documento recebido e o patch original foram preservados.

## Primeiro incremento: autenticação e qualidade

O problema do throttle foi confirmado: com `--no-proxy-headers` e o rewrite do Next.js, o IP observado pela API é o proxy, fazendo pessoas diferentes dividirem o limite antigo. O patch foi aplicado com `git apply`, seguido de duas melhorias: o limite global é verificado antes de alocar o balde do e-mail e a chave usa SHA-256 do e-mail normalizado, sem guardar e-mail em claro no mapa de tentativas.

| Operação | Limite em janela móvel de dez minutos | Motivo |
| --- | --- | --- |
| Login por e-mail normalizado | 10 tentativas | Reduz força bruta na conta; mudar IP declarado não contorna o limite. |
| Login global | 300 tentativas | Protege custo de hash de senha e limita criação de chaves na memória. É um teto global deliberado, não isolamento absoluto sob ataque. |
| Cadastro global | 60 tentativas | Proteção de criação de contas e custo de hash, separada do login. |
| Assistente local/OpenAI | 60 por conta | Uma conta não consome o balde de outra. |
| Verificação de conexão | 12 por conta | Testes de um usuário não bloqueiam os demais. |
| Groq | Ledger global e por usuário já existente | Mantém as quotas compartilhadas do fornecedor, sem substituí-las pelo novo throttle. |

Não foi necessário confiar em `X-Forwarded-For`, `CF-Connecting-IP` ou habilitar proxy headers. A sugestão textual de IP/e-mail e o patch diferem: escolhemos a abordagem do patch, por conta, preservando os tetos globais de proteção. O limite por conta também permite que um atacante bloqueie temporariamente o login de uma vítima conhecida; CAPTCHA, recuperação de conta e controles no proxy são evoluções separadas. Não foi configurado nenhum serviço novo.

O limitador permanece em memória, com exclusão de chaves vencidas e lock entre threads. Reiniciar o processo limpa os contadores; múltiplos processos/instâncias exigirão armazenamento compartilhado. O Dockerfile agora declara `--workers 1` explicitamente, também necessário para os controles locais do STT. `COOKIE_SECURE=true` foi confirmado no servidor sem alterar nem publicar variáveis.

Verificação concluída com 235 testes no Windows/Linux e QA isolado através do proxy real Next.js. O script `scripts/testar-throttle-proxy.mjs` usa apenas contas sintéticas: bloqueia a conta-alvo após dez falhas, confirma que cabeçalhos falsos não contornam o limite, faz login em outra conta e verifica que cadastro não compartilha o balde. Nenhuma chamada à IA ou ao microfone.

Ruff passou a verificar correção (`F`, Pyflakes) no código de produção. Removidos imports/variável sem uso e o sombreamento do `event` do SQLAlchemy, sem reformatação geral. Imports de fixtures nos testes não devem ser removidos automaticamente: pytest usa vários deles por injeção de nome. A configuração inicial de CI limita lint a `backend/app`, e executa toda a suíte de testes separadamente.

O workflow `.github/workflows/ci.yml` executa pytest, Ruff, TypeScript e build do Next em PRs e pushes de `main`/`develop`, em runners hospedados pelo GitHub. Permissão somente de leitura, sem segredos da aplicação, deploy, modelos baixados ou chamadas a fornecedores. Usa a quota de minutos de Actions da conta; não foi habilitado plano pago. O resultado remoto deve ser conferido no PR antes da integração; testes locais não equivalem a uma execução remota aprovada.

## Pontos confirmados com ajustes na proposta

**Rede da API:** a sugestão literal quebraria a Groq, pois `private` tem `internal: true`. A alternativa concreta é `isolamento-api.proposta.yaml`: API em `private` + `api_egress`, web em `private` + `edge`, túnel somente em `edge`. A rede de saída permite a Groq sem publicar portas; ela não é uma allowlist de destinos. O modelo Compose pode ser validado sem executar:

```powershell
docker compose -f compose.yaml -f docs/analise/isolamento-api.proposta.yaml config --quiet
```

Não foi aplicado ao servidor. Antes disso, obter aprovação de infraestrutura conforme as regras do projeto, testar em projeto descartável que web alcança API, túnel não resolve/alcança API e Groq continua disponível, registrar redes/IDs existentes e um plano de retorno. Nenhuma alteração de túnel ou volume é necessária.

**CSP/HSTS:** a falta dos cabeçalhos no Next é real. Aplicar CSP estrita diretamente bloquearia scripts inline da hidratação. Uma entrega própria deve usar nonce por requisição, renderização dinâmica e testes de instalação PWA, áudio `blob:`, service worker, formulários e navegação. HSTS deve seguir o HTTPS efetivo e ser configurado sem `preload` ou inclusão automática de subdomínios. Não foi inserida uma política que quebraria o app, nem anunciado esse item como concluído. Referência: [CSP no Next.js](https://nextjs.org/docs/app/guides/content-security-policy).

**Erro de transcrição:** os `RuntimeError('invalid_audio')` realmente não são capturados pelo `except` interno de `local_speech.py`, mas `process_next_job` já captura exceções e registra `local_transcription_failed`. Portanto isso não prova um erro HTTP 500 sem tratamento. Exceções próprias e mensagens mais precisas são uma melhoria válida, a entregar com testes do contrato, sem mudar agora o processamento ou a política de consentimento.

**Adaptadores:** o adaptador VoiceStudio é diagnóstico, restrito ao loopback e não ligado às rotas de conversa. Relaxar a proteção de loopback antes de decidir e autorizar a integração amplia a superfície desnecessariamente. Unificar contratos é pré-requisito para futura integração, não motivo para ativar outro serviço nesta correção.

**Frontend:** há scripts Playwright automatizados no repositório, executados manualmente em QA; falta sua execução contínua e testes de componentes. Dizer que não há testes de frontend é impreciso. A próxima entrega deve colocar os fluxos críticos no CI e acrescentar testes de decisão, evitando testes que apenas copiem a implementação.

## Sequência das próximas entregas

1. **Fluxos no CI:** cadastro → atividade → proposta → confirmação → foco; sincronização sem rolagem; recuperação sem microfone automático. Dados sintéticos e fornecedor simulado, sem banco/segredos reais. Aceite: regressões relevantes falham no PR.
2. **Uso no celular:** controles de foco/pausa/conclusão com área mínima de 44 px, `autoComplete`, `inputMode` e `enterKeyHint`; depois diálogos acessíveis da aplicação, com cancelamento em foco e informação exata sobre exclusão. Aceite com teclado, leitor de tela e viewport móvel.
3. **Cabeçalhos e redes:** CSP/HSTS validados em navegador e proposta de isolamento testada antes de aprovação de infraestrutura. Separar de ajustes de UX para facilitar retorno.
4. **Primeiro passo e estados:** testar uma ação principal visível e estados de sincronização/erro. Esconder toda a agenda não é uma correção técnica óbvia: validar com usuários e manter acesso direto às atividades, sem impor um novo bloqueio.
5. **PWA/Android:** revisar ícones `any` e `maskable`, instalação e requisitos do empacotamento. Escolher TWA versus um contêiner com integração nativa considerando o microfone em segundo plano. Um empacotamento TWA, sozinho, não resolve captura em segundo plano. Não iniciar reescrita em outro framework agora.
6. **Notificações/áudio:** definir agendamento e push sem prometer funcionamento infalível; testar captura em dispositivo físico; medir pt-BR, ruído e sobreposição com consentimento e material próprio/sintético. Falantes continuam desconhecidos até revisão, sem inferência pelo turno.
7. **Manutenção:** extrair um router/hook por vez, revisar contratos de transcrição e só depois considerar outro STT. Mover documentação histórica preservando links; manter um índice curto de estado atual.

## Comunicação e apresentação

Os apontamentos são úteis para a próxima edição. Preferir “pensado para quem tem dificuldade de começar ou retomar tarefas, incluindo pessoas com TDAH”. Descrever processamento como **Whisper.cpp no servidor próprio do Ritmo**, e não no celular: áudio sai do aparelho para esse servidor; o conteúdo não é enviado à Groq/OpenAI. As duas contas autorizadas recebem a transcrição, portanto “a transcrição não sai do servidor” seria literalmente incorreto. Não há finalidade externa nova autorizada.

Divulgação deve preservar a diferença entre organização e cuidado clínico, indicar que o app não substitui acompanhamento profissional e deixar claro o limite dos lembretes com app fechado. A apresentação aprovada não foi sobrescrita nesta correção de backend; os ajustes editoriais ficam registrados para uma nova versão editável e revisada visualmente. Mudança de finalidade, processamento ou participantes continua exigindo os controles próprios de autorização.

Referências de implementação: [Ruff](https://docs.astral.sh/ruff/configuration/), [CI Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python), [merge e substituição de redes Compose](https://docs.docker.com/reference/compose-file/merge/#replace-value).
