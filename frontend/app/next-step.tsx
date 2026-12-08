'use client';

import {ArrowRight, Leaf, Play, Plus} from 'lucide-react';
import type {FocusPlan} from './focus-plan';

type Activity = {id: string; title: string; minutes: number; break_minutes: number; scheduled_at: number | null; priority: number; focus_plan: FocusPlan};
export function nextActivity(tasks: Activity[], now: number, selectedId: string | null) {
  const chosen = tasks.find(task => task.id === selectedId);
  if (chosen) return chosen;
  // A future appointment is never silently selected for an early start.
  return tasks.filter(task => task.scheduled_at === null || task.scheduled_at <= now)
    .sort((a, b) => (a.scheduled_at ?? Infinity) - (b.scheduled_at ?? Infinity) || a.priority - b.priority)[0] ?? null;
}

export default function NextStep({tasks, selectedId, now, busy, choose, start, create, explore, conversation, resumeProjects, support = null, shortTime = null, chosenNote = null, open = false}: {
  tasks: Activity[]; selectedId: string | null; now: number; busy: boolean;
  choose: (id: string) => void; start: (id: string) => void; create: () => void; explore: () => void;
  conversation: (() => void) | null;
  resumeProjects: (() => void) | null;
  support?: React.ReactNode;
  shortTime?: React.ReactNode;
  chosenNote?: string | null;
  open?: boolean;
}) {
  const task = nextActivity(tasks, now, selectedId);
  const minutes = task ? Math.ceil((task.focus_plan?.next_block_seconds ?? Math.min(task.minutes, 30) * 60) / 60) : 0;
  const scheduled = (value: number) => new Date(value * 1000).toLocaleString('pt-BR', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'});
  return <section className="next-step" aria-label="Seu próximo passo">
    <span className="section-kicker"><Leaf size={17} aria-hidden="true"/>UM PASSO DE CADA VEZ</span>
    {conversation ? <>
      <h2>Sua conversa continua.</h2><p>Volte à sessão em andamento. O foco nas atividades pode esperar.</p>
      <button className="primary" onClick={conversation}>Voltar à conversa<ArrowRight size={17}/></button>
    </> : task ? <>
      <p className="next-step-intro">{chosenNote && task.id === selectedId ? chosenNote : 'Uma atividade possível para agora'}</p><h2 tabIndex={-1}>{task.title}</h2>
      <p>{minutes} min neste bloco · pausa de {Math.max(5, task.break_minutes)} min depois.</p>
      {task.focus_plan?.extra_block && <p>Você já dedicou o tempo previsto. Confira a entrega; outro bloco de foco é opcional.</p>}
      {task.scheduled_at !== null && <p className="next-step-schedule">Programada para {scheduled(task.scheduled_at)}. Você decide quando começar.</p>}
      <button className="primary" disabled={busy} onClick={() => start(task.id)}><Play size={17}/>Começar a focar</button>
      <small>Você revisa a atividade antes de iniciar. Tempo dedicado não significa entrega concluída.</small>
      {support}
    </> : tasks.length ? <>
      <h2>Há espaço para escolher.</h2><p>Suas atividades estão programadas para depois. Se quiser começar outra agora, escolha abaixo; nenhum horário será alterado.</p>
    </> : resumeProjects ? <>
      <h2>Seu projeto pode continuar.</h2><p>Volte de onde está e escolha um próximo passo. Não precisa compensar os dias anteriores.</p>
      <button className="primary" onClick={resumeProjects}>Retomar um projeto<ArrowRight size={17}/></button>
    </> : <>
      <h2>Por onde você quer começar?</h2><p>Uma atividade pequena já é um começo. Você não precisa organizar o dia inteiro.</p>
      <button className="primary" onClick={create}><Plus size={17}/>Nova atividade</button>
      <button className="next-step-alternative" onClick={explore}>Prefiro guardar uma ideia<ArrowRight size={16}/></button>
    </>}
    {!conversation && tasks.length > 0 && <details className="next-step-choice" open={open || undefined}>
      <summary>{task ? 'Escolher outra atividade' : 'Escolher uma atividade'}</summary>
      <label>Atividade para o próximo foco<select value={task?.id ?? ''} onChange={event => choose(event.target.value)}>
        {!task && <option value="" disabled>Escolha quando fizer sentido</option>}
        {tasks.map(item => <option value={item.id} key={item.id}>{item.title}{item.scheduled_at !== null ? ` · ${scheduled(item.scheduled_at)}` : ' · sem horário'}</option>)}
      </select></label><p>Escolher aqui não inicia o timer nem muda sua agenda.</p>
      {shortTime}
    </details>}
  </section>;
}
