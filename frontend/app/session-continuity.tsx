'use client';
import ScreenAwakeControl from './screen-awake-control';
import { Pause, Play, Square } from 'lucide-react';

export default function SessionContinuity({ phase, running, title, time, busy, control, returnToFocus,recoveryRemaining=0 }: {
  phase: string; running: boolean; title: string; time: string; busy: boolean;
  control: (kind: string) => void; returnToFocus: () => void;recoveryRemaining?:number;
}) {
  if (phase === 'idle') return recoveryRemaining>0?<section className="session-continuity" aria-label="Pausa de recuperação"><strong>Respire. Descanse. Beba água.</strong><p className="fine-print">Sua pausa continua: {Math.floor(recoveryRemaining/60)}:{String(Math.ceil(recoveryRemaining%60)).padStart(2,'0')}. Depois, retome quando estiver pronto.</p></section>:null;
  return <section className="session-continuity" aria-label="Sessão em andamento">
    <div className="session-continuity-main"><button className="session-return" onClick={returnToFocus}><strong>{phase === 'break' ? 'Pausa' : phase === 'ready' ? 'Bloco encerrado' : running ? 'Foco em andamento' : 'Foco pausado'}</strong><span>{title}</span></button><span className="session-time" role="timer" aria-label="Tempo restante">{time}</span><button className="icon-button" disabled={busy} aria-label={phase === 'ready' ? 'Iniciar próximo ciclo' : running ? 'Pausar sessão' : 'Continuar sessão'} onClick={() => control(phase === 'ready' ? 'next' : running ? 'pause' : 'resume')}>{running ? <Pause size={18} /> : <Play size={18} />}</button><button className="icon-button" disabled={busy} aria-label="Encerrar sessão e salvar tempo" onClick={() => control('stop')}><Square size={17} /></button></div>
    {phase !== 'ready' && <ScreenAwakeControl running={running} phase={phase} />}
    {phase==='break'&&<p className="fine-print">Respire, descanse e beba água. Você não precisa correr para voltar.</p>}
  </section>;
}
