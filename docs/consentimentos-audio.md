# Consentimentos de áudio — preparação

> Registro da etapa anterior. A implementação atual, política versão 2 e operação estão descritas em [gravação e transcrição local](gravacao-transcricao-local.md).

Em **Conversa a dois → abrir uma conversa → Privacidade de áudio**, cada pessoa pode registrar suas escolhas usando a própria conta. Esta entrega prepara os consentimentos; não oferece gravação, upload, reprodução, transcrição, resumo ou exportação de áudio. A interface identifica a seção como **Em preparação**.

## Como funciona

Primeiro vinculem as duas contas pelo convite e confiram quem participa. O aceite desse convite cobre nomes, assunto e turnos; não vale como consentimento de áudio.

Em **Revisar minhas escolhas de áudio**, a pessoa lê a política de preparação e escolhe gravação e, opcionalmente, transcrição local. Nada começa marcado no primeiro acesso. A transcrição depende da escolha de gravação. A confirmação de leitura é sempre desmarcada ao abrir a janela. O botão salva somente a escolha da conta atual; não permite aceitar pela outra pessoa. A seção mostra as duas escolhas separadamente.

**Retirar meus consentimentos** é imediato, sem confirmação extra. Não muda a escolha da outra pessoa nem encerra o turno: consentimento e contagem são estados diferentes. Não apaga registros de turnos. Antes de existir captura, ainda será necessário implementar a interrupção correspondente da gravação/filas, testando também perda de rede e múltiplos dispositivos.

Desvincular contas invalida as duas escolhas. Um novo vínculo, inclusive com a mesma pessoa, não recupera aceites antigos. Formulários usam a versão do vínculo, da política e da própria escolha para impedir sobrescrever alterações feitas em outro aparelho. Mudanças de turno não bloqueiam a retirada.

Há histórico das escolhas dentro do vínculo e da versão de política atuais. Aceites de pessoas anteriormente vinculadas não aparecem para um novo participante. As escolhas não são enviadas ao assistente de organização ou ao transcritor. Excluir uma preparação ou conversa encerrada remove também os registros de consentimento e seu histórico do banco ativo; backups privados anteriores seguem a retenção operacional.

## Limites da política de preparação

A versão 1 registra o escopo pretendido: processamento local, áudio por até 7 dias e texto por até 30 dias no banco ativo, acesso limitado às duas contas e possibilidade de solicitar exclusão. Esses limites são propostas para a futura implementação; ainda não há arquivos de áudio nem rotina de retenção ativada.

Resumo por IA, exportação e compartilhamento externo não estão incluídos. A expiração dos backups precisa estar definida antes de habilitar áudio. A ativação exigirá revisão da política e uma nova versão, com aceites novos dos dois. Alterar fornecedor, retenção ou finalidade também exige nova versão.

O servidor retorna `capture_available=false` e `audio_authorized=false` mesmo quando ambos registram suas escolhas. Não existe variável de ambiente que habilite esse recurso nesta entrega, nem rota para iniciar captura. O timer, lembretes, início da conversa e registro de consentimentos não solicitam microfone.

## Dados e implantação

Migração aditiva 5 cria `conversationaudioconsent` (escolha por conversa/conta) e `conversationaudioevent` (histórico). Não altera colunas ou registros anteriores. Retirada e invalidação conservam uma versão crescente da escolha, evitando que um formulário antigo volte a autorizar algo. Eventos anteriores ficam fora da visualização de um novo vínculo.

Antes de publicar, fazer backup, restaurar e migrar uma cópia, verificar preservação dos dados e testar concorrência no PostgreSQL. Publicar apenas API/web do Ritmo; não é necessário iniciar VoiceStudio, mudar túnel, criar volume ou abrir porta. O aplicativo permanece PWA; não há APK nesta etapa.

A próxima implementação continua descrita em [captura consentida e critérios de aceite](proxima-entrega-audio.md): armazenamento privado, blocos idempotentes, lacunas, expiração, exclusão e recuperação antes de conectar o transcritor local.
