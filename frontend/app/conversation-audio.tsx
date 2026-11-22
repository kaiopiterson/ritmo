'use client';
import {useEffect,useRef,useState} from 'react';
import type {Conversation} from './conversations';
import type {RecordingSummary} from './conversation-recordings';
import type {RecorderControl} from './use-conversation-recorder';

type Choice={recording:boolean;transcription:boolean;updated_at:number|null};
export type AudioConsent={policy:{version:number;terms:string[];audio_retention_days:number;transcript_retention_days:number};version:number;self:Choice;other:Choice;capture_available:boolean;audio_authorized:boolean;transcription_authorized:boolean;requires_policy_review_before_activation:boolean;recordings:RecordingSummary[];previous_link_count:number;events:{action:string;actor:'self'|'other';recording:boolean;transcription:boolean;created_at:number}[]};
type Request=(path:string,body?:unknown,method?:string)=>Promise<unknown>;

export default function ConversationAudio({item,busy,request,perform,refresh,recorder,reviewRequest=0}:{item:Conversation;busy:boolean;request:Request;perform:(fn:()=>Promise<void>)=>Promise<void>;refresh:()=>Promise<void>;recorder:RecorderControl;reviewRequest?:number}){
  const audio=item.access.audio;const sectionRef=useRef<HTMLDetailsElement>(null);const lastRequest=useRef(reviewRequest);
  const [error,setError]=useState('');const [notice,setNotice]=useState('');
  useEffect(()=>{if(lastRequest.current===reviewRequest)return;lastRequest.current=reviewRequest;if(sectionRef.current){sectionRef.current.open=true;sectionRef.current.scrollIntoView({behavior:'smooth',block:'center'});}},[reviewRequest]);
  async function act(fn:()=>Promise<void>){setError('');setNotice('');await perform(async()=>{try{await fn();}catch(e){setError((e as Error).message);throw e;}});}
  return <details ref={sectionRef} className="growth-section conversation-audio" open={!audio.audio_authorized}><summary>Permissão desta conversa <span>Individual</span></summary>
    <p className="fine-print">Os termos de uso pertencem à conta. Aqui você autoriza somente esta conversa. O convite não liga o microfone; o início com áudio exige clique explícito e autorização dos dois.</p>
    {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
    {item.access.mode!=='shared'?<p className="fine-print">Vincule a outra conta e confiram quem participa.</p>:<>
      <div className="audio-consent-choices"><p><strong>Você</strong><span>Gravação: {audio.self.recording?'aceita':'pendente'} · Transcrição: {audio.self.transcription?'aceita':'pendente'}</span></p><p><strong>Outra pessoa</strong><span>Gravação: {audio.other.recording?'aceita':'pendente'} · Transcrição: {audio.other.transcription?'aceita':'pendente'}</span></p></div>
      {(!audio.self.recording||!audio.self.transcription)&&<button className="secondary" disabled={busy} onClick={()=>void act(async()=>{await request(`/conversations/${item.id}/audio-consent`,{expected_access_version:item.access.version,expected_consent_version:audio.version,policy_version:audio.policy.version,allow_recording:true,allow_transcription:true,confirm_policy:true},'POST');await refresh();setNotice('Você autorizou gravação e transcrição nesta conversa. O início continua por clique explícito.');})}>Autorizar gravação e transcrição nesta conversa</button>}
      {(audio.self.recording||audio.self.transcription)&&<button className="subtle-button" disabled={busy} onClick={()=>{if(recorder.active?.conversationId===item.id)recorder.abort('Você retirou a autorização. Microfone desligado.');void act(async()=>{await request(`/conversations/${item.id}/audio-consent`,{},'DELETE');await refresh();setNotice('Sua autorização foi retirada. Os turnos continuam disponíveis.');});}}>Retirar minha autorização de áudio</button>}
    </>}
    <p className="fine-print">Áudio até sete dias; texto até trinta dias. Processamento local. Retirar autorização interrompe novas capturas e processamento; use a exclusão para apagar conteúdos anteriores para ambos.</p>
  </details>;
}
