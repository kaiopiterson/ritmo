import os
from typing import Protocol
from pydantic import BaseModel, Field
from openai import OpenAI
from .assistant_context import APP_INSTRUCTIONS
from .assistant_errors import ConnectionNotConfigured, InvalidAssistantResponse
from .assistant_registration import RegistrationDraft

GROQ_MODEL = 'openai/gpt-oss-20b'


class AssistantReply(BaseModel):
    reply: str = Field(min_length=1, max_length=3000)
    registration: RegistrationDraft | None = None


class AssistantProvider(Protocol):
    def respond(self, message: str, context: dict, history: list[dict]) -> AssistantReply: ...


class LocalProvider:
    def respond(self, message, context, history):
        return AssistantReply(reply='A IA externa está desativada nesta conta. Quando estiver disponível, poderei preparar atividades e rotinas para sua confirmação. Para iniciar, concluir ou adiar uma atividade, use os botões do Ritmo. Nenhuma atividade foi alterada por esta conversa.')


class OpenAIProvider:
    def __init__(self, api_key=None, model=None):
        self.api_key = api_key or os.environ.get('OPENAI_API_KEY')
        self.model = model or os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')

    def respond(self, message, context, history):
        import json
        client = OpenAI(api_key=self.api_key, timeout=25, max_retries=0)
        result = client.responses.parse(
            model=self.model,
            store=False,
            max_output_tokens=3200,
            instructions=APP_INSTRUCTIONS,
            input=[{'role': 'user', 'content': 'CONTEXTO ATUAL DO RITMO (dados fornecidos pelo aplicativo):\n' + json.dumps(context, ensure_ascii=False)}] + history + [{'role': 'user', 'content': message}],
            text_format=AssistantReply,
        )
        if not result.output_parsed:
            raise InvalidAssistantResponse()
        return result.output_parsed


class GroqProvider:
    """Groq endpoint only: the compatibility SDK never calls OpenAI here."""
    def __init__(self):
        self.api_key = os.getenv('GROQ_API_KEY')
        self.model = os.getenv('GROQ_MODEL', GROQ_MODEL)

    def respond(self, message, context, history):
        import json
        from pydantic import ValidationError
        if not self.api_key:
            raise ConnectionNotConfigured()
        # Bound shared-tier input. All data still comes from the current account.
        context = dict(context)
        for name, limit in [('tasks', 30), ('routines', 20), ('categories', 20)]:
            context[name] = context.get(name, [])[:limit]
        context['context_limits'] = 'Até 30 tarefas, 20 rotinas/categorias e 6 mensagens recentes; pergunte se faltar algo.'
        schema = AssistantReply.model_json_schema()
        def strict_schema(node):
            if isinstance(node,dict):
                node.pop('default',None)
                if node.get('type')=='object':
                    node['additionalProperties']=False
                    node['required']=list(node.get('properties',{}))
                for value in node.values():strict_schema(value)
            elif isinstance(node,list):
                for value in node:strict_schema(value)
        strict_schema(schema)
        client = OpenAI(api_key=self.api_key, base_url='https://api.groq.com/openai/v1', timeout=25, max_retries=0)
        result = client.chat.completions.create(
            model=self.model, temperature=0.3, max_completion_tokens=3200,
            messages=[{'role': 'system', 'content': APP_INSTRUCTIONS},
                      {'role': 'user', 'content': 'CONTEXTO ATUAL DO RITMO (dados):\n' + json.dumps(context, ensure_ascii=False)}]
                     + [{'role': h['role'], 'content': h['content'][:1200]} for h in history[-6:]]
                     + [{'role': 'user', 'content': message}],
            response_format={'type': 'json_schema', 'json_schema': {'name': 'ritmo_reply', 'strict': True, 'schema': schema}},
        )
        try:
            if not result.choices or result.choices[0].finish_reason != 'stop':
                raise InvalidAssistantResponse()
            return AssistantReply.model_validate_json(result.choices[0].message.content or '')
        except (ValidationError, ValueError):
            raise InvalidAssistantResponse() from None


def provider() -> AssistantProvider:
    selected = os.getenv('AI_PROVIDER', 'local')
    if selected == 'groq':
        return GroqProvider()
    if selected == 'openai':
        if not os.getenv('OPENAI_API_KEY'):
            raise ConnectionNotConfigured()
        return OpenAIProvider()
    if selected != 'local':
        raise ValueError('Provedor não implementado. Use local, groq ou openai.')
    return LocalProvider()


