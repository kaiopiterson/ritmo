'use client';
// Day planning on Meu dia: the next commitment, choosing by available time, tomorrow's first action,
// a simpler view for today, the next activity chosen in a transition, capacity in "Organizar dia"
// and how long a tracked routine took. All of it works without AI, timer or notifications.
// Titles, notes and steps typed here are never logged and never go to notifications.
import {useEffect, useRef, useState} from 'react';
import {ArrowRight, CalendarClock, Check, Clock3, MoreHorizontal, Sunrise} from 'lucide-react';
import Modal from './modal';
import type {TaskStep} from './organizer';

type Request = (path: string, body?: unknown, method?: string) => Promise<unknown>;

export type DayWindow = {
  task_id: string; kind: 'fixed' | 'scheduled'; starts_at: number; prep_minutes: number; prep_starts_at: number | null;
  limit_at: number; preparing: boolean; window_until: number; window_minutes: number; timezone: string;
};
export type DayIntention = {day: string; task_id: string | null; available: boolean; step_id: string | null; step_text: string | null; acknowledged: boolean; version: number};
export type NextChoice = {task_id: string; created_at: number};
export type Observation = {task_id: string; routine_id: string; estimate_minutes: number; focus_minutes: number; focus_seconds: number; reported_minutes: number | null; completed_at: number};
export type PlanItem = {task_id: string; minutes: number; minutes_today: number; reserved_seconds: number; scheduled_at: number; fits: boolean};
export type Capacity = {
  timezone: string; window_start: number; window_end: number; free_seconds: number; largest_gap_seconds: number;
  focus_seconds: number; reserved_seconds: number; unknown_count: number; overflow_count: number; fixed_count: number; items: PlanItem[];
};
export type PlanOptions = {exclude_task_ids: string[]; today_minutes: Record<string, number>};
type Activity = {
  id: string; title: string; minutes: number; priority: number; status: string; scheduled_at: number | null; created_at?: number;
  fixed_time?: boolean; duration_unknown?: boolean; prep_minutes?: number | null; routine_id: string | null;
};

/** "14h" or "14h25", in the account time zone. */
export function clockText(seconds: number, timeZone?: string) {
  const parts = new Intl.DateTimeFormat('pt-BR', {hour: '2-digit', minute: '2-digit', hour12: false, ...(timeZone ? {timeZone} : {})}).formatToParts(new Date(seconds * 1000));
  const hour = String(Number(parts.find(part => part.type === 'hour')?.value ?? 0));
  const minute = parts.find(part => part.type === 'minute')?.value ?? '00';
  return minute === '00' ? `${hour}h` : `${hour}h${minute}`;
}

/** "45 min", "2h", "2h40". */
export function spanText(seconds: number) {
  const minutes = Math.max(0, Math.floor(seconds / 60));
  if (minutes < 60) return `${minutes} min`;
  const rest = minutes % 60;
  return rest ? `${Math.floor(minutes / 60)}h${String(rest).padStart(2, '0')}` : `${Math.floor(minutes / 60)}h`;
}

/** Rounded to 5 minutes, for "cerca de". */
const about = (seconds: number) => spanText(Math.round(seconds / 300) * 300);

export function windowMinutes(window: DayWindow | null | undefined, now: number) {
  if (!window) return null;
  if (window.preparing) return 0;
  return Math.max(0, Math.floor((window.window_until - now) / 60));
}

/** Same rule as the API (planning.short_eligible): total planned duration, never unknown, never a fixed commitment. */
export function shortEligible<T extends Activity>(tasks: T[], minutes: number, exclude: string[] = []) {
  return tasks.filter(task => task.status === 'pending' && !task.duration_unknown && !task.fixed_time && !exclude.includes(task.id) && task.minutes <= minutes)
    .sort((a, b) => a.priority - b.priority || b.minutes - a.minutes || (a.created_at ?? 0) - (b.created_at ?? 0) || a.id.localeCompare(b.id));
}

const HIDE_LINE_KEY = 'ritmo:day-line-hidden';
const SIMPLE_DAY_KEY = 'ritmo:simple-day';

