'use client';
import {useState} from 'react';
import {ArrowRight} from 'lucide-react';
import Modal from './modal';
import {FocusPlanPreview} from './focus-plan';
import type {Observation} from './day-planning';

type EditableTask = {
  title: string; notes: string; category_id: string | null; routine_id: string | null; minutes: number; break_minutes: number; priority: number; scheduled_at: number | null;
  prep_minutes?: number | null; prep_reminder?: boolean; fixed_time?: boolean; duration_unknown?: boolean;
};
type TaskFormData = {categories: {id: string; name: string}[]; routines: {id: string; name: string; track_duration?: boolean}[]};
const toInput = (s: number | null) => s ? new Date(s * 1000 - new Date(s * 1000).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : '';

export default function TaskForm({task, data, busy, close, submit, projectName, error, observations = {}}: {
  task: EditableTask | null; data: TaskFormData; busy: boolean; close: () => void; submit: (body: unknown, asNext: boolean) => Promise<void>;
  projectName?: string; error?: string; observations?: Record<string, Observation[]>;
}) {
  const [planned, setPlanned] = useState(task?.minutes || 30);
  const [rest, setRest] = useState(Math.max(5, task?.break_minutes || 5));
  const [routineId, setRoutineId] = useState(task?.routine_id || '');
  const [when, setWhen] = useState(toInput(task?.scheduled_at || null));
  const [prep, setPrep] = useState(task?.prep_minutes ? String(task.prep_minutes) : '');
  const history = (routineId ? observations[routineId] ?? [] : []).filter(item => item.reported_minutes !== null).slice(0, 3);
  return <Modal title={task ? 'Editar atividade' : projectName ? 'Nova atividade no projeto' : 'Uma nova atividade'} close={close} busy={busy}>
    {projectName && <p className="fine-print">Projeto: <strong>{projectName}</strong>. A atividade será criada e vinculada ao salvar.</p>}
    {error && <p className="project-form-error" role="alert">{error}</p>}
    <form onSubmit={e => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      const scheduled = fd.get('scheduled_at') ? new Date(String(fd.get('scheduled_at'))).getTime() / 1000 : null;
      const prepValue = scheduled !== null && fd.get('prep_minutes') ? Number(fd.get('prep_minutes')) : 0;
      void submit({
        title: fd.get('title'), notes: fd.get('notes'), minutes: Number(fd.get('minutes')), break_minutes: Number(fd.get('break_minutes')), priority: Number(fd.get('priority')),
        scheduled_at: scheduled, category_id: fd.get('category_id') || null, routine_id: fd.get('routine_id') || null,
        // Absent preparation keeps the original time; 0 removes it.
        prep_minutes: prepValue || null, prep_reminder: prepValue > 0 && fd.get('prep_reminder') === 'on',
        fixed_time: scheduled !== null && fd.get('fixed_time') === 'on', duration_unknown: fd.get('duration_unknown') === 'on',
      }, fd.get('as_next_action') === 'on');
    }}>
      <label>O que você quer fazer?<input autoFocus name="title" enterKeyHint="next" placeholder="Ex.: Ler um capítulo" required maxLength={160} defaultValue={task?.title}/></label>
      <div className="form-grid">
        <label>Categoria<select aria-label="Categoria" name="category_id" defaultValue={task?.category_id || ''}><option value="">Sem categoria</option>{data.categories.map(c => <option value={c.id} key={c.id}>{c.name}</option>)}</select></label>
        <label>Rotina<select aria-label="Rotina" name="routine_id" value={routineId} onChange={event => setRoutineId(event.target.value)}><option value="">Sem rotina</option>{data.routines.map(r => <option value={r.id} key={r.id}>{r.name}</option>)}</select></label>
      </div>
      {history.length > 0 && <div className="routine-history" role="group" aria-label="Vezes anteriores desta rotina">
        <p>Vezes anteriores: {history.map(item => `${item.reported_minutes} min (previsto ${item.estimate_minutes})`).join(' · ')}{history.length < 3 ? '. Poucos registros, mostrados como estão.' : '.'}</p>
        <button type="button" className="next-step-alternative" onClick={() => setPlanned(history[0].reported_minutes!)}>Usar {history[0].reported_minutes} min como duração prevista</button>
      </div>}
      <div className="form-grid">
        <label>Duração prevista (minutos)<input name="minutes" type="number" inputMode="numeric" min={1} max={240} value={planned} onChange={event => setPlanned(Number(event.target.value))} required/></label>
        <label>Pausa (minutos)<input name="break_minutes" type="number" inputMode="numeric" min={5} max={60} value={rest} onChange={event => setRest(Number(event.target.value))} required/></label>
      </div>
      <label className="project-next-choice"><input type="checkbox" name="duration_unknown" defaultChecked={!!task?.duration_unknown}/><span>Ainda não sei quanto tempo leva<br/><small>Fica fora de “Tenho só alguns minutos” e da soma do Organizar dia.</small></span></label>
      <div className="form-grid">
        <label>Quando? (opcional)<input name="scheduled_at" type="datetime-local" value={when} onChange={event => setWhen(event.target.value)}/></label>
        <label>Prioridade<select aria-label="Prioridade" name="priority" defaultValue={task?.priority || 2}><option value="1">Alta</option><option value="2">Normal</option><option value="3">Baixa</option></select></label>
      </div>
      {when && <fieldset className="prep-fields">
        <legend>Horário marcado</legend>
        <label className="project-next-choice"><input type="checkbox" name="fixed_time" defaultChecked={!!task?.fixed_time}/><span>É um compromisso com horário fixo<br/><small>O Organizar dia não move este horário.</small></span></label>
        <label>Quanto tempo antes você precisa começar a se preparar ou sair? (minutos, opcional)<input name="prep_minutes" type="number" inputMode="numeric" min={0} max={720} value={prep} onChange={event => setPrep(event.target.value)} placeholder="Ex.: 35"/></label>
        {Number(prep) > 0 && <label className="project-next-choice"><input type="checkbox" name="prep_reminder" defaultChecked={!!task?.prep_reminder}/><span>Avisar quando for hora de se preparar<br/><small>Só com lembretes ativos. A notificação não mostra o título.</small></span></label>}
      </fieldset>}
      <FocusPlanPreview minutes={planned} rest={rest}/>
      <label>Uma observação?<textarea name="notes" maxLength={2000} defaultValue={task?.notes} placeholder="Deixe uma nota para você…"/></label>
      {projectName && <label className="project-next-choice"><input type="checkbox" name="as_next_action"/><span>Definir como próxima ação<br/><small>Substitui a próxima ação atual. O foco começa somente quando você escolher Iniciar.</small></span></label>}
      <p className="fine-print">Horários no fuso deste dispositivo. A agenda reserva todos os blocos e pausas; 2h de foco com pausas de 5 min reservam 2h20.</p>
      <div className="form-actions"><button type="button" className="secondary" disabled={busy} onClick={close}>Cancelar</button><button className="primary" disabled={busy}>{task ? 'Revisar alterações' : 'Adicionar atividade'}<ArrowRight size={16}/></button></div>
    </form>
  </Modal>;
}
