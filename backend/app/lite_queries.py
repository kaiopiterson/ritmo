"""Read-only answers for the overview. No model inference or registration."""
from datetime import datetime
from math import ceil, floor
import re
import unicodedata


def answer_agenda(message, context):
    if context.get('ui', {}).get('surface') != 'overview' or 'pending_count' not in context:
        return None
    query = unicodedata.normalize('NFKD', message.casefold()).encode('ascii', 'ignore').decode().strip()
    if re.search(r'\b(cri[ea]r?|adicion\w+|agend[ea]r|agende|registr\w+|cadastr\w+|inclu\w+|marque|exclu\w+|adiar)\b', query):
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
