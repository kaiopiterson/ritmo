import { createRequire } from 'node:module';
import { randomBytes } from 'node:crypto';
import { mkdirSync, writeFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({ headless: true, executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
const origin = 'https://ritmo.cortexlab.software';
const headers = { Origin: origin, 'X-Ritmo-Client': 'web' };
mkdirSync('test-results', { recursive: true });
const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
try {
  const result = await context.request.post(origin + '/api/auth/register', { headers, data: { email: `qa-guia-${Date.now()}@example.invalid`, name: 'QA Guia', password: randomBytes(24).toString('hex') } });
  if (result.status() !== 200) throw new Error('QA registration failed');
  await context.request.put(origin + '/api/assistant/profile', { headers, data: { goal: 'Organizar meus estudos com pausas', preferences: 'Uma próxima ação por vez', timezone: 'America/Sao_Paulo' } });
  await context.request.post(origin + '/api/tasks', { headers, data: { title: 'Estudar um capítulo', notes: 'NOTA-PRIVADA-EXCLUIDA' } });
  const page = await context.newPage();
  const pageErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async text => { window.__contextCopy = text; } } }));
  await page.goto(origin);
  await page.getByRole('button', { name: 'Minha IA', exact: true }).click();
  await page.getByText('O login direto com ChatGPT ainda não está habilitado neste aplicativo.').waitFor();
  if (await page.getByLabel('Chave de API OpenAI').isVisible()) throw new Error('API setup should be separated and collapsed');
  const link = page.getByRole('link', { name: 'Abrir meu ChatGPT' });
  if (await link.getAttribute('href') !== 'https://chatgpt.com/') throw new Error('Context or credentials were put in external URL');
  await page.getByRole('button', { name: 'Copiar mensagem pronta', exact: true }).click();
  await page.getByText('Mensagem pronta copiada. Abra seu ChatGPT, cole e envie. Esse modo é manual e não conecta sua conta ao Ritmo.').waitFor();
  const copied = await page.evaluate(() => window.__contextCopy);
  if (!copied.includes('Organizar meus estudos com pausas') || !copied.includes('Estudar um capítulo') || copied.includes('NOTA-PRIVADA-EXCLUIDA')) throw new Error('Incorrect or private context in copy');
  await page.screenshot({ path: 'test-results/chatgpt-guia-mobile.png', fullPage: true });

  const blocked = await browser.newContext({ viewport: { width: 390, height: 844 }, storageState: await context.storageState() });
  try {
    const fallbackPage = await blocked.newPage();
    await fallbackPage.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async () => { throw new DOMException('Denied', 'NotAllowedError'); } } }));
    await fallbackPage.goto(origin);
    await fallbackPage.getByRole('button', { name: 'Minha IA', exact: true }).click();
    await fallbackPage.getByRole('button', { name: 'Copiar mensagem pronta', exact: true }).click();
    await fallbackPage.getByLabel('Contexto para copiar manualmente').waitFor();
    if (!(await fallbackPage.getByLabel('Contexto para copiar manualmente').inputValue()).includes('Estudar um capítulo')) throw new Error('Manual clipboard fallback missing');
    await fallbackPage.getByRole('button', { name: 'Selecionar texto', exact: true }).click();
    await fallbackPage.screenshot({ path: 'test-results/chatgpt-copia-manual.png', fullPage: true });
  } finally { await blocked.close(); }
  if (pageErrors.length) throw new Error(pageErrors.join('\n'));
  writeFileSync('test-results/chatgpt-guia.json', JSON.stringify({ success: true, integratedLoginAvailable: false, checks: ['discoverable My AI button', 'explicit unavailable direct login', 'separate advanced API flow', 'copy account-owned context', 'exclude private notes', 'open ChatGPT without data in URL', 'manual fallback when clipboard denied'], pageErrors }, null, 2));
  console.log('ChatGPT manual guide and advanced API separation validated. Integrated ChatGPT login remains unavailable.');
} finally { await context.close(); await browser.close(); }
