'use client';
import {useConfirmation} from './confirmation';
import {useEffect,useRef,useState} from 'react';
import type {Conversation} from './conversations';
import type {RecorderControl} from './use-conversation-recorder';

type Request=(path:string,body?:unknown,method?:string)=>Promise<unknown>;
export type Segment={index:number;start_ms:number|null;end_ms:number|null;original_text:string;text:string;speaker:0|1|null};
export type TranscriptValue={status:string;version:number;expires_at?:number;error_code?:string|null;reviewed_self?:boolean;reviewed_other?:boolean;content?:{segments:Segment[];warnings:string[];duration_seconds:number;engine:string;partial?:boolean;source_sequence?:number}};
export type RecordingSummary={id:string;status:string;stop_reason:string|null;created_at:number;expires_at:number;next_sequence:number;last_offset_ms:number;stored_bytes:number;recorder_self:boolean;transcript:TranscriptValue};
const statusNames:Record<string,string>={recording:'Gravando',stopped:'Gravação parada',interrupted:'Captura interrompida',deleted:'Áudio apagado ou expirado'};
const transcriptNames:Record<string,string>={queued:'Na fila local',processing:'Transcrevendo no servidor',ready:'Texto pronto para revisão',failed:'Não foi possível transcrever',blocked:'Transcrição interrompida por mudança de autorização',deleted:'Texto apagado ou expirado',none:'Sem transcrição'};
const clock=(ms:number|null)=>ms===null?'tempo desconhecido':`${Math.floor(ms/60000)}:${String(Math.floor(ms/1000)%60).padStart(2,'0')}`;

export default function ConversationRecordings({item,recorder,request,refresh,reviewAudio}:{item:Conversation;recorder:RecorderControl;request:Request;refresh:()=>Promise<void>;reviewAudio:()=>void}){
  const {confirm:confirmAction}=useConfirmation();
  const [error,setError]=useState('');const [busy,setBusy]=useState(false);
  const audio=item.access.audio;const ownActive=recorder.active?.conversationId===item.id;const records=audio.recordings??[];
  return <section className="conversation-recordings" aria-label="Áudio e transcrição"><h3>Áudio e transcrição</h3>
    <p className="fine-print">Iniciar, continuar e passar a vez controlam o áudio junto com o turno, após autorização dos dois. O microfone é solicitado no aparelho de quem clica. O texto é atualizado durante a gravação, com atraso do processamento local.</p>
    {!audio.capture_available&&<p className="fine-print">O recurso aguarda ativação neste servidor. Seus aceites podem ser revisados na seção de privacidade.</p>}
    {audio.capture_available&&<div className="audio-start-checklist" role="status">
      <p><strong>{audio.audio_authorized?'Permissões de gravação prontas':'O que falta para gravar'}</strong></p>
      {item.access.mode!=='shared'?<p className="fine-print">Vincule a outra conta em Acesso e participação. O convite e a permissão de gravação são etapas separadas.</p>:<>
        <p className="fine-print">{audio.audio_authorized?'As duas pessoas autorizaram gravação nesta conversa.':'Convite aceito. Cada pessoa precisa autorizar o áudio na própria conta.'}</p>
        <p className="fine-print">Você: {audio.self.recording?'gravação aceita':'falta aceitar gravação'} · Outra pessoa: {audio.other.recording?'gravação aceita':'falta aceitar gravação'}.</p>
        {(!audio.self.recording||!audio.self.transcription)&&<button className="secondary" disabled={busy} onClick={reviewAudio}>Definir minhas permissões de áudio</button>}
        {!audio.other.recording&&<p className="fine-print">A outra pessoa deve abrir esta conversa na conta dela e definir as próprias permissões.</p>}
        <p className="fine-print">Transcrição: {audio.transcription_authorized?'aceita pelas duas pessoas':!audio.self.transcription&&!audio.other.transcription?'falta o aceite das duas pessoas':!audio.self.transcription?'falta seu aceite':'falta o aceite da outra pessoa'}. O texto aparece durante a captura e é finalizado ao parar.</p>
      </>}
      {item.status==='draft'&&<p className="fine-print">Depois das permissões, use Iniciar com áudio e transcrição acima para começar juntos o turno e a captura.</p>}
      {item.status==='ended'&&<p className="fine-print">Esta conversa foi encerrada. Para gravar, prepare uma nova conversa e vincule a outra conta.</p>}
      {!ownActive&&records.some(row=>row.status==='recording')&&<p className="fine-print">Há uma captura registrada em andamento. Se a página foi fechada ou recarregada, use Interromper gravação neste vínculo abaixo para liberar uma nova captura.</p>}
    </div>}
    <p className="fine-print">Cada captura tem até 10 minutos e limites de espaço. Use Pausar turno e Continuar turno para controlar timer, gravação e transcrição juntos. Fechar a página ou bloquear o aparelho pode interromper o áudio; somente os blocos confirmados são recuperáveis.</p>
    {error&&<p className="ai-settings-error" role="alert">{error}</p>}{recorder.message&&<p className="ai-settings-notice" role="status">{recorder.message}</p>}
    {audio.previous_link_count>0&&<div><p className="fine-print">Há conteúdos de vínculos anteriores. Eles não ficam acessíveis ao novo participante. A conta original pode apagá-los sem ouvir ou abrir o texto.</p><button className="subtle-button" disabled={busy} onClick={async ()=>{if(await confirmAction({title:'Apagar conteúdos de vínculos anteriores',description:'Apagar áudio e transcrições de vínculos anteriores desta conversa? O vínculo atual e os turnos serão preservados.',confirmLabel:'Apagar conteúdos anteriores'})){setBusy(true);setError('');void request(`/conversations/${item.id}/audio-previous-links`,{},'DELETE').then(refresh).catch(e=>setError((e as Error).message)).finally(()=>setBusy(false));}}}>Apagar conteúdos de vínculos anteriores</button></div>}
    <div className="recordings-list">{records.map(row=><RecordingCard key={row.id} item={item} recording={row} recorder={recorder} request={request} refresh={refresh}/>)}</div>
  </section>;
}

