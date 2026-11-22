import type { Metadata, Viewport } from 'next';
import './globals.css';
import PwaInstall from './pwa-install';
import ConfirmationProvider from './confirmation';
export const metadata: Metadata = {
  title: 'Ritmo · Seu dia, com intenção',
  description: 'Organize suas rotinas, encontre seu foco e respeite suas pausas.',
  manifest: '/manifest.webmanifest',
  appleWebApp: { capable: true, title: 'Ritmo', statusBarStyle: 'default' },
  icons: { icon: '/icon.svg', apple: '/icon-192.png' }
};
export const viewport: Viewport = { width: 'device-width', initialScale: 1, themeColor: '#244e3e' };
export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="pt-BR"><body><ConfirmationProvider><PwaInstall>{children}</PwaInstall></ConfirmationProvider></body></html>;
}
