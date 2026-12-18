'use client';
import {useConfirmation} from './confirmation';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Check, CheckCircle2, Sparkles, Trash2, X } from 'lucide-react';

export type AssistantSettingsValue = {
  goal: string; preferences: string; timezone: string; context_ready: boolean;
  defaults: { goal: string; preferences: string; starter: string; model: string };
  connection: { provider: string; source: string; configured: boolean; model: string; masked_key: string | null; encryption_available: boolean };
};

async function request(path: string, body?: unknown, method = 'GET') {
  const response = await fetch('/api' + path, { method, credentials: 'same-origin', cache: 'no-store',
    headers: { 'Content-Type': 'application/json', 'X-Ritmo-Client': 'web' },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Confira os campos e tente novamente.');
  return result;
}

export default function AssistantSettings({ open, value, close, saved,contextPath='/assistant/context' }: {
  contextPath?:string;open: boolean; value: AssistantSettingsValue; close: () => void; saved: () => Promise<void>;
}) {
  const {confirm:confirmAction}=useConfirmation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [goal, setGoal] = useState('');
  const [preferences, setPreferences] = useState('');
  const [timezone, setTimezone] = useState('America/Sao_Paulo');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [context, setContext] = useState<unknown>(null);
  const initial = useRef(value);
  initial.current = value;
  useEffect(() => {
    setError(''); setNotice(''); setContext(null);
    if (open) {
      const current = initial.current;
      setGoal(current.goal.trim() || current.defaults.goal);
      setPreferences(current.preferences.trim() || current.defaults.preferences);
      setTimezone(current.timezone);
      dialog.current?.showModal();
    }
  }, [open]);
  async function run(fn: () => Promise<void>) {
    setBusy(true); setError(''); setNotice('');
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  function saveProfile(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await request('/assistant/profile', { goal, preferences, timezone }, 'PUT');
      await saved(); setContext(null); setNotice('Seu contexto foi salvo para as próximas interações.');
    });
  }
  if (!open) return null;
  return <dialog ref={dialog} className="modal ai-settings" aria-labelledby="ai-settings-title" onCancel={close}>
    <div className="modal-heading"><h2 id="ai-settings-title"><Sparkles size={20} />Minha IA no Ritmo</h2><button className="icon-button" aria-label="Fechar configurações da IA" onClick={close}><X size={20} /></button></div>
    {error && <p className="ai-settings-error" role="alert">{error}</p>}
    {notice && <p className="ai-settings-notice" role="status">{notice}</p>}
    <div className="ai-ready-card"><CheckCircle2 size={22} /><div><strong>Uma IA do Ritmo para todos</strong><p>Você não precisa conectar conta nem cadastrar chave. Seu objetivo, suas tarefas e sua conversa continuam separados dos demais usuários.</p></div></div>
    {value.connection.provider==='lite'?<p className="ai-connection-state">Ritmo Lite V4 · O chat usa o modelo {value.connection.model} no servidor do Ritmo. A priorização funciona também sem conexão com o modelo.</p>:<>
    <p className="ai-connection-state">{value.connection.provider === 'groq' ? (value.connection.configured ? 'Groq configurada pela plataforma. Converse no assistente após autorizar o contexto.' : 'Aguardando o administrador configurar a chave Groq. Suas rotinas e tarefas continuam disponíveis.') : 'A IA compartilhada ainda precisa ser ativada pelo administrador.'}</p>
    <p className="fine-print">O Ritmo utiliza a Groq. O plano gratuito tem uma cota compartilhada; quando ela for atingida, será necessário aguardar. Não há troca automática para uma API paga.</p>
    </>}
    <section className="ai-settings-section"><h3>Seu contexto já vem preparado</h3><form onSubmit={saveProfile}>
      <label>Seu objetivo com o Ritmo<textarea name="goal" value={goal} onChange={e => setGoal(e.target.value)} maxLength={1000} /></label>
      <label>Como prefere receber ajuda?<textarea name="preferences" value={preferences} onChange={e => setPreferences(e.target.value)} maxLength={1500} /></label>
      <label>Fuso horário da IA<input name="timezone" value={timezone} onChange={e => setTimezone(e.target.value)} required maxLength={80} /></label>
      <button type="button" className="subtle-button" onClick={() => setTimezone(Intl.DateTimeFormat().resolvedOptions().timeZone)}>Usar fuso deste dispositivo</button>
      <button type="button" className="subtle-button" onClick={() => { setGoal(value.defaults.goal); setPreferences(value.defaults.preferences); }}>Usar sugestões do Ritmo</button>
      <div className="ai-settings-actions"><button disabled={busy} className="primary"><Check size={16} />Salvar contexto</button></div>
    </form></section>
    <section className="ai-settings-section"><h3>Você decide o que compartilhar</h3>{value.connection.provider==='lite'?<p className="ai-settings-intro">Ao autorizar o chat, você permite ao modelo no servidor do Ritmo usar seu objetivo, preferências, até quatro mensagens anteriores e um resumo da área selecionada, incluindo até 12 atividades. O texto fica no histórico da conta. Você pode conferir os dados da área abaixo. Nenhum registro é criado sem confirmação.</p>:<><p className="ai-settings-intro">Com sua autorização no chat, a Groq recebe seu objetivo, preferências, tarefas, rotinas, categorias, timer, projetos (resultado, datas, próxima ação e dedicação) e resumo de produtividade desta conta. Para respeitar a cota gratuita, enviamos até 30 tarefas, 20 rotinas e categorias, e as 6 mensagens mais recentes, com até 1.200 caracteres cada. Notas de tarefas, e-mail, senhas e chaves ficam fora do contexto.</p>
      <p className="fine-print">A Groq informa que não retém o conteúdo de inferência por padrão, com exceções para confiabilidade e investigação de abuso. <a href="https://console.groq.com/docs/your-data" target="_blank" rel="noopener noreferrer">Política de dados da Groq</a>.</p></>}
      <div className="ai-settings-actions"><button className="subtle-button" disabled={busy} onClick={() => void run(async () => setContext(await request(contextPath)))}>Ver contexto desta área</button></div>
      {context !== null && <pre className="ai-context-preview" aria-label="Contexto desta área">{JSON.stringify(context, null, 2)}</pre>}
      <p className="fine-print">A conversa fica salva nesta conta para continuar em outros dispositivos. Mantemos até 200 mensagens. A IA pode preparar atividades e rotinas a partir da conversa. Revise o cartão e confirme para registrar. Nada é salvo na agenda só por conversar.</p>
      <button className="subtle-button" disabled={busy} onClick={async () => { if (await confirmAction({title:'Apagar histórico do assistente',description:'Apagar o histórico do assistente de todas as áreas desta conta? As propostas ainda não confirmadas também serão descartadas. Suas rotinas e tarefas serão preservadas.',confirmLabel:'Apagar histórico'})) void run(async () => { await request('/assistant/messages', {}, 'DELETE'); await saved(); setNotice('Histórico da conversa apagado desta conta.'); }); }}><Trash2 size={14} />Limpar conversas de todas as áreas</button>
    </section>
    <div className="form-actions"><button className="secondary" onClick={close}>Voltar ao Ritmo</button></div>
  </dialog>;
}
