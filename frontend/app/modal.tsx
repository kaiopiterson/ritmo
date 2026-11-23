'use client';
import {useEffect, useRef} from 'react';
import {X} from 'lucide-react';
import {keepDialogFocus} from './dialog-keyboard';

export default function Modal({ title, close, children, busy = false }: { title: string; close: () => void; children: React.ReactNode; busy?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
    // Confirmations focus their safe action; forms start at their first field, not at "Fechar".
    const target = ref.current?.querySelector<HTMLElement>('[data-safe-action]') ?? ref.current?.querySelector<HTMLElement>('form input:not([type=hidden]), form select, form textarea');
    target?.focus({preventScroll:true});
  }, []);
  return <dialog aria-label={title} ref={ref} className="modal" onKeyDown={keepDialogFocus} onCancel={event => { if (busy) event.preventDefault(); else close(); }}><div className="modal-heading"><h2>{title}</h2><button disabled={busy} className="icon-button" aria-label="Fechar janela" onClick={close}><X size={20} /></button></div>{children}</dialog>;
}
