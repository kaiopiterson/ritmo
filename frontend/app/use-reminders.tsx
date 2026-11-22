'use client';
import {useCallback, useEffect, useRef, useState} from 'react';

type Api = (path: string, body?: unknown, method?: string) => Promise<any>;
type ReminderData = {
  user: {email: string};
  tasks: {id: string; status: string; scheduled_at: number | null}[];
  conversations: {id: string; status: string; turn_number: number}[];
  timer: {running: boolean; ends_at: number | null; phase: string};
};
export type PushState = 'checking' | 'on' | 'off' | 'unavailable' | 'needs-install';

// Tags match the server push payloads, so a local and a pushed alert replace each other.
export const TIMER_TAG = 'ritmo-timer';
const TASK_WINDOW_SECONDS = 600;
const SENT_KEY = 'ritmo:avisos-mostrados';

function accountKey(email: string) {
  let hash = 0;
  for (const char of email) hash = (hash * 31 + char.charCodeAt(0)) | 0;
  return 'ritmo:lembretes:' + (hash >>> 0).toString(36); // per account on this device, without storing the e-mail
}
function read(key: string, storage: () => Storage) { try { return storage().getItem(key); } catch { return null; } }
function write(key: string, value: string, storage: () => Storage) { try { storage().setItem(key, value); } catch { /* private mode */ } }
function shown(): Set<string> { try { return new Set(JSON.parse(read(SENT_KEY, () => sessionStorage) || '[]')); } catch { return new Set(); } }
function remember(ids: Set<string>) { write(SENT_KEY, JSON.stringify([...ids].slice(-200)), () => sessionStorage); }

