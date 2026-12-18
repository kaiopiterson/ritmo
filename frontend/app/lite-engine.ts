// Ritmo Lite V4. Pure calculation on the current account's pending activities.
export type Activity = {
  fixed_time?:boolean; duration_unknown?:boolean; prep_minutes?:number|null;
  id:string; title:string; minutes:number; break_minutes:number; priority:number; scheduled_at:number|null;
  focus_plan?:{next_block_seconds:number;remaining_seconds:number;extra_block:boolean};
};
export type Option = {effort?:number; due?:number; after?:string};
export type Options = Record<string, Option>;
type Window = {preparing:boolean;window_until:number;task_id:string};

export function rankLite(tasks:Activity[], opts:Options, energy:number, minutes:number, now:number, window?:Window|null) {
  const byId = new Map(tasks.map(t=>[t.id,t]));
  const children = new Map<string,string[]>();
  let available = window?.preparing ? 0 : Math.min(minutes, window ? Math.max(0, Math.floor((window.window_until-now)/60)) : minutes);
  for (const t of tasks) {
    if (t.scheduled_at!==null && t.scheduled_at>now) available=Math.min(available,Math.max(0,Math.floor((t.scheduled_at-now)/60)-(t.prep_minutes??0)));
    const parent=opts[t.id]?.after;
    if (parent && byId.has(parent)) {
      if (!children.has(parent)) children.set(parent,[]);
      children.get(parent)!.push(t.id);
    }
  }
  function budget(t:Activity) {
    const rest=Math.max(t.break_minutes,5);
    const block=Math.ceil((t.focus_plan?.next_block_seconds??Math.min(30,t.minutes)*60)/60);
    const remaining=Math.ceil((t.focus_plan?.remaining_seconds??t.minutes*60)/60);
    return {block,rest,total:remaining+Math.ceil(remaining/30)*rest};
  }
  const rows=tasks.map(task=>{
    const {block,rest,total}=budget(task);
    const option=opts[task.id]??{};
    const blocked:string[]=[], reasons:string[]=[];
    const parent=option.after && byId.get(option.after);
    if(task.fixed_time)blocked.push('Compromisso fixo. Confira o horário na agenda.');
    if(task.duration_unknown)blocked.push('Estime a duração antes de escolher.');
    if (parent) blocked.push('Depende de '+parent.title);
    if (task.focus_plan?.extra_block) blocked.push('Tempo previsto já dedicado. Confira a entrega.');
    if ((task.scheduled_at!==null && task.scheduled_at>now) || task.id===window?.task_id) blocked.push('Horário reservado');
    if (block+rest>available) blocked.push('Precisa de '+(block+rest)+' min com a pausa');
    let limit=option.due===undefined?Infinity:option.due-total*60;
    // Each descendant's start limit propagates up its chain of prerequisites.
    const queue:[string,number][]=[[task.id,total]];
    const seen=new Set([task.id]);
    for (let i=0;i<queue.length;i++){
      const [id,cost]=queue[i];
      for(const key of children.get(id)??[]){
        if(seen.has(key)){blocked.push('Dependência circular. Revise os ajustes.');continue;}
        seen.add(key);
        const child=byId.get(key)!;
        const nextCost=cost+budget(child).total;
        if(child.scheduled_at!==null && child.scheduled_at>now) limit=Math.min(limit,child.scheduled_at-(cost+(child.prep_minutes??0))*60);
        if(opts[key]?.due!==undefined) limit=Math.min(limit,opts[key].due!-nextCost*60);
        queue.push([key,nextCost]);
      }
    }
    let points=(3-task.priority)*16;
    if(task.priority===1) reasons.push('importância alta');
    if(seen.size>1){
      points+=Math.min(45,25+5*(seen.size-1));
      reasons.push(seen.size===2?'desbloqueia outra atividade':'desbloqueia uma sequência');
    }
    const slack=Math.floor((limit-now)/60);
    if(Number.isFinite(slack)){
      points+=slack<0?110:slack<=30?100:slack<=120?80:slack<=480?45:slack<=1440?24:6;
      reasons.push(slack<0?'prazo em risco':slack<1440?'folga de até '+slack+' min para começar':'prazo em outro dia');
    }
    // A past appointment is not a deadline. Favor a slot only while still active.
    if(task.scheduled_at!==null && task.scheduled_at<=now && now<task.scheduled_at+total*60){
      points+=60;reasons.push('horário em andamento');
    }
    const gap=(option.effort??2)-energy;
    points+=gap>0?-22*gap:12;
    reasons.push(gap>0?'pede mais energia':'combina com sua energia');
    if(block+rest<=15)points+=6;
    return {task,points,blocked,reasons,block,rest,total,slack};
  });
  rows.sort((a,b)=>Number(!!a.blocked.length)-Number(!!b.blocked.length)||b.points-a.points||a.slack-b.slack||a.block+a.rest-b.block-b.rest||a.task.title.localeCompare(b.task.title,'pt-BR'));
  return {available,rows};
}

// Only intercept requests to choose a task. Leave creation and editing to the chat.
export function freeWindow(message:string){
  const q=message.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim();
  const match=q.match(/^(?:eu )?(?:so )?(?:tenho|disponho de|sobram|restam) (?:so |apenas )?(\d{1,3})\s*(?:minutos?|min)\b(.*)$/);
  if(!match||+match[1]<1||+match[1]>240)return;
  const tail=match[2].replace(/[?!.,;]+/g,' ').replace(/\s+/g,' ').trim();
  if(!/^(?:(?:livres?|disponiveis|agora|hoje|e|com|pouca energia|energia baixa|muita energia|energia alta|energia media|por onde comeco|o que (?:fazer|faco|priorizar|cabe|da para fazer)|qual (?:a )?(?:proxima )?(?:tarefa|atividade)(?: cabe)?|com (?:a )?pausa|sem alterar (?:a |minha )?agenda)(?: |$))*$/.test(tail))return;
  return {minutes:+match[1],energy:/pouca energia|energia baixa/.test(q)?1:/muita energia|energia alta/.test(q)?3:/energia media/.test(q)?2:undefined};
}