function RecordingCard({item,recording,recorder,request,refresh}:{item:Conversation;recording:RecordingSummary;recorder:RecorderControl;request:Request;refresh:()=>Promise<void>}){
  const {confirm:confirmAction}=useConfirmation();
  const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [opened,setOpened]=useState(false);const [text,setText]=useState<TranscriptValue|null>(null);const [player,setPlayer]=useState('');const [editing,setEditing]=useState<{index:number;text:string;speaker:string;version:number}|null>(null);const [gaps,setGaps]=useState<{start_ms:number;end_ms:number|null;reason:string}[]>([]);
  const audioRef=useRef<HTMLAudioElement>(null);const sourceRef=useRef('');const base=`/conversations/${item.id}/recordings/${recording.id}`;
  const latest=useRef({request,base});latest.current={request,base};
  async function act(fn:()=>Promise<void>){setBusy(true);setError('');try{await fn();}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
  async function load(){const value=await request(base+'/transcript') as TranscriptValue;setText(value);}
  useEffect(()=>{let current=true;if(opened||recording.status==='recording'){setOpened(true);void latest.current.request(latest.current.base+'/transcript').then(value=>{if(current)setText(value as TranscriptValue);}).catch(()=>{if(current)setError('Não foi possível atualizar o texto.');});}return()=>{current=false;};},[opened,recording.status,recording.transcript.version]);
  useEffect(()=>()=>{audioRef.current?.pause();if(sourceRef.current)URL.revokeObjectURL(sourceRef.current);},[]);
  useEffect(()=>{if(recording.status==='deleted'){audioRef.current?.pause();if(sourceRef.current)URL.revokeObjectURL(sourceRef.current);sourceRef.current='';setPlayer('');}},[recording.status]);
  const value=text||recording.transcript;const canReview=recording.status!=='recording'&&recording.transcript.status==='ready'&&!value.content?.partial;const available=recording.status!=='recording'&&recording.status!=='deleted'&&recording.next_sequence>0;
  return <article className="recording-card"><div className="recording-card-heading"><strong>{statusNames[recording.status]||recording.status}</strong><small>{new Date(recording.created_at*1000).toLocaleString('pt-BR')}</small></div><p className="fine-print">{recording.next_sequence} blocos confirmados · intervalo informado até {clock(recording.last_offset_ms)} · {recording.recorder_self?'gravado nesta conta':'gravado pela outra conta'}</p>
    {recording.status==='interrupted'&&<p className="ai-settings-notice">A captura foi interrompida. Pode haver trechos ausentes; o timer não reconstrói áudio.</p>}
    {error&&<p role="alert" className="ai-settings-error">{error}</p>}
    <div className="recording-actions">
      {recording.status==='recording'&&recorder.active?.recordingId!==recording.id&&<button className="secondary" disabled={busy} onClick={()=>void act(async()=>{await request(base+'/interrupt',{},'POST');await refresh();})}>Interromper gravação neste vínculo</button>}
      {available&&<button className="secondary" disabled={busy} onClick={()=>void act(async()=>{const response=await fetch('/api'+base+'/media',{credentials:'same-origin',cache:'no-store'});if(!response.ok)throw new Error('Áudio indisponível ou incompleto.');const blob=await response.blob();if(sourceRef.current)URL.revokeObjectURL(sourceRef.current);sourceRef.current=URL.createObjectURL(blob);setPlayer(sourceRef.current);const manifest=await request(base) as {gaps:typeof gaps};setGaps(manifest.gaps);})}>Ouvir áudio confirmado</button>}
      {available&&(['none','failed','blocked'].includes(recording.transcript.status)||(recording.transcript.status==='ready'&&!!value.content?.partial))&&<button className="secondary" disabled={busy||!item.access.audio.transcription_authorized} onClick={()=>void act(async()=>{await request(base+'/transcribe',{},'POST');await refresh();})}>Transcrever localmente</button>}
      {recording.transcript.status==='ready'&&<button className="secondary" disabled={busy} onClick={()=>void act(async()=>{await load();setOpened(!opened);})}>{opened?'Fechar transcrição':'Revisar transcrição'}</button>}
      {recording.status!=='deleted'&&<button className="subtle-button" disabled={busy||recorder.active?.recordingId===recording.id} onClick={async ()=>{if(await confirmAction({title:'Apagar áudio e transcrição',description:'Apagar este áudio e a transcrição correspondente para as duas contas? Esta exclusão não pode ser desfeita.',confirmLabel:'Apagar áudio e texto'}))void act(async()=>{await request(base,{},'DELETE');setText(null);setOpened(false);await refresh();});}}>Apagar áudio e texto</button>}
    </div>
    {player&&<audio ref={audioRef} controls preload="metadata" src={player} aria-label="Áudio confirmado desta captura"/>}
    {gaps.length>0&&<p className="fine-print">Intervalos possivelmente ausentes: {gaps.map(row=>`${clock(row.start_ms)} a ${row.end_ms===null?'fim desconhecido':clock(row.end_ms)}`).join('; ')}.</p>}
    <p className="fine-print" role="status">{recording.transcript.status==='ready'&&value.content?.partial?'Prévia atualizada · aguardando novos trechos':transcriptNames[recording.transcript.status]||recording.transcript.status}</p>
    {opened&&value.content&&!['deleted','blocked'].includes(recording.transcript.status)&&<div className="transcript-review"><p role="status"><strong>{canReview?'Transcrição final · pronta para revisão':'Transcrição durante a conversa · texto provisório'}</strong></p><p className="fine-print">{value.content.warnings.join(' ')} Os tempos são relativos ao áudio recuperado. O turno não determina quem falou.</p><p className="fine-print">Sua revisão: {value.reviewed_self?'registrada':'pendente'} · Outra pessoa: {value.reviewed_other?'registrada':'pendente'}. Alterações no texto ou falante exigem nova revisão.</p>
      {value.content.segments.map(segment=><article className="transcript-segment" key={segment.index}><div><strong>{segment.speaker===null?'Falante não identificado':segment.speaker===0?item.participant_a:item.participant_b}</strong><small>{clock(segment.start_ms)} — {clock(segment.end_ms)}</small></div><p>{segment.text||'(Trecho sem texto)'}</p><details><summary>Texto original da transcrição</summary><p>{segment.original_text}</p></details><button className="subtle-button" disabled={busy||!canReview} onClick={()=>setEditing({index:segment.index,text:segment.text,speaker:segment.speaker===null?'':String(segment.speaker),version:value.version})}>Corrigir este trecho</button>
        {editing?.index===segment.index&&<form onSubmit={event=>{event.preventDefault();void act(async()=>{await request(base+'/transcript',{expected_version:editing.version,index:editing.index,text:editing.text,speaker:editing.speaker===''?null:Number(editing.speaker)},'PUT');setEditing(null);await load();await refresh();});}}><label>Texto do trecho<textarea aria-label="Texto do trecho" value={editing.text} maxLength={4000} onChange={event=>setEditing({...editing,text:event.target.value})}/></label><label>Quem falou neste trecho?<select aria-label="Quem falou neste trecho?" value={editing.speaker} onChange={event=>setEditing({...editing,speaker:event.target.value})}><option value="">Não identificado</option><option value="0">{item.participant_a}</option><option value="1">{item.participant_b}</option></select></label><div className="form-actions"><button type="button" className="secondary" onClick={()=>setEditing(null)}>Cancelar correção</button><button className="primary" disabled={busy}>Salvar correção</button></div></form>}
      </article>)}
      <div className="recording-actions"><button className="secondary" disabled={busy||!canReview||!!value.reviewed_self} onClick={()=>void act(async()=>{await request(base+'/transcript/review',{expected_version:value.version},'POST');await load();await refresh();})}>Marcar minha revisão</button><button className="subtle-button" disabled={busy} onClick={async ()=>{if(await confirmAction({title:'Apagar somente a transcrição',description:'Apagar somente a transcrição para as duas contas? O áudio continuará disponível até ser apagado ou expirar.',confirmLabel:'Apagar somente o texto'}))void act(async()=>{await request(base+'/transcript',{},'DELETE');setText(null);setOpened(false);await refresh();});}}>Apagar somente o texto</button></div>
      <p className="fine-print">Áudio até 7 dias; texto até 30 dias. Os backups do Ritmo não incluem esses conteúdos. Não há compartilhamento externo ou resumo por IA nesta etapa.</p>
    </div>}
  </article>;
}
