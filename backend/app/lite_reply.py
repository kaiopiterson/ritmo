"""Keep one complete conversational step, without touching structured drafts."""
import re

from .lite_queries import normalize


def named_activity(message, context):
    """Only narrow the overview when a pending title has a distinctive match."""
    if context.get('ui', {}).get('surface') != 'overview':
        return None
    ignored = set('tenho minutos tarefa atividade agenda preciso quero posso minha hoje agora passo primeiro comecar fazer me ajuda tempo'.split())
    def terms(value):
        return set(re.findall(r'[a-z0-9]{4,}', normalize(value))) - ignored
    words = terms(message)
    matches = []
    for task in context.get('tasks', []):
        if task.get('status') != 'pending':
            continue
        title = terms(task['title'])
        score = len(words & title)
        if score >= 2 or (score and title <= words):
            matches.append((score, task))
    matches.sort(key=lambda pair: -pair[0])
    if matches and (len(matches) == 1 or matches[0][0] > matches[1][0]):
        return matches[0][1]
    return None


def first_step(message, title):
    """A short, broad title may describe several distinct jobs. Ask before guessing."""
    query = normalize(message)
    if not re.search(r'\b(comecar|comeco|passo|adiando|priorizar|por onde)\b', query):
        return None
    if re.search(r'\bconfirmar (?:o )?prazo\b', query) and 'prazo' in normalize(title):
        return 'Escreva a pergunta “Qual é a data limite da entrega?”'
    if not re.fullmatch(r'(arrumar|resolver|consertar|melhorar|organizar) (?:o |a |os |as )?[a-z0-9]+', normalize(title)):
        return None
    if re.search(r'\b(porque|pois|problema|preciso de|para que|quebrou|quebrado)\b|[:()]', query):
        return None
    return f'Em “{title}”, o que precisa de atenção primeiro?'


# The model also coordinates two actions in the infinitive.
_INFINITIVES = re.compile(r',?\s+e\s+(?=(?:[a-záéíóúâêôãõç]{2,}(?:ar|er|ir)|pôr)\b)', re.I)
_ACTION = re.compile(r'^(?:[a-záéíóúâêôãõç]{2,}(?:ar|er|ir)|pôr|você pode|tente|comece por)\b', re.I)

# Prefer a complete sentence to a character cutoff.
_BOUNDARY = re.compile(r'(?<=[!?])\s+|(?<!\bSr\.)(?<!\bSra\.)(?<!\bDr\.)(?<!\bDra\.)(?<=\.)\s+|[\r\n]+|;\s+|,\s+(?=depois\b|em seguida\b|então\b)', re.I)
_NEXT = re.compile(r',?\s+(?:e\s+)?(?:depois|em seguida|logo após|a seguir)\s*,?\s+|,?\s+e\s+(?=(?:abra|anote|envie|escreva|liste|faça|pegue|separe|escolha|confirme|verifique|revise|defina|organize|marque|agende|comece|guarde|prepare|registre|procure|leia|acesse|pergunte|responda)\b)', re.I)
_PREFIX = re.compile(r'^(?:[-*•]\s+|\d+[.)]\s+|(?:primeiro|para começar|passo 1|primeiro passo|ação)\s*[:,–-]\s*)+', re.I)


def concise(text):
    """Retain a full first step when the model adds a list or explanation."""
    quoted = []
    def protect(match):
        quoted.append(match[0])
        return f'\x00{len(quoted)-1}\x00'
    text = re.sub(r'“[^”\n]*”|"[^"\n]*"', protect, text.replace('\x00',''))
    for part in _BOUNDARY.split(_PREFIX.sub('', text.strip())):
        step = _PREFIX.sub('', part.strip()).strip()
        if not step or step.endswith(':') or step.casefold().rstrip('!.') in {'claro', 'vamos lá', 'entendi', 'com certeza', 'ótimo'}:
            continue
        extra = _NEXT.search(step)
        if _ACTION.match(step):
            second = _INFINITIVES.search(step)
            if second and (not extra or second.start() < extra.start()):
                extra = second
        if extra and len(step[:extra.start()].split()) >= 2:
            step = step[:extra.start()].rstrip(' ,') + '.'
        step = re.sub(r'\x00(\d+)\x00', lambda m: quoted[int(m[1])], step)
        if len(step) > 180 or len(step.split()) > 28:
            return 'Qual parte dessa tarefa está mais difícil agora?'
        return step[0].upper() + step[1:]
    return 'Qual tarefa você quer começar agora?'
