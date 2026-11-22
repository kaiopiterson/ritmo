// Run with PLAYWRIGHT_MODULE pointing at an installed Playwright package.
// Uses a fresh local QA account; never imports or modifies another account's data.
import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({ headless: true, ...(process.env.EDGE_PATH ? { executablePath: process.env.EDGE_PATH } : { channel: 'msedge' }) });
const context = await browser.newContext({ viewport: { width: 1440, height: 1080 } });
const page = await context.newPage();
const errors = [];
page.on('pageerror', err => errors.push(err.message));
const root = process.env.RITMO_URL || 'https://ritmo.cortexlab.software';
mkdirSync('test-results', { recursive: true });
const email = `qa-ritmo-${Date.now()}@example.invalid`;
try {
  await page.goto(root);
  await page.getByRole('button', { name: 'Criar conta', exact: true }).click();
  await page.getByLabel('Como podemos chamar você?').fill('Teste Ritmo');
  await page.getByLabel('E-mail', { exact: true }).fill(email);
  await page.getByLabel('Senha', { exact: true }).fill(randomBytes(24).toString('hex'));
  await page.getByRole('button', { name: 'Criar meu espaço' }).click();
  await page.getByRole('heading', { name: 'Seu dia, com intenção.' }).waitFor();
  // Category and routine through the same controls used by a real user.
  await page.getByRole('button', { name: 'Categorias', exact: true }).click();
  await page.getByRole('button', { name: 'Criar', exact: true }).click();
  await page.getByRole('dialog').getByLabel('Nome', { exact: true }).fill('Aprendizado');
  await page.getByRole('button', { name: 'Salvar', exact: true }).click();
  await page.getByRole('heading', { name: 'Aprendizado', exact: true }).waitFor();
  await page.getByRole('button', { name: 'Minhas rotinas', exact: true }).click();
  await page.getByRole('button', { name: 'Criar', exact: true }).click();
  await page.getByRole('dialog').getByLabel('Nome', { exact: true }).fill('Manhã com intenção');
  await page.getByRole('dialog').getByLabel('Descrição').fill('Uma atividade de cada vez.');
  await page.getByRole('button', { name: 'Salvar', exact: true }).click();
  await page.getByRole('heading', { name: 'Manhã com intenção', exact: true }).waitFor();
  await page.getByRole('button', { name: 'Meu dia', exact: false }).first().click();
  for (const [title, minutes, priority] of [['Ler um capítulo', '30', '1'], ['Planejar a semana', '20', '2'], ['Caminhar ao ar livre', '30', '3']]) {
    await page.getByRole('button', { name: 'Nova atividade', exact: true }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByLabel('O que você quer fazer?').fill(title);
    await dialog.getByLabel('Foco (minutos)').fill(minutes);
    await dialog.getByLabel('Categoria', { exact: true }).selectOption({ label: 'Aprendizado' });
    await dialog.getByLabel('Rotina', { exact: true }).selectOption({ label: 'Manhã com intenção' });
    await dialog.getByLabel('Prioridade', { exact: true }).selectOption(priority);
    await dialog.getByRole('button', { name: 'Adicionar atividade', exact: true }).click();
    await page.getByRole('heading', { name: title, exact: true }).waitFor();
  }
  await page.getByRole('button', { name: 'Organizar dia', exact: true }).click();
  await page.getByRole('dialog').waitFor();
  const unconfirmed = await context.request.get(root + '/api/state');
  if (!(await unconfirmed.json()).tasks.every(t => t.scheduled_at === null)) throw new Error('Planner applied before confirmation');
  await page.getByRole('button', { name: 'Confirmar alterações' }).click();
  await page.getByRole('dialog').waitFor({ state: 'hidden' });
  await page.getByRole('button', { name: 'Iniciar Ler um capítulo', exact: true }).click();
  await page.getByRole('button', { name: 'Confirmar alterações' }).click();
  await page.getByRole('button', { name: 'Pausar', exact: true }).waitFor();
  await page.getByRole('button', { name: 'Pausar', exact: true }).click();
  await page.getByRole('button', { name: 'Continuar', exact: true }).waitFor();
  // A second client with the same cookie sees server timer state immediately.
  const secondContext = await browser.newContext({ storageState: await context.storageState() });
  const sync = await secondContext.request.get(root + '/api/state');
  const syncState = await sync.json();
  if (syncState.timer.phase !== 'focus' || syncState.timer.running !== false) throw new Error('Timer not synchronized');
  await secondContext.close();
  await page.getByRole('button', { name: 'Encerrar timer e salvar tempo' }).click();
  await page.getByRole('button', { name: 'Começar a focar', exact: true }).waitFor();
  await page.getByLabel('Mensagem ao assistente').fill('concluir Ler um capítulo');
  await page.getByRole('button', { name: 'Enviar mensagem', exact: true }).click();
  await page.getByRole('dialog').waitFor();
  await page.getByRole('button', { name: 'Confirmar alterações' }).click();
  await page.getByRole('dialog').waitFor({ state: 'hidden' });
  await page.screenshot({ path: 'test-results/desktop.png', fullPage: true });
  await page.getByRole('button', { name: 'Meu progresso', exact: true }).click();
  await page.getByRole('heading', { name: 'Seu progresso na semana' }).waitFor();
  await page.getByRole('button', { name: 'Meu dia', exact: false }).first().click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: 'test-results/mobile.png', fullPage: true });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  if (overflow) throw new Error('Horizontal overflow on mobile');
  const sw = await page.evaluate(async () => { const registration = await navigator.serviceWorker.ready; return !!registration.active; });
  if (!sw) throw new Error('Service worker inactive');
  const manifest = await context.request.get(root + '/manifest.webmanifest');
  if ((await manifest.json()).icons.length < 2) throw new Error('Missing PWA icons');
  await context.setOffline(true);
  await page.reload();
  await page.getByRole('heading', { name: 'Vamos reconectar.' }).waitFor();
  await context.setOffline(false);
  await page.goto(root);
  await page.getByRole('heading', { name: 'Seu dia, com intenção.' }).waitFor();
  // PostgreSQL must serialize two confirmations of the same proposal.
  const headers = { 'X-Ritmo-Client': 'web', Origin: root };
  const raceTaskResponse = await context.request.post(root + '/api/tasks', { headers, data: { title: 'Verificação de concorrência' } });
  const raceTask = await raceTaskResponse.json();
  const raceProposalResponse = await context.request.post(root + `/api/tasks/${raceTask.id}/proposal`, { headers, data: { action: 'complete' } });
  const raceProposal = await raceProposalResponse.json();
  const race = await Promise.all([0, 1].map(() => context.request.post(root + `/api/proposals/${raceProposal.id}/confirm`, { headers, data: {} })));
  if (race.map(r => r.status()).sort().join(',') !== '200,409') throw new Error('Confirmation race was not serialized');
  await page.getByRole('button', { name: 'Sair', exact: true }).click();
  await page.getByRole('button', { name: 'Entrar no meu espaço' }).waitFor();
  if (errors.length) throw new Error(errors.join('\n'));
  writeFileSync('test-results/browser.json', JSON.stringify({ success: true, account: email, checks: ['registration', 'category', 'routine', 'task creation', 'planner preview and confirmation', 'timer start/pause/stop', 'cross-session sync', 'assistant confirmation', 'history', 'responsive viewport', 'service worker', 'PWA manifest', 'offline fallback', 'concurrent PostgreSQL confirmation', 'mobile logout'], pageErrors: errors }, null, 2));
  console.log('Browser checks passed. Screenshots: test-results/desktop.png and mobile.png');
} catch (error) {
  await page.screenshot({ path: 'test-results/failure.png', fullPage: true }).catch(() => {});
  throw error;
} finally {
  await context.close();
  await browser.close();
}
