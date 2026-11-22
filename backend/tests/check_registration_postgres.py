"""Temporary restored PostgreSQL only; no provider call or real account writes."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from fastapi.testclient import TestClient
from app import main,ai

os.environ['AI_PROVIDER']='local'
os.environ['ALLOW_REGISTRATION']='true'
os.environ['APP_ORIGIN']='http://localhost:3210'
os.environ['COOKIE_SECURE']='false'
headers={'X-Ritmo-Client':'web','Origin':'http://localhost:3210'}
a=TestClient(main.app,headers=headers);b=TestClient(main.app,headers=headers)
response=a.post('/auth/register',json={'email':str(uuid4())+'@example.invalid','password':str(uuid4()),'name':'QA registration lock','accept_terms_version':1})
assert response.status_code==200,response.text
b.cookies.update(a.cookies)
ai.LocalProvider.respond=lambda *args:ai.AssistantReply(reply='Proposta sintética.',registration={
    'routine_name':'QA rotina única','routine_id':None,'activities':[{'title':'QA um'},{'title':'QA dois'}]})
proposal=a.post('/assistant',json={'message':'QA proposta'}).json()['registration']
barrier=Barrier(2)
def confirm(client):
    barrier.wait(timeout=10)
    return client.post('/assistant/registrations/'+proposal['id']+'/confirm',json=proposal['draft']).status_code
with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(confirm,[a,b]))
assert sorted(results)==[200,409],results
state=a.get('/state').json()
assert len(state['tasks'])==2 and len(state['routines'])==1 and not state['timer']['running']
print('PostgreSQL concurrent registration confirmations passed: one commit, no duplicate routine/tasks, no timer start.')
a.close();b.close()
