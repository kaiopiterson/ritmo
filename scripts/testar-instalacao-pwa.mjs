import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
mkdirSync('test-results', { recursive: true });
const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const browser = await chromium.launch({ headless: true, executablePath });
const errors = [];

async function visit() {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('https://ritmo.cortexlab.software');
  await page.getByRole('button', { name: 'Usar Ritmo como aplicativo' }).waitFor();
  return { context, page };
}

try {
  const { context, page } = await visit();
  // No install event: help is available, but no imitation of a native install button.
  await page.getByRole('button', { name: 'Usar Ritmo como aplicativo' }).click();
  await page.getByRole('heading', { name: 'Ritmo no seu celular' }).waitFor();
  if (await page.getByRole('button', { name: 'Instalar Ritmo', exact: true }).count()) throw new Error('Native button visible without browser availability');
  await page.getByText('O navegador ainda não disponibilizou a instalação automática nesta página.').waitFor();
  await page.getByRole('button', { name: 'Fechar instalação' }).click();
  // Deterministically verify that clicking invokes the real event supplied by the browser.
  await page.evaluate(() => {
    window.__ritmoPromptCalls = 0;
    const event = new Event('beforeinstallprompt', { cancelable: true });
    event.prompt = async () => { window.__ritmoPromptCalls++; };
    event.userChoice = Promise.resolve({ outcome: 'dismissed' });
    window.dispatchEvent(event);
  });
  await page.getByRole('button', { name: 'Usar Ritmo como aplicativo' }).click();
  await page.getByRole('button', { name: 'Instalar Ritmo', exact: true }).waitFor();
  await page.screenshot({ path: 'test-results/pwa-install-mobile.png', fullPage: true });
  await page.getByRole('button', { name: 'Instalar Ritmo', exact: true }).click();
  await page.getByText('Instalação cancelada. Você pode continuar usando o site normalmente.').waitFor();
  if (await page.evaluate(() => window.__ritmoPromptCalls) !== 1) throw new Error('Native prompt not invoked exactly once');
  if (await page.getByRole('button', { name: 'Instalar Ritmo', exact: true }).count()) throw new Error('Consumed install event reused');
  await page.getByRole('button', { name: 'Continuar pelo site' }).click();
  await page.evaluate(() => window.dispatchEvent(new Event('appinstalled')));
  await page.getByRole('button', { name: 'Usar Ritmo como aplicativo' }).waitFor({ state: 'hidden' });
  await context.close();

  // A real non-incognito Chrome profile checks Chrome's actual installability signal.
  const persistent = await chromium.launchPersistentContext('test-results/pwa-install-profile', { headless: true, executablePath, viewport: { width: 390, height: 844 } });
  try {
    const realPage = persistent.pages()[0];
    await realPage.goto('https://ritmo.cortexlab.software');
    await realPage.getByRole('button', { name: 'Usar Ritmo como aplicativo' }).click();
    await realPage.getByRole('button', { name: 'Instalar Ritmo', exact: true }).waitFor();
    const cdp = await persistent.newCDPSession(realPage);
    const installability = await cdp.send('Page.getInstallabilityErrors');
    if (installability.installabilityErrors.length) throw new Error(JSON.stringify(installability));
    await realPage.screenshot({ path: 'test-results/pwa-install-chrome.png', fullPage: true });
    writeFileSync('test-results/pwa-install-test.json', JSON.stringify({ success: true, checks: ['visible before login on mobile', 'fallback without native event', 'native prompt invoked once', 'dismissal handled', 'appinstalled hides control', 'real Chrome beforeinstallprompt received', 'no Chrome installability errors'], errors }, null, 2));
  } finally { await persistent.close(); }
  if (errors.length) throw new Error(errors.join('\n'));
  console.log('PWA install UI checks passed; real Chrome installation prompt available.');
} finally { await browser.close(); }
