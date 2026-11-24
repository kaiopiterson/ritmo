'use client';

import {useCallback, useEffect, useId, useRef, useState} from 'react';
import {Bell, Check, LogOut, Menu, X, type LucideIcon} from 'lucide-react';
import {AndroidDownloadEntry,InstallEntry} from './pwa-install';
import {keepDialogFocus} from './dialog-keyboard';

type Item = {id: string; label: string; icon: LucideIcon};
const purposes: Record<string, string> = {
  overview: 'Atividades, foco e pausas', ideas: 'Possibilidades sem compromisso',
  projects: 'Resultados e próximas ações', routines: 'Atividades agrupadas',
  categories: 'Áreas da sua vida', history: 'Dedicação e entregas',
  conversations: 'Fala e escuta entre duas pessoas',
};

export default function MobileMenu({items, view, select, name, busy, notifications, enableNotifications, testReminder, logout, openAccount}: {
  items: Item[]; view: string; select: (id: string) => void; name: string; busy: boolean;
  notifications: boolean; enableNotifications: () => void; testReminder?: () => void; logout: () => void;
  openAccount: () => void;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null), dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const close = useCallback(() => {
    dialog.current?.close();
    setOpen(false);
    if (trigger.current?.isConnected) trigger.current.focus({preventScroll: true});
  }, []);
  useEffect(() => {if (open) dialog.current?.showModal();}, [open]);
  useEffect(() => {
    const media = matchMedia('(max-width: 760px)');
    const resize = () => {if (!media.matches) close();};
    media.addEventListener('change', resize);
    return () => media.removeEventListener('change', resize);
  }, [close]);
  return <>
    <button ref={trigger} type="button" className="mobile-menu-trigger" aria-label="Abrir menu" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}><Menu size={20} aria-hidden="true"/>Menu</button>
    {open && <dialog ref={dialog} className="modal mobile-menu-dialog" aria-labelledby={titleId} aria-modal="true" onKeyDown={keepDialogFocus} onCancel={event => {event.preventDefault(); close();}}>
      <div className="modal-heading"><h2 id={titleId}>Menu do Ritmo</h2><button type="button" className="icon-button" aria-label="Fechar menu" onClick={close}><X size={20}/></button></div>
      <nav aria-label="Escolher um espaço">{items.map(item => <button key={item.id} type="button" className="mobile-menu-item" aria-label={item.label} aria-current={item.id === view ? 'page' : undefined} onClick={() => {close(); select(item.id);}}>
        <item.icon size={21} aria-hidden="true"/><span><strong>{item.label}</strong><small>{purposes[item.id]}</small></span>{item.id === view && <Check size={17} aria-hidden="true"/>}
      </button>)}</nav>
      <section className="mobile-menu-account" aria-label="Sua conta"><p>Na conta de <strong>{name}</strong></p>
        <AndroidDownloadEntry className="mobile-menu-utility android-download-entry" beforeDownload={close}/>
        <InstallEntry className="mobile-menu-utility" beforeOpen={close}/>
        <button type="button" className="mobile-menu-utility" disabled={busy} onClick={()=>{close();openAccount();}}>Conta e acesso</button>
        <button type="button" className="mobile-menu-utility" aria-pressed={notifications} disabled={busy} onClick={() => {close(); enableNotifications();}}><Bell size={18}/>{notifications ? 'Lembretes ativos · desligar' : 'Ativar lembretes'}</button>
        {testReminder && <button type="button" className="mobile-menu-utility" disabled={busy} onClick={() => {close(); testReminder();}}><Bell size={18}/>Testar aviso</button>}
        <button type="button" className="mobile-menu-utility" aria-label="Sair" disabled={busy} onClick={() => {close(); logout();}}><LogOut size={18}/>Sair da conta</button>
      </section>
    </dialog>}
  </>;
}
