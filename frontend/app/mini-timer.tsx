'use client';
import {useEffect, useState} from 'react';
import {createPortal} from 'react-dom';
import {PictureInPicture2, Pause, Play, Square} from 'lucide-react';

// Document Picture-in-Picture: an always-on-top mini window (Chrome/Edge 116+, Firefox 151+).
// Progressive enhancement: the button only appears where the API exists.
type PipWindow = Window & typeof globalThis;
type PipApi = {requestWindow: (options: {width: number; height: number}) => Promise<PipWindow>; window: PipWindow | null};
const pipApi = () => (typeof window === 'undefined' ? undefined : (window as Window & {documentPictureInPicture?: PipApi}).documentPictureInPicture);

const STYLE = `
:root{color-scheme:light}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;background:#244e3e;color:#f3f8ea}
.mini{display:flex;align-items:center;gap:12px;padding:14px 16px;min-height:100vh;box-sizing:border-box}
.mini-text{flex:1;min-width:0}
.mini-text strong{display:block;font-size:13px;font-weight:600}
.mini-text span{display:block;font-size:12px;opacity:.8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mini-time{font-size:28px;font-variant-numeric:tabular-nums;letter-spacing:.5px}
.mini button{min-width:44px;min-height:44px;border-radius:8px;border:1px solid #ffffff40;background:#ddebba;color:#1d3d30;display:inline-flex;align-items:center;justify-content:center;gap:6px;font:600 12px system-ui;cursor:pointer;padding:0 10px}
.mini button.ghost{background:transparent;color:#f3f8ea}
.mini button:disabled{opacity:.5;cursor:default}
`;

export function phaseLabel(phase: string, running: boolean) {
  return phase === 'break' ? 'Pausa' : phase === 'ready' ? 'Bloco encerrado' : running ? 'Foco' : 'Foco pausado';
}

export default function MiniTimer({phase, running, title, time, busy, control, stop}: {
  phase: string; running: boolean; title: string; time: string; busy: boolean;
  control: (kind: string) => void; stop: () => void;
}) {
  const [supported, setSupported] = useState(false);
  const [pip, setPip] = useState<PipWindow | null>(null);
  useEffect(() => setSupported(!!pipApi()), []);
  useEffect(() => { if (phase === 'idle') pip?.close(); }, [phase, pip]);
  useEffect(() => () => { pipApi()?.window?.close(); }, []);

  async function open() {
    const api = pipApi();
    if (!api) return;
    const win = api.window ?? await api.requestWindow({width: 340, height: 120});
    const style = win.document.createElement('style');
    style.textContent = STYLE;
    win.document.head.replaceChildren(style);
    win.document.title = 'Ritmo · mini-timer';
    win.addEventListener('pagehide', () => setPip(null), {once: true});
    setPip(win);
  }

  if (!supported || phase === 'idle') return null;
  const next = phase === 'ready' ? 'next' : running ? 'pause' : 'resume';
  return <>
    {!pip && <button type="button" className="secondary mini-timer-open" onClick={() => void open()}>
      <PictureInPicture2 size={16} aria-hidden="true"/>Mini-timer
    </button>}
    {pip && createPortal(
      <div className="mini" role="group" aria-label="Mini-timer do Ritmo">
        <div className="mini-text"><strong>{phaseLabel(phase, running)}</strong><span>{title}</span></div>
        <span className="mini-time" role="timer">{time}</span>
        {phase !== 'break' && <button type="button" disabled={busy} aria-label={next === 'pause' ? 'Pausar' : next === 'next' ? 'Iniciar próximo bloco' : 'Continuar'} onClick={() => control(next)}>
          {next === 'pause' ? <Pause size={18}/> : <Play size={18}/>}
        </button>}
        {phase === 'focus' && <button type="button" className="ghost" disabled={busy} onClick={stop}><Square size={16}/>Encerrar</button>}
      </div>, pip.document.body)}
  </>;
}
