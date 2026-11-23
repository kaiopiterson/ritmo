# Lembretes, timer fora da página e mini-timer

Entrega da branch `feat/ux-timer-alertas`, a partir da análise de UX de 22/11/2026.

## O que muda para a pessoa

- **Lembretes persistem.** A escolha fica salva por conta neste aparelho; recarregar a página não desliga os avisos. O menu mostra "Lembretes ativos" e permite desligar.
- **Avisos com o Ritmo fechado (Web Push).** Fim do bloco, fim da pausa e horário de atividades agendadas. Funciona no Chrome/Edge/Firefox e no Android; no iPhone, só com o Ritmo adicionado à Tela de Início (iOS 16.4+). Botão "Testar aviso" confirma o recebimento.
- **Clicar no aviso** abre ou traz de volta a janela do Ritmo.
- **Título da aba** mostra o tempo e a fase ("24:13 · Foco · Ritmo"). O badge do app indica uma sessão/pausa ativa onde o sistema suporta; não mostra uma contagem regressiva no ícone.
- **Mini-timer** (Chrome e Edge no computador; Firefox 151+): janela pequena sempre visível, com pausar, continuar e encerrar. Não aparece no celular.
- **Encerrar** tem texto visível e espera 6 s com "Desfazer" antes de salvar.
- **Falso início:** encerrar com menos de 2 min de foco registra o tempo, mas não impõe a pausa de 5 min.
- **Barra de sessão** some enquanto o cartão de foco está visível e não cobre o fim da página.
- Cadastro com dica de senha visível e erros por campo; modais abrem no primeiro campo; ações da agenda em linha no celular.

## Privacidade

- O aviso por push leva só texto genérico ("Seu bloco terminou…", "Uma atividade agendada começa agora"). Título de atividade, notas e conversa a dois não saem no push.
- O conteúdo é cifrado de ponta a ponta (RFC 8291); o serviço de push (Google, Mozilla, Apple, Microsoft) só repassa.
- Sair da conta remove a inscrição do aparelho, para um aparelho compartilhado não receber avisos da conta anterior.
- O servidor só envia para serviços de push conhecidos (lista fixa em `backend/app/push.py`), o que impede usar a inscrição para fazer o servidor chamar endereços internos.

## Implantação

1. Atualizar dependências da API (`http-ece` foi adicionado) e reconstruir a imagem.
2. Criar a chave: `python scripts/configurar-push.py` (gera `VAPID_PRIVATE_KEY` em `.env.push` sem exibir; preserva uma chave existente).
3. Preencher `VAPID_SUBJECT` em `.env.push` com `mailto:...` ou `https://...`.
4. Recriar só a API: `docker compose up -d --build --no-deps api web`. A migração 11 cria `pushsubscription` e `pushevent`.

Sem `.env.push`, o recurso fica desligado e o app se comporta como antes (lembretes só com a página aberta).

**Não troque a chave depois de publicada:** isso invalida as inscrições de todos os aparelhos, que terão de ativar os lembretes de novo.

A API precisa de saída HTTPS para os serviços de push (já existe para a Groq). O laço de envio roda a cada 15 s no processo da API e usa trava no PostgreSQL; com `--workers 1` não há duplicidade.

## Decisões para revisão

- **Carência de 2 min** (`SHORT_FOCUS_GRACE_SECONDS` em `focus_policy.py`): acima disso a pausa mínima de 5 min continua valendo.
- **Desfazer no cliente:** o encerramento só é enviado após 6 s. Se a página fechar nesse intervalo, o foco continua rodando no servidor.
- **Início do foco com confirmação** foi mantido; mudar para um clique com desfazer depende de decisão de produto.
- Avisos de turno da conversa a dois continuam apenas com a página aberta.

## Não validado

Entrega real de push em aparelho físico (Android, iPhone instalado, Windows), pois o ambiente de teste não alcança os serviços de push. O fluxo foi coberto por testes de unidade (cifragem, assinatura VAPID, fila, idempotência, descarte de inscrições) e QA no navegador com o push indisponível.

## Revisão para publicação de teste antes do merge

A publicação de teste usou a branch `feat/ux-timer-alertas` antes do merge. Após aceite, o PR #5 foi integrado na main em `4c08ad0`. O endereço de teste foi o endereço habitual do Ritmo, visível aos usuários dessa instância. Migração 11 aditiva, backup integral privado antes da atualização e imagens de retorno preparadas a partir da main anterior. A reversão da aplicação não exige apagar as novas tabelas.

Na revisão, foi acrescentada validação do ponto P-256 da inscrição: uma chave com tamanho/prefixo corretos, mas fora da curva, agora recebe 400 antes de ser salva e não pode interromper a fila durante a cifragem. Teste de regressão incluído; 260 testes de backend aprovados, com Ruff. Os testes de navegador acompanham a barra que agora fica oculta quando o cartão está visível e acrescentam cenários de encerramento com Desfazer, falso início e lembretes persistidos/desligados.

Um encerramento aguardando os seis segundos também é cancelado ao sair, trocar de conta ou perder autenticação. Isso evita aplicar uma ação pendente a outra sessão de usuário. Há um cenário de regressão que sai durante a contagem e verifica que o foco original continua no servidor.

Roteiro para experimentar: atualizar/reabrir o Ritmo; ativar **Lembretes** no menu e permitir avisos no navegador; usar **Testar aviso**; recarregar para conferir a escolha; criar/iniciar uma atividade explicitamente; observar o título da aba; usar **Encerrar** e **Desfazer**; testar o mini-timer em computador compatível. Fechar a aba durante os seis segundos de desfazer conserva o foco em execução. O aviso recebido após fechar o app precisa ser confirmado no aparelho real; build e testes automatizados não comprovam essa entrega.