/** Local, per-device preferences. "Hoje quero simplificar" ends with the account's local day. */
export function useDayPreferences(accountToday: string | undefined) {
  const [lineHidden, setLineHidden] = useState(false);
  const [simpleDay, setSimpleDay] = useState<string | null>(null);
  useEffect(() => {
    try {setLineHidden(localStorage.getItem(HIDE_LINE_KEY) === '1'); setSimpleDay(localStorage.getItem(SIMPLE_DAY_KEY));} catch {/* storage unavailable */}
  }, []);
  const save = (key: string, value: string | null) => {try {if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value);} catch {/* storage unavailable */}};
  return {
    lineHidden,
    setLineHidden: (value: boolean) => {setLineHidden(value); save(HIDE_LINE_KEY, value ? '1' : null);},
    simplified: !!accountToday && simpleDay === accountToday,
    setSimplified: (value: boolean) => {const next = value && accountToday ? accountToday : null; setSimpleDay(next); save(SIMPLE_DAY_KEY, next);},
  };
}

/** One quiet line. Not a live region: the minute count is read when the person reaches it, never announced every minute. */
export function NextCommitmentLine({window, tasks, now}: {window: DayWindow | null | undefined; tasks: Activity[]; now: number}) {
  if (!window) return null;
  const task = tasks.find(item => item.id === window.task_id);
  if (!task || window.starts_at <= now) return null;
  const name = window.kind === 'fixed' ? task.title : `Próxima atividade agendada: ${task.title}`;
  const at = clockText(window.starts_at, window.timezone);
  const left = Math.max(0, Math.floor((window.limit_at - now) / 60));
  let text: string;
  if (window.preparing) text = `Hora de se preparar · ${name} às ${at}`;
  else if (window.prep_starts_at !== null) text = `Começar a se preparar às ${clockText(window.prep_starts_at, window.timezone)} · ${name} às ${at} · faltam ${spanText(left * 60)}`;
  else text = `${name} às ${at} · faltam ${spanText(left * 60)}`;
  return <p className="day-line"><CalendarClock size={16} aria-hidden="true"/><span>{text}</span></p>;
}

