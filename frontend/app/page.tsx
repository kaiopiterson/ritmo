'use client';

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import {useConfirmation} from './confirmation';
import MobileMenu from './mobile-menu';
import {AndroidDownloadEntry,InstallEntry} from './pwa-install';
import {freeWindow} from './lite-engine';
import Lite, {type LiteControls} from './lite';
import NextStep,{nextActivity} from './next-step';
import {ActivitySupport,ResumeCard,WeeklyReview,type ResumePoint,type TaskStep} from './organizer';
import {CapacitySummary,DayMenu,DurationQuestion,IntentionCard,NextCommitmentLine,ShortTimeChooser,TomorrowDialog,TransitionCard,useDayPreferences,type Capacity,type DayIntention,type DayWindow,type NextChoice,type Observation,type PlanOptions} from './day-planning';
import AccountAccess, {GoogleAccess} from './google-access';
import Modal from './modal';
import TaskForm from './task-form';
import AssistantRegistration,{type Registration} from './assistant-registration';
import {SignupTerms,ExistingAccountTerms,type AccountTerms} from './account-terms';
import { InvitationReview } from './conversation-sharing';
import Conversations, { ConversationBar, activeConversation, type Conversation } from './conversations';
import {useConversationRecorder,RecordingBar} from './use-conversation-recorder';
import Ideas, { type Idea } from './ideas';
import Projects, { type Project, type TaskProject } from './projects';
import SessionContinuity from './session-continuity';
import {useReminders} from './use-reminders';
import MiniTimer,{phaseLabel} from './mini-timer';
import {type FocusPlan} from './focus-plan';
import AssistantSettings, { type AssistantSettingsValue } from './assistant-settings';
import { RefreshCw, Undo2, Activity, ArrowDown, ArrowRight, Bell, BookOpen, CalendarDays, Check, CheckCircle2, ChevronRight, Circle, Clock3, Coffee, Edit3, Flame, Folder, Headphones, LayoutDashboard, Leaf, Lightbulb, ListTodo, LogOut, MessageSquare, Mic, MoreHorizontal, Pause, Play, Plus, Send, Settings2, Sparkles, Square, Target, Trash2, Volume2, X } from 'lucide-react';

type Task = { focus_plan:FocusPlan; id: string; title: string; notes: string; category_id: string | null; routine_id: string | null; minutes: number; break_minutes: number; priority: number; scheduled_at: number | null; status: string; completed_at: number | null; created_at?: number; prep_minutes?: number | null; prep_reminder?: boolean; fixed_time?: boolean; duration_unknown?: boolean };
type Category = { id: string; name: string; color: string };
type Routine = { id: string; name: string; description: string; track_duration?: boolean };
type Timer = { task_id: string | null; phase: string; running: boolean; ends_at: number | null; remaining: number; elapsed:number; version: number };
type FocusLog = { id: string; task_id: string; seconds: number; ended_at: number };
type SurfaceProfile={label:string;heading:string;description:string;title:string;purpose:string;placeholder:string;primary:string;primary_prompt:string;secondary:string;secondary_prompt:string;can_register:boolean};
type Data = { day_window?:DayWindow|null; day_intentions?:{today:DayIntention|null;tomorrow:DayIntention|null}; next_choice?:NextChoice|null; routine_observations?:Record<string,Observation[]>; account_timezone?:string; account_today?:string; task_steps?:TaskStep[]; resume_points?:ResumePoint[]; assistant_surfaces:Record<string,SurfaceProfile>;assistant_threads:Record<string,Chat[]>;assistant_registrations:Record<string,Registration>; focus_recovery_until:number; assistant_registration:Registration|null; account_terms:AccountTerms; user: { name: string; email: string }; conversations: Conversation[]; ideas: Idea[]; projects: Project[]; task_projects: TaskProject[]; tasks: Task[]; categories: Category[]; routines: Routine[]; timer: Timer; logs: FocusLog[]; total_focus_seconds: number; server_time: number; ai_provider: string; assistant_messages: Chat[]; assistant_settings: AssistantSettingsValue };
type Change = { action: string; task_id: string; title: string; values?: Partial<Task> };
type Proposal = { id: string; summary: string; changes: Change[]; expires: number; capacity?: Capacity };
type Chat = { role: 'user' | 'assistant'; content: string };

type Speech = { lang: string; continuous: boolean; interimResults: boolean; onresult: ((e: { results: { [index: number]: { [index: number]: { transcript: string } } } }) => void) | null; onend: (() => void) | null; onerror: (() => void) | null; start: () => void; stop: () => void };
type SpeechWindow = Window & { SpeechRecognition?: new () => Speech; webkitSpeechRecognition?: new () => Speech };

const dateKey = (s: number) => new Date(s * 1000).toLocaleDateString('en-CA');
const timeText = (s: number | null) => s ? new Date(s * 1000).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : 'Sem horário';
const dateText = (s: number | null) => s ? new Date(s * 1000).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : 'Sem horário';
const duration = (s: number) => s >= 3600 ? `${Math.floor(s / 3600)}h ${Math.floor(s % 3600 / 60)}min` : `${Math.floor(s / 60)}min`;

// FastAPI validation errors (422) arrive as a list; name the first field instead of a generic message.
const FIELD_NAMES: Record<string, string> = { password: 'Senha', email: 'E-mail', name: 'Nome', title: 'Título', minutes: 'Dedicação', break_minutes: 'Pausa', accept_terms_version: 'Termos de uso' };
function fieldProblem(detail: unknown) {
  const first = Array.isArray(detail) ? detail[0] as { loc?: unknown[]; type?: string; ctx?: { min_length?: number; max_length?: number } } : null;
  const field = first?.loc?.length ? String(first.loc[first.loc.length - 1]) : '';
  const label = FIELD_NAMES[field];
  if (!label) return 'Confira os campos e tente novamente.';
  if (first?.type === 'string_too_short' && first.ctx?.min_length) return `${label}: use pelo menos ${first.ctx.min_length} caracteres.`;
  if (first?.type === 'string_too_long' && first.ctx?.max_length) return `${label}: use no máximo ${first.ctx.max_length} caracteres.`;
  return `Confira o campo ${label} e tente novamente.`;
}

