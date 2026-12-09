'use client';
import {useEffect, useState, type FormEvent} from 'react';
import Modal from './modal';
import McpConnections from './mcp-connections';

type Config = {enabled: boolean; registration_allowed: boolean};
type Account = {google_enabled: boolean; password_login_enabled: boolean; google: {email: string; linked_at: number} | null};
async function request(path: string, body?: unknown) {
  const response = await fetch('/api' + path, {method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', 'X-Ritmo-Client': 'web'}, ...(body === undefined ? {} : {body: JSON.stringify(body)})});
  const value = await response.json();
  if (!response.ok) throw new Error(typeof value.detail === 'string' ? value.detail : 'Não foi possível concluir. Tente novamente.');
  return value;
}

export function GoogleAccess({register, termsVersion}: {register: boolean; termsVersion: number | null}) {
  const [config, setConfig] = useState<Config | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  useEffect(() => {let alive = true; void request('/auth/google/config').then(value => {if (alive) setConfig(value);}).catch(() => {}); return () => {alive = false;};}, []);
  if (!config?.enabled) return null;
  async function start() {
    setBusy(true); setError('');
    try {const value = await request('/auth/google/start', {intent: register ? 'register' : 'login', accept_terms_version: register ? termsVersion : null}); window.location.assign(value.url);}
    catch (e) {setError((e as Error).message); setBusy(false);}
  }
  return <div className="google-access">{error && <p role="alert">{error}</p>}
    <button type="button" className="google-signin" disabled={busy || (register && (!termsVersion || !config.registration_allowed))} onClick={() => void start()}><img src="/google-g.png" width={20} height={20} alt=""/>{busy ? 'Abrindo Google…' : register ? 'Criar conta com Google' : 'Continuar com Google'}</button>
    <p>O Google compartilha nome, e-mail e identificação. O Ritmo não solicita acesso ao Gmail, Drive ou agenda. <a href="/privacidade">Privacidade</a></p>
    {register && !termsVersion && <p>Aceite os termos abaixo para criar sua conta.</p>}
    <span className="auth-alternative">ou use e-mail e senha</span>
  </div>;
}

export default function AccountAccess({close, canRedirect, refresh}: {close: () => void; canRedirect: boolean; refresh: () => Promise<void>}) {
  const [value, setValue] = useState<Account | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  useEffect(() => {let alive = true;void request('/account/auth').then(data => {if (alive) setValue(data);}).catch(e => {if (alive) setError(e.message);});return () => {alive = false;};}, []);
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('');
    const password = String(new FormData(event.currentTarget).get('password') || '');
    try {
      if (value?.google) {await request('/account/google/unlink', {password}); setValue(await request('/account/auth')); await refresh(); setBusy(false);}
      else {const result = await request('/auth/google/start', {intent: 'link', password}); window.location.assign(result.url);}
    } catch (e) {setError((e as Error).message); setBusy(false);}
  }
  return <Modal title="Conta e acesso" close={close} busy={busy}>
    <p>Escolha como entrar na sua conta. Seus projetos, atividades e registros continuam no mesmo lugar.</p>
    {error && <p role="alert" className="project-form-error">{error}</p>}
    {!value ? <p role="status">Consultando seus acessos…</p> : <>
      <h3>Acesso com Google</h3>
      <p>{value.google ? `Google vinculado: ${value.google.email}` : 'Nenhuma conta Google vinculada.'}</p>
      {!value.google_enabled && <p>O acesso com Google ainda não foi ativado pelo administrador deste Ritmo. Seu acesso atual continua funcionando.</p>}
      {!canRedirect && <p role="status">Pause a gravação antes de vincular uma conta, pois você precisará visitar o Google.</p>}
      {value.google && !value.password_login_enabled ? <p>Google é seu método de acesso atual. Ele não pode ser removido sem outro método de entrada.</p> : <form onSubmit={e => void save(e)}>
        <label>Senha atual do Ritmo<input name="password" type="password" autoComplete="current-password" required minLength={10} maxLength={128}/></label>
        <p className="fine-print">{value.google ? 'Desvincular impede novas entradas com esse Google e encerra sessões Google anteriores. Seu acesso por senha e seus dados permanecem.' : 'Confirme sua senha e escolha sua conta no Google. O vínculo só será concluído nesta mesma sessão Ritmo.'}</p>
        <div className="form-actions"><button type="button" className="secondary" disabled={busy} onClick={close}>Voltar</button><button className="primary" disabled={busy || (!value.google && (!value.google_enabled || !canRedirect))}>{value.google ? 'Desvincular Google' : 'Vincular minha conta Google'}</button></div>
      </form>}
      <p className="fine-print">Permissões limitadas a identificação, nome e e-mail. Nenhum conteúdo de tarefa ou conversa a dois é enviado ao Google para autenticar. <a href="/privacidade">Como esses dados são usados</a>.</p>
    </>}
    <McpConnections />
  </Modal>;
}
