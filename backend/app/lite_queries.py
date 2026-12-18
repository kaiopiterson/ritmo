"""Read-only answers for the overview. No model inference or registration."""
from datetime import datetime
from math import ceil, floor
import re
import unicodedata


def normalize(message):
    return ' '.join(unicodedata.normalize('NFKD', message.casefold()).encode('ascii', 'ignore').decode().split())


def wants_registration(message):
    """Require a positive request. A reference to 'minha agenda' is not a command."""
    query = normalize(message)
    if re.search(r'\b(?:nao|nunca|sem|evite)\b.{0,48}\b(?:cri|adicion|inclu|agend|registr|cadastr|salv|alter|mex|marc|mud|propost|rascunh)\w*', query):
        return False
    if re.match(r'^(?:como|por que|onde|quando|qual|o que)\b', query):
        return False
    return bool(re.search(
        r'\b(?:crie|cria|criar|adicione|adiciona|adicionar|inclua|inclui|incluir|agende|agendar|'
        r'registre|registra|registrar|cadastre|cadastra|cadastrar|marque|marcar)\b'
        r'|^(?:por favor,? )?agenda (?:uma?|meu|minha|o|a|para) '
        r'|\b(?:monte|montar|planeje|planejar|prepare|preparar) (?:uma? )?(?:rotina|atividade|tarefa|registro|proposta)\b',
        query))


def answer_agenda(message, context):
    if context.get('ui', {}).get('surface') != 'overview' or 'pending_count' not in context:
        return None
    query = normalize(message)
    if wants_registration(query):
        return None
    count = context['pending_count']
    if re.fullmatch(r'(?:eu )?(?:tenho )?quantas? (?:atividades|tarefas|pendencias)(?: (?:pendentes|tenho|eu|em aberto|na minha agenda|ainda|no total))*[?!. ]*', query):
        return 'Você tem 1 atividade pendente.' if count == 1 else f'Você tem {count} atividades pendentes.'
    free = re.search(r'\b(?:tenho|disponho de|sobram|restam|em) (?:so |apenas )?(\d{1,3})\s*(?:minutos?|min)\b', query)
    priority = context['ui'].get('intent') == 'primary_suggestion' or re.search(
        r'\b(por onde comeco|o que priorizar|qual (?:a )?proxim[ao] (?:passo|atividade|tarefa)|qual (?:tarefa|atividade) cabe)\b', query)
    if not priority and not (free and (re.search(r'livres?|disponiveis|o que|cabe|prioriz|comec', query) or free.end() == len(query))):
        return None
    if not count:
        return 'Você não tem atividades pendentes.'
    tasks = [t for t in context['tasks'] if t['status'] == 'pending']
    if len(tasks) != count:
        return 'Abra Priorizar em Meu dia para comparar todas as suas pendências.'
    now = datetime.fromisoformat(context['now']).timestamp()
    if context['timer']['phase'] != 'idle' or context['focus_policy']['recovery_until'] > now:
        return 'Respeite o ciclo ou a pausa em andamento. Podemos escolher o próximo passo depois.'
    minutes = int(free[1]) if free else 45
    available = minutes
    choices = []
    for task in tasks:
        start = datetime.fromisoformat(task['scheduled_at']).timestamp() if task['scheduled_at'] else None
        if start and start > now:
            available = min(available, floor((start-now)/60) - (task.get('prep_minutes') or 0))
            continue
        plan = task['focus_plan']
        if task.get('fixed_time') or task.get('duration_unknown') or plan['extra_block']:
            continue
        work, rest = ceil(plan['next_block_seconds']/60), plan['break_minutes']
        total = ceil(plan['remaining_seconds']/60) + ceil(plan['remaining_seconds']/1800)*rest
        score = 16*(3-task['priority']) + 6*(work+rest <= 15)
        if start and now < start + total*60:
            score += 60
        choices.append((-score, work+rest, task['title'], work, rest))
    for _, cost, title, work, rest in sorted(choices):
        if cost <= available:
            return f'Para uma janela de {minutes} min, sugiro “{title}”. Reserve {work} min de foco + {rest} min de pausa. Nada foi iniciado.'
    return 'Nenhum bloco com pausa cabe agora. Você pode revisar as opções em Meu dia.'
