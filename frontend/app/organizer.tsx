'use client';
// Organizer support for Meu dia and Meu progresso: first steps, resume points and a brief weekly review.
// Everything works offline-first in the UI (examples are local), without AI, timer or reminders.
// Personal notes typed here are never logged or put in notifications.
import {useCallback, useEffect, useRef, useState} from 'react';
import {Bookmark, Check, CheckCircle2, Circle, CornerDownRight, Pause, RotateCcw} from 'lucide-react';
import Modal from './modal';

export type TaskStep = {id: string; task_id: string; text: string; origin: string; done: boolean; done_at: number | null; archived: boolean; version: number; created_at: number};
export type ResumePoint = {id: string; task_id: string; note: string; paused_timer: boolean; created_at: number; resumed_at: number | null; open: boolean};
type Request = (path: string, body?: unknown, method?: string) => Promise<unknown>;
type Activity = {id: string; title: string};

// Editable examples, available offline. Wording is an implementation choice to validate with people.
export const TOO_BIG_EXAMPLES = [
  {from: 'Resolver a falha da pipeline', step: 'Abrir o último job que falhou e localizar a primeira mensagem de erro'},
  {from: 'Organizar a manhã do meu filho', step: 'Separar a mochila'},
  {from: 'Fazer o relatório do mês', step: 'Abrir a planilha e copiar os números da semana 1'},
  {from: 'Arrumar a casa', step: 'Recolher a louça da sala e levar para a pia'},
];
// "Quero só experimentar": one small step to see how it goes. Stopping afterwards is a valid outcome.
export const TRY_EXAMPLES = ['Abrir um recibo e localizar o valor', 'Abrir o log e localizar o primeiro erro'];
export const START_EXAMPLES = {
  work: ['Abrir o arquivo e ler só o primeiro parágrafo', 'Escrever o assunto do e-mail', 'Anotar a primeira dúvida para perguntar'],
  home: ['Separar a mochila', 'Deixar a roupa da escola na cadeira', 'Juntar as contas em um só lugar'],
};

const when = (seconds: number) => new Date(seconds * 1000).toLocaleString('pt-BR', {weekday: 'short', hour: '2-digit', minute: '2-digit'});

/** Latest open resume point first: the note stays tied to the activity that was interrupted. */
export function ResumeCard({points, tasks, busy, resume, quiet = false}: {points: ResumePoint[]; tasks: Activity[]; busy: boolean; resume: (point: ResumePoint) => Promise<void>; quiet?: boolean}) {
  const open = points.filter(point => point.open && tasks.some(task => task.id === point.task_id)).sort((a, b) => b.created_at - a.created_at);
  const [showAll, setShowAll] = useState(false);
  if (!open.length) return null;
  const shown = showAll ? open : open.slice(0, 1);
  return <section className="resume-card" aria-label="Pontos de retomada">
    <span className="section-kicker"><Bookmark size={16} aria-hidden="true"/>ONDE VOCÊ PAROU</span>
    {shown.map(point => {const task = tasks.find(item => item.id === point.task_id)!; return <article key={point.id} className="resume-item">
      <h2>{task.title}</h2>
      {point.note ? <p className="resume-note"><CornerDownRight size={15} aria-hidden="true"/><span>{point.note}</span></p> : <p className="resume-note muted">Pausa registrada sem anotação.</p>}
      <small>Interrompida {when(point.created_at)}{point.paused_timer ? ' · o bloco de foco ficou pausado' : ''}</small>
      {/* Another choice may be highlighted (today's intention or the next one chosen); then this stays available, not competing. */}
      <button className={quiet ? 'secondary' : 'primary'} disabled={busy} onClick={() => void resume(point)}><RotateCcw size={16}/>Retomar daqui</button>
    </article>;})}
    {open.length > 1 && <button className="next-step-alternative" aria-expanded={showAll} onClick={() => setShowAll(value => !value)}>{showAll ? 'Mostrar só o mais recente' : `Ver outros ${open.length - 1} pontos de retomada`}</button>}
  </section>;
}

