# Próxima entrega: captura consentida, antes de resumo por IA

> Registro da etapa anterior. A implementação atual, política versão 2 e operação estão descritas em [gravação e transcrição local](gravacao-transcricao-local.md).

O Ritmo continua voltado à organização pessoal. Áudio pertence somente ao módulo de conversa; foco, tarefas e notificações não podem abrir o microfone.

## Sequência proposta

1. **Escolher o transcritor por evidência.** A comparação sintética foi concluída: Whisper.cpp/base levou 4,421 s para 26,73 s de áudio; VoiceStudio/large-v3 levou 40,219 e 47,603 s. Começar pela configuração leve e manter VoiceStudio opcional, sem extrapolar qualidade para conversas reais. Manter a IA de leitura/resposta separada. Nenhum fornecedor recebeu conversa pessoal nessa avaliação. Detalhes em [avaliação VoiceStudio](avaliacao-voicestudio.md).
2. **Consentimento próprio para áudio.** A preparação individual foi entregue em [Privacidade de áudio](consentimentos-audio.md), com captura sempre desativada. A ativação exige revisão da política, definição da expiração de backups e aceites novos das duas contas. Consentimento de acesso não vale para isso. Alterar participantes, política ou escopo exige novos aceites. A futura captura/filas deverão validar essas escolhas em cada operação; retirada precisará impedir novas capturas/uploads e interromper a gravação, sem depender da versão de turno.
3. **Captura no aparelho escolhido, em primeiro plano.** Um gravador por sessão, escolhido explicitamente. Um botão próprio inicia captura após os dois aceites; preparar conversa ou iniciar turno não liga o microfone. Mostrar estado e duração da gravação separados do turno. Permitir pausar/retomar/encerrar, sinalizar perdas de dispositivo, permissão, fechamento e rede. Não prometer gravação contínua com Android/navegador bloqueado.
4. **Persistência por blocos.** A [base interna](armazenamento-audio.md) está implementada e testada com dados sintéticos: identificador por captura/sequência, cifragem, deduplicação, cotas, um gravador e registro de interrupções. Ainda sem transporte HTTP de áudio ou microfone. Antes de ativar, concluir gestão de chave, agendamento da expiração e política de backups. Recuperação só dos blocos confirmados: horários do timer não reconstroem áudio ausente. Testar contêineres reais de MediaRecorder e montagem/decodificação antes de transcrever.
5. **Transcrição revisável.** Associar cada trecho à sessão, captura e posição de áudio. Usar falante desconhecido até revisão, com sugestão de turno rotulada como sugestão, nunca autoria presumida. Edição de texto e participante com revisão de versão. Diarização automática vem depois de testes com duas vozes, sobreposição e ruído, e continua corrigível.
6. **Guardar, apagar e exportar.** Definir retenção curta e limites, exclusão de áudio/transcrição/resultados derivados, tratamento de backups e exportação. Aprovar acesso e revisão dos dois antes de disponibilizar exportação externa. Não tratar desvincular como apagar nem permitir que um vínculo novo herde áudio antigo sem consentimento.
7. **Resumo somente depois.** Envio à IA exige escolha própria dos dois, com fornecedor explicitado. Texto dito/citações rastreáveis separados de sugestões. Acordos apenas explícitos, sem diagnósticos, atribuição de intenções ou julgamento. Aprovação de ambos ligada à versão revisada do material antes de compartilhar.

## Critérios de aceite da primeira entrega com áudio

- Nenhuma captura antes de ambos aceitarem e de um clique específico para gravar.
- Recusa/retirada de qualquer um bloqueia o microfone e novos uploads; o servidor também valida consentimento, vínculo e versão.
- Indicador de microfone corresponde ao estado real da captura, separado do timer; interrupções viram lacunas visíveis, não segundos fictícios de áudio.
- Fechar/reabrir mantém timer e blocos confirmados, sinaliza captura interrompida e exige clique para nova gravação.
- Teste de reenvio não duplica blocos, transcrição ou cobrança; falha de rede não perde silenciosamente blocos já confirmados.
- Conta não participante não pode ler áudio, transcrição ou inferir existência por erros detalhados.
- Exclusão remove arquivos e registros ativos correspondentes; a interface explica retenção de backups.
- Foco comum continua sem microfone. Sem resumo automático, diarização prometida ou publicação de conteúdo.

Antes de implementar esse escopo, escolher duração/limite por conversa, retenção padrão, quem pode pedir exclusão e se exportação será permitida apenas após revisão dos dois. Proposta inicial para revisão: gravação no aparelho de um dos participantes, processamento local, áudio removível separadamente e sem exportação pública automática.

## Infraestrutura ainda não ativada

O adaptador de avaliação roda no Windows e só aceita loopback. Dentro do container, `127.0.0.1` aponta para o próprio container, não para VoiceStudio no host. Não trocar para `host.docker.internal` nem abrir o serviço silenciosamente. Uma integração de produção precisará de autenticação, caminho de rede limitado, armazenamento persistente privado, cotas, fila de processamento e revisão de recursos; essas mudanças precisam de aprovação específica e backup antes da implantação.

A futura aplicação Android pode precisar de serviço em primeiro plano para capturar fora da tela, com indicador e permissões próprios. Isso é uma entrega nativa separada; o PWA não oferece essa garantia.
