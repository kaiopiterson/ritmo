import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
mkdirSync('test-results', { recursive: true });
const context = await chromium.launchPersistentContext('test-results/pwa-chrome-profile', {
  headless: true,
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  viewport: { width: 412, height: 915 },
});
try {
  const page = context.pages()[0];
  await page.addInitScript(() => { window.__ritmoInstallEvents = []; window.addEventListener('beforeinstallprompt', () => window.__ritmoInstallEvents.push('beforeinstallprompt')); });
  await page.goto('https://ritmo.cortexlab.software');
  await page.evaluate(() => navigator.serviceWorker.ready);
  const cdp = await context.newCDPSession(page);
  await cdp.send('Page.enable');
  const appManifest = await cdp.send('Page.getAppManifest');
  const installability = await cdp.send('Page.getInstallabilityErrors');
  const browserVersion = await cdp.send('Browser.getVersion');
  const state = await page.evaluate(async () => {
    const manifestUrl = document.querySelector('link[rel="manifest"]')?.href;
    const response = await fetch(manifestUrl);
    const manifest = await response.json();
    const icons = await Promise.all(manifest.icons.map(async icon => {
      const image = new Image(); image.src = icon.src; await image.decode();
      return { url: image.src, width: image.naturalWidth, height: image.naturalHeight, purpose: icon.purpose };
    }));
    return { secure: window.isSecureContext, manifestUrl, icons, serviceWorkerControlled: !!navigator.serviceWorker.controller, events: window.__ritmoInstallEvents, nativeInstallApi: typeof navigator.install, standalone: matchMedia('(display-mode: standalone)').matches };
  });
  const result = { browserVersion, manifestErrors: appManifest.errors, installability, state };
  writeFileSync('test-results/pwa-diagnostico.json', JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));
} finally { await context.close(); }