/** Discreet help under the current activity: current first step, last resume note, "Estou travado" and "Fui interrompido". */
export function ActivitySupport({task, steps, points, outcome, inFocus, request, refresh, tone = 'light'}: {
  task: Activity; steps: TaskStep[]; points: ResumePoint[]; outcome: string | null; inFocus: boolean;
  request: Request; refresh: () => Promise<void>; tone?: 'light' | 'dark';
}) {
  const [dialog, setDialog] = useState<'stuck' | 'interrupt' | null>(null);
  const [tryOutcome, setTryOutcome] = useState<string | null>(null);
  const [status, setStatus] = useState('');
  const [problem, setProblem] = useState('');
  const [saving, setSaving] = useState(false);
  const own = steps.filter(step => step.task_id === task.id && !step.archived).sort((a, b) => b.created_at - a.created_at);
  const current = own.find(step => !step.done);
  const lastDone = !current ? own.find(step => step.done) : undefined;
  const lastPoint = points.find(point => point.task_id === task.id && !point.open && point.note);
  useEffect(() => {setStatus(''); setProblem(''); setTryOutcome(null);}, [task.id]);
  async function toggle(step: TaskStep) {
    setSaving(true); setProblem('');
    try {
      await request('/steps/' + step.id, {expected_version: step.version, done: !step.done}, 'PUT');
      setStatus(step.done ? 'Passo reaberto.' : 'Passo feito. A atividade continua aberta até você concluí-la.');
      setTryOutcome(!step.done && step.origin === 'try' ? step.id : null);
      await refresh();
    }
    catch (e) {setProblem((e as Error).message);}
    finally {setSaving(false);}
  }
  return <div className={'activity-support ' + tone} aria-label={`Apoio para ${task.title}`} role="group">
    {current && <div className="support-step"><button className="task-check" disabled={saving} aria-label={`Marcar como feito: ${current.text}`} onClick={() => void toggle(current)}><Circle size={20}/></button><div><small>Primeiro passo</small><p>{current.text}</p></div></div>}
    {lastDone && <div className="support-step done"><button className="task-check" disabled={saving} aria-label={`Reabrir passo: ${lastDone.text}`} onClick={() => void toggle(lastDone)}><CheckCircle2 size={20}/></button><div><small>Passo feito</small><p>{lastDone.text}</p></div></div>}
    {tryOutcome && lastDone?.id === tryOutcome && <div className="try-outcome" role="group" aria-label="Depois de experimentar">
      <p>Você experimentou. Parar aqui também está tudo bem.</p>
      <div className="support-actions">
        <button className="support-link" onClick={() => {setTryOutcome(null); setStatus('Você parou por aqui. A atividade continua na lista, sem cobrança.');}}>Parar por aqui</button>
        <button className="support-link" onClick={() => {setTryOutcome(null); setStatus(''); setDialog('stuck');}}>Continuar com outro passo</button>
      </div>
    </div>}
    {lastPoint && <p className="support-note"><CornerDownRight size={14} aria-hidden="true"/><span><small>Onde você parou</small>{lastPoint.note}</span></p>}
    <div className="support-actions">
      <button className="support-link" onClick={() => {setStatus(''); setDialog('stuck');}}>Estou travado</button>
      <button className="support-link" onClick={() => {setStatus(''); setDialog('interrupt');}}>Fui interrompido</button>
    </div>
    <p className="support-status" role="status" aria-live="polite">{status}</p>
    {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
    {dialog === 'stuck' && <StuckDialog task={task} outcome={outcome} request={request} close={() => setDialog(null)} done={async message => {setDialog(null); setStatus(message); await refresh();}}/>}
    {dialog === 'interrupt' && <InterruptDialog task={task} inFocus={inFocus} request={request} close={() => setDialog(null)} done={async message => {setDialog(null); setStatus(message); await refresh();}}/>}
  </div>;
}

type StuckKind = 'too_big' | 'where_to_start' | 'worry';

function StuckDialog({task, outcome, request, close, done}: {task: Activity; outcome: string | null; request: Request; close: () => void; done: (message: string) => Promise<void>}) {
  const [kind, setKind] = useState<StuckKind | null>(null);
  const [trying, setTrying] = useState(false);
  const [text, setText] = useState('');
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState('');
  // One id per attempt, kept across retries so a repeated request is never saved twice.
  const requestId = useRef(crypto.randomUUID());
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {if (kind) input.current?.focus();}, [kind]);
  function choose(next: StuckKind) {setKind(next); setText(''); setProblem(''); setTrying(false); requestId.current = crypto.randomUUID();}
  async function save() {
    const value = text.trim();
    if (!value || !kind || saving) return;
    setSaving(true); setProblem('');
    try {
      if (kind === 'worry') {
        await request('/ideas', {request_id: requestId.current, title: value, description: ''});
        await done(`Guardado em Minhas ideias, sem prazo e sem virar tarefa. Você pode voltar para “${task.title}”.`);
      } else {
        // "Quero só experimentar" reuses the same step record; only the origin changes.
        await request(`/tasks/${task.id}/steps`, {request_id: requestId.current, text: value, origin: kind === 'too_big' && trying ? 'try' : kind});
        await done(trying ? 'Passo para experimentar salvo. Faça só ele; depois você decide se para ou continua.' : 'Primeiro passo salvo nesta atividade. Você pode fazê-lo agora, com ou sem bloco de foco.');
      }
    } catch (e) {
      setProblem(navigator.onLine ? (e as Error).message : 'Sem conexão. Seu texto continua aqui; tentar de novo não salva duas vezes.');
    } finally {setSaving(false);}
  }
  const examples = kind === 'too_big' && trying ? TRY_EXAMPLES : kind === 'too_big' ? TOO_BIG_EXAMPLES.map(item => item.step) : kind === 'where_to_start' ? [...START_EXAMPLES.work, ...START_EXAMPLES.home] : [];
  return <Modal title="O que está travando?" close={close} busy={saving}>
    {!kind ? <div className="stuck-options">
      <p className="proposal-intro">{task.title}</p>
      <button className="stuck-option" data-safe-action onClick={() => choose('too_big')}>Está grande demais.</button>
      <button className="stuck-option" onClick={() => choose('where_to_start')}>Não sei por onde começar.</button>
      <button className="stuck-option" onClick={() => choose('worry')}>Estou preocupado com outra coisa.</button>
      <div className="form-actions"><button className="secondary" onClick={close}>Ir direto à tarefa</button></div>
    </div> : <form onSubmit={event => {event.preventDefault(); void save();}}>
      {kind === 'too_big' && <p className="proposal-intro">{trying ? 'Escolha um passo pequeno só para experimentar. Depois dele, você pode parar ou continuar.' : <>Transforme a atividade em um primeiro passo que dá para ver feito. Por exemplo: de “{TOO_BIG_EXAMPLES[0].from}” para “{TOO_BIG_EXAMPLES[0].step}”.</>}</p>}
      {kind === 'too_big' && <label className="project-next-choice"><input type="checkbox" checked={trying} onChange={event => {setTrying(event.target.checked); setText(''); requestId.current = crypto.randomUUID();}}/><span>Quero só experimentar<br/><small>Um passo para ver como é. Não conclui a atividade.</small></span></label>}
      {kind === 'where_to_start' && <>{outcome ? <p className="proposal-intro"><strong>Resultado esperado:</strong> {outcome}</p> : null}</>}
      {kind === 'worry' && <p className="proposal-intro">Guarde a pendência em uma linha e volte para “{task.title}”. Ela fica em Minhas ideias, sem prazo e sem virar tarefa.</p>}
      <label>{kind === 'worry' ? 'O que está ocupando sua cabeça?' : kind === 'where_to_start' ? 'Qual é a menor ação que faria isso andar?' : 'Qual é o primeiro passo observável?'}
        <input ref={input} value={text} onChange={event => setText(event.target.value)} required maxLength={kind === 'worry' ? 120 : 200} placeholder={kind === 'worry' ? 'Ex.: ligar para a escola amanhã' : 'Escreva com suas palavras ou escolha um exemplo'}/></label>
      {examples.length > 0 && <div className="example-chips" role="group" aria-label="Exemplos editáveis">{examples.map(example => <button type="button" key={example} onClick={() => {setText(example); input.current?.focus();}}>{example}</button>)}</div>}
      {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
      <div className="form-actions"><button type="button" className="secondary" onClick={() => setKind(null)}>Voltar</button><button type="button" className="secondary" onClick={close}>Sair</button><button className="primary" disabled={saving || !text.trim()}>{problem ? 'Tentar novamente' : kind === 'worry' ? 'Guardar e voltar' : 'Salvar passo'}</button></div>
    </form>}
  </Modal>;
}

function InterruptDialog({task, inFocus, request, close, done}: {task: Activity; inFocus: boolean; request: Request; close: () => void; done: (message: string) => Promise<void>}) {
  const [note, setNote] = useState('');
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState('');
  // The same id is reused on every retry: the server counts one interruption, never two.
  const requestId = useRef(crypto.randomUUID());
  async function save(withNote: boolean) {
    if (saving) return;
    setSaving(true); setProblem('');
    try {
      const result = await request(`/tasks/${task.id}/interruptions`, {request_id: requestId.current, note: withNote ? note.trim() : '', pause: true}) as {paused: boolean};
      await done((withNote && note.trim() ? 'Ponto de retomada salvo.' : 'Pausa registrada.') + (result.paused ? ' O bloco de foco foi pausado.' : '') + ' Ele aparece em Meu dia quando você voltar.');
    } catch {
      setProblem('Não conseguimos confirmar se a interrupção foi salva. Seu texto continua aqui. Tentar de novo não registra uma segunda interrupção.');
    } finally {setSaving(false);}
  }
  return <Modal title="Fui interrompido" close={close} busy={saving}>
    <form onSubmit={event => {event.preventDefault(); void save(true);}}>
      <p className="proposal-intro">{task.title}</p>
      <label>O que você precisa ver quando voltar? (opcional)
        <textarea value={note} onChange={event => setNote(event.target.value)} maxLength={500} placeholder="Ex.: O build passou. Falta comparar as variáveis de homologação."/></label>
      <p className="fine-print">{inFocus ? 'Salvar pausa o bloco de foco. Ele só continua quando você tocar em Continuar.' : 'Nenhum timer será iniciado ou alterado.'} A anotação fica só nesta conta e não aparece em notificações.</p>
      {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
      <div className="form-actions"><button type="button" className="secondary" data-safe-action disabled={saving} onClick={() => void save(false)}><Pause size={14}/>Pausar sem escrever</button><button className="primary" disabled={saving}>{problem ? 'Tentar novamente' : inFocus ? 'Salvar e pausar' : 'Salvar ponto de retomada'}</button></div>
    </form>
  </Modal>;
}

type Facts = {interruptions: number; interruptions_resumed_same_day: number; interruptions_resumed_later: number; interruptions_open: number; interrupted_activities: number; activities_resumed_same_day: number; steps_saved: number; steps_done: number; focus_seconds: number; completed_activities: number};
type Review = {timezone: string; week_start: string; week_end: string; week_offset: number; facts: Facts; has_records: boolean; practice: {skill: string | null; repeat_note: string; version: number}; previous_repeat: {week_start: string; repeat_note: string} | null};

export const SKILLS = [
  {id: 'start', label: 'Começar', example: 'Ex.: deixar a mochila separada antes de dormir.'},
  {id: 'resume', label: 'Retomar', example: 'Ex.: anotar o próximo comando antes de atender uma ligação.'},
  {id: 'finish', label: 'Concluir', example: 'Ex.: enviar o relatório mesmo sem revisar pela terceira vez.'},
];

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;
const dayLabel = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString('pt-BR', {day: '2-digit', month: '2-digit'});
const minutes = (seconds: number) => seconds >= 3600 ? `${Math.floor(seconds / 3600)}h ${Math.floor(seconds % 3600 / 60)}min` : `${Math.floor(seconds / 60)} min`;

/** Brief, optional weekly review with facts the app really observes. No scores, streaks or comparisons. */
export function WeeklyReview({request}: {request: Request}) {
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<Review | null>(null);
  const [problem, setProblem] = useState('');
  const [note, setNote] = useState('');
  const [status, setStatus] = useState('');
  const [saving, setSaving] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const load = useCallback(async () => {
    try {const value = await request('/review?week_offset=' + offset) as Review; setData(value); setNote(value.practice.repeat_note); setProblem('');}
    catch (e) {setProblem((e as Error).message);}
  }, [offset, request]);
  useEffect(() => {void load();}, [load]);
  async function save(values: {skill?: string | null; repeat_note?: string}, message: string) {
    if (!data) return;
    setSaving(true); setProblem('');
    try {await request('/review/practice', {week_start: data.week_start, skill: data.practice.skill, repeat_note: data.practice.repeat_note, ...values, expected_version: data.practice.version}, 'PUT'); setStatus(message); setChoosing(false); await load();}
    catch (e) {setProblem((e as Error).message);}
    finally {setSaving(false);}
  }
  if (!data) return <section className="weekly-review" aria-label="Revisão da semana">{problem ? <p className="ai-settings-error" role="alert">{problem} <button className="secondary" onClick={() => void load()}>Tentar novamente</button></p> : <p className="fine-print">Carregando a revisão…</p>}</section>;
  const f = data.facts;
  const skill = SKILLS.find(item => item.id === data.practice.skill);
  return <section className="weekly-review" aria-labelledby="weekly-review-title">
    <div className="section-heading"><div><h2 id="weekly-review-title">Revisão da semana</h2><p>{dayLabel(data.week_start)} a {dayLabel(data.week_end)} · dias contados no fuso da conta ({data.timezone})</p></div>
      <div className="review-weeks" role="group" aria-label="Escolher semana"><button className="subtle-button" aria-pressed={offset === -1} onClick={() => setOffset(-1)} disabled={offset === -1}>Semana anterior</button><button className="subtle-button" aria-pressed={offset === 0} onClick={() => setOffset(0)} disabled={offset === 0}>Esta semana</button></div></div>

    <div className="review-skill">
      <h3>Habilidade para praticar <small>(opcional)</small></h3>
      {skill && !choosing ? <p>{skill.label}. {skill.example} <button className="support-link" onClick={() => setChoosing(true)}>Trocar</button></p>
        : choosing || offset === 0 ? <details open={choosing} onToggle={event => setChoosing((event.target as HTMLDetailsElement).open)}>
          <summary>Escolher uma habilidade para esta semana</summary>
          <div className="skill-options" role="group" aria-label="Habilidades">{SKILLS.map(item => <button key={item.id} className="stuck-option" disabled={saving} aria-pressed={data.practice.skill === item.id} onClick={() => void save({skill: item.id}, `Habilidade escolhida: ${item.label}.`)}><strong>{item.label}</strong><span>{item.example}</span></button>)}</div>
          <button className="support-link" onClick={() => {if (data.practice.skill) void save({skill: null}, 'Escolha removida.'); else setChoosing(false);}}>{data.practice.skill ? 'Remover escolha' : 'Pular por agora'}</button>
        </details> : <p className="fine-print">Nenhuma habilidade escolhida nesta semana.</p>}
    </div>

    <h3 className="history-title">O que o Ritmo registrou</h3>
    {!data.has_records ? <div className="empty-state"><h3>Nenhum registro nesta semana.</h3><p>A revisão só mostra o que foi registrado no Ritmo. Ela não mede você.</p></div> : <ul className="review-facts">
      <li><strong>Interrupções (cada vez que você usou “Fui interrompido”):</strong> {plural(f.interruptions, 'interrupção registrada', 'interrupções registradas')}, em {plural(f.interrupted_activities, 'atividade', 'atividades')}.
        {f.interruptions > 0 && <> Retomadas no mesmo dia: {f.interruptions_resumed_same_day} de {plural(f.interruptions, 'interrupção', 'interrupções')}. Retomadas em outro dia: {f.interruptions_resumed_later} de {f.interruptions}. Ainda sem retomada: {f.interruptions_open} de {f.interruptions}.</>}</li>
      {f.interrupted_activities > 0 && <li><strong>Atividades interrompidas:</strong> {f.activities_resumed_same_day} de {plural(f.interrupted_activities, 'atividade', 'atividades')} tiveram ao menos uma retomada no mesmo dia da interrupção.</li>}
      <li><strong>Primeiros passos:</strong> {plural(f.steps_saved, 'passo salvo', 'passos salvos')} nesta semana; {plural(f.steps_done, 'passo marcado', 'passos marcados')} como feito nesta semana.</li>
      <li><strong>Entregas:</strong> {plural(f.completed_activities, 'atividade concluída', 'atividades concluídas')}.</li>
      <li><strong>Tempo de foco:</strong> {minutes(f.focus_seconds)} em blocos encerrados. Atividades feitas sem timer não entram nesta medida.</li>
    </ul>}
    <p className="fine-print">Foco, entregas e retomadas são medidas diferentes e não se somam. Elas descrevem registros, não avaliam desempenho, humor ou saúde.</p>

    {data.previous_repeat && <p className="review-previous"><CornerDownRight size={14} aria-hidden="true"/><span><small>Na revisão de {dayLabel(data.previous_repeat.week_start)}, você quis repetir:</small>{data.previous_repeat.repeat_note}</span></p>}
    <form className="review-question" onSubmit={event => {event.preventDefault(); void save({repeat_note: note.trim()}, note.trim() ? 'Resposta guardada. Ela volta na próxima revisão.' : 'Resposta removida.');}}>
      <label htmlFor="repeat-note">O que vale repetir na próxima semana? <small>(opcional)</small></label>
      <textarea id="repeat-note" value={note} maxLength={280} onChange={event => setNote(event.target.value)} placeholder="Ex.: deixar escrito o próximo comando · separar a mochila depois do jantar"/>
      <button className="secondary" disabled={saving || note.trim() === data.practice.repeat_note}><Check size={14}/>Guardar resposta</button>
    </form>
    <p className="support-status" role="status" aria-live="polite">{status}</p>
    {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
  </section>;
}
