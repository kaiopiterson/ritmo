'use client';

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import {SignupTerms,ExistingAccountTerms,type AccountTerms} from './account-terms';
import { InvitationReview } from './conversation-sharing';
import Conversations, { ConversationBar, activeConversation, type Conversation } from './conversations';
import {useConversationRecorder,RecordingBar} from './use-conversation-recorder';
import Ideas, { type Idea } from './ideas';
import Projects, { type Project, type TaskProject } from './projects';
import SessionContinuity from './session-continuity';
import AssistantSettings, { type AssistantSettingsValue } from './assistant-settings';
import { Activity, ArrowDown, ArrowRight, Bell, BookOpen, CalendarDays, Check, CheckCircle2, ChevronRight, Circle, Clock3, Coffee, Download, Edit3, Flame, Folder, Headphones, LayoutDashboard, Leaf, Lightbulb, ListTodo, LogOut, MessageSquare, Mic, MoreHorizontal, Pause, Play, Plus, Send, Settings2, Sparkles, Square, Target, Trash2, Volume2, X } from 'lucide-react';

type Task = { id: string; title: string; notes: string; category_id: string | null; routine_id: string | null; minutes: number; break_minutes: number; priority: number; scheduled_at: number | null; status: string; completed_at: number | null };
type Category = { id: string; name: string; color: string };
type Routine = { id: string; name: string; description: string };
type Timer = { task_id: string | null; phase: string; running: boolean; ends_at: number | null; remaining: number; version: number };
type FocusLog = { id: string; task_id: string; seconds: number; ended_at: number };
type Data = { account_terms:AccountTerms; user: { name: string; email: string }; conversations: Conversation[]; ideas: Idea[]; projects: Project[]; task_projects: TaskProject[]; tasks: Task[]; categories: Category[]; routines: Routine[]; timer: Timer; logs: FocusLog[]; total_focus_seconds: number; server_time: number; ai_provider: string; assistant_messages: Chat[]; assistant_settings: AssistantSettingsValue };
type Change = { action: string; task_id: string; title: string; values?: Partial<Task> };
type Proposal = { id: string; summary: string; changes: Change[]; expires: number };
type Chat = { role: 'user' | 'assistant'; content: string };

type Speech = { lang: string; continuous: boolean; interimResults: boolean; onresult: ((e: { results: { [index: number]: { [index: number]: { transcript: string } } } }) => void) | null; onend: (() => void) | null; onerror: (() => void) | null; start: () => void; stop: () => void };
type SpeechWindow = Window & { SpeechRecognition?: new () => Speech; webkitSpeechRecognition?: new () => Speech };

