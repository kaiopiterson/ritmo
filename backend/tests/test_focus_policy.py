import pytest
from sqlmodel import Session,select
from app import main,focus_policy
from app.models import FocusLog,Task,Timer,User
from test_app import client,signup,task,propose,confirm


@pytest.fixture
def clock(monkeypatch):
    value=[main.time.time()]
    monkeypatch.setattr(main.time,'time',lambda:value[0])
    return value


def control(client,action):
    timer=client.get('/state').json()['timer']
    return client.post('/timer',json={'action':action,'version':timer['version']})


def test_two_hours_are_four_focus_blocks_with_real_breaks_and_manual_return(client,clock):
    signup(client);item=task(client,minutes=120)
    assert confirm(client,propose(client,item,'start')).status_code==200
    for index in range(4):
        state=client.get('/state').json()
        assert state['timer']['remaining']==1800 and state['timer']['running']
        assert state['tasks'][0]['minutes']==120
        clock[0]+=1800
        state=client.get('/state').json()
        assert state['timer']['phase']=='break' and state['timer']['remaining']==300
        assert len(state['logs'])==index+1 and sum(row['seconds'] for row in state['logs'])==(index+1)*1800
        assert control(client,'next').status_code==409
        clock[0]+=299
        assert client.get('/state').json()['timer']['phase']=='break'
        clock[0]+=1
        state=client.get('/state').json()
        assert state['timer']['phase']=='ready' and not state['timer']['running']
        assert state['tasks'][0]['status']=='pending'  # Dedication is not delivery.
        if index<3:assert control(client,'next').status_code==200
    assert state['tasks'][0]['focus_plan']['remaining_seconds']==0
    assert state['tasks'][0]['focus_plan']['extra_block']
    assert state['tasks'][0]['focus_plan']['reserved_minutes']==140
    assert len(client.get('/state').json()['logs'])==4


def test_partial_last_block_uses_only_planned_remainder(client,clock):
    signup(client);item=task(client,minutes=75)
    with Session(main.engine) as db:
        owner=db.exec(select(User)).one()
        db.add(FocusLog(user_id=owner.id,task_id=item['id'],seconds=3600,cycle_id='previous',ended_at=clock[0]));db.commit()
    assert confirm(client,propose(client,item,'start')).status_code==200
    assert client.get('/state').json()['timer']['remaining']==900


def test_stop_and_reopen_cannot_skip_recovery_or_duplicate_time(client,clock):
    signup(client);item=task(client,minutes=120);other=task(client,'Outra')
    assert confirm(client,propose(client,item,'start')).status_code==200
    clock[0]+=1800
    assert client.get('/state').json()['timer']['phase']=='break'
    assert control(client,'stop').status_code==200
    proposal=propose(client,other,'start')
    response=confirm(client,proposal)
    assert response.status_code==409 and int(response.headers['Retry-After'])==300
    client.post('/auth/logout',json={});client.post('/auth/login',json={'email':'ana@example.com','password':'uma-senha-forte-123'})
    assert confirm(client,proposal).status_code==409
    state=client.get('/state').json();assert state['timer']['phase']=='idle' and len(state['logs'])==1
    clock[0]+=300
    assert confirm(client,proposal).status_code==200
    assert len(client.get('/state').json()['logs'])==1


def test_interrupted_focus_resumes_remaining_part_of_same_planned_block(client,clock):
    signup(client);item=task(client,minutes=120)
    confirm(client,propose(client,item,'start'));clock[0]+=600
    assert control(client,'stop').status_code==200
    clock[0]+=300
    assert confirm(client,propose(client,item,'start')).status_code==200
    state=client.get('/state').json()
    assert state['timer']['remaining']==1200
    assert state['tasks'][0]['focus_plan']['block_number']==1


def test_long_activity_schedule_includes_all_recovery_intervals(client,clock):
    signup(client);when=clock[0]+3600;task(client,minutes=120,scheduled_at=when)
    assert client.post('/tasks',json={'title':'Cedo demais','scheduled_at':when+125*60}).status_code==409
    assert client.post('/tasks',json={'title':'Após recuperação','scheduled_at':when+140*60}).status_code==200
    assert client.post('/tasks',json={'title':'Pausa curta','break_minutes':1}).status_code==422


def test_legacy_short_break_is_not_mutated_but_runtime_uses_minimum(client,clock):
    signup(client);item=task(client,minutes=30)
    with Session(main.engine) as db:
        row=db.get(Task,item['id']);row.break_minutes=1;db.add(row);db.commit()
    assert confirm(client,propose(client,item,'start')).status_code==200
    clock[0]+=1800
    state=client.get('/state').json()
    assert state['tasks'][0]['break_minutes']==1
    assert state['timer']['remaining']==300


def test_ai_context_uses_platform_rules_and_explicit_total_time(client):
    signup(client);task(client,minutes=120)
    context=client.get('/assistant/context').json()
    assert context['focus_policy']['max_block_minutes']==30
    assert context['focus_policy']['min_break_minutes']==5
    assert context['tasks'][0]['focus_plan']['blocks']==[30,30,30,30]


def test_organize_day_preserves_all_remaining_blocks_of_active_activity(client,clock):
    signup(client);active=task(client,minutes=120);other=task(client,'Depois')
    started=clock[0]
    assert confirm(client,propose(client,active,'start')).status_code==200
    clock[0]+=600
    proposal=client.post('/plan',json={}).json()
    assert len(proposal['changes'])==1
    assert proposal['changes'][0]['task_id']==other['id']
    assert proposal['changes'][0]['values']['scheduled_at']==started+140*60


def test_organize_day_waits_for_recovery_even_after_stopping_timer(client,clock):
    signup(client);active=task(client)
    assert confirm(client,propose(client,active,'start')).status_code==200
    clock[0]+=600;assert control(client,'stop').status_code==200
    proposal=client.post('/plan',json={}).json()
    assert proposal['changes'][0]['values']['scheduled_at']>=clock[0]+300
