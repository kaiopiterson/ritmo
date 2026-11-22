# Wispr Flow e a transcrição do Ritmo

Consulta em 19/11/2026, motivada pela pergunta do usuário. Decisão proposta: manter Groq para leitura/resposta e Whisper.cpp como primeiro candidato local à transcrição. A transcrição de conversas de usuários ainda não está ativada.

O Wispr Flow tem [API oficial](https://api-docs.wisprflow.ai/introduction), com REST/WebSocket. A [introdução ao acesso](https://api-docs.wisprflow.ai/quickstart) informa que a organização precisa ser aprovada pela equipe Flow antes de entrar no painel. Não confundir isso com a assinatura pessoal ou o plano gratuito do aplicativo. O [plano Free](https://docs.wisprflow.ai/articles/9559327591-flow-plans-and-what-s-included) tem limites de ditado; não foi confirmado um plano de API gratuito para atender todos os usuários do Ritmo.

A API é apresentada como ditado com edição contextual, remoção de hesitações e reformulação. Isso pode ajudar a inserir ideias, tarefas ou mensagens. Para o módulo de conversa, a fala original deve permanecer separada de qualquer reformulação; seria necessário verificar opções de retorno, fidelidade, timestamps, falantes e comportamento com áudio contínuo. Não foi feito teste comparativo de qualidade com Wispr Flow e não se afirma que Whisper.cpp seja mais preciso.

A [página de privacidade do Flow](https://wisprflow.ai/privacy) informa processamento de ditado na nuvem, com controles de armazenamento e treinamento. Uma adoção exigiria rever política/consentimentos e condições da API, pois a preparação atual do Ritmo prevê processamento local. Não foram enviados dados, criadas contas, pedidas chaves ou ativadas integrações nessa avaliação.

Conclusão de produto: considerar Wispr Flow como ferramenta pessoal opcional de ditado; não trocar a base do Ritmo neste momento. Reavaliar como fornecedor opcional se houver acesso aprovado, custo de API conhecido e teste com áudio sintético/consentido que justifique a mudança.
