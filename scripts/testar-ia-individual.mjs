// Public integration checks with an explicitly fictitious API key. No OpenAI calls.
import { createRequire } from 'node:module';
import { randomBytes } from 'node:crypto';
import { mkdirSync, writeFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await context.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const root = 'https://ritmo.cortexlab.software';
const headers = { Origin: root, 'X-Ritmo-Client': 'web' };
const fakeKey = 'sk-test-ritmo-no-live-api-' + 'x'.repeat(30);
mkdirSync('test-results', { recursive: true });
try {
  await page.goto(root);
  await page.getByRole('button', { name: 'Criar conta', exact: true }).click();
  await page.getByLabel('Como podemos chamar você?').fill('QA Contexto');
  await page.getByLabel('E-mail', { exact: true }).fill(`qa-contexto-${Date.now()}@example.invalid`);
  await page.getByLabel('Senha', { exact: true }).fill(randomBytes(24).toString('hex'));
  await page.getByRole('button', { name: 'Criar meu espaço' }).click();
  await page.getByRole('button', { name: 'Configurar minha IA' }).click();
  await page.getByLabel('Seu objetivo com o Ritmo').fill('Estudar com consistência e respeitar minhas pausas');
  await page.getByLabel('Como prefere receber ajuda?').fill('Respostas curtas e uma ação por vez');
  await page.getByLabel('Fuso horário da IA').fill('America/Sao_Paulo');
  await page.getByRole('button', { name: 'Salvar contexto', exact: true }).click();
  await page.getByText('Seu contexto foi salvo e será usado nas próximas interações.').waitFor();
  await page.getByRole('button', { name: 'Ver contexto compartilhado' }).click();
  await page.getByLabel('Contexto enviado à IA').waitFor();
  if (!(await page.getByLabel('Contexto enviado à IA').textContent()).includes('Estudar com consistência')) throw new Error('Saved goal absent from context');
  await page.getByText('Conectar API OpenAI — opção avançada', { exact: true }).click();
  await page.getByLabel('Chave de API OpenAI').fill(fakeKey);
  await page.getByLabel('Modelo da sua conta').fill('gpt-4.1-mini');
  await page.getByRole('button', { name: 'Salvar chave e modelo' }).click();
  await page.getByText('Chave e modelo salvos. Toque em Testar acesso API para verificar se essa configuração já responde.').waitFor();
  const settingsResponse = await context.request.get(root + '/api/assistant/settings');
  const raw = await settingsResponse.text();
  if (raw.includes(fakeKey) || JSON.parse(raw).connection.source !== 'personal') throw new Error('Credential response leak or connection not stored');
  const consent = await context.request.post(root + '/api/assistant', { headers, data: { message: 'Sem autorização', use_ai: false } });
  if (consent.status() !== 400) throw new Error('Consent guard failed');
  await page.getByRole('button', { name: 'Fechar configurações da IA' }).click();
  await page.reload();
  await page.getByRole('button', { name: 'Configurar minha IA' }).click();
  await page.getByText('Conectar API OpenAI — opção avançada', { exact: true }).click();
  if (await page.getByLabel('Chave de API OpenAI').inputValue() !== '') throw new Error('Saved credential returned to form');
  if (!(await page.getByLabel('Seu objetivo com o Ritmo').inputValue()).includes('Estudar com consistência')) throw new Error('Profile not synchronized after reload');
  await page.screenshot({ path: 'test-results/ia-individual-mobile.png', fullPage: true });
  await page.getByRole('button', { name: 'Desconectar', exact: true }).click();
  await page.getByText('OpenAI desconectada desta conta. Os comandos locais continuam disponíveis.').waitFor();
  await page.getByRole('button', { name: 'Fechar configurações da IA' }).click();
  await page.getByLabel('Mensagem ao assistente').fill('Olá, vamos organizar meu ritmo');
  await page.getByRole('button', { name: 'Enviar mensagem', exact: true }).click();
  await page.getByText('Para conversar sobre seus objetivos e rotinas', { exact: false }).waitFor();
  await page.reload();
  await page.getByText('Olá, vamos organizar meu ritmo', { exact: true }).waitFor();

  const second = await browser.newContext();
  try {
    const registration = await second.request.post(root + '/api/auth/register', { headers, data: { email: `qa-contexto-b-${Date.now()}@example.invalid`, name: 'QA Outra Conta', password: randomBytes(24).toString('hex') } });
    if (registration.status() !== 200) throw new Error('Second account registration failed');
    const secondState = await (await second.request.get(root + '/api/state')).json();
    if (secondState.assistant_settings.goal !== '' || secondState.assistant_messages.length || secondState.assistant_settings.connection.source !== 'local') throw new Error('Cross-account context leakage');
    const sameAccount = await browser.newContext({ storageState: await context.storageState() });
    try {
      const ownState = await (await sameAccount.request.get(root + '/api/state')).json();
      if (ownState.assistant_messages.length !== 2 || !ownState.assistant_settings.goal.includes('Estudar com consistência')) throw new Error('Cross-device context or conversation not synchronized');
    } finally { await sameAccount.close(); }
    await second.request.post(root + '/api/auth/logout', { headers, data: {} });
  } finally { await second.close(); }
  if (errors.length) throw new Error(errors.join('\n'));
  writeFileSync('test-results/ia-individual.json', JSON.stringify({ success: true, noOpenAIRequests: true, checks: ['mobile settings', 'profile saved', 'context preview', 'encrypted-key API workflow with fictitious key', 'consent required', 'key not returned to browser', 'profile survives reload', 'disconnect selects local provider', 'history survives reload', 'cross-account isolation', 'cross-session synchronization'], pageErrors: errors }, null, 2));
  console.log('Individual AI, privacy and synchronization checks passed without live OpenAI requests.');
} finally { await context.close(); await browser.close(); }
