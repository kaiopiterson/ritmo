'use client';

import {createContext, useCallback, useContext, useEffect, useId, useMemo, useRef, useState, type ReactNode} from 'react';

type Options = {title: string; description: string; confirmLabel: string};
type Pending = Options & {resolve: (accepted: boolean) => void; opener: HTMLElement | null};
type Confirmation = {confirm: (options: Options) => Promise<boolean>; cancel: () => void};
const Context = createContext<Confirmation | null>(null);

export function useConfirmation() {
  const value = useContext(Context);
  if (!value) throw new Error('ConfirmationProvider ausente');
  return value;
}

export default function ConfirmationProvider({children}: {children: ReactNode}) {
  const [pending, setPending] = useState<Pending | null>(null);
  const current = useRef<Pending | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const safeButton = useRef<HTMLButtonElement>(null);
  const titleId = useId(), descriptionId = useId();
  const finish = useCallback((accepted: boolean) => {
    const request = current.current;
    if (!request) return;
    current.current = null;
    dialog.current?.close();
    setPending(null);
    if (request.opener?.isConnected) request.opener.focus({preventScroll: true});
    request.resolve(accepted);
  }, []);
  const cancel = useCallback(() => finish(false), [finish]);
  const confirm = useCallback((options: Options) => new Promise<boolean>(resolve => {
    // Never queue stale actions or execute a duplicate click.
    if (current.current) { resolve(false); return; }
    const request = {...options, resolve, opener: document.activeElement instanceof HTMLElement ? document.activeElement : null};
    current.current = request;
    setPending(request);
  }), []);
  useEffect(() => {
    if (!pending) return;
    dialog.current?.showModal();
    safeButton.current?.focus({preventScroll: true});
  }, [pending]);
  useEffect(() => {
    window.addEventListener('pagehide', cancel);
    return () => {
      window.removeEventListener('pagehide', cancel);
      current.current?.resolve(false);
      current.current = null;
    };
  }, [cancel]);
  const value = useMemo(() => ({confirm, cancel}), [confirm, cancel]);
  return <Context.Provider value={value}>{children}{pending &&
    <dialog ref={dialog} className="modal confirmation-dialog" role="alertdialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={descriptionId} onCancel={event => {event.preventDefault(); cancel();}}
      onKeyDown={event => {
        if (event.key !== 'Tab') return;
        const buttons = event.currentTarget.querySelectorAll<HTMLButtonElement>('button');
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last.focus({preventScroll: true});}
        else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first.focus({preventScroll: true});}
      }}>
      <h2 id={titleId}>{pending.title}</h2>
      <p id={descriptionId}>{pending.description}</p>
      <div className="form-actions">
        <button ref={safeButton} type="button" className="secondary" onClick={cancel}>Cancelar</button>
        <button type="button" className="primary" onClick={() => finish(true)}>{pending.confirmLabel}</button>
      </div>
    </dialog>
  }</Context.Provider>;
}
