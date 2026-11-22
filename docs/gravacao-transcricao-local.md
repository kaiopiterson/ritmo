# Gravação e transcrição local da conversa

Esta entrega acrescenta captura consentida, áudio recuperável, transcrição em português e revisão de trechos. O módulo continua separado das tarefas e do foco. Não há envio da conversa à Groq, OpenAI ou Wispr Flow, resumo por IA ou compartilhamento externo.

Nesta instalação, o recurso está habilitado desde 21/11/2026 em **https://ritmo.cortexlab.software**. A disponibilidade do servidor não substitui os aceites e o início explícito de cada captura.

## Uso

1. Os **termos de uso e privacidade** são lidos e aceitos no cadastro. Contas anteriores veem uma página de aceite único ao entrar; nenhum aceite é criado retroativamente. Essa aprovação não liga o microfone nem autoriza qualquer conversa por conta própria.
2. Ao gerar e aceitar o vínculo, cada pessoa pode marcar a opção separada de autorizar **gravação e transcrição local nesta conversa**. As opções começam desmarcadas. Para vínculos já existentes, há o botão **Autorizar gravação e transcrição nesta conversa** na seção **Permissão desta conversa**, sem janela repetida de termos.
3. Quando ambos autorizarem, o botão **Iniciar com áudio e transcrição** solicita o microfone no aparelho de quem clicou e inicia o turno e a captura. Negar a permissão do navegador não inicia o turno. Aceitar o convite, entrar, receber lembrete ou terminar um turno não abre microfone. Sem autorização bilateral, **Iniciar conversa sem áudio** mantém o fluxo apenas de turnos.
4. A faixa **Microfone ativo** acompanha a gravação ao trocar de área. Blocos confirmados entram automaticamente na fila local. A prévia aparece durante a gravação para ambas as contas. Ela é provisória e pode mudar; ainda não permite corrigir texto ou marcar revisão.
5. A primeira prévia usa os primeiros blocos disponíveis; atualizações seguintes são limitadas a uma solicitação por aproximadamente 25 segundos por captura pronta. A fila e o processamento em CPU acrescentam atraso, portanto não é transcrição palavra a palavra instantânea. O servidor retranscreve o conjunto confirmado; não há envio a uma API externa.
6. **Pausar turno**, **Pausar conversa** na barra de continuidade e **Pausar tudo** na faixa do microfone pausam juntos o timer e a captura. **Continuar turno** ou **Continuar conversa** retomam os dois pelo mesmo clique, com transcrição automática, após autorização bilateral. **Encerrar este turno** interrompe a captura; **Passar a vez** inicia o próximo turno e seu trecho de áudio. Não existe botão separado obrigatório de gravação. Ao parar, os blocos confirmados entram na finalização automática; uma falha de transcrição pode ser reenviada explicitamente em **Transcrever localmente**.
7. Na versão final, cada trecho permite corrigir texto e escolher manualmente um participante. O falante começa como **não identificado**, independentemente do turno. O texto original permanece separado. Cada conta pode marcar sua revisão; editar invalida as revisões anteriores. Uma transcrição final e suas correções não são substituídas por novas inferências.

Qualquer conta vinculada pode interromper uma captura em outro aparelho. O servidor recusa novos blocos assim que a autorização for retirada; a outra página desliga o microfone quando detecta a mudança por resposta de upload, heartbeat ou sincronização. Isso depende da rede e não é um controle remoto instantâneo do hardware.

## Limites e continuidade

- Uma captura por vez na conversa, até 10 minutos. Cada retomada cria um novo trecho, sem duplicar o áudio anterior. O navegador encerra com margem para confirmar o último bloco; continuar exige novo clique e cria outra captura. Os limites de bytes também podem encerrar a captura antes disso.
- Blocos normalmente a cada 4 segundos. Reenvios usam a mesma sequência e não duplicam armazenamento. A fila no navegador é limitada; se a conexão falhar, a captura é interrompida e os possíveis trechos ausentes são indicados. Áudio ainda não confirmado fica apenas na memória da página e pode se perder no fechamento.
- Pausa, fim de turno ou encerramento acionados pela outra conta interrompem a captura no servidor. O navegador gravador desliga o microfone quando recebe a atualização ou uma resposta de envio; a rede pode atrasar essa detecção. Blocos ainda não confirmados podem se perder nessa interrupção e os intervalos são sinalizados.
- Ao terminar o tempo do turno, a captura é interrompida; a próxima vez e o próximo microfone dependem do clique explícito em Passar a vez.
- Sair da área da conversa não encerra o gravador. Recarregar, fechar ou perder o microfone interrompe a captura; reabrir **não** religa o microfone. Os blocos confirmados permanecem acessíveis. Uma sessão sem heartbeat por 60 segundos é tratada como interrompida; também é possível interrompê-la explicitamente pelo painel. Com o turno já em execução e sem captura ativa, **Continuar conversa com áudio e transcrição** recupera a captura por clique, sem reiniciar o timer.
- Ditado e leitura em voz alta do assistente ficam desabilitados durante a captura da conversa, inclusive ao navegar para outra área. O microfone do assistente usa um fluxo diferente e não recebe o áudio da conversa.
- A reprodução finaliza o índice do contêiner localmente, sem reencodar o áudio, para permitir duração e navegação pelo player. A transcrição decodifica o conjunto confirmado com FFmpeg e executa Whisper.cpp/base em CPU, duas threads, sem downloads em tempo de execução.
- Interrupções e intervalos ausentes permanecem visíveis. Os tempos da transcrição são relativos ao áudio recuperado; não comprovam continuidade ou autoria. O transcritor pode errar, especialmente em falas cortadas, silêncio, ruído e sobreposição. Revisem o material.
- Android PWA: usar navegador compatível em HTTPS. O navegador/sistema pode suspender microfone em segundo plano ou com tela bloqueada; o aplicativo sinaliza a interrupção e exige nova ação. Não há promessa de gravação em segundo plano nem APK nativo nesta entrega.

