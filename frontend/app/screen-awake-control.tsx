'use client';
import { useEffect, useState } from 'react';

type Lock = { release: () => Promise<void>; addEventListener: (name: string, callback: () => void) => void };
type WakeNavigator = Navigator & { wakeLock?: { request: (kind: 'screen') => Promise<Lock> } };

export default function ScreenAwakeControl({ running, phase }: { running: boolean; phase: string }) {
  const [keepAwake, setKeepAwake] = useState(false);
  const [wakeStatus, setWakeStatus] = useState('');
  useEffect(() => {
    let cancelled = false;
    let lock: Lock | undefined;
    let acquiring = false;
    const awake = (navigator as WakeNavigator).wakeLock;
    async function acquire() {
      if (cancelled || acquiring || lock || !keepAwake || !running || document.visibilityState !== 'visible') return;
      if (!awake) { setWakeStatus('Este navegador não oferece tela acordada.'); return; }
      acquiring = true;
      try {
        const next = await awake.request('screen');
        if (cancelled) { await next.release(); return; }
        lock = next; setWakeStatus('Tela acordada enquanto o aplicativo estiver visível.');
        next.addEventListener('release', () => { if (lock === next) lock = undefined; if (!cancelled) setWakeStatus('O sistema liberou a tela. A sessão continua registrada.'); });
      } catch { if (!cancelled) setWakeStatus('Não foi possível manter a tela acordada. A sessão continua registrada.'); }
      finally { acquiring = false; }
    }
    if (!keepAwake || !running) setWakeStatus('');
    void acquire();
    document.addEventListener('visibilitychange', acquire);
    return () => { cancelled = true; document.removeEventListener('visibilitychange', acquire); void lock?.release().catch(() => {}); };
  }, [keepAwake, running, phase]);
  return <><label className="session-awake"><input type="checkbox" checked={keepAwake} onChange={event => setKeepAwake(event.target.checked)} />Tentar manter a tela acordada</label>{wakeStatus && <small role="status">{wakeStatus}</small>}</>;
}
