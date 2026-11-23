'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import ProjectProgress, { type Milestone, type ProjectEntry } from './project-progress';
import TaskForm from './task-form';
import { ArrowLeft, ArrowRight, Edit3, Folder, Play, Plus, Target, X } from 'lucide-react';

export type Project = {
  id: string; name: string; outcome: string; starts_on: string; due_on: string; timezone: string;
  next_task_id: string | null; version: number; total_days: number; day_number: number;
  days_remaining: number; starts_in_days: number; overdue_days: number; elapsed_percent: number;
  milestones: Milestone[]; entries: ProjectEntry[]; milestones_total: number; milestones_done: number; focus_seconds: number; active_focus_seconds: number; delivery_percent: number | null;
};
export type TaskProject = { task_id: string; project_id: string };
type Task = { id: string; title: string; status: string };
type Request = (path: string, body?: unknown, method?: string) => Promise<unknown>;
const dedicated = (seconds: number) => `${Math.floor(seconds / 3600)}h${String(Math.floor(seconds % 3600 / 60)).padStart(2, '0')}`;

export default function Projects({ projects, tasks, links, categories, routines, busy, request, perform, refresh, start, initialProjectId,onSelection }: {
  onSelection?:(id:string|null)=>void;initialProjectId?: string | null; projects: Project[]; tasks: Task[]; links: TaskProject[]; busy: boolean; request: Request;
  categories: {id: string; name: string}[]; routines: {id: string; name: string}[];
  perform: (fn: () => Promise<void>) => Promise<void>; refresh: () => Promise<void>; start: (taskId: string) => void;
}) {
  const [selected, setSelected] = useState<string | null>(initialProjectId || null);
  const [dialog, setDialog] = useState<'create' | 'edit' | 'link' | 'next' | 'activity' | null>(null);
  const creationRequest = useRef('');
  const nextCard = useRef<HTMLDivElement>(null);
  const versionOnOpen = useRef(0);
  const linksOnOpen = useRef<TaskProject[]>([]);
  const [formError, setFormError] = useState('');
  useEffect(()=>{onSelection?.(selected);return()=>onSelection?.(null);},[selected,onSelection]);
  const current = projects.find(p => p.id === selected);
  const linked = tasks.filter(t => links.some(link => link.task_id === t.id && link.project_id === current?.id));
  const next = linked.find(t => t.id === current?.next_task_id && t.status === 'pending');
  function openDialog(kind: 'create' | 'edit' | 'link' | 'next' | 'activity') {
    if (kind === 'activity') creationRequest.current = crypto.randomUUID();
    versionOnOpen.current = current?.version || 0; linksOnOpen.current = links; setFormError(''); setDialog(kind);
  }
  async function mutate(fn: () => Promise<void>) {
    setFormError('');
    await perform(async () => { try { await fn(); } catch (error) { setFormError((error as Error).message); throw error; } });
  }
  function saveProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fd = new FormData(event.currentTarget);
    void mutate(async () => {
      await request('/projects' + (dialog === 'edit' && current ? '/' + current.id : ''), {
        name: fd.get('name'), outcome: fd.get('outcome'), starts_on: fd.get('starts_on'), due_on: fd.get('due_on'),
        timezone: fd.get('timezone'), expected_version: dialog === 'edit' ? versionOnOpen.current : 0,
      }, dialog === 'edit' ? 'PUT' : 'POST');
      setDialog(null); await refresh();
    });
  }
  const date = (value: string) => new Date(value + 'T12:00:00').toLocaleDateString('pt-BR');
  return <section className="projects-workspace" aria-label="Meus projetos">
    <div className="section-heading"><div><h2>{current ? current.name : 'Projetos assumidos'}</h2><p>{current ? current.outcome : 'Um resultado que importa. Um próximo passo possível.'}</p></div>{!current && <button className="secondary" disabled={busy} onClick={() => openDialog('create')}><Plus size={16} />Novo projeto</button>}</div>
    {current ? <>
      <div className="project-detail-actions"><button className="subtle-button" onClick={() => setSelected(null)}><ArrowLeft size={15} />Todos os projetos</button><button className="subtle-button" disabled={busy} onClick={() => openDialog('edit')}><Edit3 size={14} />Editar projeto</button></div>
      <div ref={nextCard} className="project-next"><span className="section-kicker"><Target size={15} />PRÓXIMA AÇÃO</span><h3>{next?.title || 'Qual pequeno passo ajuda você a continuar?'}</h3><p>Você pode voltar de onde está. Não precisa compensar os dias anteriores.</p><div className="project-detail-actions">{next && <button className="primary" disabled={busy} onClick={() => start(next.id)}><Play size={15} />Iniciar próxima ação</button>}<button className={next ? 'secondary' : 'primary'} disabled={busy} onClick={() => openDialog('next')}>{next ? 'Escolher outra ação' : 'Definir próxima ação'}</button></div></div>
      <div className="project-metrics"><div><small>Prazo percorrido</small><strong>{current.elapsed_percent}%</strong><span>{current.starts_in_days ? `Começa em ${current.starts_in_days} dias` : `Dia ${current.day_number} de ${current.total_days}`}</span><span>{current.overdue_days ? `${current.overdue_days} dias após o prazo` : `${current.days_remaining} dias restantes após hoje`}</span></div><div><small>Tempo dedicado e registrado</small><strong>{dedicated(current.focus_seconds)}</strong><span>{current.active_focus_seconds ? `+ ${dedicated(current.active_focus_seconds)} na sessão atual, ainda não finalizada` : 'Sessões de foco encerradas'}</span></div><div><small>Entregas</small><strong className={current.delivery_percent === null ? "project-no-deliveries" : ""}>{current.delivery_percent === null ? "Ainda não definidas" : `${current.delivery_percent}%`}</strong><span>{current.milestones_total ? `${current.milestones_done}/${current.milestones_total} marcos concluídos, todos com o mesmo peso.` : "Tempo de foco não é percentual de conclusão."}</span></div></div>
      <p className="fine-print">{date(current.starts_on)} a {date(current.due_on)} · {current.timezone}. Dias de calendário, incluindo início e prazo.</p>
      <ProjectProgress key={current.id} project={current} busy={busy} request={request} perform={perform} refresh={refresh} />
      <div className="section-heading"><div><h3>Atividades deste projeto</h3><p>Vincular uma atividade não inicia o foco nem muda sua agenda.</p></div><div className="project-detail-actions"><button className="secondary" disabled={busy} onClick={() => openDialog('activity')}><Plus size={15} />Nova atividade no projeto</button><button className="subtle-button" disabled={busy || !tasks.some(task => !linked.some(item => item.id === task.id))} onClick={() => openDialog('link')}>Vincular existente</button></div></div>
      {linked.length ? linked.map(task => <div className="project-task" key={task.id}><span>{task.title}<small>{task.status === 'done' ? 'Concluída' : 'Pendente'}</small></span><div>{task.status === 'pending' && <button className="icon-button" aria-label={`Iniciar ${task.title}`} disabled={busy} onClick={() => start(task.id)}><Play size={16} /></button>}<button className="subtle-button" disabled={busy} onClick={() => void mutate(async () => { await request(`/tasks/${task.id}/project`, { project_id: null, expected_project_id: current.id }, 'PUT'); await refresh(); })}>Desvincular</button></div></div>) : <p className="project-empty">Crie uma atividade aqui ou vincule uma que você já tem. Você revisa o foco e as pausas antes de salvar.</p>}
    </> : projects.length ? <div className="project-list">{projects.map(project => <article className="project-card" key={project.id}><Folder size={22} /><h3>{project.name}</h3><p>{project.outcome}</p><div className="project-card-metrics"><span>{project.starts_in_days ? 'Ainda não começou' : `Dia ${project.day_number} de ${project.total_days}`}</span><span>{dedicated(project.focus_seconds)} dedicadas</span></div><p className="project-card-next">Próximo passo: {tasks.find(task=>task.id===project.next_task_id&&task.status==='pending')?.title||'escolher uma ação possível'}</p><button className="primary" onClick={() => setSelected(project.id)}>Retomar projeto<ArrowRight size={15} /></button></article>)}</div> : <div className="empty-state"><Folder size={30} /><h3>Uma intenção pode ganhar um próximo passo.</h3><p>Defina o resultado e o prazo. Você não precisa planejar tudo agora.</p><button className="primary" disabled={busy} onClick={() => openDialog('create')}><Plus size={16} />Criar primeiro projeto</button></div>}
    {dialog === 'activity' && current && <TaskForm task={null} data={{categories, routines}} busy={busy} projectName={current.name} error={formError} close={() => setDialog(null)} submit={async (body, asNext) => mutate(async () => {
      await request(`/projects/${current.id}/tasks`, {...body as Record<string, unknown>, request_id: creationRequest.current, expected_project_version: versionOnOpen.current, as_next_action: asNext});
      setDialog(null); await refresh();
    })}/>}
    {dialog && dialog !== 'activity' && <ProjectDialog title={dialog === 'create' ? 'Novo projeto' : dialog === 'edit' ? 'Editar projeto' : dialog === 'next' ? 'Definir próxima ação' : 'Vincular atividade'} close={() => setDialog(null)}>
      {formError && <p className="ai-settings-error project-form-error" role="alert">{formError}</p>}
      {(dialog === 'create' || dialog === 'edit') ? <form onSubmit={saveProject}>
        <label>Nome do projeto<input name="name" required autoFocus maxLength={120} defaultValue={dialog === 'edit' ? current?.name : ''} placeholder="Ex.: Meu livro" /></label>
        <label>Qual resultado você quer entregar?<textarea name="outcome" required maxLength={1500} defaultValue={dialog === 'edit' ? current?.outcome : ''} placeholder="Ex.: Primeiro rascunho pronto para revisão" /></label>
        <div className="form-grid"><label>Data de início<input type="date" name="starts_on" required defaultValue={dialog === 'edit' ? current?.starts_on : new Date().toLocaleDateString('en-CA')} /></label><label>Prazo<input type="date" name="due_on" required defaultValue={dialog === 'edit' ? current?.due_on : ''} /></label></div>
        <label>Fuso do projeto<input name="timezone" required maxLength={80} defaultValue={dialog === 'edit' ? current?.timezone : Intl.DateTimeFormat().resolvedOptions().timeZone} /></label>
        <p className="fine-print">O prazo acompanha o calendário. A dedicação será registrada separadamente.</p><div className="form-actions"><button className="primary" disabled={busy}>Salvar projeto</button></div>
      </form> : dialog === 'next' && current ? <form onSubmit={e => { e.preventDefault(); const taskId = String(new FormData(e.currentTarget).get('task_id') || ''); void mutate(async () => { await request(`/projects/${current.id}/next-action`, { task_id: taskId || null, expected_version: versionOnOpen.current }, 'PUT'); setDialog(null); await refresh(); }); }}><label>Próxima atividade<select name="task_id" defaultValue={current.next_task_id || ''}><option value="">Ainda vou escolher</option>{linked.filter(t => t.status === 'pending').map(t => <option key={t.id} value={t.id}>{t.title}</option>)}</select></label>{!linked.some(task => task.status === 'pending') && <p className="project-empty">Ainda não há atividade pendente neste projeto. <button type="button" className="subtle-button" disabled={busy} onClick={() => openDialog('activity')}>Criar atividade neste projeto</button></p>}<p className="fine-print">Apenas atividades pendentes deste projeto. Nenhuma será iniciada automaticamente.</p><div className="form-actions"><button className="primary" disabled={busy}>Salvar próxima ação</button></div></form> : current && <form onSubmit={e => { e.preventDefault(); const taskId = String(new FormData(e.currentTarget).get('task_id')); void mutate(async () => { await request(`/tasks/${taskId}/project`, { project_id: current.id, expected_project_id: linksOnOpen.current.find(l => l.task_id === taskId)?.project_id || null }, 'PUT'); setDialog(null); await refresh(); }); }}><label>Atividade existente<select name="task_id" required defaultValue=""><option value="" disabled>Selecione uma atividade</option>{tasks.filter(t => !linked.some(l => l.id === t.id)).map(t => <option key={t.id} value={t.id}>{t.title}{links.some(l => l.task_id === t.id) ? ' (mover de outro projeto)' : ''}</option>)}</select></label><p className="fine-print">Sessões antigas mantêm o projeto em que foram iniciadas. O vínculo vale para novos blocos de foco.</p><div className="form-actions"><button className="primary" disabled={busy}>Salvar vínculo</button></div></form>}
    </ProjectDialog>}
  </section>;
}

function ProjectDialog({title, close, children}: {title: string; close: () => void; children: React.ReactNode}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return <dialog aria-label={title} ref={ref} className="modal" onCancel={close}><div className="modal-heading"><h2>{title}</h2><button className="icon-button" aria-label="Fechar projeto" onClick={close}><X size={20} /></button></div>{children}</dialog>;
}