/** "Tenho só alguns minutos": one eligible activity at a time. Choosing only selects; it never starts the timer. */
export function ShortTimeChooser<T extends Activity>({window, tasks, steps, now, choose}: {
  window: DayWindow | null | undefined; tasks: T[]; steps: TaskStep[]; now: number; choose: (id: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [minutes, setMinutes] = useState('');
  const [index, setIndex] = useState(0);
  const [status, setStatus] = useState('');
  const preparing = !!window?.preparing;
  const prefill = windowMinutes(window, now);
  function start() {setOpen(true); setIndex(0); setStatus(''); setMinutes(prefill !== null && prefill > 0 ? String(prefill) : '15');}
  if (!open) return <><button type="button" className="next-step-alternative" onClick={start}><Clock3 size={16} aria-hidden="true"/>Tenho só alguns minutos</button>{status && <p role="status">{status}</p>}</>;
  const value = Math.max(0, Math.floor(Number(minutes) || 0));
  const found = preparing ? [] : shortEligible(tasks, value, window ? [window.task_id] : []);
  const shown = found.length ? found[index % found.length] : null;
  const commitment = window ? tasks.find(task => task.id === window.task_id) : undefined;
  // A saved first step without an estimate is an alternative, never presented as fitting.
  const unknownStep = preparing ? undefined : steps.filter(step => !step.done && !step.archived)
    .find(step => {const task = tasks.find(item => item.id === step.task_id); return task && task.status === 'pending' && !found.some(item => item.id === task.id) && !task.fixed_time;});
  const unknownTask = unknownStep ? tasks.find(task => task.id === unknownStep.task_id) : undefined;
  const leave = () => {setOpen(false); setStatus('Tempo livre. Nada foi agendado nem iniciado.');};
  return <div className="short-time" role="group" aria-label="Escolher pelo tempo disponível">
    {preparing ? <p>Agora é hora de se preparar{commitment ? ` para ${commitment.title}` : ''}. Nenhuma atividade é sugerida neste intervalo.</p> : <>
      <label>Quantos minutos você tem?<input type="number" inputMode="numeric" min={1} max={720} value={minutes} onChange={event => {setMinutes(event.target.value); setIndex(0);}}/></label>
      {prefill !== null && window && <small>Até o próximo compromisso: {spanText(prefill * 60)}.</small>}
      {shown ? <div className="short-time-option">
        <strong>{shown.title}</strong>
        <span>{shown.minutes} min previstos no total</span>
        <div className="short-time-actions">
          <button type="button" className="secondary" onClick={() => {choose(shown.id); setOpen(false); setStatus(`“${shown.title}” escolhida. O foco começa só quando você confirmar.`);}}>Escolher esta</button>
          {found.length > 1 && <button type="button" className="next-step-alternative" onClick={() => setIndex(value => value + 1)}>Ver outra</button>}
        </div>
      </div> : value > 0 && <p>Nenhuma atividade com duração prevista cabe em {spanText(value * 60)}.</p>}
      {unknownStep && unknownTask && <div className="short-time-option unknown">
        <span>Alternativa · Duração desconhecida</span>
        <strong>{unknownStep.text}</strong>
        <small>Passo salvo em “{unknownTask.title}”</small>
        <button type="button" className="next-step-alternative" onClick={() => {choose(unknownTask.id); setOpen(false); setStatus(`“${unknownTask.title}” escolhida. O foco começa só quando você confirmar.`);}}>Escolher esta</button>
      </div>}
    </>}
    <button type="button" className="next-step-alternative" onClick={leave}>Deixar esse tempo livre</button>
  </div>;
}

/** The menu that keeps alternatives out of the home screen. */
export function DayMenu({simplified, setSimplified, lineHidden, setLineHidden, hasWindow, planTomorrow}: {
  simplified: boolean; setSimplified: (value: boolean) => void; lineHidden: boolean; setLineHidden: (value: boolean) => void;
  hasWindow: boolean; planTomorrow: (() => void) | null;
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  const pick = (fn: () => void) => () => {if (ref.current) ref.current.open = false; fn();};
  return <details className="day-menu" ref={ref}>
    <summary><MoreHorizontal size={16} aria-hidden="true"/>Mais opções do dia</summary>
    <div className="day-menu-items">
      {planTomorrow && <button type="button" onClick={pick(planTomorrow)}><Sunrise size={16} aria-hidden="true"/>Deixar amanhã encaminhado</button>}
      {!simplified && <button type="button" onClick={pick(() => setSimplified(true))}>Hoje quero simplificar</button>}
      {(hasWindow || lineHidden) && <button type="button" onClick={pick(() => setLineHidden(!lineHidden))}>{lineHidden ? 'Mostrar o próximo compromisso' : 'Ocultar o próximo compromisso'}</button>}
    </div>
  </details>;
}

/** "Deixar amanhã encaminhado": an activity and, optionally, its first step. Time, deadline and routine stay as they are. */
export function TomorrowDialog<T extends Activity>({tasks, steps, existing, tomorrow, request, close, saved}: {
  tasks: T[]; steps: TaskStep[]; existing: DayIntention | null; tomorrow: string; request: Request; close: () => void; saved: (message: string) => Promise<void>;
}) {
  const pending = tasks.filter(task => task.status === 'pending');
  const openStep = (taskId: string) => steps.filter(step => step.task_id === taskId && !step.done && !step.archived).sort((a, b) => b.created_at - a.created_at)[0];
  const initialTask = existing?.task_id && pending.some(task => task.id === existing.task_id) ? existing.task_id : pending[0]?.id ?? '';
  const [taskId, setTaskId] = useState(initialTask);
  const [text, setText] = useState(existing?.task_id === initialTask && existing?.step_text ? existing.step_text : openStep(initialTask)?.text ?? '');
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState('');
  // Kept across retries: a resend after a network failure is the same choice and the same step.
  const requestId = useRef(crypto.randomUUID());
  const renew = () => {requestId.current = crypto.randomUUID();};
  async function save() {
    if (!taskId || saving) return;
    setSaving(true); setProblem('');
    const step = openStep(taskId);
    const value = text.trim();
    try {
      await request('/day-intention', {request_id: requestId.current, day: tomorrow, task_id: taskId, step_id: step && step.text === value ? step.id : null, step_text: value || null}, 'PUT');
      await saved('Amanhã está encaminhado. Ao abrir o Ritmo, você vê por onde escolheu começar.');
    } catch (e) {
      setProblem(navigator.onLine ? (e as Error).message : 'Sem conexão. Sua escolha continua aqui; tentar de novo não salva duas vezes.');
    } finally {setSaving(false);}
  }
  async function remove() {
    setSaving(true); setProblem('');
    try {await request('/day-intention/' + tomorrow, {}, 'DELETE'); await saved('Escolha para amanhã removida.');}
    catch (e) {setProblem(navigator.onLine ? (e as Error).message : 'Sem conexão. Nada foi removido ainda.');}
    finally {setSaving(false);}
  }
  return <Modal title="Deixar amanhã encaminhado" close={close} busy={saving}>
    {!pending.length ? <><p className="proposal-intro">Não há atividades pendentes para escolher agora.</p><div className="form-actions"><button className="secondary" data-safe-action onClick={close}>Fechar</button></div></> :
    <form onSubmit={event => {event.preventDefault(); void save();}}>
      <p className="proposal-intro">Escolha por onde começar amanhã. Horário, prazo e rotina da atividade continuam como estão.</p>
      {existing?.available && <p className="fine-print">Você já tinha escolhido uma atividade para amanhã. Salvar troca a escolha.</p>}
      <label>Atividade<select value={taskId} onChange={event => {setTaskId(event.target.value); setText(openStep(event.target.value)?.text ?? ''); renew();}}>
        {pending.map(task => <option key={task.id} value={task.id}>{task.title}</option>)}
      </select></label>
      <label>Primeiro passo (opcional)<input value={text} maxLength={200} onChange={event => {setText(event.target.value); renew();}} placeholder="Ex.: Abrir a planilha e copiar os números da semana 1"/></label>
      {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
      <div className="form-actions">
        {existing && <button type="button" className="secondary" disabled={saving} onClick={() => void remove()}>Remover escolha</button>}
        <button type="button" className="secondary" disabled={saving} onClick={close}>Cancelar</button>
        <button className="primary" disabled={saving || !taskId}>{problem ? 'Tentar novamente' : 'Salvar para amanhã'}<ArrowRight size={16}/></button>
      </div>
    </form>}
  </Modal>;
}

/** First opening of the chosen day. Older choices are simply not shown. */
export function IntentionCard<T extends Activity>({intention, tasks, busy, keep, change}: {
  intention: DayIntention; tasks: T[]; busy: boolean; keep: () => void; change: () => void;
}) {
  const task = intention.task_id ? tasks.find(item => item.id === intention.task_id) : undefined;
  if (!intention.available || !task) return <section className="intention-card neutral" aria-label="Escolha para hoje">
    <span className="section-kicker"><Sunrise size={16} aria-hidden="true"/>PARA HOJE</span>
    <p>A atividade que você tinha escolhido não está mais na lista. Escolha por onde começar quando fizer sentido.</p>
    <button className="secondary" disabled={busy} onClick={keep}>Ok</button>
  </section>;
  return <section className="intention-card" aria-label="Escolha para hoje">
    <span className="section-kicker"><Sunrise size={16} aria-hidden="true"/>VOCÊ ESCOLHEU COMEÇAR POR AQUI</span>
    <h2 tabIndex={-1}>{task.title}</h2>
    {intention.step_text && <p><small>Primeiro passo</small> {intention.step_text}</p>}
    <div className="intention-actions">
      <button className="primary" disabled={busy} onClick={keep}><Check size={16}/>Manter</button>
      <button className="secondary" disabled={busy} onClick={change}>Trocar</button>
    </div>
    <small>Manter só deixa a atividade em destaque. O foco começa quando você confirmar.</small>
  </section>;
}

/** After a voluntary end: optionally leave the next activity chosen. Shown again when the pause ends. */
export function TransitionCard<T extends Activity>({tasks, endedId, request, done, dismiss, duration}: {
  tasks: T[]; endedId: string; request: Request; done: (message: string) => Promise<void>; dismiss: () => void; duration?: React.ReactNode;
}) {
  const options = tasks.filter(task => task.status === 'pending' && task.id !== endedId);
  const [picking, setPicking] = useState(false);
  const [taskId, setTaskId] = useState(options[0]?.id ?? '');
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState('');
  if (duration) return <section className="transition-card" aria-label="Encerramento">{duration}</section>;
  if (!options.length) return null;
  async function save() {
    setSaving(true); setProblem('');
    try {await request('/next-choice', {task_id: taskId}, 'PUT'); await done('Próxima atividade escolhida. Ela aparece primeiro quando você voltar; o foco começa só quando você confirmar.');}
    catch (e) {setProblem(navigator.onLine ? (e as Error).message : 'Sem conexão. Sua escolha continua aqui; tente de novo.');}
    finally {setSaving(false);}
  }
  return <section className="transition-card" aria-label="Próxima atividade">
    {!picking ? <>
      <p>Quer deixar a próxima escolhida? Ela aparece primeiro quando você voltar.</p>
      <div className="intention-actions"><button className="secondary" onClick={() => setPicking(true)}>Deixar a próxima escolhida</button><button className="next-step-alternative" onClick={dismiss}>Agora não</button></div>
    </> : <form onSubmit={event => {event.preventDefault(); void save();}}>
      <label>Próxima atividade<select value={taskId} onChange={event => setTaskId(event.target.value)}>{options.map(task => <option key={task.id} value={task.id}>{task.title}</option>)}</select></label>
      {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
      <div className="intention-actions"><button className="primary" disabled={saving || !taskId}>{problem ? 'Tentar novamente' : 'Escolher'}</button><button type="button" className="next-step-alternative" disabled={saving} onClick={dismiss}>Agora não</button></div>
    </form>}
  </section>;
}

/** "Quanto tempo levou desta vez?" for a tracked routine. Optional; works without the timer. */
export function DurationQuestion({task, routine, history, request, finish, adjust}: {
  task: {id: string; title: string; minutes: number}; routine: {id: string; name: string; description: string};
  history: Observation[]; request: Request; finish: (message: string) => Promise<void>; adjust: ((minutes: number) => void) | null;
}) {
  const current = history.find(item => item.task_id === task.id);
  const previous = history.filter(item => item.task_id !== task.id && item.reported_minutes !== null).slice(0, 3);
  const [minutes, setMinutes] = useState(current?.reported_minutes ? String(current.reported_minutes) : '');
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState('');
  const [savedMinutes, setSavedMinutes] = useState<number | null>(null);
  async function save() {
    const value = Math.floor(Number(minutes));
    if (!value || value < 1 || saving) return;
    setSaving(true); setProblem('');
    try {await request(`/tasks/${task.id}/duration`, {minutes: value}, 'PUT'); setSavedMinutes(value);}
    catch (e) {setProblem(navigator.onLine ? (e as Error).message : 'Sem conexão. O valor continua aqui; enviar de novo não duplica.');}
    finally {setSaving(false);}
  }
  async function stopAsking() {
    setSaving(true); setProblem('');
    try {await request('/routines/' + routine.id, {name: routine.name, description: routine.description, track_duration: false}, 'PUT'); await finish('Não vamos mais perguntar nesta rotina. Você pode reativar ao editar a rotina.');}
    catch (e) {setProblem((e as Error).message);}
    finally {setSaving(false);}
  }
  if (savedMinutes !== null) return <div className="duration-question">
    <p>Registrado: {savedMinutes} min desta vez. A estimativa de {current?.estimate_minutes ?? task.minutes} min continua guardada como era.</p>
    <div className="intention-actions">
      {adjust && savedMinutes !== task.minutes && <button className="secondary" onClick={() => adjust(savedMinutes)}>Usar {savedMinutes} min na próxima vez</button>}
      <button className="next-step-alternative" onClick={() => void finish('')}>Continuar</button>
    </div>
  </div>;
  return <form className="duration-question" onSubmit={event => {event.preventDefault(); void save();}}>
    <label>Quanto tempo levou desta vez? <small>(opcional)</small><input type="number" inputMode="numeric" min={1} max={1440} value={minutes} onChange={event => setMinutes(event.target.value)} placeholder="minutos"/></label>
    <small>Duração prevista: {current?.estimate_minutes ?? task.minutes} min{current && current.focus_seconds > 0 ? ` · Tempo de foco medido: ${current.focus_minutes} min` : ''}</small>
    {previous.length > 0 && <small>Vezes anteriores: {previous.map(item => `${item.reported_minutes} min`).join(', ')}{previous.length < 3 ? ' (poucos registros, mostrados como estão)' : ''}</small>}
    {problem && <p className="ai-settings-error" role="alert">{problem}</p>}
    <div className="intention-actions">
      <button className="primary" disabled={saving || !minutes}>{problem ? 'Tentar novamente' : 'Salvar'}</button>
      <button type="button" className="secondary" disabled={saving} onClick={() => void finish('')}>Pular</button>
      <button type="button" className="next-step-alternative" disabled={saving} onClick={() => void stopAsking()}>Não perguntar mais nesta rotina</button>
    </div>
  </form>;
}

/** Capacity in the "Organizar dia" preview. Remove, reduce today's part or accept; discarding changes nothing. */
export function CapacitySummary<T extends Activity>({capacity, tasks, options, busy, replan}: {
  capacity: Capacity; tasks: T[]; options: PlanOptions; busy: boolean; replan: (options: PlanOptions) => void;
}) {
  const [reducing, setReducing] = useState<string | null>(null);
  const [part, setPart] = useState('');
  const title = (id: string) => tasks.find(task => task.id === id)?.title ?? 'Atividade';
  const until = clockText(capacity.window_end, capacity.timezone);
  const pauses = capacity.reserved_seconds - capacity.focus_seconds;
  return <div className="capacity" role="group" aria-label="Quanto cabe no dia">
    <p className="capacity-summary">
      Você tem cerca de {about(capacity.free_seconds)} livres até {until === '0h' ? 'o fim do dia' : until}.
      {capacity.items.length > 0 && <> As atividades com estimativa somam {spanText(capacity.focus_seconds)}{pauses > 0 ? ` (${spanText(capacity.reserved_seconds)} com pausas e preparo)` : ''}.</>}
      {capacity.unknown_count > 0 && <> Há {capacity.unknown_count === 1 ? '1 atividade' : `${capacity.unknown_count} atividades`} sem estimativa, fora desta conta.</>}
    </p>
    {capacity.overflow_count > 0 && <p className="fine-print">{capacity.overflow_count === 1 ? '1 atividade não cabe' : `${capacity.overflow_count} atividades não cabem`} em um intervalo contínuo de hoje. O maior intervalo livre tem {spanText(capacity.largest_gap_seconds)}. Você pode tirar, reduzir a parte de hoje ou aceitar assim.</p>}
    <ul className="capacity-items">{capacity.items.map(item => <li key={item.task_id} className={item.fits ? '' : 'overflow'}>
      <div><strong>{title(item.task_id)}</strong><span>{item.minutes_today < item.minutes ? `${item.minutes_today} min hoje de ${item.minutes} previstos` : `${item.minutes} min previstos`} · {item.fits ? `às ${clockText(item.scheduled_at, capacity.timezone)}` : 'não cabe hoje'}</span></div>
      {reducing === item.task_id ? <form className="capacity-reduce" onSubmit={event => {event.preventDefault(); const value = Math.floor(Number(part)); if (value >= 1 && value <= item.minutes) {setReducing(null); replan({...options, today_minutes: {...options.today_minutes, [item.task_id]: value}});}}}>
        <label>Minutos hoje<input type="number" inputMode="numeric" min={1} max={item.minutes} value={part} onChange={event => setPart(event.target.value)} autoFocus/></label>
        <button className="secondary" disabled={busy}>Aplicar</button><button type="button" className="next-step-alternative" onClick={() => setReducing(null)}>Cancelar</button>
      </form> : <div className="capacity-actions">
        <button type="button" className="next-step-alternative" disabled={busy} onClick={() => replan({...options, exclude_task_ids: [...options.exclude_task_ids, item.task_id]})}>Tirar de hoje</button>
        {item.minutes > 1 && <button type="button" className="next-step-alternative" disabled={busy} onClick={() => {setReducing(item.task_id); setPart(String(Math.max(1, Math.floor(item.minutes_today / 2))));}}>Reduzir a parte de hoje</button>}
      </div>}
    </li>)}</ul>
    {options.exclude_task_ids.length > 0 && <p className="fine-print">Fora de hoje: {options.exclude_task_ids.map(title).join(', ')}. <button type="button" className="next-step-alternative" disabled={busy} onClick={() => replan({exclude_task_ids: [], today_minutes: options.today_minutes})}>Trazer de volta</button></p>}
    <p className="fine-print">A duração total prevista de cada atividade não muda. Compromissos de horário fixo continuam onde estão.</p>
  </div>;
}
