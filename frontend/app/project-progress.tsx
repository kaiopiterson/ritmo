'use client';
import {useConfirmation} from './confirmation';
import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, Circle, Edit3, Plus, RotateCcw, X } from 'lucide-react';

export type Milestone = { id: string; title: string; criterion: string; done: boolean; archived: boolean; version: number };
export type ProjectEntry = { id: string; kind: string; content: string; created_at: number };
type ProgressProject = { id: string; version: number; milestones: Milestone[]; milestones_total: number; milestones_done: number; delivery_percent: number | null; entries: ProjectEntry[] };
type Request = (path: string, body?: unknown, method?: string) => Promise<unknown>;
const kinds: Record<string,string> = { action: 'Ação registrada', decision: 'Decisão', note: 'Nota', milestone: 'Marco', project: 'Projeto' };

export default function ProjectProgress({ project, busy, request, perform, refresh }: {
  project: ProgressProject; busy: boolean; request: Request; perform: (fn:()=>Promise<void>)=>Promise<void>; refresh: ()=>Promise<void>;
}) {
  const {confirm:confirmAction}=useConfirmation();
  const [dialog,setDialog]=useState<{kind:'milestone'|'entry';item?:Milestone;version:number;requestId:string}|null>(null);
  const [error,setError]=useState('');
  const [older,setOlder]=useState<ProjectEntry[]>([]);
  const [hasMore,setHasMore]=useState(project.entries.length===20);
  const history=useRef<HTMLDetailsElement>(null);
  useEffect(()=>{setOlder([]);setHasMore(project.entries.length===20);},[project.entries[0]?.id,project.id]);
  function open(kind:'milestone'|'entry',item?:Milestone){setError('');setDialog({kind,item,version:project.version,requestId:crypto.randomUUID()});}
  async function mutate(fn:()=>Promise<void>){setError('');await perform(async()=>{try{await fn();}catch(e){setError((e as Error).message);throw e;}});}
  async function change(item:Milestone,values:Record<string,unknown>){await mutate(async()=>{await request('/milestones/'+item.id,{...values,expected_version:item.version,expected_project_version:project.version},'PUT');await refresh();});}
  async function archive(item:Milestone){
    const removing=!item.archived;
    const total=project.milestones_total+(removing?-1:1);
    const done=project.milestones_done+(item.done?(removing?-1:1):0);
    const calculation=total ? `${done}/${total} marcos (${Math.round(done/total*100)}%)` : 'Entregas ainda não definidas';
    if(await confirmAction({title:removing?'Retirar marco do cálculo':'Restaurar marco no cálculo',description:`${removing?'Retirar':'Restaurar'} “${item.title}” ${removing?'do':'no'} cálculo? O resultado será: ${calculation}. O histórico será preservado.`,confirmLabel:removing?'Retirar marco do cálculo':'Restaurar marco no cálculo'})) void change(item,{archived:removing});
  }
  const entries=[...project.entries,...older].filter((item,index,all)=>all.findIndex(other=>other.id===item.id)===index);
  function row(item:Milestone){return <article className="milestone-row" key={item.id}><div><strong>{item.title}</strong><p><b>Concluído quando:</b> {item.criterion}</p><small>{item.archived?'Fora do cálculo':item.done?'Entrega concluída':'Entrega pendente'}</small></div><div className="milestone-actions">{!item.archived&&<><button className="secondary" disabled={busy} aria-label={`${item.done?'Reabrir':'Concluir'} marco ${item.title}`} onClick={()=>void change(item,{done:!item.done})}>{item.done?<RotateCcw size={14}/>:<CheckCircle2 size={14}/>}{item.done?'Reabrir':'Concluir marco'}</button><button className="icon-button" disabled={busy} aria-label={`Editar marco ${item.title}`} onClick={()=>open('milestone',item)}><Edit3 size={15}/></button></>}<button className="subtle-button" disabled={busy} onClick={()=>archive(item)}>{item.archived?'Restaurar marco':'Retirar do cálculo'}</button></div></article>;}
  return <section className="project-growth" aria-label="Entregas e avanços">
    {!dialog&&error&&<p className="ai-settings-error" role="alert">{error}</p>}
    <details className="growth-section"><summary>Marcos e entregas <span>{project.milestones_done}/{project.milestones_total}</span></summary><p className="fine-print">Todos têm o mesmo peso. Percentual = marcos concluídos ÷ marcos ativos × 100. Foco e registros manuais não alteram esse cálculo.</p><button className="secondary" disabled={busy} onClick={()=>open('milestone')}><Plus size={15}/>Adicionar marco</button>{project.milestones.filter(item=>!item.archived).map(row)}{!project.milestones_total&&<p className="project-empty">Defina uma pequena entrega e como você saberá que ficou pronta.</p>}{project.milestones.some(item=>item.archived)&&<details className="archived-milestones"><summary>Marcos fora do cálculo</summary>{project.milestones.filter(item=>item.archived).map(row)}</details>}</details>
    <details ref={history} className="growth-section"><summary>Histórico e avanços</summary><p className="fine-print">Registre o que fez ou decidiu, mesmo sem timer. Estes textos ficam no Ritmo e não entram no contexto enviado à IA.</p><button className="secondary" disabled={busy} onClick={()=>open('entry')}><Plus size={15}/>Registrar avanço</button>{entries.map(entry=><article className="project-entry" key={entry.id}><small>{kinds[entry.kind]||'Registro'} · {new Date(entry.created_at*1000).toLocaleString('pt-BR')}</small><p>{entry.content}</p></article>)}{!entries.length&&<p className="project-empty">Um passo pequeno também merece ser lembrado.</p>}{hasMore&&<button className="subtle-button" disabled={busy} onClick={()=>void mutate(async()=>{const result=await request(`/projects/${project.id}/entries?offset=${entries.length}`) as {entries:ProjectEntry[];has_more:boolean};setOlder([...older,...result.entries]);setHasMore(result.has_more);})}>Ver registros anteriores</button>}</details>
    {dialog&&<GrowthDialog title={dialog.kind==='entry'?'Registrar avanço':dialog.item?'Editar marco':'Adicionar marco'} close={()=>setDialog(null)}>
      {error&&<p className="ai-settings-error project-form-error" role="alert">{error}</p>}
      <form onSubmit={event=>{event.preventDefault();const fd=new FormData(event.currentTarget);void mutate(async()=>{
        if(dialog.kind==='entry') await request(`/projects/${project.id}/entries`,{request_id:dialog.requestId,kind:fd.get('kind'),content:fd.get('content')},'POST');
        else if(dialog.item) await request(`/milestones/${dialog.item.id}`,{title:fd.get('title'),criterion:dialog.item.done?dialog.item.criterion:fd.get('criterion'),expected_version:dialog.item.version,expected_project_version:dialog.version},'PUT');
        else await request(`/projects/${project.id}/milestones`,{request_id:dialog.requestId,title:fd.get('title'),criterion:fd.get('criterion'),expected_project_version:dialog.version},'POST');
        const recorded=dialog.kind==='entry';setDialog(null);await refresh();if(recorded&&history.current)history.current.open=true;
      });}}>
        {dialog.kind==='entry'?<><label>Tipo de registro<select aria-label="Tipo de registro" name="kind" defaultValue="action"><option value="action">Ação realizada</option><option value="decision">Decisão tomada</option><option value="note">Nota para retomar</option></select></label><label>O que avançou ou ficou decidido?<textarea autoFocus name="content" maxLength={2000} required placeholder="Ex.: defini o tema ou enviei o orçamento"/></label><p className="fine-print">Este registro não adiciona minutos nem conclui marcos. Ele ficará no histórico do projeto, fora do contexto da IA.</p></>:<><label>Qual entrega será feita?<input name="title" autoFocus required maxLength={120} defaultValue={dialog.item?.title} placeholder="Ex.: Primeiro capítulo revisado"/></label><label>Como reconhecer que ficou pronta?<textarea aria-label="Como reconhecer que ficou pronta?" name="criterion" required disabled={dialog.item?.done} maxLength={1500} defaultValue={dialog.item?.criterion} placeholder="Ex.: capítulo revisado e arquivo salvo na pasta final"/></label><p className="fine-print">{dialog.item?.done?'Reabra o marco para mudar o critério.':dialog.item?'Revisar o critério não marca a entrega como concluída.':'Ao salvar, este marco entra no total de entregas e pode mudar o percentual. A inclusão ficará no histórico.'}</p></>}
        <div className="form-actions"><button className="primary" disabled={busy}>{dialog.kind==='entry'?'Salvar avanço':'Salvar marco'}</button></div>
      </form>
    </GrowthDialog>}
  </section>;
}
function GrowthDialog({title,close,children}:{title:string;close:()=>void;children:React.ReactNode}){const ref=useRef<HTMLDialogElement>(null);useEffect(()=>{ref.current?.showModal();},[]);return <dialog aria-label={title} className="modal" ref={ref} onCancel={close}><div className="modal-heading"><h2>{title}</h2><button className="icon-button" aria-label="Fechar registro" onClick={close}><X size={20}/></button></div>{children}</dialog>;}
