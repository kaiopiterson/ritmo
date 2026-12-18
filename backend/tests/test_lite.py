import json
import httpx
from app import ai
from test_app import client, signup


def test_lite_consent_draft_and_outage(client, monkeypatch):
    signup(client)
    monkeypatch.setenv('AI_PROVIDER', 'lite')
    state = client.get('/state').json()
    assert state['ai_provider'] == 'lite'
    assert state['assistant_settings']['connection']['model'] == ai.LITE_MODEL
    body = {'message': 'Crie uma atividade para ler'}
    assert client.post('/assistant', json=body).status_code == 400
    body['use_ai'] = True
    calls = []

    def post(self, url, **kwargs):
        calls.append(url)
        assert kwargs['json']['model'] == ai.LITE_MODEL
        content = json.dumps({'reply': 'Proposta', 'registration': {'activities': [{'title': 'Ler'}]}})
        return httpx.Response(200, request=httpx.Request('POST', url), json={'message': {'content': content}})

    monkeypatch.setattr(httpx.Client, 'post', post)
    result = client.post('/assistant', json=body).json()
    assert result['registration']['draft']['activities'][0]['title'] == 'Ler'
    assert result['reply'].count('Confirmar registro') == 1 and len(result['reply']) < 100
    assert client.get('/state').json()['tasks'] == state['tasks']
    assert calls == ['http://host.docker.internal:11434/api/chat']
    advice = client.post('/assistant', json={**body, 'message': 'Sugira um passo sem alterar minha agenda.'}).json()
    assert advice['registration'] is None
    assert client.get('/state').json()['assistant_registration']['id'] == result['registration']['id']
    result = client.post('/assistant', json={**body, 'surface': 'ideas'}).json()
    assert result['registration'] is None

    def unavailable(self, url, **kwargs):
        raise httpx.ConnectError('private error')

    monkeypatch.setattr(httpx.Client, 'post', unavailable)
    result = client.post('/assistant', json=body)
    assert result.status_code == 503 and 'private error' not in result.text
    assert client.get('/state').json()['tasks'] == state['tasks']


def test_lite_agenda_answers_do_not_guess_or_create(client, monkeypatch):
    from test_app import task
    signup(client)
    monkeypatch.setenv('AI_PROVIDER', 'lite')
    task(client, title='Confirmar prazo', minutes=15)
    for index in range(12):
        task(client, title=f'Outro item {index}', minutes=45)
    before = client.get('/state').json()
    def ask(message):
        result = client.post('/assistant', json={'message': message, 'use_ai': True})
        assert result.status_code == 200
        assert result.json()['registration'] is None
        return result.json()['reply']
    assert '13 atividades pendentes' in ask('Quantas atividades pendentes tenho?')
    assert 'Nenhum bloco' in ask('Tenho 19 minutos livres')
    reply = ask('Tenho 20 minutos disponíveis. Qual atividade cabe com a pausa?')
    assert 'Confirmar prazo' in reply and '15 min de foco + 5 min de pausa' in reply
    after = client.get('/state').json()
    assert after['tasks'] == before['tasks'] and after['timer']['phase'] == 'idle'


def test_lite_respects_preparation_progress_and_scope():
    from app.lite_queries import answer_agenda
    from app.focus_policy import plan
    ctx = dict(ui={'surface': 'overview'}, now='2026-12-18T09:00:00-03:00',
               timer={'phase': 'idle'}, focus_policy={'recovery_until': 0}, pending_count=2,
               tasks=[dict(title='Em andamento', status='pending', priority=2, scheduled_at=None, focus_plan=plan(45,5,15*60)),
                      dict(title='Reunião', status='pending', priority=1, fixed_time=True, prep_minutes=10, scheduled_at='2026-12-18T09:29:00-03:00')])
    question = 'Tenho 20 minutos disponíveis. Qual atividade cabe com a pausa?'
    assert 'Nenhum bloco' in answer_agenda(question, ctx)
    ctx['tasks'][1]['prep_minutes'] = 9
    assert 'Em andamento' in answer_agenda(question, ctx)
    ctx['timer']['phase'] = 'break'
    assert 'pausa em andamento' in answer_agenda(question, ctx)
    assert answer_agenda('Crie uma tarefa em 20 minutos', ctx) is None
    ctx['ui']['surface'] = 'ideas'
    assert answer_agenda(question, ctx) is None


