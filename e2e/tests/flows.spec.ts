import {navigate} from '../../scripts/test-navigation.mjs';
import {test, expect, type Page} from '@playwright/test';
import {randomUUID} from 'node:crypto';

const headers = {Origin: 'http://127.0.0.1:4173', 'X-Ritmo-Client': 'web'};
test('identificação pública de versão é mínima e não fica em cache', async ({page}) => {
  for (const [path, service] of [['/version', 'web'], ['/api/version', 'api']]) {
    const response = await page.request.get(path);
    expect(response.status()).toBe(200);
    expect(response.headers()['cache-control']).toContain('no-store');
    const value = await response.json();
    expect(Object.keys(value).sort()).toEqual(['revision', 'service']);
    expect(value.service).toBe(service);
    expect(value.revision).toMatch(/^(?:[a-f0-9]{40}|unknown)$/);
  }
});
const microphoneCalls = new WeakMap<Page, number>();
const pageErrors = new WeakMap<Page, string[]>();
async function openProjectForActivity(page: Page) {
  await signup(page);
  const response = await page.request.post('/api/projects', {headers, data: {
    name: 'Meu livro', outcome: 'Primeiro rascunho pronto', starts_on: '2026-01-01', due_on: '2027-03-31', timezone: 'America/Sao_Paulo',
  }});
  expect(response.status()).toBe(200);
  const {id} = await response.json();
  await page.reload();
  await navigate(page, 'Meus projetos');
  await page.getByRole('button', {name: 'Retomar projeto', exact: true}).click();
  await page.getByRole('button', {name: 'Nova atividade no projeto', exact: true}).click();
  return id as string;
}
async function state(page: Page) {
  const response = await page.request.get('/api/state');
  expect(response.status()).toBe(200);
  return response.json();
}
async function signup(page: Page) {
  await page.goto('/');
  await page.getByRole('button', {name: 'Criar conta', exact: true}).click();
  await expect(page.getByLabel('E-mail', {exact: true})).toHaveAttribute('autocomplete', 'email');
  await expect(page.getByLabel('Senha', {exact: true})).toHaveAttribute('autocomplete', 'new-password');
  await page.getByLabel('Como podemos chamar você?').fill('Pessoa de demonstração');
  await page.getByLabel('E-mail', {exact: true}).fill(`e2e-${randomUUID()}@example.invalid`);
  await page.getByLabel('Senha', {exact: true}).fill('senha-sintetica-de-teste-123');
  await page.getByRole('checkbox', {name: /Li e aceito os termos/}).check();
  await page.getByRole('button', {name: 'Criar meu espaço', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Seu dia, com intenção.', exact: true})).toBeVisible();
}

test('permite revisar e desconectar acesso MCP', async ({page, isMobile}) => {
  test.skip(isMobile, 'O acesso em desktop cobre o diálogo compartilhado.');
  let revoked = false;
  await page.route('**/api/mcp/oauth/connections**', async route => {
    if (route.request().method() === 'DELETE') {
      revoked = true;
      await route.fulfill({status: 200, json: {ok: true}});
    } else {
      await route.fulfill({status: 200, json: [{id: 'grant-test', client: 'Assistente de teste', scope: 'ritmo:read', expires: 2000000000}]});
    }
  });
  await signup(page);
  await page.getByRole('button', {name: 'Conta e acesso'}).click();
  const section = page.getByRole('region', {name: 'Conexões com assistentes'});
  await expect(section.getByText('Assistente de teste')).toBeVisible();
  await section.getByRole('button', {name: 'Desconectar', exact: true}).click();
  await section.getByRole('button', {name: 'Confirmar', exact: true}).click();
  await expect(section.getByText('Nenhuma conexão ativa.')).toBeVisible();
  expect(revoked).toBe(true);
});
async function touchTargets(page: Page) {
  // Select and measure in one browser turn: React may replace a previously
  // selected button between locator resolution and evaluation.
  const small = await page.evaluate(() => Array.from(document.querySelectorAll('button')).flatMap(button => {
    if (!button.getClientRects().length || getComputedStyle(button).visibility === 'hidden') return [];
    const rect = button.getBoundingClientRect();
    return rect.width < 43.9 || rect.height < 43.9 ? [{label: button.getAttribute('aria-label') || button.textContent, width: rect.width, height: rect.height}] : [];
  }));
  expect(small).toEqual([]);
  const layout = await page.evaluate(() => ({
    width: innerWidth, scrollWidth: document.documentElement.scrollWidth,
    overflowing: Array.from(document.querySelectorAll('body *')).filter(element => {
      const rect = element.getBoundingClientRect();
      return rect.width > 0 && rect.right > innerWidth + 1;
    }).slice(0, 12).map(element => ({tag: element.tagName, class: element.getAttribute('class')})),
  }));
  expect(layout.scrollWidth, JSON.stringify(layout)).toBeLessThanOrEqual(layout.width);
}

test.beforeEach(async ({page, context}) => {
  microphoneCalls.set(page, 0);
  pageErrors.set(page, []);
  page.on('pageerror', error => pageErrors.get(page)!.push(error.message));
  await page.exposeFunction('__reportMicrophoneAttempt', () => microphoneCalls.set(page, microphoneCalls.get(page)! + 1));
  await context.route('**/*', route => {
    const url = new URL(route.request().url());
    if (['127.0.0.1', 'localhost'].includes(url.hostname)) return route.continue();
    return route.abort();
  });
  await page.addInitScript(() => {
    if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = async () => {
      await (window as unknown as {__reportMicrophoneAttempt: () => Promise<void>}).__reportMicrophoneAttempt();
      throw new Error('No microphone in organization tests');
    };
  });
});
test.afterEach(async ({page}) => {
  expect(microphoneCalls.get(page)).toBe(0);
  expect(pageErrors.get(page)).toEqual([]);
});

test('cadastro, atividade e foco exigem escolha explícita e sobrevivem à recarga', async ({page}, testInfo) => {
  await signup(page);
  await touchTargets(page);
  await page.screenshot({path: testInfo.outputPath('meu-dia.png')});
  await page.getByRole('button', {name: 'Nova atividade', exact: true}).click();
  const form = page.getByRole('dialog', {name: 'Uma nova atividade', exact: true});
  await form.getByLabel('O que você quer fazer?').fill('Ler um capítulo');
  await expect(form.getByLabel('Duração prevista (minutos)')).toHaveAttribute('inputmode', 'numeric');
  await expect(form.getByLabel('Pausa (minutos)')).toHaveAttribute('inputmode', 'numeric');
  await form.getByRole('button', {name: 'Adicionar atividade'}).click();
  await expect(form).toBeHidden();
  await touchTargets(page);
  expect((await state(page)).timer.running).toBe(false);
  await page.getByRole('button', {name: 'Começar a focar', exact: true}).click();
  const proposal = page.getByRole('dialog', {name: 'Vamos confirmar?', exact: true});
  await expect(proposal.getByRole('button', {name: 'Cancelar', exact: true})).toBeFocused();
  expect((await state(page)).timer.running).toBe(false);
  await proposal.getByRole('button', {name: 'Confirmar alterações'}).click();
  await expect(proposal).toBeHidden();
  const started = await state(page);
  expect(started.timer.running).toBe(true);
  await navigate(page, 'Minhas ideias');
  await expect(page.getByRole('region', {name: 'Sessão em andamento'})).toBeVisible();
  await touchTargets(page);
  await page.reload();
  expect((await state(page)).timer.ends_at).toBe(started.timer.ends_at);
  // Reload returns to Meu dia: the focus card replaces the floating controls.
  await expect(page.getByRole('region', {name: 'Sessão em andamento'})).toBeHidden();
  await page.getByRole('button', {name: 'Pausar', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Continuar', exact: true})).toBeVisible();
  expect((await state(page)).timer.running).toBe(false);
  const complete = page.getByRole('button', {name: 'Concluir Ler um capítulo', exact: true});
  await complete.click();
  await expect(proposal).toBeVisible();
  expect((await state(page)).tasks[0].status).toBe('pending');
  await proposal.getByRole('button', {name: 'Cancelar', exact: true}).click();
  expect((await state(page)).tasks[0].status).toBe('pending');
  await complete.click();
  await proposal.getByRole('button', {name: 'Confirmar alterações'}).click();
  await expect.poll(async () => (await state(page)).tasks[0].status).toBe('done');
});

test('encerrar permite desfazer e falso início preserva atividade sem impor pausa', async ({page}, testInfo) => {
  await signup(page);
  await page.getByRole('button', {name: 'Nova atividade', exact: true}).click();
  const form = page.getByRole('dialog', {name: 'Uma nova atividade', exact: true});
  await form.getByLabel('O que você quer fazer?').fill('Experimento de foco');
  await form.getByRole('button', {name: 'Adicionar atividade'}).click();
  await page.getByRole('button', {name: 'Começar a focar', exact: true}).click();
  await page.getByRole('button', {name: 'Confirmar alterações', exact: true}).click();
  await expect(page).toHaveTitle(/\d+:\d{2} · Foco · Ritmo/);
  await expect(page.getByRole('region', {name: 'Sessão em andamento'})).toBeHidden();
  await page.getByRole('button', {name: 'Encerrar timer e salvar tempo', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Desfazer', exact: true})).toBeVisible();
  expect((await state(page)).timer.running).toBe(true);
  await page.screenshot({path: testInfo.outputPath('timer-desfazer.png')});
  await page.getByRole('button', {name: 'Desfazer', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Desfazer', exact: true})).toBeHidden();
  expect((await state(page)).timer.running).toBe(true);
  await page.getByRole('button', {name: 'Encerrar timer e salvar tempo', exact: true}).click();
  await expect.poll(async () => (await state(page)).timer.phase, {timeout: 12000}).toBe('idle');
  const result = await state(page);
  expect(result.focus_recovery_until).toBe(0);
  expect(result.tasks[0].status).toBe('pending');
  await expect(page).not.toHaveTitle(/ · Foco · /);
});

test('sair da conta cancela encerramento pendente e conserva o foco no servidor', async ({page}) => {
  await signup(page);
  const email = (await state(page)).user.email;
  await page.getByRole('button', {name: 'Nova atividade', exact: true}).click();
  const form = page.getByRole('dialog', {name: 'Uma nova atividade', exact: true});
  await form.getByLabel('O que você quer fazer?').fill('Foco que continua após sair');
  await form.getByRole('button', {name: 'Adicionar atividade'}).click();
  await page.getByRole('button', {name: 'Começar a focar', exact: true}).click();
  await page.getByRole('button', {name: 'Confirmar alterações', exact: true}).click();
  await expect.poll(async () => (await state(page)).timer.running).toBe(true);
  const started = await state(page);
  await page.getByRole('button', {name: 'Encerrar timer e salvar tempo', exact: true}).click();
  const menu = page.getByRole('button', {name: 'Abrir menu', exact: true});
  if (await menu.isVisible()) await menu.click();
  await page.getByRole('button', {name: 'Sair', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Bom ter você por aqui.', exact: true})).toBeVisible();
  await page.waitForTimeout(7000); // Must outlast the pending six-second stop.
  await expect(page.locator('.auth-error')).toBeHidden();
  expect((await page.request.post('/api/auth/login', {headers, data: {email, password: 'senha-sintetica-de-teste-123'}})).status()).toBe(200);
  const after = await state(page);
  expect(after.timer.running).toBe(true);
  expect(after.timer.ends_at).toBe(started.timer.ends_at);
});

test('lembretes persistem por conta no aparelho e podem ser desligados', async ({page, context}) => {
  await context.grantPermissions(['notifications'], {origin: 'http://127.0.0.1:4173'});
  await signup(page);
  async function menu() {
    const trigger = page.getByRole('button', {name: 'Abrir menu', exact: true});
    if (await trigger.isVisible()) await trigger.click();
  }
  await menu();
  await page.getByRole('button', {name: 'Ativar lembretes', exact: true}).click();
  await expect(page.getByText('Lembretes ativos enquanto o Ritmo estiver aberto neste aparelho.', {exact: true})).toBeVisible();
  const savedChoice = () => page.evaluate(() => ({
    permission: Notification.permission,
    preferences: Object.entries(localStorage).filter(([key]) => key.startsWith('ritmo:lembretes:')),
  }));
  const beforeReload = await savedChoice();
  expect(beforeReload.permission).toBe('granted');
  expect(beforeReload.preferences.map(([, value]) => value)).toEqual(['on']);
  await page.reload();
  await expect(page.getByRole('heading', {name: 'Seu dia, com intenção.', exact: true})).toBeVisible();
  expect(await savedChoice()).toEqual(beforeReload);
  await menu();
  const off = page.getByRole('button', {name: /^Lembretes ativos(?: · desligar)?$/});
  await expect(off).toHaveAttribute('aria-pressed', 'true');
  await off.click();
  await expect(page.getByText('Lembretes desligados neste aparelho.', {exact: true})).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', {name: 'Seu dia, com intenção.', exact: true})).toBeVisible();
  await menu();
  await expect(page.getByRole('button', {name: 'Ativar lembretes', exact: true})).toHaveAttribute('aria-pressed', 'false');
});

test('proposta da IA só registra após revisar, persiste e não inicia foco', async ({page}) => {
  await signup(page);
  await expect(page.getByRole('textbox', {name: 'Mensagem ao assistente'})).toHaveAttribute('enterkeyhint', 'send');
  await page.getByRole('textbox', {name: 'Mensagem ao assistente'}).fill('[e2e-register] Preparar uma atividade');
  await page.getByRole('button', {name: 'Enviar mensagem', exact: true}).click();
  const card = page.getByRole('region', {name: 'Revisar registro da IA'});
  await expect(card).toBeVisible();
  expect((await state(page)).tasks).toHaveLength(0);
  await page.reload();
  await expect(card).toBeVisible();
  await card.getByLabel('Nome da atividade 1', {exact: true}).fill('Leitura revisada');
  await card.getByRole('button', {name: 'Confirmar registro', exact: true}).click();
  await expect(card).toBeHidden();
  const result = await state(page);
  expect(result.tasks).toHaveLength(1);
  expect(result.tasks[0].title).toBe('Leitura revisada');
  expect(result.timer.running).toBe(false);
  await touchTargets(page);
});

test('diálogo seguro dentro das configurações cancela, restaura foco e só então apaga', async ({page}, testInfo) => {
  await signup(page);
  await page.request.post('/api/assistant', {headers, data: {message: 'Olá'}});
  await page.reload();
  await page.getByRole('button', {name: 'Configurar minha IA'}).click();
  const opener = page.getByRole('button', {name: 'Limpar conversas de todas as áreas', exact: true});
  await opener.click();
  const confirmation = page.getByRole('alertdialog', {name: 'Apagar histórico do assistente', exact: true});
  await expect(confirmation.getByRole('button', {name: 'Cancelar', exact: true})).toBeFocused();
  await page.screenshot({path: testInfo.outputPath('confirmacao.png')});
  await page.keyboard.press('Shift+Tab');
  await expect(confirmation.getByRole('button', {name: 'Apagar histórico', exact: true})).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(confirmation.getByRole('button', {name: 'Cancelar', exact: true})).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(confirmation.getByRole('button', {name: 'Apagar histórico', exact: true})).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(confirmation.getByRole('button', {name: 'Cancelar', exact: true})).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(confirmation).toBeHidden();
  await expect(opener).toBeFocused();
  expect((await state(page)).assistant_messages.length).toBeGreaterThan(0);
  await opener.click();
  await confirmation.getByRole('button', {name: 'Cancelar', exact: true}).click();
  expect((await state(page)).assistant_messages.length).toBeGreaterThan(0);
  await opener.click();
  await confirmation.getByRole('button', {name: 'Apagar histórico', exact: true}).click();
  await expect(confirmation).toBeHidden();
  await expect.poll(async () => (await state(page)).assistant_messages.length).toBe(0);
});

test('sincronização não rola a página e menus conservam contexto próprio', async ({page}) => {
  await signup(page);
  for (let index = 0; index < 8; index++) await page.request.post('/api/assistant', {headers, data: {message: 'Olá ' + index}});
  await page.reload();
  await expect(page.getByRole('heading', {name: 'IA para o seu dia', exact: true})).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 120));
  const position = await page.evaluate(() => scrollY);
  await page.waitForTimeout(9000); // One real polling interval, without a mocked timer.
  expect(Math.abs(await page.evaluate(() => scrollY) - position)).toBeLessThan(3);
  await navigate(page, 'Minhas ideias');
  await expect(page.getByRole('heading', {name: 'IA para explorar ideias', exact: true})).toBeVisible();
  expect(await page.getByRole('region', {name: 'Revisar registro da IA'}).count()).toBe(0);
});

test('encerrar e apagar conversa preservam dados ao cancelar e não abrem microfone', async ({page}) => {
  await signup(page);
  const response = await page.request.post('/api/conversations', {headers, data: {
    request_id: randomUUID(), participant_a: 'Pessoa A', participant_b: 'Pessoa B',
    topic: 'Conversa de demonstração', minutes_a: 15, minutes_b: 15,
  }});
  expect(response.status()).toBe(200);
  await page.reload();
  await navigate(page, 'Conversa a dois');
  await page.getByRole('button', {name: 'Abrir conversa', exact: true}).click();
  await page.getByRole('button', {name: 'Iniciar conversa sem áudio', exact: true}).click();
  const opener = page.getByRole('button', {name: 'Encerrar conversa', exact: true});
  await expect(opener).toBeVisible();
  await touchTargets(page);
  await opener.click();
  const end = page.getByRole('alertdialog', {name: 'Encerrar conversa', exact: true});
  await expect(end.getByRole('button', {name: 'Cancelar', exact: true})).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(opener).toBeFocused();
  expect((await state(page)).conversations[0].status).toBe('running');
  await navigate(page, 'Meu dia');
  await expect(page.getByRole('button', {name: 'Começar a focar', exact: true})).toHaveCount(0);
  await page.getByRole('button', {name: 'Voltar à conversa', exact: true}).click();
  await opener.click();
  await end.getByRole('button', {name: 'Encerrar conversa', exact: true}).click();
  await expect(end).toBeHidden();
  await expect.poll(async () => (await state(page)).conversations[0].status).toBe('ended');
  await page.getByRole('button', {name: 'Apagar esta conversa', exact: true}).click();
  const remove = page.getByRole('alertdialog', {name: 'Apagar conversa', exact: true});
  await remove.getByRole('button', {name: 'Cancelar', exact: true}).click();
  expect((await state(page)).conversations).toHaveLength(1);
  await page.getByRole('button', {name: 'Apagar esta conversa', exact: true}).click();
  await remove.getByRole('button', {name: 'Apagar conversa', exact: true}).click();
  await expect.poll(async () => (await state(page)).conversations.length).toBe(0);
});

test('próxima atividade é visível e a escolha não antecipa compromissos', async ({page}, testInfo) => {
  await signup(page);
  const future = Math.floor(Date.now() / 1000) + 86400;
  const one = await page.request.post('/api/tasks', {headers, data: {title: 'Preparar o próximo capítulo', minutes: 120, break_minutes: 5, scheduled_at: future}});
  expect(one.status()).toBe(200);
  const task = await one.json();
  await page.reload();
  const step = page.getByRole('region', {name: 'Seu próximo passo', exact: true});
  await expect(step.getByRole('button', {name: 'Começar a focar'})).toHaveCount(0);
  await step.getByText('Escolher uma atividade', {exact: true}).click();
  await step.getByLabel('Atividade para o próximo foco').selectOption(task.id);
  await expect(step.getByRole('heading', {name: 'Preparar o próximo capítulo', exact: true})).toBeVisible();
  await expect(step.getByText('30 min neste bloco · pausa de 5 min depois.', {exact: true})).toBeVisible();
  await touchTargets(page);
  await page.screenshot({path: testInfo.outputPath('proxima-atividade.png')});
  const before = await state(page);
  expect(before.timer.running).toBe(false);
  expect(before.tasks[0].scheduled_at).toBe(future);
  await step.getByRole('button', {name: 'Começar a focar', exact: true}).click();
  const confirmation = page.getByRole('dialog', {name: 'Vamos confirmar?', exact: true});
  await expect(confirmation.getByText('Preparar o próximo capítulo', {exact: true})).toBeVisible();
  await confirmation.getByRole('button', {name: 'Cancelar', exact: true}).click();
  expect((await state(page)).timer.running).toBe(false);
});

test('busca sem resultado oferece limpar filtros e métricas ficam em segundo plano', async ({page}) => {
  await signup(page);
  const response = await page.request.post('/api/tasks', {headers, data: {title: 'Ler com calma', minutes: 30, break_minutes: 5}});
  expect(response.status()).toBe(200);
  await page.reload();
  await expect(page.getByText('Atividades para hoje', {exact: true})).toBeHidden();
  const agenda = page.getByRole('region', {name: 'Sua agenda', exact: true});
  await page.getByRole('textbox', {name: 'Buscar atividade', exact: true}).fill('não existe');
  await expect(agenda.getByRole('heading', {name: 'Nenhuma atividade com esse filtro.', exact: true})).toBeVisible();
  await agenda.getByRole('button', {name: 'Limpar filtros', exact: true}).click();
  await expect(agenda.getByRole('heading', {name: 'Ler com calma', exact: true})).toBeVisible();
  await page.getByText('Seu dia até aqui', {exact: true}).click();
  await expect(page.getByText('Atividades para hoje', {exact: true})).toBeVisible();
});

test('falha de sincronização conserva o formulário e desaparece ao tentar novamente', async ({page}) => {
  await signup(page);
  await page.getByRole('button', {name: 'Nova atividade', exact: true}).click();
  const form = page.getByRole('dialog', {name: 'Uma nova atividade', exact: true});
  await form.getByLabel('O que você quer fazer?').fill('Rascunho preservado');
  await page.route('**/api/state', route => route.fulfill({status: 503, json: {detail: 'Indisponibilidade de teste'}}), {times: 1});
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(page.locator('.sync-notice')).toBeVisible();
  await expect(form.getByLabel('O que você quer fazer?')).toHaveValue('Rascunho preservado');
  await form.getByRole('button', {name: 'Cancelar', exact: true}).click();
  await page.getByRole('button', {name: 'Tentar novamente', exact: true}).click();
  await expect(page.locator('.sync-notice')).toBeHidden();
  expect((await state(page)).tasks).toHaveLength(0);
});

test('controles continuam acessíveis em tela de 320 pixels', async ({page}) => {
  await page.setViewportSize({width: 320, height: 720});
  await signup(page);
  await page.addStyleTag({content: 'html { scrollbar-gutter: stable; }'});
  await touchTargets(page);
  await page.getByRole('button', {name: 'Nova atividade', exact: true}).click();
  await touchTargets(page);
});

test('perder autenticação cancela a confirmação pendente sem apagar histórico', async ({page}) => {
  await signup(page);
  await page.request.post('/api/assistant', {headers, data: {message: 'Olá'}});
  await page.getByRole('button', {name: 'Configurar minha IA'}).click();
  await page.getByRole('button', {name: 'Limpar conversas de todas as áreas', exact: true}).click();
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await page.route('**/api/state', route => route.fulfill({status: 401, json: {detail: 'Entre na sua conta'}}), {times: 1});
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(page.getByRole('alertdialog')).toBeHidden();
  await expect(page.getByRole('heading', {name: 'Bom ter você por aqui.', exact: true})).toBeVisible();
  await expect(page.getByLabel('E-mail', {exact: true})).toHaveAttribute('autocomplete', 'username');
  await expect(page.getByLabel('Senha', {exact: true})).toHaveAttribute('autocomplete', 'current-password');
  expect((await state(page)).assistant_messages.length).toBeGreaterThan(0);
});

test('menu nomeado alcança todos os espaços, fecha com Escape e permite sair', async ({page}, testInfo) => {
  await signup(page);
  const trigger = page.getByRole('button', {name: 'Abrir menu', exact: true});
  if (await trigger.isVisible()) {
    await page.evaluate(() => window.scrollTo(0, 100));
    const position = await page.evaluate(() => scrollY);
    await trigger.click();
    const menu = page.getByRole('dialog', {name: 'Menu do Ritmo', exact: true});
    await expect(menu).toBeVisible();
    await expect(menu.getByRole('button', {name: 'Fechar menu'})).toBeFocused();
    await page.screenshot({path: testInfo.outputPath('menu-celular.png')});
    await page.keyboard.press('Shift+Tab');
    await expect(menu.getByRole('button', {name: 'Sair', exact: true})).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(menu.getByRole('button', {name: 'Fechar menu'})).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(trigger).toBeFocused();
    expect(Math.abs(await page.evaluate(() => scrollY) - position)).toBeLessThan(3);
    await trigger.click();
    await page.setViewportSize({width: 1024, height: 900});
    await expect(menu).toBeHidden();
    await expect(page.getByRole('navigation', {name: 'Navegação principal'})).toBeVisible();
    await page.setViewportSize({width: 393, height: 851});
  }
  for (const [label, heading] of [
    ['Meu dia', 'Seu dia, com intenção.'], ['Minhas ideias', 'Espaço para possibilidades.'],
    ['Meus projetos', 'Um próximo passo possível.'], ['Minhas rotinas', 'Encontre uma rotina possível.'],
    ['Categorias', 'Cada coisa em seu lugar.'], ['Meu progresso', 'Cada passo conta.'],
    ['Conversa a dois', 'Um espaço para escutar.'],
  ]) {
    await navigate(page, label);
    await expect(page.getByRole('heading', {name: heading, exact: true})).toBeFocused();
  }
  if (await trigger.isVisible()) await trigger.click();
  await page.getByRole('button', {name: 'Sair', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Bom ter você por aqui.', exact: true})).toBeVisible();
});

test('instalação na tela de acesso só solicita o prompt após clique explícito', async ({page}) => {
  await page.goto('/');
  const entry = page.getByRole('button', {name: 'Usar a versão web do Ritmo como aplicativo', exact: true});
  await expect(entry).toBeVisible();
  await page.evaluate(() => {
    const local = window as unknown as {__installCalls: number};
    local.__installCalls = 0;
    const event = new Event('beforeinstallprompt', {cancelable: true});
    Object.assign(event, {
      prompt: async () => {local.__installCalls++;},
      userChoice: Promise.resolve({outcome: 'dismissed'}),
    });
    window.dispatchEvent(event);
  });
  expect(await entry.evaluate(element => getComputedStyle(element).position)).not.toBe('fixed');
  await entry.click();
  const dialog = page.getByRole('dialog', {name: 'Ritmo no seu celular', exact: true});
  await expect(dialog).toBeVisible();
  expect(await page.evaluate(() => (window as unknown as {__installCalls: number}).__installCalls)).toBe(0);
  await page.keyboard.press('Escape');
  await expect(entry).toBeFocused();
  await entry.click();
  await dialog.getByRole('button', {name: 'Instalar Ritmo', exact: true}).click();
  await expect(dialog.getByText('Instalação cancelada. Você pode continuar usando o site normalmente.', {exact: true})).toBeVisible();
  expect(await page.evaluate(() => (window as unknown as {__installCalls: number}).__installCalls)).toBe(1);
  await dialog.getByRole('button', {name: 'Continuar pelo site', exact: true}).click();
  await expect(entry).toBeFocused();
  await page.evaluate(() => window.dispatchEvent(new Event('appinstalled')));
  await expect(entry).toBeHidden();
});

test('ajuda de instalação fica nos controles e não cobre a atividade', async ({page}, testInfo) => {
  await signup(page);
  expect(await page.locator('.pwa-launcher').count()).toBe(0);
  await touchTargets(page);
  await page.screenshot({path: testInfo.outputPath('inicio-sem-sobreposicao.png')});
  const trigger = page.getByRole('button', {name: 'Abrir menu', exact: true});
  const mobile = await trigger.isVisible();
  if (mobile) await trigger.click();
  const entry = page.getByRole('button', {name: 'Usar a versão web do Ritmo como aplicativo', exact: true});
  await entry.click();
  const dialog = page.getByRole('dialog', {name: 'Ritmo no seu celular', exact: true});
  await expect(dialog).toBeVisible();
  await expect(page.getByRole('dialog', {name: 'Menu do Ritmo', exact: true})).toBeHidden();
  await dialog.getByRole('button', {name: 'Continuar pelo site', exact: true}).click();
  await expect(mobile ? trigger : entry).toBeFocused();
  expect((await state(page)).timer.running).toBe(false);
});

test('atividade nasce vinculada ao projeto, com foco e próxima ação explícitos', async ({page}, testInfo) => {
  const id = await openProjectForActivity(page);
  const form = page.getByRole('dialog', {name: 'Nova atividade no projeto', exact: true});
  await expect(form.getByLabel('O que você quer fazer?')).toBeFocused();
  await expect(form.getByRole('checkbox', {name: /Definir como próxima ação/})).not.toBeChecked();
  await form.getByRole('button', {name: 'Cancelar', exact: true}).click();
  expect((await state(page)).tasks).toHaveLength(0);
  await page.getByRole('button', {name: 'Nova atividade no projeto', exact: true}).click();
  await form.getByLabel('O que você quer fazer?').fill('Revisar o primeiro capítulo');
  await form.getByLabel('Duração prevista (minutos)').fill('120');
  await expect(form.getByRole('status')).toContainText('4 blocos de até 30 min');
  await expect(form.getByRole('status')).toContainText('140 min');
  await form.getByRole('checkbox', {name: /Definir como próxima ação/}).check();
  await page.screenshot({path: testInfo.outputPath('atividade-no-projeto.png')});
  await form.getByRole('button', {name: 'Adicionar atividade', exact: true}).click();
  await expect(form).toBeHidden();
  await expect(page.getByRole('button', {name: 'Iniciar próxima ação', exact: true})).toBeVisible();
  const saved = await state(page);
  expect(saved.tasks).toHaveLength(1);
  expect(saved.task_projects).toHaveLength(1);
  expect(saved.task_projects[0].project_id).toBe(id);
  expect(saved.projects[0].next_task_id).toBe(saved.tasks[0].id);
  expect(saved.projects[0].delivery_percent).toBeNull();
  expect(saved.projects[0].focus_seconds).toBe(0);
  expect(saved.timer.running).toBe(false);
  await touchTargets(page);
  await page.reload();
  await navigate(page, 'Meus projetos');
  await page.getByRole('button', {name: 'Retomar projeto', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Iniciar próxima ação', exact: true})).toBeVisible();
});

test('resposta perdida ao criar atividade conserva formulário e repetir não duplica', async ({page}) => {
  await openProjectForActivity(page);
  const requests: string[] = [];
  await page.route('**/api/projects/*/tasks', async route => {
    requests.push(route.request().postDataJSON().request_id);
    if (requests.length === 1) {await route.fetch(); await route.abort('connectionreset');}
    else await route.continue();
  });
  const form = page.getByRole('dialog', {name: 'Nova atividade no projeto', exact: true});
  await form.getByLabel('O que você quer fazer?').fill('Atividade salva uma vez');
  await form.getByRole('checkbox', {name: /Definir como próxima ação/}).check();
  await form.getByRole('button', {name: 'Adicionar atividade', exact: true}).click();
  await expect(form.getByRole('alert')).toBeVisible();
  await expect(form.getByLabel('O que você quer fazer?')).toHaveValue('Atividade salva uma vez');
  expect((await state(page)).tasks).toHaveLength(1);
  await form.getByRole('button', {name: 'Adicionar atividade', exact: true}).click();
  await expect(form).toBeHidden();
  expect(requests).toHaveLength(2);
  expect(requests[1]).toBe(requests[0]);
  const saved = await state(page);
  expect(saved.tasks).toHaveLength(1);
  expect(saved.projects[0].version).toBe(1);
  expect(saved.timer.running).toBe(false);
});

test('projeto alterado em outra aba conserva rascunho e permite reabrir atualizado', async ({page}) => {
  const id = await openProjectForActivity(page);
  const form = page.getByRole('dialog', {name: 'Nova atividade no projeto', exact: true});
  await form.getByLabel('O que você quer fazer?').fill('Rascunho preservado');
  const response = await page.request.put(`/api/projects/${id}`, {headers, data: {
    name: 'Meu livro revisado', outcome: 'Primeiro rascunho pronto', starts_on: '2026-01-01', due_on: '2027-03-31', timezone: 'America/Sao_Paulo', expected_version: 0,
  }});
  expect(response.status()).toBe(200);
  await form.getByRole('button', {name: 'Adicionar atividade', exact: true}).click();
  await expect(form.getByRole('alert')).toContainText('reabra');
  await expect(form.getByLabel('O que você quer fazer?')).toHaveValue('Rascunho preservado');
  expect((await state(page)).tasks).toHaveLength(0);
  await form.getByRole('button', {name: 'Cancelar', exact: true}).click();
  await page.getByRole('button', {name: 'Atualizar dados', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Meu livro revisado', exact: true})).toBeVisible();
  await page.getByRole('button', {name: 'Nova atividade no projeto', exact: true}).click();
  await form.getByLabel('O que você quer fazer?').fill('Revisão confirmada');
  await form.getByRole('button', {name: 'Adicionar atividade', exact: true}).click();
  await expect(form).toBeHidden();
  const saved = await state(page);
  expect(saved.tasks).toHaveLength(1);
  expect(saved.projects[0].next_task_id).toBeNull();
  expect(saved.timer.running).toBe(false);
});

async function review(page: Page) {
  const response = await page.request.get('/api/review?week_offset=0');
  expect(response.status()).toBe(200);
  return response.json();
}

test('interrupção pausa o foco, sobrevive à recarga e retomar não duplica nem reinicia o timer', async ({page}, testInfo) => {
  await signup(page);
  expect((await page.request.post('/api/tasks', {headers, data: {title: 'Resolver a falha da pipeline', minutes: 60, break_minutes: 5}})).status()).toBe(200);
  await page.reload();
  await page.getByRole('button', {name: 'Começar a focar', exact: true}).click();
  await page.getByRole('dialog', {name: 'Vamos confirmar?', exact: true}).getByRole('button', {name: 'Confirmar alterações'}).click();
  await expect.poll(async () => (await state(page)).timer.running).toBe(true);
  await page.getByRole('button', {name: 'Fui interrompido', exact: true}).click();
  const dialog = page.getByRole('dialog', {name: 'Fui interrompido', exact: true});
  await dialog.getByLabel('O que você precisa ver quando voltar? (opcional)').fill('Já conferi o build; falta comparar homologação');
  await dialog.getByRole('button', {name: 'Salvar e pausar', exact: true}).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('status').filter({hasText: 'Ponto de retomada salvo.'})).toBeVisible();
  expect((await state(page)).timer.running).toBe(false);
  await page.reload();
  const card = page.getByRole('region', {name: 'Pontos de retomada', exact: true});
  await expect(card.getByRole('heading', {name: 'Resolver a falha da pipeline', exact: true})).toBeVisible();
  await expect(card.getByText('Já conferi o build; falta comparar homologação', {exact: true})).toBeVisible();
  await touchTargets(page);
  await page.screenshot({path: testInfo.outputPath('retomada.png')});
  await card.getByRole('button', {name: 'Retomar daqui', exact: true}).click();
  await expect(card).toBeHidden();
  const resumed = await state(page);
  expect(resumed.timer.running).toBe(false);
  expect(resumed.resume_points).toHaveLength(1);
  expect(resumed.resume_points[0].open).toBe(false);
  await expect(page.getByRole('group', {name: 'Apoio para Resolver a falha da pipeline'})).toContainText('Onde você parouJá conferi o build; falta comparar homologação');
  await page.getByRole('button', {name: 'Continuar', exact: true}).click();
  await expect.poll(async () => (await state(page)).timer.running).toBe(true);
  expect((await review(page)).facts.interruptions).toBe(1);
});

test('rotina familiar sem timer salva o primeiro passo e mantém a atividade aberta', async ({page}) => {
  await signup(page);
  expect((await page.request.post('/api/tasks', {headers, data: {title: 'Preparar a manhã', minutes: 30, break_minutes: 5}})).status()).toBe(200);
  await page.reload();
  await page.getByRole('button', {name: 'Estou travado', exact: true}).click();
  const dialog = page.getByRole('dialog', {name: 'O que está travando?', exact: true});
  await dialog.getByRole('button', {name: 'Está grande demais.', exact: true}).click();
  await dialog.getByRole('button', {name: 'Separar a mochila', exact: true}).click();
  await expect(dialog.getByLabel('Qual é o primeiro passo observável?')).toHaveValue('Separar a mochila');
  await dialog.getByRole('button', {name: 'Salvar passo', exact: true}).click();
  await expect(dialog).toBeHidden();
  await page.getByRole('button', {name: 'Marcar como feito: Separar a mochila', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Reabrir passo: Separar a mochila', exact: true})).toBeVisible();
  const saved = await state(page);
  expect(saved.tasks[0].status).toBe('pending');
  expect(saved.timer.phase).toBe('idle');
  expect(saved.logs).toHaveLength(0);
  expect(saved.task_steps[0].done).toBe(true);
});

test('dia de pouca energia guarda uma preocupação e volta à atividade sem IA, timer ou questionário', async ({page}) => {
  await signup(page);
  expect((await page.request.post('/api/tasks', {headers, data: {title: 'Planilha do mês', minutes: 30, break_minutes: 5}})).status()).toBe(200);
  await page.reload();
  await page.getByRole('button', {name: 'Estou travado', exact: true}).click();
  const dialog = page.getByRole('dialog', {name: 'O que está travando?', exact: true});
  await dialog.getByRole('button', {name: 'Estou preocupado com outra coisa.', exact: true}).click();
  await dialog.getByLabel('O que está ocupando sua cabeça?').fill('Ligar para a escola amanhã');
  await dialog.getByRole('button', {name: 'Guardar e voltar', exact: true}).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('region', {name: 'Seu próximo passo'}).getByRole('heading', {name: 'Planilha do mês', exact: true})).toBeVisible();
  const saved = await state(page);
  expect(saved.ideas.map((idea: {title: string}) => idea.title)).toEqual(['Ligar para a escola amanhã']);
  expect(saved.tasks).toHaveLength(1);
  expect(saved.timer.phase).toBe('idle');
});

test('falha de rede ao interromper preserva o texto e repetir conta uma única interrupção', async ({page}) => {
  await signup(page);
  expect((await page.request.post('/api/tasks', {headers, data: {title: 'Deploy de homologação', minutes: 30, break_minutes: 5}})).status()).toBe(200);
  await page.reload();
  const requests: string[] = [];
  await page.route('**/api/tasks/*/interruptions', async route => {
    requests.push(route.request().postDataJSON().request_id);
    if (requests.length === 1) {await route.fetch(); await route.abort('connectionreset');}
    else await route.continue();
  });
  await page.getByRole('button', {name: 'Fui interrompido', exact: true}).click();
  const dialog = page.getByRole('dialog', {name: 'Fui interrompido', exact: true});
  await dialog.getByLabel('O que você precisa ver quando voltar? (opcional)').fill('Falta comparar as variáveis');
  await dialog.getByRole('button', {name: 'Salvar ponto de retomada', exact: true}).click();
  await expect(dialog.getByRole('alert')).toContainText('Seu texto continua aqui');
  await expect(dialog.getByLabel('O que você precisa ver quando voltar? (opcional)')).toHaveValue('Falta comparar as variáveis');
  await dialog.getByRole('button', {name: 'Tentar novamente', exact: true}).click();
  await expect(dialog).toBeHidden();
  expect(requests).toHaveLength(2);
  expect(requests[1]).toBe(requests[0]);
  expect((await review(page)).facts.interruptions).toBe(1);
});

test('revisão semanal é opcional, neutra sem registros e guarda o que vale repetir', async ({page}, testInfo) => {
  await signup(page);
  await navigate(page, 'Meu progresso');
  const section = page.getByRole('region', {name: 'Revisão da semana', exact: true});
  await expect(section.getByRole('heading', {name: 'Nenhum registro nesta semana.', exact: true})).toBeVisible();
  await section.getByText('Escolher uma habilidade para esta semana', {exact: true}).click();
  await section.getByRole('button', {name: /^Retomar/}).click();
  await expect(section.getByText(/^Retomar\. Ex\./)).toBeVisible();
  await section.getByLabel(/O que vale repetir na próxima semana\?/).fill('Deixar escrito o próximo comando');
  await section.getByRole('button', {name: 'Guardar resposta', exact: true}).click();
  await expect(section.getByRole('status')).toHaveText('Resposta guardada. Ela volta na próxima revisão.');
  await touchTargets(page);
  await page.screenshot({path: testInfo.outputPath('revisao-semanal.png')});
  const saved = await review(page);
  expect(saved.practice).toMatchObject({skill: 'resume', repeat_note: 'Deixar escrito o próximo comando'});
  await page.reload();
  await navigate(page, 'Meu progresso');
  await expect(page.getByLabel(/O que vale repetir na próxima semana\?/)).toHaveValue('Deixar escrito o próximo comando');
});
