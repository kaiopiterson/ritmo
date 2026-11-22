'use client';

import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, Download, Smartphone, X } from 'lucide-react';

type InstallPrompt = Event & {
  prompt: () => Promise<unknown>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
};

export default function PwaInstall() {
  const [ready, setReady] = useState(false);
  const [installed, setInstalled] = useState(false);
  const [prompt, setPrompt] = useState<InstallPrompt | null>(null);
  const [open, setOpen] = useState(false);
  const [installing, setInstalling] = useState(false);
  const [message, setMessage] = useState('');
  const [ios, setIos] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const media = window.matchMedia('(display-mode: standalone)');
    const updateMode = () => setInstalled(media.matches || !!(navigator as Navigator & { standalone?: boolean }).standalone);
    const capture = (event: Event) => {
      event.preventDefault();
      setPrompt(event as InstallPrompt);
      setMessage('');
    };
    const complete = () => { setInstalled(true); setPrompt(null); setOpen(false); };
    updateMode();
    setIos(/iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1));
    setReady(true);
    window.addEventListener('beforeinstallprompt', capture);
    window.addEventListener('appinstalled', complete);
    media.addEventListener('change', updateMode);
    return () => {
      window.removeEventListener('beforeinstallprompt', capture);
      window.removeEventListener('appinstalled', complete);
      media.removeEventListener('change', updateMode);
    };
  }, []);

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

  if (!ready || installed) return null;

  return <>
    <button className="pwa-launcher" onClick={() => setOpen(true)} aria-label="Usar Ritmo como aplicativo">
      <Smartphone size={17} />Usar como app{prompt && <span className="pwa-ready-dot" aria-label="Instalação disponível" />}
    </button>
    {open && <dialog ref={dialog} className="modal pwa-dialog" aria-labelledby="pwa-title" onCancel={() => setOpen(false)}>
      <div className="modal-heading"><h2 id="pwa-title">Ritmo no seu celular</h2><button className="icon-button" aria-label="Fechar instalação" onClick={() => setOpen(false)}><X size={20} /></button></div>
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
      <div className="form-actions"><button className="secondary" onClick={() => setOpen(false)}>Continuar pelo site</button></div>
    </dialog>}
  </>;
}