def test_registration_requires_positive_request():
    from app.lite_queries import wants_registration
    for question in ['Como começar sem alterar minha agenda?', 'Veja minha agenda', 'Não crie uma tarefa',
                     'Me ajude a criar um plano sem registrar nada', 'Como agendar uma atividade?',
                     'O que cabe na agenda?', 'Não quero uma proposta, só uma dica', 'Agenda de hoje']:
        assert not wants_registration(question), question
    for command in ['Crie uma atividade para ler', 'Agende um retorno', 'Agenda uma reunião',
                    'Quero registrar a leitura', 'Pode adicionar uma tarefa?', 'Prepare uma rotina curta']:
        assert wants_registration(command), command


def test_short_replies_preserve_titles_questions_and_times():
    from app.lite_reply import concise
    assert concise('Claro! Primeiro, abra o documento. Depois, envie a proposta.') == 'Abra o documento.'
    assert concise('1. Abra o documento.\n2. Escreva o título.') == 'Abra o documento.'
    assert concise('Pegue o caderno e anote o prazo.') == 'Pegue o caderno.'
    assert concise('Confira com a Dra. Rita às 10:30. Depois, anote.') == 'Confira com a Dra. Rita às 10:30.'
    assert concise('Abra “Projeto. Etapa 2”. Depois, leia.') == 'Abra “Projeto. Etapa 2”.'
    assert concise('Qual é o prazo? Quem vai participar?') == 'Qual é o prazo?'
    assert concise('Abrir o aplicativo e selecionar a aba da agenda.') == 'Abrir o aplicativo.'
    assert concise('Fechar os olhos e relaxar por 30 segundos.') == 'Fechar os olhos.'
    assert concise('Você pode anotar o prazo e conferir o custo.') == 'Você pode anotar o prazo.'
    assert concise('Separe papel e caneta.') == 'Separe papel e caneta.'
    assert concise('palavra ' * 60).endswith('?')


def test_lite_switches_to_named_activity_without_previous_topic(monkeypatch):
    calls = []
    def post(self, url, **kwargs):
        calls.append(kwargs['json']['messages'])
        content = json.dumps({'reply': 'Abra o caderno. Depois escreva uma frase.'})
        return httpx.Response(200, request=httpx.Request('POST', url), json={'message': {'content': content}})
    monkeypatch.setattr(httpx.Client, 'post', post)
    context = {'ui': {'surface': 'overview'}, 'tasks': [
        {'title': 'Separar recibos', 'status': 'pending'},
        {'title': 'Estudar história', 'status': 'pending'}]}
    history = [{'role': 'assistant', 'content': 'Separar recibos'}]
    provider = ai.LiteProvider()
    answer = provider.respond('Como começar a estudar história?', context, history)
    assert answer.reply == 'Abra o caderno.' and answer.registration is None
    assert 'Estudar história' in str(calls[0]) and 'Separar recibos' not in str(calls[0])
    provider.respond('E agora?', context, history)
    assert history[0] in calls[1]
    assert len(context['tasks']) == 2


def test_lite_ambiguous_and_scoped_requests_keep_context():
    from app.lite_reply import named_activity
    context = {'ui': {'surface': 'overview'}, 'tasks': [
        {'title': 'Revisar projeto azul', 'status': 'pending'},
        {'title': 'Revisar projeto verde', 'status': 'pending'}]}
    assert named_activity('Revisar projeto', context) is None
    context['ui']['surface'] = 'ideas'
    assert named_activity('Revisar projeto azul', context) is None


def test_lite_clarifies_a_broad_task_without_guessing():
    context = {'ui': {'surface': 'overview'}, 'tasks': [{'title': 'Arrumar o quarto', 'status': 'pending'}]}
    answer = ai.LiteProvider().respond('Como começar a arrumar o quarto?', context, [])
    assert answer.reply == 'Em “Arrumar o quarto”, o que precisa de atenção primeiro?'
    assert answer.registration is None


def test_first_step_for_deadline_does_not_assume_a_recipient():
    context = {'ui': {'surface': 'overview'}, 'tasks': [{'title': 'Confirmar prazo do orçamento', 'status': 'pending'}]}
    answer = ai.LiteProvider().respond('Como começar a confirmar o prazo do orçamento?', context, [])
    assert 'Qual é a data limite' in answer.reply and answer.registration is None
