"""Product purposes and bounded AI scopes, shared with the interface."""
from typing import Literal
from fastapi import HTTPException

Surface=Literal['overview','ideas','projects','routines','categories','history','conversations']
PROFILES={
 'overview':dict(label='Meu dia',heading='Seu dia, com intenção.',description='Escolha um próximo passo possível. Foco e descanso fazem parte do caminho.',title='IA para o seu dia',purpose='Escolher uma próxima ação possível, considerando agenda, foco e descanso.',placeholder='Qual próximo passo cabe no meu dia?',primary='Sugerir próximo passo',primary_prompt='Sugira uma única próxima ação possível para hoje, respeitando minha pausa e meu tempo. Não altere a agenda.',secondary='Preparar uma atividade',secondary_prompt='Ajude-me a definir uma atividade concreta e preparar seu registro para revisão. Faça uma pergunta curta se faltar informação.',can_register=True),
 'ideas':dict(label='Minhas ideias',heading='Espaço para possibilidades.',description='Guarde e explore possibilidades, sem obrigação de transformá-las em compromisso.',title='IA para explorar ideias',purpose='Explorar possibilidades sem impor prazo, tarefa, agenda ou compromisso.',placeholder='Vamos explorar uma possibilidade?',primary='Explorar uma possibilidade',primary_prompt='Ajude-me a explorar uma possibilidade sem criar tarefas ou prazos. Faça uma pergunta curta para começar.',secondary='Clarear uma ideia',secondary_prompt='Ajude-me a esclarecer uma ideia, suas possibilidades e o que quero entender melhor. Não transforme isso em compromisso.',can_register=False),
 'projects':dict(label='Meus projetos',heading='Um próximo passo possível.',description='Defina o resultado, acompanhe entregas e encontre por onde retomar.',title='IA para avançar no projeto',purpose='Apoiar um projeto assumido, resultado, marcos e próxima ação verificável. Dedicação não é percentual de entrega.',placeholder='Como posso avançar neste projeto?',primary='Encontrar próxima ação',primary_prompt='Sugira uma próxima ação pequena para o projeto em contexto. Diferencie prazo, dedicação e entregas. Se nenhum projeto estiver aberto, pergunte qual quero retomar.',secondary='Rever uma entrega',secondary_prompt='Ajude-me a definir um critério simples para verificar uma entrega do projeto em contexto, sem inventar conclusão ou percentual.',can_register=True),
 'routines':dict(label='Minhas rotinas',heading='Encontre uma rotina possível.',description='Agrupe atividades que fazem sentido juntas e facilite a retomada.',title='IA para organizar rotinas',purpose='Organizar atividades em grupos e rotinas possíveis. Não prometer recorrência automática: rotina é agrupamento.',placeholder='Que rotina faria sentido para mim?',primary='Simplificar uma rotina',primary_prompt='Ajude-me a simplificar a rotina em contexto, considerando foco de até 30 minutos e pausas mínimas de cinco. Não altere registros existentes.',secondary='Preparar uma rotina',secondary_prompt='Ajude-me a preparar uma rotina pequena com atividades concretas para eu revisar e confirmar, sem prometer repetição automática.',can_register=True),
 'categories':dict(label='Categorias',heading='Cada coisa em seu lugar.',description='Organize áreas da sua vida com nomes claros e poucas divisões úteis.',title='IA para organizar categorias',purpose='Sugerir nomes e agrupamentos de áreas da vida, distinguindo categoria, rotina e projeto. Não criar tarefas nesta área.',placeholder='Como posso organizar minhas categorias?',primary='Rever meus agrupamentos',primary_prompt='Ajude-me a avaliar os nomes das minhas categorias e possíveis sobreposições, sem alterar nada.',secondary='Entender as diferenças',secondary_prompt='Explique com um exemplo curto a diferença entre categoria, rotina e projeto no Ritmo.',can_register=False),
 'history':dict(label='Meu progresso',heading='Cada passo conta.',description='Observe sua dedicação e suas entregas para retomar com clareza, sem cobranças.',title='IA para entender o progresso',purpose='Interpretar os registros disponíveis sem julgar a pessoa ou inventar produtividade, diagnóstico ou entrega.',placeholder='O que meus registros mostram?',primary='Entender meu progresso',primary_prompt='Explique meus registros recentes separando tempo dedicado, prazo e entregas. Não invente dados nem trate tempo como conclusão.',secondary='Pensar na retomada',secondary_prompt='Ajude-me a pensar em uma retomada possível, sem culpa ou compensação de atrasos. Nesta área, apenas reflita e sugira, sem criar tarefas.',can_register=False),
 'conversations':dict(label='Conversa a dois',heading='Um espaço para escutar.',description='Uma pessoa fala, a outra escuta. Turnos, áudio e transcrição têm controles próprios.',title='Conversa a dois',purpose='Organizar fala e escuta com autorização bilateral e processamento local de áudio. Fora da IA de organização.',placeholder='',primary='',primary_prompt='',secondary='',secondary_prompt='',can_register=False),
}


def key(surface,project_id=None,routine_id=None):
    return surface+(':'+project_id if surface=='projects' and project_id else ':'+routine_id if surface=='routines' and routine_id else '')


def scope(context,surface='overview',project_id=None,routine_id=None,intent='conversation'):
    if surface=='conversations':raise HTTPException(409,'A conversa a dois tem controles próprios. Seu conteúdo não é enviado ao assistente de organização.')
    profile=PROFILES[surface]
    result=dict(context)
    if surface=='ideas':
        result={name:result[name] for name in ['app','person','timezone','now','focus_policy']}
        result['privacy']='Ideias guardadas, anotações, agenda e dados de outras áreas não são incluídos. Explore somente o que a pessoa escrever nesta conversa.'
    elif surface=='categories':
        result={name:result[name] for name in ['app','person','timezone','now','categories']}
    elif surface=='history':
        result.pop('pending_registration',None);result.pop('routines',None);result.pop('categories',None)
        result['tasks']=[row for row in result['tasks'] if row['status']=='done']
    elif surface=='projects':
        if project_id:
            result['projects']=[p for p in result['projects'] if p['id']==project_id]
            result['tasks']=[t for t in result['tasks'] if t['project_id']==project_id]
        else:result['tasks']=[]
        result.pop('last_seven_days',None)
    elif surface=='routines':
        result.pop('projects',None);result.pop('last_seven_days',None)
        result['tasks']=[row for row in result['tasks'] if row.get('routine_id')]
        if routine_id:
            result['routines']=[r for r in result['routines'] if r['id']==routine_id]
            routine=next(iter(result['routines']),None)
            result['tasks']=[t for t in result['tasks'] if routine and t.get('routine_id')==routine_id]
    result['ui']={'surface':surface,'label':profile['label'],'purpose':profile['purpose'],
        'intent':intent,'project_id':project_id,'routine_id':routine_id,'can_prepare_registration':profile['can_register']}
    if not profile['can_register']:result.pop('pending_registration',None)
    result['assistant_mode']='registration_with_confirmation' if profile['can_register'] else 'exploration_only'
    return result
