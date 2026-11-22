'use client';
import {useEffect,useRef,useState} from 'react';
import type {Conversation} from './conversations';

type Request=(path:string,body?:unknown,method?:string)=>Promise<unknown>;
type Chunk={sequence:number;start:number;end:number;blob:Blob};
type Running={account:string;cid:string;rid:string;token:string;title:string;accessVersion:number;stream:MediaStream;media:MediaRecorder|null;started:number;offset:number;sequence:number;confirmed:number;queue:Chunk[];pump:Promise<void>|null;failed:boolean;stopping:boolean;aborted:boolean;seen:boolean;heartbeat:number;deadline:number;resolve:()=>void;done:Promise<void>;abortRequest:AbortController|null};
export type RecorderState={conversationId:string;recordingId:string;title:string;phase:'starting'|'recording'|'finishing';elapsed:number;pending:number;confirmed:number};

export function useConversationRecorder(account:string|null,conversations:Conversation[],request:Request,refresh:()=>Promise<void>){
  const [active,setActive]=useState<RecorderState|null>(null);const [message,setMessage]=useState('');
  const running=useRef<Running|null>(null);const starting=useRef(false);const generation=useRef(0);const latest=useRef({account,conversations,request,refresh});latest.current={account,conversations,request,refresh};
  const controlling=useRef(false);
  function tracksOff(r:Running){r.stream.getTracks().forEach(track=>track.stop());}
  function publish(r:Running,phase:RecorderState['phase']='recording'){if(running.current===r&&!r.aborted)setActive({conversationId:r.cid,recordingId:r.rid,title:r.title,phase,elapsed:Math.min(600,Math.floor((performance.now()-r.started)/1000)),pending:r.queue.length,confirmed:r.confirmed});}
  function endpoint(r:Running){return `/conversations/${r.cid}/recordings/${r.rid}`;}
  function requestStop(r:Running){if(r.stopping)return;r.stopping=true;publish(r,'finishing');clearInterval(r.heartbeat);clearTimeout(r.deadline);if(r.media&&r.media.state!=='inactive')r.media.stop();else void finish(r);tracksOff(r);}
  function abort(reason:string){const r=running.current;if(!r)return;setMessage(reason);r.failed=true;r.abortRequest?.abort();requestStop(r);}
  async function send(r:Running,chunk:Chunk){
    for(let attempt=0;attempt<3;attempt++){
      if(r.failed||r.aborted)throw new Error('Captura interrompida.');
      const controller=new AbortController();r.abortRequest=controller;const timer=setTimeout(()=>controller.abort(),15000);
      try{
        const response=await fetch('/api'+endpoint(r)+`/blocks/${chunk.sequence}?start_ms=${chunk.start}&end_ms=${chunk.end}`,{method:'PUT',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/octet-stream','X-Ritmo-Client':'web','X-Ritmo-Recorder':r.token},body:chunk.blob,signal:controller.signal});
        if(!response.ok){const error=Object.assign(new Error('O bloco não foi confirmado pelo servidor.'),{permanent:response.status<500});throw error;}
        return;
      }catch(error){if(r.failed||r.aborted||(error as Error&{permanent?:boolean}).permanent||attempt===2)throw error;await new Promise(resolve=>setTimeout(resolve,400*(attempt+1)));}
      finally{clearTimeout(timer);r.abortRequest=null;}
    }
  }
  function pump(r:Running):Promise<void>{
    if(r.pump)return r.pump;
    r.pump=(async()=>{
      while(r.queue.length&&!r.failed&&!r.aborted){
        await send(r,r.queue[0]);r.queue.shift();r.confirmed++;publish(r,r.stopping?'finishing':'recording');
      }
    })().catch(()=>{if(!r.aborted){r.failed=true;setMessage('A captura foi interrompida. Alguns blocos não foram confirmados; somente os confirmados poderão ser recuperados.');requestStop(r);}}).finally(()=>{r.pump=null;});
    return r.pump;
  }
  async function finish(r:Running){
    if(!r.stopping){r.stopping=true;r.failed=true;setMessage('O navegador encerrou a captura. Confira os blocos confirmados e possíveis trechos ausentes.');publish(r,'finishing');}
    tracksOff(r);clearInterval(r.heartbeat);clearTimeout(r.deadline);
    try{
      if(!r.aborted){
        await pump(r);
        if(!r.failed){
          try{await latest.current.request(endpoint(r)+'/heartbeat',{writer_token:r.token,observed_offset_ms:r.offset},'POST');}catch{r.failed=true;setMessage('A captura foi interrompida. Confira os blocos confirmados e possíveis trechos ausentes.');}
        }
        try{await latest.current.request(endpoint(r)+'/stop',{writer_token:r.token},'POST');}catch{setMessage('Microfone desligado. Confira o estado e os trechos confirmados ao sincronizar.');}
        if(!r.failed)setMessage('Microfone desligado. Áudio confirmado; a transcrição será finalizada automaticamente.');
      }
    }finally{
      r.queue=[];r.token='';if(running.current===r){running.current=null;setActive(null);}r.resolve();
      if(!r.aborted)await latest.current.refresh();
    }
  }
  async function stop(){const r=running.current;if(!r)return;requestStop(r);await r.done;}
  async function start(item:Conversation,beginConversation?:()=>Promise<Conversation>){
    if(running.current||starting.current)return;
    const audio=item.access.audio;
    if(!audio.audio_authorized||!latest.current.account){setMessage('As duas contas precisam aceitar a política de gravação atual.');return;}
    if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){setMessage('Este navegador não oferece gravação. Use um navegador compatível em HTTPS.');return;}
    const mime=['audio/webm;codecs=opus','audio/ogg;codecs=opus'].find(value=>MediaRecorder.isTypeSupported(value));
    if(!mime){setMessage('Este navegador não oferece o formato de áudio necessário.');return;}
    starting.current=true;setMessage('');const owner=latest.current.account;const ticket=generation.current;
    let stream:MediaStream|null=null;let r:Running|null=null;
    setActive({conversationId:item.id,recordingId:'',title:item.topic,phase:'starting',elapsed:0,pending:0,confirmed:0});
    try{
      stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:false});
      if(ticket!==generation.current||latest.current.account!==owner)throw new Error('A conta mudou. A gravação não foi iniciada.');
      if(beginConversation)item=await beginConversation();
      const bytes=crypto.getRandomValues(new Uint8Array(32));const token=btoa(String.fromCharCode(...bytes)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
      let resolve=()=>{};const done=new Promise<void>(value=>{resolve=value;});
      r={account:owner,cid:item.id,rid:crypto.randomUUID(),token,title:item.topic,accessVersion:item.access.version,stream,media:null,started:performance.now(),offset:0,sequence:0,confirmed:0,queue:[],pump:null,failed:false,stopping:false,aborted:false,seen:false,heartbeat:0,deadline:0,resolve,done,abortRequest:null};
      running.current=r;
      await request(`/conversations/${item.id}/recordings`,{recording_id:r.rid,writer_token:token,mime_type:mime},'POST');
      if(ticket!==generation.current||latest.current.account!==owner||r.aborted)throw new Error('A captura foi cancelada.');
      const capture=r;const media=new MediaRecorder(stream,{mimeType:mime,audioBitsPerSecond:24000});r.media=media;r.started=performance.now();
      media.ondataavailable=event=>{
        if(capture.failed||capture.aborted||!event.data.size)return;
        const end=Math.min(600000,Math.max(capture.offset+1,Math.floor(performance.now()-capture.started)));
        if(end<=capture.offset||event.data.size>256*1024||capture.queue.reduce((total,chunk)=>total+chunk.blob.size,0)+event.data.size>2*1024*1024){abort('A gravação foi interrompida pelo limite de áudio pendente. Confira possíveis trechos ausentes.');return;}
        capture.queue.push({sequence:capture.sequence++,start:capture.offset,end,blob:event.data});capture.offset=end;
        publish(capture,capture.stopping?'finishing':'recording');void pump(capture);
      };
      media.onerror=()=>abort('O navegador interrompeu a gravação. Confira os trechos confirmados.');
      media.onstop=()=>void finish(capture);
      stream.getAudioTracks().forEach(track=>{track.onended=()=>{if(!capture.stopping)abort('O acesso ao microfone foi interrompido. Confira possíveis trechos ausentes.');};track.onmute=()=>{if(!capture.stopping)abort('O microfone foi suspenso pelo aparelho. Confira os blocos confirmados antes de retomar.');};});
      media.start(4000);publish(r);
      r.heartbeat=window.setInterval(()=>{if(capture.stopping)return;publish(capture);void latest.current.request(endpoint(capture)+'/heartbeat',{writer_token:capture.token,observed_offset_ms:Math.min(600000,Math.floor(performance.now()-capture.started))},'POST').catch(()=>abort('A conexão ou autorização da gravação mudou. Microfone desligado; confira os blocos confirmados.'));},10000);
      r.deadline=window.setTimeout(()=>{setMessage('Limite deste bloco de gravação atingido. Você poderá iniciar outro explicitamente.');requestStop(capture);},585000);
      await refresh();
    }catch(error){
      stream?.getTracks().forEach(track=>track.stop());
      if(r){r.failed=true;requestStop(r);}
      else setActive(null);
      setMessage((error as Error).name==='NotAllowedError'?'Microfone não autorizado. Nenhuma gravação foi iniciada.':(error as Error).message);
    }finally{starting.current=false;}
  }
  async function control(item:Conversation,action:string){
    if(controlling.current)return;
    controlling.current=true;
    try{
      if(running.current&&running.current.cid!==item.id)throw new Error('Pause a outra conversa antes de continuar esta.');
      const activates=['start','resume','switch','continue_capture'].includes(action);
      if(running.current&&(running.current.stopping||!activates||action==='switch'))await stop();
      const snapshot=await latest.current.request('/state') as {conversations:Conversation[]};
      const fresh=snapshot.conversations.find(row=>row.id===item.id);
      if(!fresh)throw new Error('Esta conversa não está mais disponível.');
      // Never replay a stale turn action silently. Capture recovery has no turn mutation.
      if(action!=='continue_capture'&&fresh.version!==item.version)throw new Error('A conversa mudou em outro aparelho. Atualize antes de continuar.');
      const transition=async()=>{
        if(action!=='continue_capture')await latest.current.request(`/conversations/${fresh.id}/control`,{action,expected_version:fresh.version},'POST');
        await latest.current.refresh();
        return {...fresh,status:'running' as const};
      };
      if(activates&&fresh.access.audio.audio_authorized&&fresh.access.audio.transcription_authorized&&!running.current){
        if(fresh.access.audio.recordings.some(row=>row.status==='recording'))throw new Error('Há uma captura em outro aparelho ou anterior à recarga. Interrompa essa captura no painel antes de continuar neste aparelho.');
        if(action==='continue_capture'&&fresh.status!=='running')throw new Error('Use Continuar turno ou Passar a vez para retomar a conversa.');
        await start(fresh,transition);
      }else if(action==='continue_capture'){
        if(!running.current)throw new Error('As duas pessoas precisam autorizar gravação e transcrição nesta conversa.');
      }else{await transition();}
    }finally{controlling.current=false;}
  }
  async function pauseActive(){
    const r=running.current;if(!r)return;
    const item=latest.current.conversations.find(row=>row.id===r.cid);
    try{if(item)await control(item,'pause');else await stop();}
    catch(error){setMessage((error as Error).message);}
  }
  useEffect(()=>{
    const r=running.current;if(!r)return;
    const item=conversations.find(row=>row.id===r.cid);
    if(account!==r.account){generation.current++;r.aborted=true;r.failed=true;r.abortRequest?.abort();requestStop(r);return;}
    if(r.stopping)return;
    const record=item?.access.audio.recordings?.find(row=>row.id===r.rid);
    if(record)r.seen=true;
    if(!item||item.access.version!==r.accessVersion||!item.access.audio.audio_authorized||(record&&record.status!=='recording')||(!record&&r.seen))abort('A gravação foi interrompida porque a sessão ou autorização mudou. Confira os trechos confirmados.');
    else if(item.status!=='running')requestStop(r);
  },[account,conversations]);
  useEffect(()=>{generation.current++;},[account]);
  useEffect(()=>{const tick=window.setInterval(()=>{const r=running.current;if(r&&!r.stopping)publish(r);},1000);return()=>clearInterval(tick);},[]);
  useEffect(()=>{
    function unload(){generation.current++;const r=running.current;if(!r)return;r.aborted=true;r.failed=true;r.abortRequest?.abort();clearInterval(r.heartbeat);clearTimeout(r.deadline);tracksOff(r);if(r.media?.state!=='inactive')r.media?.stop();void fetch('/api'+endpoint(r)+'/interrupt',{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json','X-Ritmo-Client':'web'},body:'{}'}).catch(()=>{});}
    window.addEventListener('pagehide',unload);return()=>{window.removeEventListener('pagehide',unload);unload();};
  },[]);
  return {active,message,start,stop,abort,control,pauseActive,clearMessage:()=>setMessage('')};
}
export type RecorderControl=ReturnType<typeof useConversationRecorder>;

export function RecordingBar({recorder,open}:{recorder:RecorderControl;open:(id:string)=>void}){
  const active=recorder.active;if(!active)return null;
  return <aside className="recording-strip" aria-label="Gravação em andamento"><div><strong>{active.phase==='recording'?'● Microfone ativo':active.phase==='starting'?'Solicitando microfone…':'Microfone desligado · confirmando áudio…'}</strong><button className="subtle-button" onClick={()=>open(active.conversationId)}>{active.title}</button><small>{Math.floor(active.elapsed/60)}:{String(Math.floor(active.elapsed%60)).padStart(2,'0')} · {active.confirmed} blocos confirmados · {active.pending} pendentes</small></div><button className="secondary" disabled={active.phase!=='recording'} onClick={()=>void recorder.pauseActive()}>Pausar tudo</button></aside>;
}