function keyBytes(value: string) {
  const base = (value + '='.repeat((4 - value.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/');
  return Uint8Array.from(atob(base), char => char.charCodeAt(0));
}
function standalone() { return matchMedia('(display-mode: standalone)').matches || (navigator as Navigator & {standalone?: boolean}).standalone === true; }
function appleMobile() { return /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1); }

async function registration() {
  if (!('serviceWorker' in navigator)) return null;
  return navigator.serviceWorker.ready;
}

export function useReminders(api: Api, data: ReminderData | null, now: number, refresh: () => void) {
  const email = data?.user.email ?? null;
  const [enabled, setEnabled] = useState(false);
  const [push, setPush] = useState<PushState>('checking');
  const [notice, setNotice] = useState('');
  const notified = useRef<Set<string>>(new Set());

  const subscribe = useCallback(async (): Promise<PushState> => {
    if (!('PushManager' in window)) return appleMobile() && !standalone() ? 'needs-install' : 'unavailable';
    const config = await api('/push/config') as {enabled: boolean; public_key: string | null};
    if (!config.enabled || !config.public_key) return 'unavailable';
    const reg = await registration();
    if (!reg) return 'unavailable';
    let subscription = await reg.pushManager.getSubscription();
    const options = {userVisibleOnly: true, applicationServerKey: keyBytes(config.public_key)};
    try {
      subscription ??= await reg.pushManager.subscribe(options);
    } catch {
      // A subscription made with an older server key must be replaced.
      await subscription?.unsubscribe().catch(() => false);
      subscription = await reg.pushManager.subscribe(options);
    }
    const json = subscription.toJSON();
    await api('/push/subscriptions', {endpoint: json.endpoint, keys: json.keys});
    return 'on';
  }, [api]);

  const forgetDevice = useCallback(async () => {
    const subscription = await (await registration())?.pushManager?.getSubscription().catch(() => null);
    if (!subscription) return;
    await api('/push/subscriptions', {endpoint: subscription.endpoint}, 'DELETE').catch(() => undefined);
    await subscription.unsubscribe().catch(() => false);
  }, [api]);

  // Restore the saved choice for this account; never ask for permission without a click.
  useEffect(() => {
    notified.current = shown();
    if (!email) { setEnabled(false); setPush('checking'); return; }
    const granted = 'Notification' in window && Notification.permission === 'granted';
    const on = granted && read(accountKey(email), () => localStorage) === 'on';
    setEnabled(on);
    if (!on) { setPush('off'); return; }
    let alive = true;
    void subscribe().then(state => { if (alive) setPush(state); }).catch(() => { if (alive) setPush('unavailable'); });
    return () => { alive = false; };
  }, [email, subscribe]);

  const toggle = useCallback(async () => {
    if (!email) return;
    setNotice('');
    if (enabled) {
      write(accountKey(email), 'off', () => localStorage);
      setEnabled(false); setPush('off');
      await forgetDevice();
      setNotice('Lembretes desligados neste aparelho.');
      return;
    }
    if (!('Notification' in window)) throw new Error('Este navegador não mostra notificações.');
    const permission = await Notification.requestPermission();
    if (permission !== 'granted') throw new Error('Permita notificações para o Ritmo nas configurações do navegador e tente de novo.');
    write(accountKey(email), 'on', () => localStorage);
    setEnabled(true);
    const state = await subscribe().catch(() => 'unavailable' as PushState);
    setPush(state);
    setNotice(state === 'on' ? 'Lembretes ativos, inclusive com o Ritmo fechado.'
      : state === 'needs-install' ? 'Lembretes ativos com o Ritmo aberto. No iPhone, adicione o Ritmo à Tela de Início para receber com o app fechado.'
      : 'Lembretes ativos enquanto o Ritmo estiver aberto neste aparelho.');
  }, [email, enabled, forgetDevice, subscribe]);

  const test = useCallback(async () => {
    setNotice('');
    const result = await api('/push/test', {}) as {sent: number};
    setNotice(result.sent === 1 ? 'Aviso de teste enviado.' : `Aviso de teste enviado para ${result.sent} aparelhos.`);
  }, [api]);

  // Alerts while the page is open. The service worker shows them, so tags dedupe with push.
  useEffect(() => {
    if (!data || !enabled || !('Notification' in window) || Notification.permission !== 'granted') return;
    const notify = (id: string, title: string, body: string, tag: string) => {
      if (notified.current.has(id)) return;
      notified.current.add(id); remember(notified.current);
      void registration().then(reg => reg?.showNotification(title, {body, icon: '/icon-192.png', badge: '/icon-192.png', tag, data: {url: '/'}}));
    };
    data.conversations.filter(item => item.status === 'awaiting_switch').forEach(item => notify('conversation:' + item.id + ':' + item.turn_number, 'Conversa: turno finalizado', 'Abra o Ritmo para passar a vez quando estiverem prontos.', 'ritmo-conversation-' + item.id));
    data.tasks.filter(t => t.status === 'pending' && t.scheduled_at && t.scheduled_at <= now && t.scheduled_at > now - TASK_WINDOW_SECONDS)
      .forEach(t => notify('task:' + t.id + ':' + t.scheduled_at, 'Hora de uma atividade', 'Uma atividade agendada começa agora.', 'ritmo-task-' + t.id));
    if (data.timer.running && data.timer.ends_at && data.timer.ends_at <= now) {
      const focus = data.timer.phase === 'focus';
      notify('timer:' + data.timer.ends_at, focus ? 'Uma pausa para recarregar' : 'Pausa concluída',
        focus ? 'Seu bloco terminou. Respire, descanse e beba água.' : 'Volte quando estiver pronto; o próximo bloco começa por um clique.', TIMER_TAG);
    }
  }, [data, enabled, now]);

  // Reconcile a finished phase even when reminders are off.
  useEffect(() => {
    if (data?.timer.running && data.timer.ends_at && data.timer.ends_at <= now) refresh();
  }, [data?.timer.running, data?.timer.ends_at, now, refresh]);

  return {enabled, push, notice, clearNotice: () => setNotice(''), toggle, test, forgetDevice};
}
