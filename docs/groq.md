# IA compartilhada do Ritmo — Groq

O assistente agora também prepara [atividades e rotinas para confirmação](registro-pela-ia.md), sem gravação automática na agenda.

A plataforma utiliza uma única chave Groq do administrador. Nenhum usuário precisa conectar ChatGPT, OpenAI ou cadastrar chave pessoal. O modelo padrão é `openai/gpt-oss-20b`: pesos abertos hospedados pela Groq, sem chamadas para a API OpenAI. As antigas conexões OpenAI ficam inativas enquanto `AI_PROVIDER=groq`; não há fallback pago. A IA lê, responde e prepara propostas de novas atividades/rotinas em Meu dia, Projetos e Rotinas; somente a confirmação do cartão registra os itens. Não altera compromissos existentes nem inicia timer. Ideias, Categorias e Progresso são consultivos, com contexto próprio. [Menus, privacidade e sugestões por área](contextos-e-comunicacao.md).

## Colocar a chave

1. Crie uma conta **Free** em https://console.groq.com e gere uma chave em https://console.groq.com/keys. Não habilite cobrança se quiser permanecer no gratuito.
2. Abra `E:\gestao-de-tempo\assistente-rotinas\.env.groq` e preencha a linha `GROQ_API_KEY=`. O arquivo já foi criado, fica fora do Git e só é carregado pela API. Não cole a chave em conversas nem no frontend.
3. Execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "E:\gestao-de-tempo\assistente-rotinas\scripts\ativar-groq.ps1"
```

O script valida somente o formato, seleciona `AI_PROVIDER=groq` no `.env` geral e recria apenas a API do Ritmo. Não altera túneis, banco ou outros projetos. Não imprime a chave. A primeira mensagem autorizada no chat valida o acesso real.

Em uma instalação nova: execute `scripts/setup.ps1`, copie `.env.groq.example` para `.env.groq`, preencha a chave e construa os serviços pelo fluxo do README. O arquivo opcional é lido pelo `env_file` do Compose; **apenas reiniciar o container não recarrega variáveis**. Recrie a API pelo comando acima.

## Limites e dados

O gratuito tem limites por organização compartilhados entre todas as pessoas, incluindo tokens. Não garante escala ilimitada nem disponibilidade para qualquer volume. Confira os valores reais em https://console.groq.com/dashboard/limits e https://console.groq.com/docs/rate-limits. Padrões adicionais do Ritmo, configuráveis no `.env`: `AI_GLOBAL_RPM=20`, `AI_GLOBAL_RPD=800`, `AI_USER_RPM=5`, `AI_USER_RPD=50`. Janelas fixas em UTC. Esses limites de requisições não substituem a cota de tokens da Groq: ela pode ser atingida antes e gera aviso para aguardar.

Contadores atômicos ficam na tabela `assistantbudget`, sobrevivem a reinícios e incluem chamadas que falharam. O limite por usuário usa o ID da conta, sem depender do IP compartilhado pelo proxy. Testes explícitos de conexão também consomem os limites. Não há repetição automática nem seleção de provedor pago ao esgotar a cota.

Cada chamada exige `use_ai=true`, autorizado pelo checkbox no chat. Contexto/histórico são consultados somente pela conta autenticada. Enviamos até 30 tarefas, 20 rotinas/categorias e 6 mensagens recentes (até 1.200 caracteres por mensagem histórica), objetivo, preferências, timer e resumo de produtividade. Notas privadas, e-mail, senhas e credenciais ficam fora. Toda mudança de agenda continua sendo uma proposta que precisa de confirmação.

Política de dados: https://console.groq.com/docs/your-data — não retenção de inferência por padrão, com exceções de confiabilidade e investigação de abuso; revise Data Controls na conta administrativa. Não há promessa de retenção zero incondicional.

Preserve `.env.groq` em backup **privado**, fora do repositório. O dump PostgreSQL não contém essa chave central. A recuperação do Ritmo usa o mesmo Compose e relê o arquivo se ele existir; não precisa alterar o script global do CortexLab.