const dateKey = (s: number) => new Date(s * 1000).toLocaleDateString('en-CA');
const timeText = (s: number | null) => s ? new Date(s * 1000).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : 'Sem horário';
const dateText = (s: number | null) => s ? new Date(s * 1000).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : 'Sem horário';
const toInput = (s: number | null) => s ? new Date(s * 1000 - new Date(s * 1000).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : '';
const duration = (s: number) => s >= 3600 ? `${Math.floor(s / 3600)}h ${Math.floor(s % 3600 / 60)}min` : `${Math.floor(s / 60)}min`;

async function api(path: string, body?: unknown, method = 'POST') {
  const res = await fetch('/api' + path, { method: body === undefined ? 'GET' : method, credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json', 'X-Ritmo-Client': 'web' }, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
  const result = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error(typeof result.detail === 'string' ? result.detail : 'Confira os campos e tente novamente.') as Error & { status: number; aiCode?: string };
    error.status = res.status;
    error.aiCode = res.headers.get('X-Ritmo-AI-Error') || undefined;
    throw error;
  }
  return result;
}

export default function Home() {
  const [data, setData] = useState<Data | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [aiFailure, setAiFailure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState('overview');
  const [pendingInvitation, setPendingInvitation] = useState('');
  const [conversationToOpen, setConversationToOpen] = useState<string | null>(null);
  const reconciledConversation = useRef('');
  const [projectToOpen, setProjectToOpen] = useState<string | null>(null);
  const [filter, setFilter] = useState('today');
  const [routineFilter, setRoutineFilter] = useState('');
  const [query, setQuery] = useState('');
  const [taskModal, setTaskModal] = useState<Task | 'new' | null>(null);
  const [collectionModal, setCollectionModal] = useState<{ type: 'categories' | 'routines'; item?: Category | Routine } | null>(null);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [now, setNow] = useState(Date.now() / 1000);
  const offset = useRef(0);
  const [chat, setChat] = useState<Chat[]>([{ role: 'assistant', content: 'Olá! Vamos encontrar um bom ritmo para o seu dia? Posso ajudar a escolher um próximo passo e pensar em um plano possível para hoje.' }]);
  const [message, setMessage] = useState('');
  const [aiConsent, setAiConsent] = useState(false);
  const [assistantSettingsOpen, setAssistantSettingsOpen] = useState(false);
  const [speak, setSpeak] = useState(false);
  const [listening, setListening] = useState(false);
  const speech = useRef<Speech | null>(null);

  const [notifications, setNotifications] = useState(false);
  const notified = useRef(new Set<string>());
  const chatEnd = useRef<HTMLDivElement>(null);
  const chatSyncLocked = useRef(false);
  const sessionOwner = useRef<string | null>(null);
  const refreshGeneration = useRef(0);
  const loggingOut = useRef(false);

  const refresh = useCallback(async () => {
    if (loggingOut.current) return;
    const generation = ++refreshGeneration.current;
    try {
      const value: Data = await api('/state');
      if (generation !== refreshGeneration.current || loggingOut.current) return;
      offset.current = value.server_time - Date.now() / 1000;
      const messages: Chat[] = value.assistant_messages.length ? value.assistant_messages : [{ role: 'assistant', content: 'Olá! Vamos encontrar um bom ritmo para o seu dia? Posso ajudar a escolher um próximo passo e pensar em um plano possível para hoje.' }];
      if (sessionOwner.current !== value.user.email) {
        sessionOwner.current = value.user.email;
        setChat(messages); setProjectToOpen(null); setConversationToOpen(null); setAiConsent(false); setAssistantSettingsOpen(false); setProposal(null);
      } else if (!chatSyncLocked.current) { setChat(messages); }
      setData(value);
    } catch (e) {
      if (generation !== refreshGeneration.current || loggingOut.current) return;
      if ((e as Error & { status?: number }).status === 401) { setData(null); }
      else { setError('Não foi possível sincronizar. Confira sua conexão.'); }
    } finally { if (generation === refreshGeneration.current) setLoading(false); }
  }, []);

  const recorder=useConversationRecorder(data?.user.email??null,data?.conversations??[],api,refresh);
  useEffect(()=>{if(recorder.active){speech.current?.stop();window.speechSynthesis?.cancel();setSpeak(false);setListening(false);}},[recorder.active?.conversationId]);

  async function logout() {
    loggingOut.current = true;
    refreshGeneration.current++;
    try {
      await recorder.stop();
      await api('/auth/logout', {});
      setData(null); setChat([]); setProposal(null); setAiConsent(false);
      sessionOwner.current = null;
      speech.current?.stop(); window.speechSynthesis?.cancel();
    } finally { loggingOut.current = false; }
  }

  useEffect(() => {
    const parameters = new URLSearchParams(window.location.hash.slice(1));
    const token = parameters.get('convite');
    if (token) {
      setPendingInvitation(token);
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const poll = setInterval(() => { if (document.visibilityState === 'visible') void refresh(); }, 8000);
    const tick = setInterval(() => setNow(Date.now() / 1000 + offset.current), 1000);
    const visible = () => { if (document.visibilityState === 'visible') void refresh(); };
    document.addEventListener('visibilitychange', visible);
    const online = () => void refresh();
    window.addEventListener('online', online);


    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
    return () => { clearInterval(poll); clearInterval(tick); document.removeEventListener('visibilitychange', visible); window.removeEventListener('online', online); speech.current?.stop(); };
  }, [refresh]);

  useEffect(() => {
    if (view === 'conversations') { speech.current?.stop(); window.speechSynthesis?.cancel(); setSpeak(false); setListening(false); setAssistantSettingsOpen(false); setAiConsent(false); }
  }, [view]);

  useEffect(() => {
    const expired = data?.conversations.find(item => item.status === 'running' && item.turn_ends_at !== null && item.turn_ends_at <= now);
    if (expired) {
      const key = expired.id + ':' + expired.turn_number + ':' + expired.version;
      if (reconciledConversation.current !== key) { reconciledConversation.current = key; void refresh(); }
    }
  }, [data, now, refresh]);

  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [chat]);

  useEffect(() => {
    if (!data || !notifications || !('Notification' in window) || Notification.permission !== 'granted') return;
    const notify = (id: string, title: string, body: string) => {
      if (notified.current.has(id)) return;
      notified.current.add(id);
      void navigator.serviceWorker.ready.then(reg => reg.showNotification(title, { body, icon: '/icon-192.png', tag: id }));
    };
    data.conversations.filter(item => item.status === 'awaiting_switch').forEach(item => notify('conversation-turn:' + item.id + ':' + item.turn_number, 'Conversa: turno finalizado', 'Abra o Ritmo para passar a vez quando estiverem prontos.'));
    data.tasks.filter(t => t.status === 'pending' && t.scheduled_at && t.scheduled_at <= now && t.scheduled_at > now - 60).forEach(t => notify(t.id + t.scheduled_at, 'Hora da sua atividade', t.title));
    if (data.timer.running && data.timer.ends_at && data.timer.ends_at <= now) {
      notify('timer' + data.timer.ends_at, data.timer.phase === 'focus' ? 'Uma pausa para recarregar' : 'Pausa concluída', data.timer.phase === 'focus' ? 'Seu bloco de foco terminou. Respire um pouco.' : 'Pronto para o próximo ciclo?');
      void refresh();
    }
  }, [data, now, notifications, refresh]);

  async function run(fn: () => Promise<void>) {
    setBusy(true); setError(''); setAiFailure(false);
    try { await fn(); } catch (e) { setError((e as Error).message); setAiFailure(!!(e as Error & { aiCode?: string }).aiCode); } finally { setBusy(false); }
  }
  const action = (task: Task, kind: string) => run(async () => {
    if (kind === 'start' && data && activeConversation(data.conversations)) throw new Error('Encerre a conversa a dois antes de iniciar um bloco de foco. Nenhuma sessão foi interrompida.');
    setProposal(await api(`/tasks/${task.id}/proposal`, { action: kind }));
  });
  const plan = () => run(async () => setProposal(await api('/plan', {})));
  const timerAction = (kind: string) => run(async () => { await api('/timer', { action: kind, version: data!.timer.version }); await refresh(); });

  async function sendChat(e?: FormEvent, text?: string) {
    e?.preventDefault();
    const value = (text ?? message).trim();
    if (!value || busy) return;
    chatSyncLocked.current = true;
    let success = false;
    setMessage('');
    setChat(c => [...c, { role: 'user', content: value }]);
    await run(async () => {
      const result = await api('/assistant', { message: value, use_ai: aiConsent });
      setChat(c => [...c, { role: 'assistant', content: result.reply }]);
      if (result.proposal) setProposal(result.proposal);
      if (speak && 'speechSynthesis' in window) { const utterance = new SpeechSynthesisUtterance(result.reply); utterance.lang = 'pt-BR'; window.speechSynthesis.speak(utterance); }
      success = true;
    });
    chatSyncLocked.current = false;
    if (success) await refresh();
    else setMessage(value);
  }

  function startVoice() {
    if(recorder.active){setError('Pare a gravação da conversa antes de usar o ditado do assistente.');return;}
    if (listening) { speech.current?.stop(); return; }
    const Constructor = (window as SpeechWindow).SpeechRecognition || (window as SpeechWindow).webkitSpeechRecognition;
    if (!Constructor) { setError('Reconhecimento de voz indisponível neste navegador. Use texto ou tente Chrome/Edge.'); return; }
    const recognition = new Constructor();
    recognition.lang = 'pt-BR'; recognition.continuous = false; recognition.interimResults = false;
    recognition.onresult = e => setMessage(e.results[0][0].transcript);
    recognition.onend = () => setListening(false);
    recognition.onerror = () => { setListening(false); setError('Não foi possível ouvir. Confira a permissão do microfone.'); };
    speech.current = recognition;
    recognition.start(); setListening(true);
  }

  if (loading) return <div className="loading"><Brand /><p>Preparando o seu espaço…</p></div>;
  if (!data) return <Auth invitationPending={!!pendingInvitation} error={error} busy={busy} submit={(path, body) => run(async () => { await api(path, body); await refresh(); })} />;
  if (!data.account_terms.accepted) return <ExistingAccountTerms policy={data.account_terms} busy={busy} error={error} accept={()=>void run(async()=>{await api('/account/terms',{version:data.account_terms.version});await refresh();})}/>;

  const today = dateKey(now);
  const pending = data.tasks.filter(t => t.status === 'pending');
  const todayTasks = data.tasks.filter(t => !t.scheduled_at || dateKey(t.scheduled_at) === today);
  const completed = data.tasks.filter(t => t.status === 'done' && t.completed_at && dateKey(t.completed_at) === today);
  const todayFocus = data.logs.filter(l => dateKey(l.ended_at) === today).reduce((a, l) => a + l.seconds, 0);
  const shownTasks = data.tasks.filter(t => {
    if (filter === 'done') return t.status === 'done';
    return t.status === 'pending' && (filter === 'all' || !t.scheduled_at || dateKey(t.scheduled_at) === today);
  }).filter(t => (!routineFilter || t.routine_id === routineFilter) && t.title.toLowerCase().includes(query.toLowerCase())).sort((a, b) => (a.scheduled_at ?? Infinity) - (b.scheduled_at ?? Infinity) || a.priority - b.priority);
  const ongoingConversation = activeConversation(data.conversations);
  const activeTask = data.tasks.find(t => t.id === data.timer.task_id);
  const remaining = data.timer.running && data.timer.ends_at ? Math.max(0, data.timer.ends_at - now) : data.timer.remaining;
  const timerText = `${Math.floor(remaining / 60).toString().padStart(2, '0')}:${Math.floor(remaining % 60).toString().padStart(2, '0')}`;
  const progress = todayTasks.length ? Math.round(completed.length / Math.max(todayTasks.length, completed.length) * 100) : 0;
  const nav = [{ id: 'overview', label: 'Meu dia', icon: LayoutDashboard }, { id: 'ideas', label: 'Minhas ideias', icon: Lightbulb }, { id: 'projects', label: 'Meus projetos', icon: BookOpen }, { id: 'routines', label: 'Minhas rotinas', icon: CalendarDays }, { id: 'categories', label: 'Categorias', icon: Folder }, { id: 'history', label: 'Meu progresso', icon: Activity }, { id: 'conversations', label: 'Conversa a dois', icon: MessageSquare }];

  return <div className={data.timer.phase !== 'idle' || ongoingConversation ? 'app-shell session-active' : 'app-shell'}>
    <aside className="sidebar">
      <Brand /><div className="workspace-label">SEU ESPAÇO PESSOAL</div>
      <nav>{nav.map(n => <button key={n.id} aria-label={n.label} className={view === n.id ? 'nav-item selected' : 'nav-item'} onClick={() => setView(n.id)}><n.icon size={19} /><span>{n.label}</span>{n.id === 'overview' && <small>{pending.length}</small>}</button>)}</nav>
      <div className="sidebar-tip"><div className="tip-icon"><Leaf size={23} /></div><h3>Consistência, sem pressa.</h3><p>Pequenos passos também<br />levam você mais longe.</p><span>Um dia de cada vez <ArrowRight size={14} /></span></div>
      <div className="sidebar-bottom"><button className="nav-item" onClick={() => run(async () => { if (!('Notification' in window)) throw new Error('Notificações indisponíveis.'); const permission = await Notification.requestPermission(); setNotifications(permission === 'granted'); if (permission !== 'granted') throw new Error('Permita notificações nas configurações do navegador.'); })}><Bell size={18} />{notifications ? 'Lembretes ativados' : 'Ativar lembretes'}</button><div className="profile"><span className="avatar">{data.user.name[0].toUpperCase()}</span><div><strong>{data.user.name}</strong><small>Seu espaço, seu ritmo</small></div><button className="icon-button" aria-label="Sair" onClick={() => run(logout)}><LogOut size={17} /></button></div></div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="breadcrumb">Meu espaço <ChevronRight size={14} /> <span>{nav.find(n => n.id === view)?.label}</span></div><div className="topbar-right"><span className="sync-dot" /> Sincronização a cada 8s <span className="topbar-divider" /><button className="icon-button" aria-label="Atualizar dados" onClick={() => void refresh()}><Settings2 size={18} /></button></div></header>
      {error && <div className="error-banner" role="alert"><span>{error}</span><div className="error-actions">{aiFailure && <button className="review-ai-button" onClick={() => { setAssistantSettingsOpen(true); setError(''); }}>Revisar minha IA</button>}<button aria-label="Fechar aviso" onClick={() => setError('')}><X size={16} /></button></div></div>}
      <div className="page-content">
        <div className="page-heading"><div><div className="eyebrow"><span />{new Date(now * 1000).toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' })}</div><h1>{view === 'overview' ? `Seu dia, com intenção.` : view === 'conversations' ? 'Um espaço para escutar.' : view === 'ideas' ? 'Espaço para possibilidades.' : view === 'projects' ? 'Um próximo passo possível.' : view === 'routines' ? 'Encontre a sua rotina.' : view === 'categories' ? 'Cada coisa em seu lugar.' : 'Cada passo conta.'}</h1><p>{view === 'overview' ? `Olá, ${data.user.name.split(' ')[0]}. Abra espaço para o que importa hoje.` : 'Organize o presente e acompanhe a sua evolução.'}</p></div>{view !== 'ideas' && view !== 'conversations' && view !== 'projects' && <button className="primary" onClick={() => setTaskModal('new')}><Plus size={18} />Nova atividade</button>}</div>

        {view !== 'conversations' && view !== 'projects' && view !== 'ideas' && <div className="stats-grid">
          <div className="stat"><span className="stat-icon sage"><ListTodo size={20} /></span><div><span>Atividades para hoje</span><strong>{todayTasks.filter(t => t.status === 'pending').length}<small> no seu ritmo</small></strong></div></div>
          <div className="stat"><span className="stat-icon peach"><Target size={20} /></span><div><span>Tempo de foco hoje</span><strong>{duration(todayFocus)}<small> de presença</small></strong></div></div>
          <div className="stat"><span className="stat-icon lavender"><CheckCircle2 size={20} /></span><div><span>Atividades concluídas</span><strong>{completed.length}<small> pequenas conquistas</small></strong></div></div>
        </div>}

        {view === 'overview' && data.projects.length > 0 && <div className="project-resume-entry"><div><strong>De onde você quer continuar?</strong><p>Seu projeto pode recomeçar por um pequeno passo.</p></div><button className="secondary" onClick={() => setView('projects')}>Retomar um projeto<ArrowRight size={15} /></button></div>}
        <div className={view === 'conversations' ? 'content-grid conversation-layout' : 'content-grid'}>
          <section className="left-column">
            {view === 'conversations' && <Conversations key={data.user.email} items={data.conversations} now={now} busy={busy} request={api} perform={run} refresh={refresh} initialId={conversationToOpen} recorder={recorder} />}
            {view === 'ideas' && <Ideas key={data.user.email} ideas={data.ideas} busy={busy} request={api} perform={run} refresh={refresh} openProject={id => { setProjectToOpen(id); setView('projects'); }} />}
            {view === 'projects' && <Projects initialProjectId={projectToOpen} key={data.user.email} projects={data.projects} tasks={data.tasks} links={data.task_projects} busy={busy} request={api} perform={run} refresh={refresh} start={id => { const task = data.tasks.find(t => t.id === id); if (task) void action(task, 'start'); }} />}
            {view === 'overview' && <><div className="focus-card"><div className="focus-top"><span className="section-kicker"><Headphones size={17} /> MOMENTO DE FOCO</span><span className="pill">{data.timer.phase === 'break' ? 'Pausa' : data.timer.running ? 'Em andamento' : data.timer.phase === 'ready' ? 'Ciclo concluído' : data.timer.phase === 'focus' ? 'Pausado' : 'Pomodoro · 30 / 5'}</span></div><div className="focus-body"><div className="focus-copy"><h2>{data.timer.phase === 'break' ? 'Respire. Você merece.' : activeTask?.title || 'Uma coisa de cada vez.'}</h2><p>{activeTask ? data.timer.phase === 'ready' ? 'Sua pausa terminou. Continue quando estiver pronto.' : `${activeTask.minutes} minutos de foco · ${activeTask.break_minutes} de pausa` : 'Escolha uma atividade e dê o primeiro passo.'}</p>{data.timer.phase === 'idle' ? <button disabled={busy || !pending.length} className="focus-button" onClick={() => pending[0] && action(pending[0], 'start')}><Play size={15} fill="currentColor" />Começar a focar</button> : <div className="timer-actions"><button className="focus-button" disabled={busy} onClick={() => timerAction(data.timer.phase === 'ready' ? 'next' : data.timer.running ? 'pause' : 'resume')}>{data.timer.running ? <Pause size={15} /> : <Play size={15} />}{data.timer.phase === 'ready' ? 'Próximo ciclo' : data.timer.running ? 'Pausar' : 'Continuar'}</button><button disabled={busy} className="focus-stop" aria-label="Encerrar timer e salvar tempo" onClick={() => timerAction('stop')}><Square size={15} /></button></div>}</div><div className="timer-ring"><svg viewBox="0 0 150 150" aria-hidden="true"><circle cx="75" cy="75" r="66" className="ring-track" /><circle cx="75" cy="75" r="66" className="ring-fill" strokeDasharray="415" strokeDashoffset={415 * (1 - (data.timer.phase === 'idle' ? 1 : remaining / ((data.timer.phase === 'break' ? activeTask?.break_minutes || 5 : activeTask?.minutes || 30) * 60)))} /></svg><div><strong>{data.timer.phase === 'idle' ? '30:00' : timerText}</strong><span>{data.timer.phase === 'break' ? 'DESCANSE' : data.timer.phase === 'ready' ? 'RECARREGADO' : 'CONCENTRAÇÃO'}</span></div></div></div><div className="focus-footer"><Leaf size={14} /><span>Foco é estar aqui. Pausas também fazem parte.</span><span className="focus-dots">● ○ ○ ○</span></div></div>
            <div className="task-panel"><div className="section-heading"><div><h2>Sua agenda <span>{pending.length}</span></h2><p>Um passo de cada vez, uma tarefa por vez.</p></div><button className="subtle-button" disabled={busy} onClick={plan}><Sparkles size={15} />Organizar dia</button></div><div className="task-toolbar"><div className="tabs">{[{ id: 'today', name: 'Hoje' }, { id: 'all', name: 'Todas' }, { id: 'done', name: 'Concluídas' }].map(t => <button key={t.id} className={filter === t.id ? 'active' : ''} onClick={() => setFilter(t.id)}>{t.name}</button>)}</div><select aria-label="Filtrar por rotina" value={routineFilter} onChange={e => setRoutineFilter(e.target.value)}><option value="">Todas as rotinas</option>{data.routines.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select></div><input className="task-search" placeholder="Buscar uma atividade…" aria-label="Buscar atividade" value={query} onChange={e => setQuery(e.target.value)} />
              <div className="task-list">{shownTasks.length ? shownTasks.map(task => { const category = data.categories.find(c => c.id === task.category_id); return <article className={`task-row ${task.status === 'done' ? 'done' : ''}`} key={task.id}><button className="task-check" disabled={busy || task.status === 'done'} aria-label={`Concluir ${task.title}`} onClick={() => action(task, 'complete')}>{task.status === 'done' ? <CheckCircle2 size={22} /> : <Circle size={22} />}</button><div className="task-info"><h3>{task.title}</h3><div className="task-meta"><span><Clock3 size={12} />{filter === 'all' ? dateText(task.scheduled_at) : timeText(task.scheduled_at)}</span><span>{task.minutes} min</span>{category && <span className="category-chip" style={{ color: category.color }}><i style={{ background: category.color }} />{category.name}</span>}{task.priority === 1 && <span className="priority-label">Prioridade alta</span>}</div></div><div className="row-actions">{task.status !== 'done' && <><button className="icon-button" disabled={busy} title="Iniciar foco" aria-label={`Iniciar ${task.title}`} onClick={() => action(task, 'start')}><Play size={16} /></button><button className="icon-button extra-action" disabled={busy} title="Adiar 30 minutos" aria-label={`Adiar ${task.title}`} onClick={() => action(task, 'postpone')}><ArrowDown size={16} /></button><button className="icon-button" title="Editar atividade" aria-label={`Editar ${task.title}`} onClick={() => setTaskModal(task)}><Edit3 size={15} /></button></>}<button className="icon-button extra-action" disabled={busy} title="Excluir atividade" aria-label={`Excluir ${task.title}`} onClick={() => action(task, 'delete')}><Trash2 size={15} /></button></div></article>; }) : <div className="empty-state"><Leaf size={30} /><h3>{filter === 'done' ? 'Suas conquistas aparecerão aqui.' : 'Um espaço para começar.'}</h3><p>{filter === 'done' ? 'Conclua uma atividade e celebre seu progresso.' : 'Adicione uma atividade para dar ritmo ao seu dia.'}</p>{filter !== 'done' && <button className="subtle-button" onClick={() => setTaskModal('new')}><Plus size={16} />Criar primeira atividade</button>}</div>}</div><button className="add-task" onClick={() => setTaskModal('new')}><Plus size={17} />Adicionar atividade</button></div></>}

            {(view === 'routines' || view === 'categories') && <section className="collection-panel"><div className="section-heading"><div><h2>{view === 'routines' ? 'Minhas rotinas' : 'Categorias'}</h2><p>{view === 'routines' ? 'Agrupe atividades em rotinas que fazem sentido para você.' : 'Organize as áreas da sua vida.'}</p></div><button className="subtle-button" onClick={() => setCollectionModal({ type: view })}><Plus size={16} />Criar</button></div><div className="collection-grid">{(view === 'routines' ? data.routines : data.categories).map(item => <div className="collection-card" key={item.id}><div className="collection-icon" style={{ color: 'color' in item ? item.color : '#244e3e' }}>{view === 'routines' ? <CalendarDays size={24} /> : <Folder size={24} />}<button className="icon-button" aria-label={`Editar ${item.name}`} onClick={() => setCollectionModal({ type: view as 'routines' | 'categories', item })}><Edit3 size={15} /></button></div><h3>{item.name}</h3><p>{'description' in item ? item.description || 'Uma rotina para cultivar.' : 'Uma área para cuidar.'}</p><span>{data.tasks.filter(t => view === 'routines' ? t.routine_id === item.id : t.category_id === item.id).length} atividades</span>{view === 'routines' && <button className="subtle-button" onClick={() => { setRoutineFilter(item.id); setFilter('all'); setView('overview'); }}>Ver atividades <ArrowRight size={14} /></button>}</div>)}</div>{!(view === 'routines' ? data.routines : data.categories).length && <div className="empty-state"><BookOpen size={30} /><h3>Construa o seu espaço.</h3><p>Crie {view === 'routines' ? 'sua primeira rotina' : 'sua primeira categoria'} para começar.</p></div>}<p className="fine-print">Rotinas são grupos manuais de atividades. Recorrência automática ficará para uma próxima versão.</p></section>}

            {view === 'history' && <section className="history-panel"><div className="section-heading"><div><h2>Seu progresso na semana</h2><p>{duration(data.total_focus_seconds)} de foco registrado no total.</p></div><Flame size={22} /></div><div className="week-chart">{Array.from({ length: 7 }, (_, i) => { const day = new Date(now * 1000); day.setDate(day.getDate() - 6 + i); const key = dateKey(day.getTime() / 1000); const total = data.logs.filter(l => dateKey(l.ended_at) === key).reduce((a, l) => a + l.seconds, 0); const max = Math.max(3600, ...data.logs.map(l => data.logs.filter(x => dateKey(x.ended_at) === dateKey(l.ended_at)).reduce((a, x) => a + x.seconds, 0))); return <div className="chart-column" key={key}><span>{duration(total)}</span><div className="bar-track"><div style={{ height: `${Math.max(2, total / max * 100)}%` }} /></div><small>{day.toLocaleDateString('pt-BR', { weekday: 'short' })}</small></div>; })}</div><h3 className="history-title">Sessões recentes</h3>{data.logs.slice(0, 30).map(l => <div className="history-row" key={l.id}><span className="stat-icon sage"><Headphones size={17} /></span><div><strong>{data.tasks.find(t => t.id === l.task_id)?.title || 'Atividade removida'}</strong><small>{dateText(l.ended_at)}</small></div><span>{duration(l.seconds)}</span></div>)}{!data.logs.length && <div className="empty-state"><Target size={30} /><h3>Seu progresso começa com um foco.</h3><p>O tempo será registrado ao encerrar ou terminar um bloco.</p></div>}<p className="fine-print">Gráfico calculado no fuso do dispositivo. Até 500 sessões recentes; o total inclui todo o histórico.</p></section>}
          </section>

          {view !== 'conversations' && <aside className="right-column"><section className="assistant-card"><div className="assistant-heading"><span className="assistant-icon"><Sparkles size={20} /></span><div><h2>Seu assistente</h2><p><span className="sync-dot" />{data.ai_provider === 'local' ? 'Comandos locais' : data.ai_provider === 'groq' ? (data.assistant_settings.connection.configured ? 'IA do Ritmo · Groq' : 'IA aguardando ativação') : 'IA da plataforma'}</p></div><button className="icon-button ai-config-button" aria-label="Configurar minha IA" title="Ajustar contexto da IA do Ritmo" onClick={() => setAssistantSettingsOpen(true)}><Settings2 size={18} /></button><span className="beta-label">RITMO AI</span></div><div className="ai-connect-entry"><div><strong>Contexto preparado para sua IA</strong><p>Sem conta ou chave pessoal. Contexto já preparado.</p></div><button onClick={() => setAssistantSettingsOpen(true)}>Minha IA</button></div>{data.assistant_settings.goal && <div className="ai-context-summary">Seu objetivo: {data.assistant_settings.goal.length > 120 ? data.assistant_settings.goal.slice(0, 120) + '…' : data.assistant_settings.goal}</div>}<div className="chat-body" aria-live="polite">{chat.map((turn, i) => <div key={i} className={`chat-message ${turn.role}`}><span>{turn.content}</span></div>)}{busy && <small className="chat-thinking">Preparando…</small>}<div ref={chatEnd} /></div><div className="chat-suggestions"><button disabled={busy} onClick={() => void sendChat(undefined, 'Sugira um próximo passo possível para hoje, sem alterar minha agenda.')}><Sparkles size={13} />Sugerir próximo passo</button><button onClick={() => setMessage('Como posso começar a atividade ')}><Play size={12} />Como começar?</button></div>{data.ai_provider !== 'local' && <label className="ai-consent"><input type="checkbox" checked={aiConsent} onChange={e => setAiConsent(e.target.checked)} />Autorizo enviar meu objetivo, preferências, rotinas, projetos, tarefas, timer, resumo de produtividade e conversa à Groq.</label>}<form className="chat-input" onSubmit={sendChat}><input aria-label="Mensagem ao assistente" placeholder={listening ? 'Estou ouvindo…' : 'O que vamos fazer hoje?'} value={message} onChange={e => setMessage(e.target.value)} maxLength={2000} /><button type="button" className={listening ? 'icon-button recording' : 'icon-button'} aria-label={listening ? 'Parar gravação' : 'Usar microfone'} disabled={!!recorder.active} onClick={startVoice}><Mic size={17} /></button><button className="send-button" disabled={busy || !message.trim()} aria-label="Enviar mensagem"><ArrowRight size={17} /></button></form><div className="assistant-footer"><span>A IA sugere. Você age pelos botões.</span><button className={speak ? 'icon-button enabled' : 'icon-button'} aria-label={speak ? 'Desativar leitura de voz' : 'Ler respostas em voz alta'} disabled={!!recorder.active} onClick={() => setSpeak(!speak)}><Volume2 size={14} /></button></div><div className="assistant-context-hint"><button className="assistant-settings-link" onClick={() => setAssistantSettingsOpen(true)}>Seu contexto e a IA do Ritmo</button></div><p className="voice-note">O microfone usa o serviço de voz do navegador e pode enviar áudio ao fornecedor. Revise o texto antes de enviar.</p></section>
            <section className="daily-progress"><div><h3>Pequenas vitórias</h3><span className="progress-flower"><Leaf size={22} /></span></div><p>Cada atividade concluída é um passo<br />na direção que você escolheu.</p><div className="progress-label"><span>Seu progresso de hoje</span><strong>{progress}%</strong></div><div className="progress-track"><div style={{ width: progress + '%' }} /></div><small>{completed.length} atividade{completed.length !== 1 ? 's' : ''} concluída{completed.length !== 1 ? 's' : ''} hoje</small></section>
            <div className="pause-note"><Coffee size={20} /><p>Uma pausa agora pode ser<br />o seu próximo grande passo.</p></div>
          </aside>}
        </div><footer className="page-footer"><span><Activity size={13} /> Menos pressa. Mais presença.</span><span>Feito para acompanhar o seu ritmo.</span></footer>
      </div>
    </main>

    {!ongoingConversation && <SessionContinuity phase={data.timer.phase} running={data.timer.running} title={activeTask?.title || 'Sua sessão'} time={timerText} busy={busy} control={kind => void timerAction(kind)} returnToFocus={() => { setView('overview'); window.scrollTo({ top: 0, behavior: 'smooth' }); }} />}
    <RecordingBar recorder={recorder} open={id=>{setConversationToOpen(id);setView('conversations');}}/>
    {ongoingConversation && <ConversationBar item={ongoingConversation} now={now} busy={busy} open={() => { setConversationToOpen(ongoingConversation.id); setView('conversations'); window.scrollTo({ top: 0, behavior: 'smooth' }); }} control={kind => void run(()=>recorder.control(ongoingConversation,kind))} />}
    {pendingInvitation && <InvitationReview token={pendingInvitation} accountName={data.user.name} request={api} close={() => setPendingInvitation('')} accepted={async id => { setPendingInvitation(''); await refresh(); setConversationToOpen(id); setView('conversations'); }} />}
    <AssistantSettings open={assistantSettingsOpen} value={data.assistant_settings} close={() => setAssistantSettingsOpen(false)} saved={async () => { setAiConsent(false); await refresh(); }} />
    {taskModal && <TaskForm task={taskModal === 'new' ? null : taskModal} data={data} busy={busy} close={() => setTaskModal(null)} submit={body => run(async () => { if (taskModal === 'new') await api('/tasks', body); else setProposal(await api(`/tasks/${taskModal.id}/edit-proposal`, body)); setTaskModal(null); await refresh(); })} />}
    {collectionModal && <Modal title={collectionModal.item ? 'Editar ' + (collectionModal.type === 'routines' ? 'rotina' : 'categoria') : 'Criar ' + (collectionModal.type === 'routines' ? 'rotina' : 'categoria')} close={() => setCollectionModal(null)}><form onSubmit={e => { e.preventDefault(); const fd = new FormData(e.currentTarget); void run(async () => { const body = collectionModal.type === 'routines' ? { name: fd.get('name'), description: fd.get('description') } : { name: fd.get('name'), color: fd.get('color') }; await api('/' + collectionModal.type + (collectionModal.item ? '/' + collectionModal.item.id : ''), body, collectionModal.item ? 'PUT' : 'POST'); setCollectionModal(null); await refresh(); }); }}><label>Nome<input autoFocus name="name" required maxLength={80} defaultValue={collectionModal.item?.name} /></label>{collectionModal.type === 'routines' ? <label>Descrição<textarea name="description" maxLength={1000} defaultValue={collectionModal.item && 'description' in collectionModal.item ? collectionModal.item.description : ''} /></label> : <label>Cor<input type="color" name="color" defaultValue={collectionModal.item && 'color' in collectionModal.item ? collectionModal.item.color : '#658a76'} /></label>}<div className="form-actions"><button type="button" className="secondary" onClick={() => setCollectionModal(null)}>Cancelar</button><button disabled={busy} className="primary">Salvar</button></div></form></Modal>}
    {proposal && <Modal title="Vamos confirmar?" close={() => setProposal(null)}><p className="proposal-intro">{proposal.summary}</p><div className="proposal-changes">{proposal.changes.map((c, i) => { const before = data.tasks.find(t => t.id === c.task_id); return <div className="proposal-change" key={i}><strong>{c.title}</strong>{c.action === 'edit' ? <><p>{dateText(before?.scheduled_at ?? null)} <ArrowRight size={13} /> {dateText(c.values && "scheduled_at" in c.values ? c.values.scheduled_at ?? null : before?.scheduled_at ?? null)}</p>{c.values?.title && <small>Novo título: {c.values.title} · {c.values.minutes} min de foco / {c.values.break_minutes} min de pausa · prioridade {c.values.priority}<br />Categoria: {data.categories.find(x => x.id === c.values?.category_id)?.name || 'Sem categoria'} · Rotina: {data.routines.find(x => x.id === c.values?.routine_id)?.name || 'Sem rotina'}<br />{c.values.notes}</small>}</> : <p>{c.action === 'start' ? `Iniciar ${before?.minutes} minutos de foco` : c.action === 'complete' ? 'Marcar como concluída e salvar o foco em andamento' : 'Remover da agenda e preservar o tempo registrado'}</p>}</div>; })}</div><p className="fine-print">Válida por 10 minutos. Se sua agenda mudar, você precisará revisar uma nova proposta.</p><div className="form-actions"><button className="secondary" onClick={() => setProposal(null)}>Cancelar</button><button className="primary" disabled={busy} onClick={() => run(async () => { await api(`/proposals/${proposal.id}/confirm`, {}); setProposal(null); await refresh(); })}><Check size={17} />Confirmar alterações</button></div></Modal>}
    {busy && <div className="busy-indicator" role="status">Salvando seu ritmo…</div>}
  </div>;
}

function Brand() { return <div className="brand"><span><i /><i /><i /><i /></span>ritmo<span className="brand-period">.</span></div>; }

function Auth({ error, busy, submit, invitationPending }: { invitationPending?: boolean; error: string; busy: boolean; submit: (path: string, body: unknown) => Promise<void> }) {
  const [register, setRegister] = useState(false);
  return <div className="auth-page"><section className="auth-story"><Brand /><span className="auth-eyebrow">UM POUCO MAIS DE PRESENÇA</span><h1>O seu tempo.<br />O seu ritmo.</h1><p>Organize o que importa, encontre seu foco<br />e crie espaço para respirar.</p><div className="auth-orbit"><div /><div /><div /><Leaf size={50} /></div><span className="auth-caption">Pequenos passos. Dias com mais intenção.</span></section><section className="auth-form"><div><div className="auth-mobile-brand"><Brand /></div><span className="eyebrow">BEM-VINDO AO SEU ESPAÇO</span><h2>{register ? 'Comece um novo ritmo.' : 'Bom ter você por aqui.'}</h2><p>{invitationPending ? 'Você recebeu um convite. Entre com sua própria conta ou crie uma para revisar e aceitar.' : register ? 'Crie sua conta e cuide do seu tempo.' : 'Entre para continuar de onde parou.'}</p>{error && <div role="alert" className="auth-error">{error}</div>}<form onSubmit={e => { e.preventDefault(); const fd = new FormData(e.currentTarget); void submit(register ? '/auth/register' : '/auth/login', { email: fd.get('email'), password: fd.get('password'), name: fd.get('name') || 'Você', ...(register?{accept_terms_version:Number(fd.get('accept_terms_version'))}:{}) }); }}>{register && <label>Como podemos chamar você?<input name="name" autoComplete="given-name" maxLength={80} required placeholder="Seu nome" /></label>}<label>E-mail<input type="email" name="email" autoComplete="email" required placeholder="voce@exemplo.com" maxLength={254} /></label><label>Senha<input type="password" name="password" autoComplete={register ? 'new-password' : 'current-password'} required minLength={10} maxLength={128} placeholder="Pelo menos 10 caracteres" /></label>{register&&<SignupTerms/>}<button className="primary auth-submit" disabled={busy}>{busy ? 'Um instante…' : register ? 'Criar meu espaço' : 'Entrar no meu espaço'}<ArrowRight size={17} /></button></form><p className="auth-switch">{register ? 'Já tem uma conta?' : 'Seu primeiro dia por aqui?'} <button onClick={() => setRegister(!register)}>{register ? 'Entrar' : 'Criar conta'}</button></p><div className="auth-privacy"><Leaf size={15} /> Seus dados ficam no seu servidor.<br />A IA externa só recebe dados com sua autorização.</div></div></section></div>;
}

function Modal({ title, close, children }: { title: string; close: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return <dialog ref={ref} className="modal" onCancel={close}><div className="modal-heading"><h2>{title}</h2><button className="icon-button" aria-label="Fechar janela" onClick={close}><X size={20} /></button></div>{children}</dialog>;
}

function TaskForm({ task, data, busy, close, submit }: { task: Task | null; data: Data; busy: boolean; close: () => void; submit: (body: unknown) => Promise<void> }) {
  return <Modal title={task ? 'Editar atividade' : 'Uma nova atividade'} close={close}><form onSubmit={e => { e.preventDefault(); const fd = new FormData(e.currentTarget); void submit({ title: fd.get('title'), notes: fd.get('notes'), minutes: Number(fd.get('minutes')), break_minutes: Number(fd.get('break_minutes')), priority: Number(fd.get('priority')), scheduled_at: fd.get('scheduled_at') ? new Date(String(fd.get('scheduled_at'))).getTime() / 1000 : null, category_id: fd.get('category_id') || null, routine_id: fd.get('routine_id') || null }); }}><label>O que você quer fazer?<input autoFocus name="title" placeholder="Ex.: Ler um capítulo" required maxLength={160} defaultValue={task?.title} /></label><div className="form-grid"><label>Categoria<select aria-label="Categoria" name="category_id" defaultValue={task?.category_id || ''}><option value="">Sem categoria</option>{data.categories.map(c => <option value={c.id} key={c.id}>{c.name}</option>)}</select></label><label>Rotina<select aria-label="Rotina" name="routine_id" defaultValue={task?.routine_id || ''}><option value="">Sem rotina</option>{data.routines.map(r => <option value={r.id} key={r.id}>{r.name}</option>)}</select></label></div><div className="form-grid"><label>Foco (minutos)<input name="minutes" type="number" min={1} max={240} defaultValue={task?.minutes || 30} required /></label><label>Pausa (minutos)<input name="break_minutes" type="number" min={1} max={60} defaultValue={task?.break_minutes || 5} required /></label></div><div className="form-grid"><label>Quando? (opcional)<input name="scheduled_at" type="datetime-local" defaultValue={toInput(task?.scheduled_at || null)} /></label><label>Prioridade<select aria-label="Prioridade" name="priority" defaultValue={task?.priority || 2}><option value="1">Alta</option><option value="2">Normal</option><option value="3">Baixa</option></select></label></div><label>Uma observação?<textarea name="notes" maxLength={2000} defaultValue={task?.notes} placeholder="Deixe uma nota para você…" /></label><p className="fine-print">Horários no fuso deste dispositivo. A agenda reserva o foco e a pausa, sem sobreposições.</p><div className="form-actions"><button type="button" className="secondary" onClick={close}>Cancelar</button><button className="primary" disabled={busy}>{task ? 'Revisar alterações' : 'Adicionar atividade'}<ArrowRight size={16} /></button></div></form></Modal>;
}




