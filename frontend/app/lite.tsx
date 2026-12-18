'use client';
import {useState, useImperativeHandle, type Ref} from 'react';
import {createPortal} from 'react-dom';
import {ListOrdered, ChevronDown, Play} from 'lucide-react';
import {rankLite, type Activity, type Option, type Options} from './lite-engine';
import type {DayWindow} from './day-planning';
import css from './lite.module.css';

const levels=['Baixa','Média','Alta'];
function localDate(value?:number){
  if(!value)return '';
  const d=new Date(value*1000);
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
}
export type LiteControls={show:(minutes?:number,energy?:number)=>void};
export default function Lite({ref,chatTarget,tasks,now,window,busy,notice,review}:{
  chatTarget:HTMLDivElement|null;ref?:Ref<LiteControls>;tasks:Activity[];now:number;window?:DayWindow|null;busy:boolean;notice:string;review:(id:string)=>void;
}){
  const [open,setOpen]=useState(false);
  const [energy,setEnergy]=useState(2);
  const [minutes,setMinutes]=useState(45);
  useImperativeHandle(ref,()=>({show(duration,level){
    if(duration!==undefined)setMinutes(duration);
    if(level!==undefined)setEnergy(level);
    setOpen(true);
  }}),[]);
  const [options,setOptions]=useState<Options>({});
  const [editing,setEditing]=useState('');
  const [all,setAll]=useState(false);

  const {rows,available}=(open||chatTarget)&&!notice&&tasks.length?rankLite(tasks,options,energy,minutes,now,window):{rows:[],available:0};
  const first=rows.find(r=>!r.blocked.length);
  function update(id:string,change:Option){
    setOptions(prev=>({...prev,[id]:{...prev[id],...change}}));
  }
  return <section className={css.panel} aria-label="Ritmo Lite V4">
    {chatTarget&&createPortal(notice||(!tasks.length?'Sem pendências.':first?
      <><strong>{first.task.title}</strong><p>{first.block} min de foco + {first.rest} min de pausa</p>
      <small>{tasks.length} pendentes · Energia {levels[energy-1].toLowerCase()} · Janela de {available} min</small></>
      :'Nenhum bloco cabe agora com a pausa.'),chatTarget)}
    <button id="ritmo-lite-toggle" className={css.toggle} aria-expanded={open} onClick={()=>setOpen(!open)}>
      <ListOrdered size={20} aria-hidden/><span>Priorizar com o Ritmo Lite <small>V4</small></span><ChevronDown size={18} aria-hidden/>
    </button>
    {open&&(!tasks.length||notice)&&<div className={css.body} role="status">
      {notice||'Adicione uma atividade em Meu dia para receber uma sugestão.'}
    </div>}
    {open&&!!tasks.length&&!notice&&<div className={css.body}>
      <p>Escolha seu ritmo agora. A ordem sugerida não altera sua agenda.</p>
      <div className={css.controls}>
        <div role="group" aria-label="Energia disponível"><strong>Energia disponível</strong>
        <div className={css.levels}>{levels.map((name,i)=><button key={name} aria-pressed={energy===i+1} onClick={()=>setEnergy(i+1)}>{name}</button>)}</div></div>
        <label>Tempo livre · {minutes} min<input aria-label="Minutos livres" type="range" min="1" max="240" step="1" value={minutes} onChange={e=>setMinutes(+e.target.value)}/></label>
      </div>
      {available<minutes&&<p>Janela disponível de {available} min antes do próximo compromisso ou da preparação.</p>}
      <div className={css.pick}>
        {first?<><small>SUGESTÃO PARA AGORA</small><h3>{first.task.title}</h3>
        <p>{first.block} min de foco + {first.rest} min de pausa · {first.reasons.join(' · ')}</p>
        <button disabled={busy} onClick={()=>review(first.task.id)}><Play size={14} aria-hidden/>Revisar início</button>
        <p>O foco só começa depois da confirmação.</p></>:<strong>Nenhum bloco cabe agora. Confira os horários e as dependências.</strong>}
      </div>
      <h3>Suas pendências ({rows.length})</h3>
      <p>Importância vem da agenda. Esforço, prazo e dependência valem só nesta tela. Horário marcado não é prazo de entrega.</p>
      {rows.filter((r,i)=>all||i<3||editing===r.task.id).map(({task,block,rest,blocked,reasons})=>{
        const id=task.id,o=options[id]??{};
        return <div key={id} className={css.item}>
          <button className={css.row} aria-expanded={editing===id} onClick={()=>setEditing(editing===id?'':id)}>
            <span><strong>{task.title}</strong><br/>{block+rest} min com pausa · {blocked.length?blocked.join(' · '):reasons.join(' · ')}</span>
            <b>{editing===id?'Fechar':'Ajustar'}</b>
          </button>
          {editing===id&&<div className={css.fields}>
            <label>Esforço necessário<select value={o.effort??2} onChange={e=>update(id,{effort:+e.target.value})}>{['Baixo','Médio','Alto'].map((l,i)=><option value={i+1} key={l}>{l}</option>)}</select></label>
            <label>Prazo de entrega (hora local)<input type="datetime-local" value={localDate(o.due)} onChange={e=>update(id,{due:e.target.value?Date.parse(e.target.value)/1000:undefined})}/></label>
            <label>Depende de<select value={o.after??''} onChange={e=>update(id,{after:e.target.value})}><option value="">Nenhuma atividade</option>{tasks.filter(t=>t.id!==id).map(t=><option key={t.id} value={t.id}>{t.title}</option>)}</select></label>
          </div>}
        </div>
      })}
      {rows.length>3&&<button className={css.more} onClick={()=>{setAll(!all);setEditing('')}}>{all?'Mostrar menos':'Ver todas as pendências'}</button>}
    </div>}
  </section>;
}
