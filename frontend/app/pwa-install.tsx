'use client';

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import {keepDialogFocus} from './dialog-keyboard';
import { CheckCircle2, Download, Smartphone, X } from 'lucide-react';

type InstallPrompt = Event & {
  prompt: () => Promise<unknown>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
};

type Installation = {ready: boolean; installed: boolean; available: boolean; android: boolean; open: () => void};
const InstallationContext = createContext<Installation | null>(null);
export function InstallEntry({className='', beforeOpen}: {className?: string; beforeOpen?: () => void}) {
  const value=useContext(InstallationContext);
  if (!value?.ready || value.installed) return null;
  return <button type="button" className={className} aria-label="Usar a versão web do Ritmo como aplicativo" onClick={() => {beforeOpen?.(); value.open();}}><Smartphone size={18} aria-hidden="true"/>{value.android ? 'Instalar versão web (PWA)' : 'Usar Ritmo como aplicativo'}{value.available && <span className="pwa-ready-dot" aria-label="Instalação disponível"/>}</button>;
}
export function AndroidDownloadEntry({className='', beforeDownload, showQr=false}: {className?: string; beforeDownload?: () => void; showQr?: boolean}) {
  return <><a className={className} href="/downloads/ritmo-android.apk" download="ritmo-android.apk" aria-label="Baixar aplicativo do Ritmo para Android" onClick={beforeDownload}><Download size={18} aria-hidden="true"/>Baixar app Android</a>{showQr && <details className="android-download-qr-inline"><summary>QR</summary><img src="/downloads/ritmo-android-qr.svg" width="176" height="176" alt="QR code para baixar o aplicativo Android do Ritmo"/></details>}</>;
}
export default function PwaInstall({children}: {children: ReactNode}) {
  const [ready, setReady] = useState(false);
  const [installed, setInstalled] = useState(false);
  const [prompt, setPrompt] = useState<InstallPrompt | null>(null);
  const [open, setOpen] = useState(false);
  const [installing, setInstalling] = useState(false);
  const [message, setMessage] = useState('');
  const [ios, setIos] = useState(false);
  const [android, setAndroid] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const close = useCallback(() => {
    dialog.current?.close(); setOpen(false);
    if (opener.current?.isConnected) opener.current.focus({preventScroll:true});
  }, []);
  const openInstall = useCallback(() => {
    opener.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
    setOpen(true);
  }, []);

  useEffect(() => {
    const media = window.matchMedia('(display-mode: standalone)');
    const updateMode = () => {const standalone=media.matches || !!(navigator as Navigator & { standalone?: boolean }).standalone;setInstalled(standalone);if(standalone)close();};
    const capture = (event: Event) => {
      event.preventDefault();
      setPrompt(event as InstallPrompt);
      setMessage('');
    };
    const complete = () => { setInstalled(true); setPrompt(null); close(); };
    updateMode();
    setIos(/iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1));
    setAndroid(/Android/i.test(navigator.userAgent));
    setReady(true);
    window.addEventListener('beforeinstallprompt', capture);
    window.addEventListener('appinstalled', complete);
    media.addEventListener('change', updateMode);
    return () => {
      window.removeEventListener('beforeinstallprompt', capture);
      window.removeEventListener('appinstalled', complete);
      media.removeEventListener('change', updateMode);
    };
  }, [close]);

  useEffect(() => {
    if (open) dialog.current?.showModal();
  }, [open]);

  async function install() {
    if (!prompt || installing) return;
    setInstalling(true);
    setMessage('');
    try {
      // The real browser prompt must be invoked directly by the user's click.
      const nativePrompt = prompt.prompt();
      setPrompt(null);
      await nativePrompt;
      const result = await prompt.userChoice;
      setMessage(result.outcome === 'accepted'
        ? 'Instalação solicitada. Conclua a confirmação do navegador ou do Android.'
        : 'Instalação cancelada. Você pode continuar usando o site normalmente.');
    } catch {
      setPrompt(null);
      setMessage('O navegador não conseguiu abrir a instalação. Confira as opções abaixo ou recarregue a página para tentar novamente.');
    } finally { setInstalling(false); }
  }

  const value=useMemo(()=>({ready,installed,available:!!prompt,android,open:openInstall}),[ready,installed,prompt,android,openInstall]);

  return <InstallationContext.Provider value={value}>{children}
    {open && <dialog ref={dialog} className="modal pwa-dialog" aria-labelledby="pwa-title" onKeyDown={keepDialogFocus} onCancel={event => {event.preventDefault(); close();}}>
      <div className="modal-heading"><h2 id="pwa-title">Ritmo no seu celular</h2><button className="icon-button" aria-label="Fechar instalação" onClick={close}><X size={20} /></button></div>
      <p className="pwa-description">Acesse suas rotinas pela tela inicial. Entre com a mesma conta para encontrar suas atividades.</p>
      {prompt && <div className="pwa-available"><CheckCircle2 size={19} /><span>O navegador liberou a instalação neste dispositivo.</span></div>}
      {prompt && <button className="primary pwa-native-button" onClick={() => void install()} disabled={installing}><Download size={17} />{installing ? 'Abrindo instalação…' : 'Instalar Ritmo'}</button>}
      {message && <p className="pwa-status" role="status">{message}</p>}
      {!prompt && !message && <p className="pwa-status">O navegador ainda não disponibilizou a instalação automática nesta página.</p>}
      <div className="pwa-instructions">
        <h3>{ios ? 'No iPhone ou iPad' : 'Pelo menu do Chrome'}</h3>
        {ios ? <ol><li>Abra este endereço no Safari.</li><li>Toque em <strong>Compartilhar</strong>.</li><li>Escolha <strong>Adicionar à Tela de Início</strong>.</li></ol> : <ol><li>Abra <strong>ritmo.cortexlab.software</strong> em uma aba normal do Chrome atualizado.</li><li>Toque em <strong>⋮</strong> e procure <strong>Instalar e criar atalho</strong> ou <strong>Adicionar à tela inicial</strong>.</li><li>Escolha <strong>Instalar</strong>, se estiver disponível. <strong>Criar atalho</strong> adiciona um acesso ao site.</li></ol>}
      </div>
      {!ios && <div className="pwa-help"><h3>Não aparece a opção?</h3><p>Confira se está fora da aba anônima e se o site foi aberto no próprio Chrome, em vez do navegador interno de outro aplicativo.</p><p>Se aparecer <strong>Abrir no app</strong>, confira em <strong>Configurações → Aplicativos → Ritmo</strong> se já há uma instalação no celular.</p><p>Se o Android bloquear a instalação, continue pelo site. A correção depende do pacote gerado pelo navegador.</p></div>}
      <div className="form-actions"><button className="secondary" onClick={close}>Continuar pelo site</button></div>
    </dialog>}
  </InstallationContext.Provider>;
}
