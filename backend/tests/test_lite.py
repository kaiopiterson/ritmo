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
