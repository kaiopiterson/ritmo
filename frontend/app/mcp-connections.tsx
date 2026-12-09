'use client';
import {useEffect, useState} from 'react';

type Connection = {id: string; client: string; scope: string; expires: number};
const labels: Record<string, string> = {'ritmo:read': 'consultar dados', 'ritmo:propose': 'propor rotinas e atividades', 'ritmo:write': 'criar ideias e projetos'};

export default function McpConnections() {
  const [items, setItems] = useState<Connection[] | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let alive = true;
    void fetch('/api/mcp/oauth/connections', {credentials: 'same-origin', cache: 'no-store', headers: {'X-Ritmo-Client': 'web'}})
      .then(async response => {if (response.ok && alive) setItems(await response.json());}).catch(() => {});
    return () => {alive = false;};
  }, []);
  async function revoke(id: string) {
    setError('');
    try {
      const response = await fetch('/api/mcp/oauth/connections/' + encodeURIComponent(id), {
        method: 'DELETE', credentials: 'same-origin', headers: {'X-Ritmo-Client': 'web'}});
      if (!response.ok) throw new Error();
      setItems(current => current?.filter(item => item.id !== id) ?? []);
      setPending(null);
    } catch {setError('Não foi possível desconectar. Tente novamente.');}
  }
  if (!items) return null;
  return <section aria-label="Conexões com assistentes">
    <h3>Conexões com assistentes</h3>
    <p>Veja e desconecte os acessos autorizados à sua conta Ritmo.</p>
    {error && <p role="alert">{error}</p>}
    {items.length === 0 ? <p>Nenhuma conexão ativa.</p> : <ul>{items.map(item => <li key={item.id}>
      <strong>{item.client}</strong> · expira em {new Date(item.expires * 1000).toLocaleString('pt-BR')}
      <p>Permissões: {item.scope.split(' ').map(scope => labels[scope] || scope).join(', ')}</p>
      {pending === item.id ? <span> Desconectar este acesso? <button type="button" onClick={() => void revoke(item.id)}>Confirmar</button>{' '}
        <button type="button" onClick={() => setPending(null)}>Cancelar</button></span> :
        <button type="button" onClick={() => setPending(item.id)}>Desconectar</button>}
    </li>)}</ul>}
  </section>;
}