Os limites de espaço continuam descritos em [armazenamento de áudio](armazenamento-audio.md): 256 KiB por bloco, 4 MiB cifrados por captura, 8 MiB por conversa, 16 MiB por conta gravadora e 64 MiB de áudio total. Texto cifrado tem limite adicional de 512 KiB por transcrição, 4 MiB por conta gravadora e 16 MiB total. A fila aceita até 10 trabalhos pendentes/processando e executa uma transcrição por vez. Erros não fazem novas tentativas de inferência sem clique explícito.

## Retenção, exclusão e backups

Áudio expira em sete dias da abertura da captura; texto, em trinta dias da solicitação inicial. Reenvios, correções e novas tentativas não estendem a retenção. A API nega leitura de conteúdo expirado e executa limpeza periódica enquanto estiver ligada. Manter `AUDIO_MAINTENANCE_ENABLED=true` mesmo ao pausar novas capturas.

**Apagar áudio e texto** remove os dois para ambas as contas. **Apagar somente o texto** preserva o áudio até ser apagado ou expirar; um reenvio do pedido não recria o texto apagado. A expiração normal do áudio não apaga antecipadamente o texto, que tem seu próprio prazo. Excluir a conversa também remove as mídias, textos e revisões correspondentes.

Desvincular interrompe a captura e impede uso do áudio/texto em outro vínculo, inclusive com a mesma pessoa. A conta original encontra **Apagar conteúdos de vínculos anteriores** para excluir esses conteúdos sem reabri-los nem revelá-los a um novo participante. A pessoa convidada perde acesso ao desvincular; se quiser apagar antes de sair, deve usar a exclusão enquanto ainda está vinculada.

Os dumps produzidos por `scripts/backup.ps1` **não incluem** gravações, transcrições, revisões ou metadados de captura. Restaurar um desses backups não recupera esses conteúdos. Tarefas, projetos, rotinas, turnos e consentimentos continuam incluídos. A chave também não entra no repositório nem no dump. Cópias manuais completas de banco/volume seguem as regras do operador e podem conter conteúdo anterior; a interface não apaga backups externos.

Áudio e texto são cifrados no banco com chave separada. Isso não é criptografia de ponta a ponta: o servidor pode descriptografar para reprodução/transcrição autorizadas. Temporários de mídia/texto ficam na memória (`/dev/shm`) do container e são removidos ao concluir/falhar. Não substituir ou perder a chave durante a operação; o script de configuração preserva a existente.

## Instalação e ativação

Fonte oficial fixada do Whisper.cpp v1.9.0: commit `86c40c3bd6fc86f1187fb751d111b49e0fc18e84`. Fonte e modelo base têm SHA256 verificados no preparo e no build. O modelo fica na imagem da API; não há serviço, porta ou volume novo em produção.

```powershell
./scripts/preparar-transcricao.ps1
docker compose build api web
```

Publicar código com captura desativada não exige criar chave. A ativação altera a configuração privada e recria somente a API, por isso deve ser aprovada pelo operador conforme as regras do projeto. Depois da aprovação:

```powershell
./scripts/ativar-audio.ps1
```

O script verifica o runtime sem rede, cria/preserva `.env.audio`, restringe o acesso ao arquivo no Windows e habilita captura/manutenção com política de backups `exclude_payloads`. A chave não é exibida. Não recria banco/volume nem modifica túneis ou outros projetos; a API aplica a migração aditiva ao iniciar. Pausar novas capturas preservando a chave e a limpeza:

```powershell
./scripts/ativar-audio.ps1 -PausarCaptura
```

Migração aditiva 8: tabela `accountterms` para versão e data do aceite individual, sem alterar contas ou inferir aceites. Migração anterior 7: `conversationtranscript` e `conversationtranscriptreview`. Não altera os dados anteriores. Restaurar um dump sem dados de áudio recria o contador vazio de quota; não recria conteúdo ausente. Para uma reinstalação, manter arquivos privados de configuração protegidos e seguir o procedimento de backup/restauração.

## Validação sem microfone físico

O QA separado usa banco temporário, rede privada, chave efêmera e apenas o frontend exposto em loopback numa porta verificada. `scripts/testar-conversa-simultanea.mjs` usa o dispositivo falso do Chrome alimentado pelo WAV sintético em português. Verifica termos no cadastro, autorização individual no vínculo, início conjunto por clique, transcrição real visível durante a captura para as duas contas, bloqueio de edição da prévia, finalização automática, retirada e recarga sem reinício. Os testes de backend e as validações anteriores cobrem exclusão, revisão bilateral e isolamento.

`scripts/testar-backup-audio.ps1` restaura o dump QA e prova que áudio/texto não sobreviveram, mas tarefa/consentimentos sim. Os testes de backend simulam exclusão, retirada e mudança de política durante inferência para impedir que um resultado tardio reapareça.

O áudio sintético é uma única voz, com repetição no dispositivo falso e final cortado. Ele valida a integração e os controles, não qualidade de conversa real ou identificação automática de falantes.
