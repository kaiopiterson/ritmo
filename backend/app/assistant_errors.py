"""Only predefined, safe explanations leave this module; never exception text."""
from cryptography.fernet import InvalidToken
from openai import APIConnectionError, APITimeoutError, APIStatusError


class ConnectionNotConfigured(Exception):
    pass


class CredentialUnavailable(Exception):
    pass


class InvalidAssistantResponse(Exception):
    pass


def explain(error, provider='openai'):
    if provider == 'groq':
        if isinstance(error, ConnectionNotConfigured):
            return 503, 'platform_not_configured', 'A IA compartilhada do Ritmo aguarda a chave Groq do administrador. Você não precisa de conta nem chave pessoal; suas tarefas continuam disponíveis.'
        if isinstance(error, APITimeoutError):
            return 504, 'groq_timeout', 'A IA do Ritmo demorou para responder. Tente novamente; suas tarefas foram preservadas.'
        if isinstance(error, APIConnectionError):
            return 503, 'groq_unreachable', 'Não foi possível alcançar a Groq. Tente novamente mais tarde; suas tarefas foram preservadas.'
        if isinstance(error, APIStatusError):
            if error.status_code == 429:
                return 429, 'groq_rate_limit', 'A cota compartilhada da Groq foi atingida. Aguarde e tente novamente; suas tarefas foram preservadas.'
            if error.status_code in (401, 403):
                return 503, 'groq_configuration', 'O acesso central à Groq precisa ser revisado pelo administrador. Você não precisa cadastrar uma chave pessoal.'
            if error.status_code in (400, 404, 413, 422):
                return 503, 'groq_model_configuration', 'A Groq recusou o modelo ou o tamanho do contexto. Tente uma mensagem menor; se persistir, o administrador precisa revisar a configuração.'
        if isinstance(error, InvalidAssistantResponse):
            return 502, 'groq_invalid_response', 'A IA respondeu sem uma sugestão válida. Reformule a mensagem; nenhuma tarefa foi alterada.'
        return 503, 'groq_unavailable', 'A IA do Ritmo está temporariamente indisponível. Tente novamente mais tarde; suas tarefas foram preservadas.'
    if isinstance(error, ConnectionNotConfigured):
        return 409, 'connection_not_configured', 'Ainda falta configurar o acesso à API. Seu contexto já está pronto: abra Minha IA para usar seu ChatGPT ou cadastrar uma chave de API válida.'
    if isinstance(error, (InvalidToken, CredentialUnavailable)):
        return 503, 'credential_unavailable', 'Não foi possível abrir a chave salva. Abra Minha IA para salvar sua chave novamente. Se persistir, a proteção de credenciais do servidor precisa ser revisada.'
    if isinstance(error, APITimeoutError):
        return 504, 'openai_timeout', 'A OpenAI demorou para responder. Tente novamente em instantes; suas tarefas foram preservadas.'
    if isinstance(error, APIConnectionError):
        return 503, 'openai_unreachable', 'Não foi possível alcançar a OpenAI. A conexão externa do servidor precisa ser verificada; seu contexto e suas tarefas foram preservados.'
    if isinstance(error, APIStatusError):
        status = error.status_code
        body = error.body if isinstance(error.body, dict) else {}
        detail = body.get('error', body)
        detail = detail if isinstance(detail, dict) else {}
        code = getattr(error, 'code', None) or detail.get('code')
        category = getattr(error, 'type', None) or detail.get('type')
        if status == 401:
            return 424, 'openai_key_rejected', 'A OpenAI recusou a chave de API salva. Em Minha IA, confira ou substitua a chave. A senha do ChatGPT não funciona nesse campo.'
        if status == 403:
            return 424, 'openai_access_denied', 'A OpenAI negou acesso a esta chamada. Confira as permissões da chave e do projeto na sua conta de API.'
        if status == 404:
            return 424, 'openai_model_unavailable', 'O modelo selecionado não está disponível para esta chave. Em Minha IA, use o modelo sugerido ou escolha um modelo ao qual sua conta de API tenha acesso.'
        if status == 429:
            if code in ('credit_balance_exhausted', 'billing_hard_limit_reached'):
                return 424, 'openai_credits_exhausted', 'A OpenAI informou que os créditos da API acabaram. Confira o saldo da conta de API vinculada. O contexto já está pronto e suas tarefas foram preservadas.'
            if code in ('organization_spend_limit_exceeded', 'project_spend_limit_exceeded'):
                return 424, 'openai_spend_limit', 'O limite de gasto da conta ou do projeto na API foi atingido. Confira os limites na sua conta OpenAI; suas tarefas foram preservadas.'
            if code in ('insufficient_quota', 'quota_exceeded', 'organization_usage_limit_exceeded') or category == 'insufficient_quota':
                return 424, 'openai_quota_unavailable', 'A OpenAI recusou a chamada por cota ou saldo da API. Confira os créditos e limites da conta de API vinculada; seu contexto já está preparado.'
            return 429, 'openai_rate_limit', 'A OpenAI pediu para reduzir o ritmo das chamadas. Aguarde um pouco e tente novamente; suas tarefas foram preservadas.'
        if status in (400, 422):
            return 424, 'openai_model_configuration', 'A OpenAI não aceitou a configuração deste modelo. Em Minha IA, confira o modelo salvo e teste um modelo compatível com o assistente.'
        if status >= 500:
            return 503, 'openai_temporarily_unavailable', 'A OpenAI está temporariamente indisponível. Tente novamente mais tarde; suas tarefas foram preservadas.'
    if isinstance(error, InvalidAssistantResponse):
        return 502, 'openai_invalid_response', 'A OpenAI respondeu sem uma sugestão válida para o Ritmo. Tente reformular a mensagem; nenhuma tarefa foi alterada.'
    return 503, 'assistant_unavailable', 'Não foi possível preparar a resposta. Abra Minha IA e use Testar acesso API para verificar a configuração. Seu contexto e suas tarefas foram preservados.'