async function api(path: string, body?: unknown, method = 'POST') {
  const res = await fetch('/api' + path, { method: body === undefined ? 'GET' : method, credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json', 'X-Ritmo-Client': 'web' }, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
  const result = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error(typeof result.detail === 'string' ? result.detail : fieldProblem(result.detail)) as Error & { status: number; aiCode?: string };
    error.status = res.status;
    error.aiCode = res.headers.get('X-Ritmo-AI-Error') || undefined;
    throw error;
  }
  return result;
}

export default function Home() {
  const {cancel:cancelConfirmation}=useConfirmation();
  const [data, setData] = useState<Data | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [syncProblem,setSyncProblem]=useState('');
  const [syncedAt,setSyncedAt]=useState<number|null>(null);
  const [selectedFocusId,setSelectedFocusId]=useState<string|null>(null);
  const [aiFailure, setAiFailure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState('overview');
  const [contextProjectId,setContextProjectId]=useState<string|null>(null);
  const [contextRoutineId,setContextRoutineId]=useState('');
  const surfaceRef=useRef({view,projectId:contextProjectId,routineId:contextRoutineId});surfaceRef.current={view,projectId:contextProjectId,routineId:contextRoutineId};
  const inputDrafts=useRef<Record<string,string>>({});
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
  const [accountAccessOpen, setAccountAccessOpen] = useState(false);
  const [googleCompleting, setGoogleCompleting] = useState(false);
  const googleProcessing = useRef(false);
  const [speak, setSpeak] = useState(false);
  const [listening, setListening] = useState(false);
  const speech = useRef<Speech | null>(null);

  const [stopAt,setStopAt]=useState<number|null>(null);
  // Day planning (local UI state; persisted choices live in the API).
  const [tomorrowOpen,setTomorrowOpen]=useState(false);
  const [transition,setTransition]=useState<{ended:string;askDuration:string|null}|null>(null);
  const [planOptions,setPlanOptions]=useState<PlanOptions>({exclude_task_ids:[],today_minutes:{}});
  const [localQuestion,setLocalQuestion]=useState('');
  const [chatResult,setChatResult]=useState<HTMLDivElement|null>(null);
  useEffect(()=>setLocalQuestion(''),[view,data?.user.email]);
  const liteControls=useRef<LiteControls>(null);
  const [showAgenda,setShowAgenda]=useState(false);
  const [chooserOpen,setChooserOpen]=useState(false);
  const [dayNotice,setDayNotice]=useState('');
  const [focusCardVisible,setFocusCardVisible]=useState(false);
  const chatBody = useRef<HTMLDivElement>(null);
  const chatSyncLocked = useRef(false);
  const sessionOwner = useRef<string | null>(null);
  const refreshGeneration = useRef(0);
  const loggingOut = useRef(false);

  const refresh = useCallback(async () => {
    if (loggingOut.current || googleProcessing.current) return;
    const generation = ++refreshGeneration.current;
    try {
      const value: Data = await api('/state');
      if (generation !== refreshGeneration.current || loggingOut.current) return;
      offset.current = value.server_time - Date.now() / 1000;
      const current=surfaceRef.current;const scopeKey=current.view+(current.view==='projects'&&current.projectId?':'+current.projectId:current.view==='routines'&&current.routineId?':'+current.routineId:'');
      const messages:Chat[]=value.assistant_threads?.[scopeKey]||[];
      if (sessionOwner.current !== value.user.email) {
        cancelConfirmation();
        setAccountAccessOpen(false);
        setStopAt(null);
        sessionOwner.current = value.user.email;
        setSelectedFocusId(null); setChat(messages); setProjectToOpen(null); setConversationToOpen(null); setAiConsent(false); setAssistantSettingsOpen(false); setProposal(null);
      } else if (!chatSyncLocked.current) { setChat(previous=>JSON.stringify(previous)===JSON.stringify(messages)?previous:messages); }
      setData(value); setSyncedAt(value.server_time); setSyncProblem('');
    } catch (e) {
      if (generation !== refreshGeneration.current || loggingOut.current) return;
      if ((e as Error & { status?: number }).status === 401) { cancelConfirmation(); setAccountAccessOpen(false); setStopAt(null); setData(null); }
      else { setSyncProblem(navigator.onLine?'Não foi possível atualizar seu espaço.':'Você está sem conexão.'); }
    } finally { if (generation === refreshGeneration.current) setLoading(false); }
  }, [cancelConfirmation]);

  const recorder=useConversationRecorder(data?.user.email??null,data?.conversations??[],api,refresh);
  const reminders=useReminders(api,data,now,refresh);
  const dayPrefs=useDayPreferences(data?.account_today);
  useEffect(()=>{if(recorder.active){speech.current?.stop();window.speechSynthesis?.cancel();setSpeak(false);setListening(false);}},[recorder.active?.conversationId]);

  async function logout() {
    setAccountAccessOpen(false);
    cancelConfirmation();
    setStopAt(null);
    loggingOut.current = true;
    refreshGeneration.current++;
    try {
      await recorder.stop();
      // A shared device must not keep receiving the previous account's reminders.
      await reminders.forgetDevice().catch(() => undefined);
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
    const params = new URLSearchParams(window.location.search);
    const finish = params.get('google_complete') === '1', failure = params.get('google_error');
    if (!finish && !failure) return;
    params.delete('google_complete'); params.delete('google_error');
    window.history.replaceState(null, '', window.location.pathname + (params.size ? '?' + params.toString() : '') + window.location.hash);
    if (failure) {setError(failure === 'cancelled' ? 'Acesso com Google cancelado. Sua conta e seus dados foram preservados.' : 'Não foi possível validar o acesso com Google. Tente novamente.');return;}
    googleProcessing.current = true; setGoogleCompleting(true);
    void (async () => {
      try {const result = await api('/auth/google/complete', {}); googleProcessing.current = false; await refresh(); if (result.action === 'linked') setAccountAccessOpen(true);}
      catch (e) {googleProcessing.current = false; setError((e as Error).message); await refresh();}
      finally {setGoogleCompleting(false);}
    })();
  }, [refresh]);

  useEffect(() => {
    void refresh();
    const poll = setInterval(() => { if (document.visibilityState === 'visible') void refresh(); }, 8000);
    const tick = setInterval(() => setNow(Date.now() / 1000 + offset.current), 1000);
    const visible = () => { if (document.visibilityState === 'visible') void refresh(); };
    document.addEventListener('visibilitychange', visible);
    const offline = () => setSyncProblem('Você está sem conexão.');
    window.addEventListener('offline', offline);
    const online = () => void refresh();
    window.addEventListener('online', online);


    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
    return () => { clearInterval(poll); clearInterval(tick); document.removeEventListener('visibilitychange', visible); window.removeEventListener('online', online); window.removeEventListener('offline',offline); speech.current?.stop(); };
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

  useEffect(()=>{const current=surfaceRef.current;const scopeKey=view+(view==='projects'&&current.projectId?':'+current.projectId:view==='routines'&&current.routineId?':'+current.routineId:'');setChat(data?.assistant_threads?.[scopeKey]||[]);setMessage(inputDrafts.current[scopeKey]||'');speech.current?.stop();window.speechSynthesis?.cancel();setListening(false);},[view,contextProjectId,contextRoutineId]);

  // Tab title and app badge show the running session, so it is visible from other tabs and the dock.
  const baseTitle=useRef<string|null>(null);
  useEffect(()=>{
    baseTitle.current??=document.title;
    const timer=data?.timer;const recovery=data?Math.max(0,Math.ceil(data.focus_recovery_until-now)):0;
    const clock=(seconds:number)=>`${Math.floor(seconds/60)}:${String(Math.floor(seconds%60)).padStart(2,'0')}`;
    let title=baseTitle.current||'Ritmo';
    if(timer&&timer.phase!=='idle'){
      const left=timer.running&&timer.ends_at?Math.max(0,timer.ends_at-now):timer.remaining;
      title=timer.phase==='ready'?'Bloco encerrado · Ritmo':`${clock(left)} · ${phaseLabel(timer.phase,timer.running)} · Ritmo`;
    }else if(recovery>0)title=`${clock(recovery)} · Pausa · Ritmo`;
    if(document.title!==title)document.title=title;
    const badge=navigator as Navigator&{setAppBadge?:()=>Promise<void>;clearAppBadge?:()=>Promise<void>};
    if(timer&&(timer.phase!=='idle'||recovery>0))void badge.setAppBadge?.().catch(()=>undefined);else void badge.clearAppBadge?.().catch(()=>undefined);
  },[data,now]);

  // Stopping waits a few seconds so a mis-tap can be undone before anything is saved.
  // The transition prompt appears only once the stop really happened (after the 6 s window), never on "Desfazer".
  useEffect(()=>{if(stopAt!==null&&Date.now()>=stopAt){setStopAt(null);const ended=data?.timer.task_id??null;void run(async()=>{await api('/timer',{action:'stop',version:data!.timer.version});if(ended)setTransition({ended,askDuration:null});await refresh();});}},[now,stopAt]);
  useEffect(()=>{if(data&&data.timer.phase!=='focus')setStopAt(null);},[data?.timer.phase]);

  // The floating session bar is redundant while the focus card itself is on screen.
  useEffect(()=>{
    const card=document.querySelector('.focus-card');
    if(!card||!('IntersectionObserver' in window)){setFocusCardVisible(false);return;}
    const observer=new IntersectionObserver(([entry])=>setFocusCardVisible(entry.isIntersecting),{threshold:0.25});
    observer.observe(card);return()=>observer.disconnect();
  },[view,data?.timer.phase,loading]);

  async function run(fn: () => Promise<void>) {
    setBusy(true); setError(''); setAiFailure(false);
    try { await fn(); } catch (e) { setError((e as Error).message); setAiFailure(!!(e as Error & { aiCode?: string }).aiCode); } finally { setBusy(false); }
  }
  function navigate(next: string) {
    setView(next); window.scrollTo({top:0,behavior:'auto'});
    requestAnimationFrame(()=>document.getElementById('page-title')?.focus({preventScroll:true}));
  }
  const toggleReminders = () => void run(reminders.toggle);
  const testReminder = () => void run(reminders.test);
  const requestStop = () => setStopAt(Date.now() + 6000);
  const action = (task: Task, kind: string) => run(async () => {
    if (kind === 'start' && data && activeConversation(data.conversations)) throw new Error('Encerre a conversa a dois antes de iniciar um bloco de foco. Nenhuma sessão foi interrompida.');
    setProposal(await api(`/tasks/${task.id}/proposal`, { action: kind }));
  });
  const plan = () => run(async () => {const options={exclude_task_ids:[],today_minutes:{}};setPlanOptions(options);setProposal(await api('/plan', options));});
  const replan = (options:PlanOptions) => run(async () => {setPlanOptions(options);setProposal(await api('/plan', options));});
  const timerAction = (kind: string) => run(async () => { await api('/timer', { action: kind, version: data!.timer.version }); await refresh(); });

  async function sendChat(e?: FormEvent, text?: string,intent='conversation') {
    e?.preventDefault();
    const value = (text ?? message).trim();
    if (!value || busy) return;
    if(data?.ai_provider==='lite'&&view==='overview'&&liteControls.current){
      const free=freeWindow(value);
      if(free||intent==='primary_suggestion'){
        liteControls.current.show(free?.minutes,free?.energy);
        setLocalQuestion(value);
        setError('');
        if(!text){inputDrafts.current[contextKey]='';setMessage('');}
        return;
      }
    }
    if(data?.ai_provider==='lite'&&!aiConsent){
      setError('Marque a autorização abaixo das sugestões para conversar com o Ritmo Lite V4.');
      return;
    }
    setLocalQuestion('');
    const sentSurface=view;const sentProject=view==='projects'?contextProjectId:null;const sentRoutine=view==='routines'?contextRoutineId||null:null;const sentKey=view+(sentProject?':'+sentProject:sentRoutine?':'+sentRoutine:'');inputDrafts.current[sentKey]='';
    chatSyncLocked.current = true;
    let success = false;
    setMessage('');
    setChat(c => [...c, { role: 'user', content: value }]);
    await run(async () => {
      const result = await api('/assistant', { message: value, use_ai: aiConsent,surface:sentSurface,project_id:sentProject,routine_id:sentRoutine,intent });
      const current=surfaceRef.current;const currentKey=current.view+(current.view==='projects'&&current.projectId?':'+current.projectId:current.view==='routines'&&current.routineId?':'+current.routineId:'');
      if(currentKey===sentKey)setChat(c => [...c, { role: 'assistant', content: result.reply }]);
      if (result.proposal) setProposal(result.proposal);
      if (currentKey===sentKey&&speak && 'speechSynthesis' in window) { const utterance = new SpeechSynthesisUtterance(result.reply); utterance.lang = 'pt-BR'; window.speechSynthesis.speak(utterance); }
      success = true;
    });
    chatSyncLocked.current = false;
    if (success) await refresh();
    else {inputDrafts.current[sentKey]=value;const current=surfaceRef.current;const key=current.view+(current.view==='projects'&&current.projectId?':'+current.projectId:current.view==='routines'&&current.routineId?':'+current.routineId:'');if(key===sentKey){setMessage(value);setChat(c=>c.at(-1)?.role==='user'&&c.at(-1)?.content===value?c.slice(0,-1):c);}}
  }

  function startVoice() {
    if(recorder.active){setError('Pare a gravação da conversa antes de usar o ditado do assistente.');return;}
    if (listening) { speech.current?.stop(); return; }
    const Constructor = (window as SpeechWindow).SpeechRecognition || (window as SpeechWindow).webkitSpeechRecognition;
    if (!Constructor) { setError('Reconhecimento de voz indisponível neste navegador. Use texto ou tente Chrome/Edge.'); return; }
    const recognition = new Constructor();
    recognition.lang = 'pt-BR'; recognition.continuous = false; recognition.interimResults = false;
    recognition.onresult = e => {const value=e.results[0][0].transcript;const current=surfaceRef.current;const key=current.view+(current.view==='projects'&&current.projectId?':'+current.projectId:current.view==='routines'&&current.routineId?':'+current.routineId:'');inputDrafts.current[key]=value;setMessage(value);};
    recognition.onend = () => setListening(false);
    recognition.onerror = () => { setListening(false); setError('Não foi possível ouvir. Confira a permissão do microfone.'); };
    speech.current = recognition;
    recognition.start(); setListening(true);
  }

  if (loading || googleCompleting) return <div className="loading"><Brand /><p>Preparando o seu espaço…</p></div>;
  if (!data) return <Auth invitationPending={!!pendingInvitation} error={error} busy={busy} submit={(path, body) => run(async () => { await api(path, body); await refresh(); })} />;
  if (!data.account_terms.accepted) return <ExistingAccountTerms policy={data.account_terms} busy={busy} error={error} accept={()=>void run(async()=>{await api('/account/terms',{version:data.account_terms.version});await refresh();})}/>;

  const today = dateKey(now);
  const liteChat=data.ai_provider==='lite';
  function openPriorities(duration?:number,level?:number){
    const toggle=document.getElementById('ritmo-lite-toggle');
    liteControls.current?.show(duration,level);
    toggle?.focus({preventScroll:true});
    toggle?.scrollIntoView({block:'start'});
  }
  const surface=data.assistant_surfaces[view]||data.assistant_surfaces.overview;
  const contextKey=view+(view==='projects'&&contextProjectId?':'+contextProjectId:view==='routines'&&contextRoutineId?':'+contextRoutineId:'');
  const contextQuery=new URLSearchParams({surface:view,...(view==='projects'&&contextProjectId?{project_id:contextProjectId}:{}),...(view==='routines'&&contextRoutineId?{routine_id:contextRoutineId}:{})}).toString();
  const pendingRegistration=surface.can_register?data.assistant_registrations[contextKey]:null;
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
  const recoveryRemaining=Math.max(0,Math.ceil(data.focus_recovery_until-now));
  const focusPlan=activeTask?.focus_plan;
  const remaining = data.timer.running && data.timer.ends_at ? Math.max(0, data.timer.ends_at - now) : data.timer.remaining;
  const timerText = `${Math.floor(remaining / 60).toString().padStart(2, '0')}:${Math.floor(remaining % 60).toString().padStart(2, '0')}`;

  const taskSteps=data.task_steps??[];const resumePoints=data.resume_points??[];
  const projectOutcome=(taskId:string)=>{const link=data.task_projects.find(l=>l.task_id===taskId);return link?data.projects.find(p=>p.id===link.project_id)?.outcome??null:null;};
  // Highlight order: today's chosen start (until answered), then the next activity left chosen, then the default.
  const nextChoiceId=data.next_choice&&pending.some(t=>t.id===data.next_choice!.task_id)?data.next_choice.task_id:null;
  const focusSelection=selectedFocusId??nextChoiceId;
  const idleActivity=nextActivity(pending,now,focusSelection);
  const todayIntention=data.day_intentions?.today??null;
  const showIntention=!!todayIntention&&!todayIntention.acknowledged;
  const simple=view==='overview'&&dayPrefs.simplified;
  const tomorrowIso=data.account_today?new Date(Date.parse(data.account_today+'T12:00:00Z')+86400000).toISOString().slice(0,10):null;
  const answerIntention=(keep:boolean)=>run(async()=>{if(!todayIntention)return;await api('/day-intention/acknowledge',{day:todayIntention.day});if(keep&&todayIntention.task_id)setSelectedFocusId(todayIntention.task_id);if(!keep&&todayIntention.available)setChooserOpen(true);await refresh();requestAnimationFrame(()=>document.querySelector<HTMLElement>('.next-step h2')?.focus?.());});
  const taskBody=(task:Task,patch:Partial<Task>)=>({title:task.title,notes:task.notes,category_id:task.category_id,routine_id:task.routine_id,minutes:task.minutes,break_minutes:task.break_minutes,priority:task.priority,scheduled_at:task.scheduled_at,...patch});
  const durationTask=transition?.askDuration?data.tasks.find(t=>t.id===transition.askDuration):undefined;
  const durationRoutine=durationTask?.routine_id?data.routines.find(r=>r.id===durationTask.routine_id):undefined;
  const nextOccurrence=durationRoutine?pending.find(t=>t.routine_id===durationRoutine.id):undefined;
  const durationNode=durationTask&&durationRoutine?<DurationQuestion task={durationTask} routine={durationRoutine} history={data.routine_observations?.[durationRoutine.id]??[]} request={api} finish={async message=>{setTransition(current=>current?{ended:current.ended,askDuration:null}:null);if(message)setDayNotice(message);await refresh();}} adjust={nextOccurrence?minutes=>void run(async()=>setProposal(await api(`/tasks/${nextOccurrence.id}/edit-proposal`,taskBody(nextOccurrence,{minutes})))):null}/>:undefined;
  // "Retomar daqui" closes the resume point and brings its activity back. A paused block waits for the existing "Continuar".
  const resumeFrom=(point:ResumePoint)=>run(async()=>{const result=await api(`/interruptions/${point.id}/resume`,{}) as {timer_paused:boolean};if(!result.timer_paused&&data.timer.phase==='idle')setSelectedFocusId(point.task_id);await refresh();requestAnimationFrame(()=>document.querySelector<HTMLElement>('.next-step h2,.focus-copy h2')?.focus?.());});
  const support=(task:{id:string;title:string},inFocus:boolean,tone:'light'|'dark'='light')=><ActivitySupport key={task.id} task={task} steps={taskSteps} points={resumePoints} outcome={projectOutcome(task.id)} inFocus={inFocus} request={api} refresh={refresh} tone={tone}/>;

  const nav = [{ id: 'overview', label: 'Meu dia', icon: LayoutDashboard }, { id: 'ideas', label: 'Minhas ideias', icon: Lightbulb }, { id: 'projects', label: 'Meus projetos', icon: BookOpen }, { id: 'routines', label: 'Minhas rotinas', icon: CalendarDays }, { id: 'categories', label: 'Categorias', icon: Folder }, { id: 'history', label: 'Meu progresso', icon: Activity }, { id: 'conversations', label: 'Conversa a dois', icon: MessageSquare }];

  return <div className={data.timer.phase !== 'idle' || ongoingConversation ? 'app-shell session-active' : 'app-shell'}>
    <aside className="sidebar">
      <Brand /><div className="workspace-label">SEU ESPAÇO PESSOAL</div>
      <nav aria-label="Navegação principal">{nav.map(n => <button key={n.id} aria-label={n.label} title={n.label} aria-current={view===n.id?'page':undefined} className={view === n.id ? 'nav-item selected' : 'nav-item'} onClick={() => navigate(n.id)}><n.icon size={19} /><span>{n.label}</span>{n.id === 'overview' && <small>{pending.length}</small>}</button>)}</nav>
      <div className="sidebar-tip"><div className="tip-icon"><Leaf size={23} /></div><h3>Consistência, sem pressa.</h3><p>Pequenos passos também<br />levam você mais longe.</p><span>Um dia de cada vez <ArrowRight size={14} /></span></div>
      <div className="sidebar-bottom"><AndroidDownloadEntry className="nav-item android-download-entry"/><InstallEntry className="nav-item"/><button className="nav-item" onClick={()=>setAccountAccessOpen(true)}>Conta e acesso</button><button className="nav-item" aria-pressed={reminders.enabled} title={reminders.enabled ? 'Toque para desligar os lembretes neste aparelho' : undefined} onClick={toggleReminders}><Bell size={18} />{reminders.enabled ? 'Lembretes ativos' : 'Ativar lembretes'}</button>{reminders.push === 'on' && <button className="nav-item" onClick={testReminder}><Bell size={18} />Testar aviso</button>}<div className="profile"><span className="avatar">{data.user.name[0].toUpperCase()}</span><div><strong>{data.user.name}</strong><small>Seu espaço, seu ritmo</small></div><button className="icon-button" aria-label="Sair" onClick={() => run(logout)}><LogOut size={17} /></button></div></div>
    </aside>

    <main className="main">
      <header className="topbar"><MobileMenu key={data.user.email} items={nav} view={view} select={navigate} name={data.user.name} busy={busy} notifications={reminders.enabled} enableNotifications={toggleReminders} testReminder={reminders.push === 'on' ? testReminder : undefined} logout={()=>void run(logout)} openAccount={()=>setAccountAccessOpen(true)}/><div className="breadcrumb"><span className="breadcrumb-root">Meu espaço</span><ChevronRight size={14} /> <span>{nav.find(n => n.id === view)?.label}</span></div><div className="topbar-right"><span className={syncProblem?'sync-dot sync-problem':'sync-dot'} aria-hidden="true"/><span className="sync-label">{syncProblem?'Atualização pendente':syncedAt?`Atualizado às ${new Date(syncedAt*1000).toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'})}`:'Atualizando…'}</span><button className="icon-button" aria-label="Atualizar dados" onClick={() => void refresh()}><RefreshCw size={18} /></button></div></header>
      {syncProblem&&<div className="sync-notice" role="status"><div><strong>{syncProblem}</strong><p>Seus registros confirmados continuam salvos. Tente atualizar antes de fazer novas alterações.</p></div><button className="secondary" onClick={()=>void refresh()}>Tentar novamente</button></div>}
      {error && <div className="error-banner" role="alert"><span>{error}</span><div className="error-actions">{aiFailure && <button className="review-ai-button" onClick={() => { setAssistantSettingsOpen(true); setError(''); }}>Revisar minha IA</button>}<button aria-label="Fechar aviso" onClick={() => setError('')}><X size={16} /></button></div></div>}
      <div className="page-content">
        <div className="page-heading"><div><div className="eyebrow"><span />{new Date(now * 1000).toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' })}</div><h1 id="page-title" tabIndex={-1}>{surface.heading}</h1><p>{surface.description}</p></div><div className="page-heading-actions">
          {liteChat&&view!=='conversations'&&<button className="secondary" onClick={()=>{
            if(simple)setShowAgenda(true);
            requestAnimationFrame(()=>{
              const card=document.getElementById('ritmo-chat');
              card?.scrollIntoView({block:'start'});
              card?.focus({preventScroll:true});
            });
          }}><Sparkles size={16}/>Conversar com a V4</button>}{view !== 'ideas' && view !== 'conversations' && view !== 'projects' && (view!=='overview'||pending.length>0||data.projects.length>0) && <button className="secondary" onClick={() => setTaskModal('new')}><Plus size={18} />Nova atividade</button>}</div></div>

        {view === 'history' && <DayStats pending={todayTasks.filter(t=>t.status==='pending').length} focus={todayFocus} completed={completed.length}/>}


        <div className={view === 'conversations' ? 'content-grid conversation-layout' : 'content-grid'}>
          <section className="left-column">
            {view === 'conversations' && <Conversations key={data.user.email} items={data.conversations} now={now} busy={busy} request={api} perform={run} refresh={refresh} initialId={conversationToOpen} recorder={recorder} />}
            {view === 'ideas' && <Ideas key={data.user.email} ideas={data.ideas} busy={busy} request={api} perform={run} refresh={refresh} openProject={id => { setProjectToOpen(id); setView('projects'); }} />}
            {view === 'projects' && <Projects onSelection={setContextProjectId} initialProjectId={projectToOpen} key={data.user.email} projects={data.projects} tasks={data.tasks} links={data.task_projects} categories={data.categories} routines={data.routines} busy={busy} request={api} perform={run} refresh={refresh} start={id => { const task = data.tasks.find(t => t.id === id); if (task) void action(task, 'start'); }} />}
            {view === 'overview' && <><div className="day-top">{!dayPrefs.lineHidden&&<NextCommitmentLine window={data.day_window} tasks={data.tasks} now={now}/>}<DayMenu simplified={dayPrefs.simplified} setSimplified={value=>{dayPrefs.setSimplified(value);setShowAgenda(false);}} lineHidden={dayPrefs.lineHidden} setLineHidden={dayPrefs.setLineHidden} hasWindow={!!data.day_window} planTomorrow={pending.length&&tomorrowIso?()=>setTomorrowOpen(true):null}/></div>{simple&&<div className="simple-day" role="group" aria-label="Visão simplificada"><p>Visão simplificada até o fim de hoje. Sua agenda continua completa.</p><div className="intention-actions"><button className="secondary" aria-expanded={showAgenda} onClick={()=>setShowAgenda(value=>!value)}>{showAgenda?'Esconder a agenda':'Ver agenda completa'}</button><button className="next-step-alternative" onClick={()=>{dayPrefs.setSimplified(false);setShowAgenda(false);}}>Voltar à visão completa</button></div></div>}{dayNotice&&<p className="day-notice" role="status">{dayNotice}<button className="icon-button" aria-label="Fechar aviso" onClick={()=>setDayNotice('')}><X size={14}/></button></p>}
            <Lite chatTarget={liteChat&&localQuestion?chatResult:null} ref={liteControls} key={data.user.email} tasks={pending} window={data.day_window} now={now} busy={busy||!!proposal}
              notice={data.timer.phase!=='idle'||recoveryRemaining>0 ? 'Conclua o ciclo ou a pausa atual para revisar outro início.'
                : ongoingConversation ? 'Termine a conversa para revisar o início de uma atividade.'
                : showIntention ? 'Responda à intenção de hoje para revisar o início de uma atividade.' : ''}
              review={id=>{const task=pending.find(t=>t.id===id);if(task)void action(task,'start');}}/>
            <ResumeCard points={resumePoints} tasks={pending} busy={busy} resume={resumeFrom} quiet={showIntention||!!nextChoiceId}/>{data.timer.phase==='idle'&&recoveryRemaining<=0&&showIntention&&todayIntention?<IntentionCard intention={todayIntention} tasks={pending} busy={busy} keep={()=>void answerIntention(true)} change={()=>void answerIntention(false)}/>:data.timer.phase==='idle'&&recoveryRemaining<=0?<NextStep shortTime={<ShortTimeChooser window={data.day_window} tasks={pending} steps={taskSteps} now={now} choose={id=>setSelectedFocusId(id)}/>} chosenNote={selectedFocusId===null&&nextChoiceId?'Você deixou esta escolhida':null} open={chooserOpen} support={idleActivity&&!ongoingConversation?support(idleActivity,false):null} tasks={pending} selectedId={focusSelection} now={now} busy={busy} choose={setSelectedFocusId} start={id=>{const task=data.tasks.find(t=>t.id===id);if(task)void action(task,'start');}} resumeProjects={data.projects.length?()=>{if(data.projects.length===1)setProjectToOpen(data.projects[0].id);setView('projects');}:null} create={()=>setTaskModal('new')} explore={()=>setView('ideas')} conversation={ongoingConversation?()=>{setConversationToOpen(ongoingConversation.id);setView('conversations');}:null}/>:<div className="focus-card"><div className="focus-top"><span className="section-kicker"><Headphones size={17} /> MOMENTO DE FOCO</span><span className="pill">{data.timer.phase === 'break'||(data.timer.phase==='idle'&&recoveryRemaining>0) ? 'Pausa' : data.timer.running ? 'Em andamento' : data.timer.phase === 'ready' ? 'Ciclo concluído' : data.timer.phase === 'focus' ? 'Pausado' : 'Pomodoro · 30 / 5'}</span></div><div className="focus-body"><div className="focus-copy"><h2 tabIndex={-1}>{data.timer.phase === 'break'||(data.timer.phase==='idle'&&recoveryRemaining>0) ? 'Respire. Descanse. Beba água.' : activeTask?.title || 'Uma coisa de cada vez.'}</h2><p>{activeTask ? data.timer.phase === 'ready' ? focusPlan?.extra_block?'Você dedicou o tempo previsto. Confira o avanço da atividade, sem pressa.':'Sua pausa terminou. Retome o próximo bloco quando estiver pronto.' : data.timer.phase==='break'?'Solte os ombros, respire e descanse um pouco. Não precisa correr para voltar.':`${focusPlan?.extra_block?'Bloco extra':`Bloco ${focusPlan?.block_number||1} de ${focusPlan?.planned_blocks||1}`} · até 30 min de foco · ${Math.max(5,activeTask.break_minutes)} min de pausa · ${activeTask.minutes} min previstos no total` : recoveryRemaining>0?'Sua pausa está em andamento. Respire, descanse e volte quando estiver pronto.':'Escolha uma atividade e dê o primeiro passo.'}</p>{data.timer.phase === 'idle' ? <button disabled={busy || !pending.length || recoveryRemaining>0} className="focus-button" onClick={() => pending[0] && action(pending[0], 'start')}><Play size={15} fill="currentColor" />Começar a focar</button> : <div className="timer-actions"><button className="focus-button" disabled={busy} onClick={() => timerAction(data.timer.phase === 'ready' ? 'next' : data.timer.running ? 'pause' : 'resume')}>{data.timer.running ? <Pause size={15} /> : <Play size={15} />}{data.timer.phase === 'ready' ? focusPlan?.extra_block?'Bloco extra (30 min)':'Continuar próximo bloco' : data.timer.running ? 'Pausar' : 'Continuar'}</button><button disabled={busy || stopAt !== null} className="focus-stop" aria-label="Encerrar timer e salvar tempo" onClick={requestStop}><Square size={15} /><span>Encerrar</span></button><MiniTimer phase={data.timer.phase} running={data.timer.running} title={activeTask?.title || 'Sua sessão'} time={timerText} busy={busy} control={kind => void timerAction(kind)} stop={requestStop}/></div>}</div><div className="timer-ring"><svg viewBox="0 0 150 150" aria-hidden="true"><circle cx="75" cy="75" r="66" className="ring-track" /><circle cx="75" cy="75" r="66" className="ring-fill" strokeDasharray="415" strokeDashoffset={415 * (1 - (data.timer.phase === 'idle' ? 1 : remaining / Math.max(1,data.timer.remaining+data.timer.elapsed)))} /></svg><div><strong>{data.timer.phase==='idle'&&recoveryRemaining>0?`${Math.floor(recoveryRemaining/60)}:${String(recoveryRemaining%60).padStart(2,'0')}`:data.timer.phase === 'idle' ? '30:00' : timerText}</strong><span>{data.timer.phase === 'break'||(data.timer.phase==='idle'&&recoveryRemaining>0) ? 'DESCANSE' : data.timer.phase === 'ready' ? 'RECARREGADO' : 'CONCENTRAÇÃO'}</span></div></div></div><div className="focus-footer"><Leaf size={14} /><span>Foco é estar aqui. Pausas também fazem parte.</span></div></div>}{activeTask&&data.timer.phase==='focus'&&activeTask.status==='pending'&&support(activeTask,data.timer.running)}{nextChoiceId&&selectedFocusId===null&&data.timer.phase==='idle'&&recoveryRemaining<=0&&!showIntention&&<button className="next-step-alternative dismiss-choice" disabled={busy} onClick={()=>void run(async()=>{await api('/next-choice',{},'DELETE');await refresh();})}>Dispensar a próxima escolhida</button>}{transition&&<TransitionCard tasks={pending} endedId={transition.ended} request={api} duration={durationNode} dismiss={()=>setTransition(null)} done={async message=>{setTransition(null);setDayNotice(message);await refresh();}}/>}
            {(!simple||showAgenda)&&<><div className="task-panel" role="region" aria-label="Sua agenda"><div className="section-heading"><div><h2>Sua agenda <span>{shownTasks.length}</span></h2><p>Um passo de cada vez, uma tarefa por vez.</p></div><button className="subtle-button" disabled={busy} onClick={plan}><Sparkles size={15} />Organizar dia</button></div><div className="task-toolbar"><div className="tabs" role="group" aria-label="Filtrar atividades">{[{ id: 'today', name: 'Hoje' }, { id: 'all', name: 'Todas' }, { id: 'done', name: 'Concluídas' }].map(t => <button key={t.id} aria-pressed={filter===t.id} className={filter === t.id ? 'active' : ''} onClick={() => setFilter(t.id)}>{t.name}</button>)}</div><select aria-label="Filtrar por rotina" value={routineFilter} onChange={e => setRoutineFilter(e.target.value)}><option value="">Todas as rotinas</option>{data.routines.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select></div><input className="task-search" placeholder="Buscar uma atividade…" aria-label="Buscar atividade" value={query} onChange={e => setQuery(e.target.value)} />
              <div className="task-list">{shownTasks.length ? shownTasks.map(task => { const category = data.categories.find(c => c.id === task.category_id); return <article className={`task-row ${task.status === 'done' ? 'done' : ''}`} key={task.id}><button className="task-check" disabled={busy || task.status === 'done'} aria-label={`Concluir ${task.title}`} onClick={() => action(task, 'complete')}>{task.status === 'done' ? <CheckCircle2 size={22} /> : <Circle size={22} />}</button><div className="task-info"><h3>{task.title}</h3><div className="task-meta"><span><Clock3 size={12} />{filter === 'all' ? dateText(task.scheduled_at) : timeText(task.scheduled_at)}</span><span>{task.minutes} min previstos · {task.focus_plan?.planned_blocks||Math.ceil(task.minutes/30)} bloco(s)</span>{category && <span className="category-chip" style={{ color: category.color }}><i style={{ background: category.color }} />{category.name}</span>}{task.priority === 1 && <span className="priority-label">Prioridade alta</span>}</div></div><div className="row-actions">{task.status !== 'done' && <><button className="icon-button" disabled={busy||recoveryRemaining>0} title="Iniciar foco" aria-label={`Iniciar ${task.title}`} onClick={() => action(task, 'start')}><Play size={16} /></button><button className="icon-button extra-action" disabled={busy} title="Adiar 30 minutos" aria-label={`Adiar ${task.title}`} onClick={() => action(task, 'postpone')}><ArrowDown size={16} /></button><button className="icon-button" title="Editar atividade" aria-label={`Editar ${task.title}`} onClick={() => setTaskModal(task)}><Edit3 size={15} /></button></>}<button className="icon-button extra-action" disabled={busy} title="Excluir atividade" aria-label={`Excluir ${task.title}`} onClick={() => action(task, 'delete')}><Trash2 size={15} /></button></div></article>; }) : <div className="empty-state"><Leaf size={30}/><h3>{query.trim()||routineFilter?'Nenhuma atividade com esse filtro.':filter==='done'?'Sem atividades concluídas nesta lista.':pending.length?'Hoje está aberto.':'Sua agenda começa com um passo.'}</h3><p>{query.trim()||routineFilter?'Tente outro nome ou volte a ver todas as atividades.':filter==='done'?'Seus registros aparecem aqui quando você concluir uma atividade.':pending.length?'Suas outras atividades continuam na aba Todas.':'Crie uma atividade acima quando fizer sentido para você.'}</p>{(query.trim()||routineFilter)?<button className="secondary" onClick={()=>{setQuery('');setRoutineFilter('');}}>Limpar filtros</button>:pending.length>0&&filter==='today'?<button className="secondary" onClick={()=>setFilter('all')}>Ver todas as atividades</button>:null}</div>}</div>{pending.length>0&&<button className="add-task" onClick={()=>setTaskModal('new')}><Plus size={17}/>Adicionar atividade</button>}</div><details className="day-summary"><summary>Seu dia até aqui</summary><DayStats pending={todayTasks.filter(t=>t.status==='pending').length} focus={todayFocus} completed={completed.length}/><p>São registros do dia, sem meta de compensar atrasos.</p></details></>}</>}

            {(view === 'routines' || view === 'categories') && <section className="collection-panel"><div className="section-heading"><div><h2>{view === 'routines' ? 'Minhas rotinas' : 'Categorias'}</h2><p>{view === 'routines' ? 'Agrupe atividades em rotinas que fazem sentido para você.' : 'Organize as áreas da sua vida.'}</p></div><button className="subtle-button" onClick={() => setCollectionModal({ type: view })}><Plus size={16} />Criar</button></div><div className="collection-grid">{(view === 'routines' ? data.routines : data.categories).map(item => <div className="collection-card" key={item.id}><div className="collection-icon" style={{ color: 'color' in item ? item.color : '#244e3e' }}>{view === 'routines' ? <CalendarDays size={24} /> : <Folder size={24} />}<button className="icon-button" aria-label={`Editar ${item.name}`} onClick={() => setCollectionModal({ type: view as 'routines' | 'categories', item })}><Edit3 size={15} /></button></div><h3>{item.name}</h3><p>{'description' in item ? item.description || 'Uma rotina para cultivar.' : 'Uma área para cuidar.'}</p><span>{data.tasks.filter(t => view === 'routines' ? t.routine_id === item.id : t.category_id === item.id).length} atividades</span>{view === 'routines' && <button className="subtle-button" onClick={() => { setRoutineFilter(item.id); setFilter('all'); setView('overview'); }}>Ver atividades <ArrowRight size={14} /></button>}</div>)}</div>{!(view === 'routines' ? data.routines : data.categories).length && <div className="empty-state"><BookOpen size={30} /><h3>Construa o seu espaço.</h3><p>Crie {view === 'routines' ? 'sua primeira rotina' : 'sua primeira categoria'} para começar.</p></div>}<p className="fine-print">Rotinas são grupos manuais de atividades. Recorrência automática ficará para uma próxima versão.</p></section>}

            {view === 'history' && <WeeklyReview request={api}/>}
            {view === 'history' && <section className="history-panel"><div className="section-heading"><div><h2>Seu progresso na semana</h2><p>{duration(data.total_focus_seconds)} de foco registrado no total.</p></div><Flame size={22} /></div><div className="week-chart">{Array.from({ length: 7 }, (_, i) => { const day = new Date(now * 1000); day.setDate(day.getDate() - 6 + i); const key = dateKey(day.getTime() / 1000); const total = data.logs.filter(l => dateKey(l.ended_at) === key).reduce((a, l) => a + l.seconds, 0); const max = Math.max(3600, ...data.logs.map(l => data.logs.filter(x => dateKey(x.ended_at) === dateKey(l.ended_at)).reduce((a, x) => a + x.seconds, 0))); return <div className="chart-column" key={key}><span>{duration(total)}</span><div className="bar-track"><div style={{ height: `${Math.max(2, total / max * 100)}%` }} /></div><small>{day.toLocaleDateString('pt-BR', { weekday: 'short' })}</small></div>; })}</div><h3 className="history-title">Sessões recentes</h3>{data.logs.slice(0, 30).map(l => <div className="history-row" key={l.id}><span className="stat-icon sage"><Headphones size={17} /></span><div><strong>{data.tasks.find(t => t.id === l.task_id)?.title || 'Atividade removida'}</strong><small>{dateText(l.ended_at)}</small></div><span>{duration(l.seconds)}</span></div>)}{!data.logs.length && <div className="empty-state"><Target size={30} /><h3>Seu progresso começa com um foco.</h3><p>O tempo será registrado ao encerrar ou terminar um bloco.</p></div>}<p className="fine-print">Gráfico calculado no fuso do dispositivo. Até 500 sessões recentes; o total inclui todo o histórico.</p></section>}
          </section>

          {view !== 'conversations' && !(simple&&!showAgenda) && <aside className="right-column"><section id="ritmo-chat" tabIndex={-1} className={liteChat?'assistant-card lite-chat':'assistant-card'}><div className="assistant-heading"><span className="assistant-icon"><Sparkles size={20} /></span><div><h2>{liteChat?'Ritmo Lite V4':surface.title}</h2><p><span className="sync-dot" />{liteChat?surface.title:data.ai_provider === 'local' ? 'Comandos locais' : data.ai_provider === 'groq' ? (data.assistant_settings.connection.configured ? 'IA do Ritmo · Groq' : 'IA aguardando ativação') : 'IA da plataforma'}</p></div><button className="icon-button ai-config-button" aria-label="Configurar minha IA" title="Ajustar contexto da IA do Ritmo" onClick={() => setAssistantSettingsOpen(true)}><Settings2 size={18} /></button>{!liteChat&&<span className="beta-label">RITMO AI</span>}</div><p className="assistant-purpose">{surface.purpose}</p>
          {liteChat&&view==='overview'&&<button type="button" className="lite-quick" onClick={()=>openPriorities()}><Sparkles size={16}/>Escolher pelo tempo e energia<ArrowRight size={15}/></button>}
          {data.assistant_settings.goal && <div className="ai-context-summary">Seu objetivo: {data.assistant_settings.goal.length > 120 ? data.assistant_settings.goal.slice(0, 120) + '…' : data.assistant_settings.goal}</div>}<div className="chat-body" ref={chatBody} aria-live="polite">{!chat.length&&<div className="chat-message assistant"><span>{view==='ideas'?'Quer explorar uma possibilidade? Escreva o que gostaria de pensar. Suas ideias guardadas não são enviadas.':surface.can_register?'Conte o que quer fazer. Se surgir uma atividade, você revisa antes de registrar.':'Escreva uma dúvida sobre esta área ou escolha uma sugestão abaixo.'}</span></div>}{chat.map((turn, i) => <div key={i} className={`chat-message ${turn.role}`}><span>{turn.content}</span></div>)}{busy && <small className="chat-thinking">{liteChat?'Preparando sua resposta no Ritmo…':'Preparando…'}</small>}</div>
          {liteChat&&view==='overview'&&localQuestion&&<div className="lite-answer" role="status">
            <small>Consulta local · {localQuestion}</small><div ref={setChatResult}/>
            <button className="subtle-button" onClick={()=>openPriorities()}>Ver opções e revisar</button>
            <button className="subtle-button" onClick={()=>setLocalQuestion('')}>Fechar resposta</button>
          </div>}
          {chat.length>2&&<button className="subtle-button" onClick={()=>{const el=chatBody.current;if(el)el.scrollTop=el.scrollHeight;}}>Ver últimas mensagens</button>}{view==='routines'&&<label className="assistant-routine-context">Rotina em contexto<select aria-label="Rotina em contexto" value={contextRoutineId} onChange={event=>setContextRoutineId(event.target.value)}><option value="">Todas as rotinas</option>{data.routines.map(row=><option key={row.id} value={row.id}>{row.name}</option>)}</select></label>}{view==='projects'&&contextProjectId&&<p className="fine-print">Projeto em contexto: {data.projects.find(row=>row.id===contextProjectId)?.name}</p>}{pendingRegistration&&<AssistantRegistration key={pendingRegistration.id} proposal={pendingRegistration} routines={data.routines} request={api} refresh={refresh} disabled={busy}/>}<div className="chat-suggestions"><button disabled={busy} onClick={() => void sendChat(undefined,surface.primary_prompt,'primary_suggestion')}><Sparkles size={13} />{surface.primary}</button><button disabled={busy} onClick={()=>void sendChat(undefined,surface.secondary_prompt,'secondary_suggestion')}><Play size={12} />{surface.secondary}</button></div>{data.ai_provider !== 'local' && <label className="ai-consent"><input type="checkbox" checked={aiConsent} onChange={e => setAiConsent(e.target.checked)} />{liteChat?'Autorizo o uso desta conversa e do contexto da área no servidor do Ritmo.':'Autorizo enviar meu objetivo, o contexto desta área e esta conversa à '+(data.ai_provider==='groq'?'Groq.':'OpenAI.')}</label>}<form className="chat-input" onSubmit={sendChat}><input aria-label="Mensagem ao assistente" enterKeyHint="send" autoComplete="off" placeholder={listening ? 'Estou ouvindo…' : liteChat&&view==='overview'?'Tenho 20 minutos. Por onde começo?':surface.placeholder} value={message} onChange={e => {inputDrafts.current[contextKey]=e.target.value;setMessage(e.target.value);}} maxLength={2000} /><button type="button" className={listening ? 'icon-button recording' : 'icon-button'} aria-label={listening ? 'Parar gravação' : 'Usar microfone'} disabled={!!recorder.active} onClick={startVoice}><Mic size={17} /></button><button className="send-button" disabled={busy || !message.trim()} aria-label="Enviar mensagem"><ArrowRight size={17} /></button></form><div className="assistant-footer"><span>{surface.can_register?'A IA prepara. Você revisa e confirma o registro.':'Explore e reflita. Esta área não cria compromissos pelo chat.'}</span><button className={speak ? 'icon-button enabled' : 'icon-button'} aria-label={speak ? 'Desativar leitura de voz' : 'Ler respostas em voz alta'} disabled={!!recorder.active} onClick={() => setSpeak(!speak)}><Volume2 size={14} /></button></div><div className="assistant-context-hint"><button className="assistant-settings-link" onClick={() => setAssistantSettingsOpen(true)}>Seu contexto e a IA do Ritmo</button></div><p className="voice-note">O microfone usa o serviço de voz do navegador e pode enviar áudio ao fornecedor. Revise o texto antes de enviar.</p></section>
          </aside>}
        </div><footer className="page-footer"><span><Activity size={13} /> Menos pressa. Mais presença.</span><span>Feito para acompanhar o seu ritmo.</span></footer>
      </div>
    </main>

    {!ongoingConversation && !(view === 'overview' && focusCardVisible) && <SessionContinuity recoveryRemaining={recoveryRemaining} phase={data.timer.phase} running={data.timer.running} title={(activeTask?.title || 'Sua sessão')+(focusPlan?` · bloco ${focusPlan.block_number} de ${focusPlan.planned_blocks}`:'')} time={timerText} busy={busy || stopAt !== null} control={kind => kind === 'stop' ? requestStop() : void timerAction(kind)} returnToFocus={() => { setView('overview'); window.scrollTo({ top: 0, behavior: 'smooth' }); }} />}
    <RecordingBar recorder={recorder} open={id=>{setConversationToOpen(id);setView('conversations');}}/>
    {ongoingConversation && <ConversationBar item={ongoingConversation} now={now} busy={busy} open={() => { setConversationToOpen(ongoingConversation.id); setView('conversations'); window.scrollTo({ top: 0, behavior: 'smooth' }); }} control={kind => void run(()=>recorder.control(ongoingConversation,kind))} />}
    {pendingInvitation && <InvitationReview token={pendingInvitation} accountName={data.user.name} request={api} close={() => setPendingInvitation('')} accepted={async id => { setPendingInvitation(''); await refresh(); setConversationToOpen(id); setView('conversations'); }} />}
    {tomorrowOpen && tomorrowIso && <TomorrowDialog tasks={data.tasks} steps={taskSteps} existing={data.day_intentions?.tomorrow??null} tomorrow={tomorrowIso} request={api} close={()=>setTomorrowOpen(false)} saved={async message=>{setTomorrowOpen(false);setDayNotice(message);await refresh();}}/>}
    {accountAccessOpen && <AccountAccess close={()=>setAccountAccessOpen(false)} canRedirect={!recorder.active} refresh={refresh}/>}
    <AssistantSettings contextPath={'/assistant/context?'+contextQuery} open={assistantSettingsOpen} value={data.assistant_settings} close={() => setAssistantSettingsOpen(false)} saved={async () => { setAiConsent(false); await refresh(); }} />
    {taskModal && <TaskForm task={taskModal === 'new' ? null : taskModal} data={data} observations={data.routine_observations??{}} busy={busy} close={() => setTaskModal(null)} submit={body => run(async () => { if (taskModal === 'new') await api('/tasks', body); else setProposal(await api(`/tasks/${taskModal.id}/edit-proposal`, body)); setTaskModal(null); await refresh(); })} />}
    {collectionModal && <Modal title={collectionModal.item ? 'Editar ' + (collectionModal.type === 'routines' ? 'rotina' : 'categoria') : 'Criar ' + (collectionModal.type === 'routines' ? 'rotina' : 'categoria')} close={() => setCollectionModal(null)}><form onSubmit={e => { e.preventDefault(); const fd = new FormData(e.currentTarget); void run(async () => { const body = collectionModal.type === 'routines' ? { name: fd.get('name'), description: fd.get('description'), track_duration: fd.get('track_duration') === 'on' } : { name: fd.get('name'), color: fd.get('color') }; await api('/' + collectionModal.type + (collectionModal.item ? '/' + collectionModal.item.id : ''), body, collectionModal.item ? 'PUT' : 'POST'); setCollectionModal(null); await refresh(); }); }}><label>Nome<input autoFocus name="name" required maxLength={80} defaultValue={collectionModal.item?.name} /></label>{collectionModal.type === 'routines' ? <><label>Descrição<textarea name="description" maxLength={1000} defaultValue={collectionModal.item && 'description' in collectionModal.item ? collectionModal.item.description : ''} /></label><label className="project-next-choice"><input type="checkbox" name="track_duration" defaultChecked={!!(collectionModal.item && 'track_duration' in collectionModal.item && collectionModal.item.track_duration)}/><span>Perguntar quanto tempo levou ao concluir<br/><small>Opcional. Guarda a estimativa da época, o total informado e o tempo de foco medido, sem metas.</small></span></label></> : <label>Cor<input type="color" name="color" defaultValue={collectionModal.item && 'color' in collectionModal.item ? collectionModal.item.color : '#658a76'} /></label>}<div className="form-actions"><button type="button" className="secondary" onClick={() => setCollectionModal(null)}>Cancelar</button><button disabled={busy} className="primary">Salvar</button></div></form></Modal>}
    {proposal && <Modal title="Vamos confirmar?" close={() => setProposal(null)}><p className="proposal-intro">{proposal.summary}</p>{proposal.capacity&&<CapacitySummary capacity={proposal.capacity} tasks={data.tasks} options={planOptions} busy={busy} replan={replan}/>}<div className="proposal-changes">{!proposal.capacity&&proposal.changes.map((c, i) => { const before = data.tasks.find(t => t.id === c.task_id); return <div className="proposal-change" key={i}><strong>{c.title}</strong>{c.action === 'edit' ? <><p>{dateText(before?.scheduled_at ?? null)} <ArrowRight size={13} /> {dateText(c.values && "scheduled_at" in c.values ? c.values.scheduled_at ?? null : before?.scheduled_at ?? null)}</p>{c.values?.title && <small>Novo título: {c.values.title} · {c.values.minutes} min de foco / {c.values.break_minutes} min de pausa · prioridade {c.values.priority}<br />Categoria: {data.categories.find(x => x.id === c.values?.category_id)?.name || 'Sem categoria'} · Rotina: {data.routines.find(x => x.id === c.values?.routine_id)?.name || 'Sem rotina'}<br />{c.values.notes}</small>}</> : <p>{c.action === 'start' ? `Iniciar ${Math.min(30,before?.minutes||30)} minutos neste bloco, de ${before?.minutes} previstos no total` : c.action === 'complete' ? 'Marcar como concluída e salvar o foco em andamento' : 'Remover da agenda e preservar o tempo registrado'}</p>}</div>; })}</div><p className="fine-print">Válida por 10 minutos. Se sua agenda mudar, você precisará revisar uma nova proposta.</p><div className="form-actions"><button data-safe-action className="secondary" onClick={() => setProposal(null)}>Cancelar</button><button className="primary" disabled={busy} onClick={() => run(async () => { await api(`/proposals/${proposal.id}/confirm`, {}); const completed=proposal.changes.find(c=>c.action==='complete'); setProposal(null); if(completed){const task=data.tasks.find(t=>t.id===completed.task_id);const routine=task?.routine_id?data.routines.find(r=>r.id===task.routine_id):undefined;setTransition({ended:completed.task_id,askDuration:routine?.track_duration?completed.task_id:null});} await refresh(); })}><Check size={17} />{proposal.capacity?'Aceitar assim':'Confirmar alterações'}</button></div></Modal>}
    {busy && <div className="busy-indicator" role="status">Um instante…</div>}
    {stopAt !== null && <div className="undo-toast" role="status"><span>Encerrando o bloco em {Math.max(1, Math.ceil((stopAt - Date.now()) / 1000))} s. O tempo feito será salvo.</span><button type="button" className="secondary" onClick={() => setStopAt(null)}><Undo2 size={16} aria-hidden="true" />Desfazer</button><button type="button" className="primary" onClick={() => setStopAt(Date.now())}>Encerrar agora</button></div>}
    {stopAt === null && reminders.notice && <div className="undo-toast" role="status"><span>{reminders.notice}</span><button type="button" className="secondary" onClick={reminders.clearNotice}>Ok</button></div>}
  </div>;
}

function Brand() { return <div className="brand"><span><i /><i /><i /><i /></span>ritmo<span className="brand-period">.</span></div>; }

function Auth({ error, busy, submit, invitationPending }: { invitationPending?: boolean; error: string; busy: boolean; submit: (path: string, body: unknown) => Promise<void> }) {
  const [register, setRegister] = useState(false);
  const [termsVersion, setTermsVersion] = useState<number|null>(null);
  return <div className="auth-page"><section className="auth-story"><Brand /><span className="auth-eyebrow">UM POUCO MAIS DE PRESENÇA</span><h1>O seu tempo.<br />O seu ritmo.</h1><p>Organize o que importa, encontre seu foco<br />e crie espaço para respirar.</p><div className="auth-orbit"><div /><div /><div /><Leaf size={50} /></div><span className="auth-caption">Pequenos passos. Dias com mais intenção.</span></section><section className="auth-form"><div><div className="auth-mobile-brand"><Brand /></div><span className="eyebrow">BEM-VINDO AO SEU ESPAÇO</span><h2>{register ? 'Comece um novo ritmo.' : 'Bom ter você por aqui.'}</h2><p>{invitationPending ? 'Você recebeu um convite. Entre com sua própria conta ou crie uma para revisar e aceitar.' : register ? 'Crie sua conta e cuide do seu tempo.' : 'Entre para continuar de onde parou.'}</p><InstallEntry className="auth-install-entry auth-install-primary"/>{error && <div role="alert" className="auth-error">{error}</div>}<GoogleAccess register={register} termsVersion={termsVersion}/>{register && <SignupTerms onChange={setTermsVersion}/>}<form onSubmit={e => { e.preventDefault(); const fd = new FormData(e.currentTarget); void submit(register ? '/auth/register' : '/auth/login', { email: fd.get('email'), password: fd.get('password'), name: fd.get('name') || 'Você', ...(register?{accept_terms_version:termsVersion}:{}) }); }}>{register && <label>Como podemos chamar você?<input name="name" enterKeyHint="next" autoComplete="given-name" maxLength={80} required placeholder="Seu nome" /></label>}<label>E-mail<input type="email" name="email" inputMode="email" autoCapitalize="none" spellCheck={false} enterKeyHint="next" autoComplete={register ? 'email' : 'username'} required placeholder="voce@exemplo.com" maxLength={254} /></label><label>Senha<input type="password" name="password" enterKeyHint="go" autoComplete={register ? 'new-password' : 'current-password'} required minLength={10} maxLength={128} aria-describedby="password-hint" placeholder="Pelo menos 10 caracteres" /></label><small id="password-hint" className="field-hint">{register ? 'Mínimo de 10 caracteres.' : ''}</small><button className="primary auth-submit" disabled={busy || (register && !termsVersion)}>{busy ? 'Um instante…' : register ? 'Criar meu espaço' : 'Entrar no meu espaço'}<ArrowRight size={17} /></button></form><p className="auth-switch">{register ? 'Já tem uma conta?' : 'Seu primeiro dia por aqui?'} <button onClick={() => {setTermsVersion(null);setRegister(!register);}}>{register ? 'Entrar' : 'Criar conta'}</button></p><div className="auth-privacy"><Leaf size={15} /> Seus dados ficam no servidor do Ritmo.<br />A IA externa só recebe dados com sua autorização.</div></div></section></div>;
}

function DayStats({pending,focus,completed}:{pending:number;focus:number;completed:number}) {
  return <div className="stats-grid"><div className="stat"><span className="stat-icon sage"><ListTodo size={20}/></span><div><span>Atividades para hoje</span><strong>{pending}</strong></div></div><div className="stat"><span className="stat-icon peach"><Target size={20}/></span><div><span>Tempo de foco hoje</span><strong>{duration(focus)}</strong></div></div><div className="stat"><span className="stat-icon lavender"><CheckCircle2 size={20}/></span><div><span>Atividades concluídas</span><strong>{completed}</strong></div></div></div>;
}
