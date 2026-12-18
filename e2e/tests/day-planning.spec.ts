// Day planning on Meu dia: next commitment, short time, tomorrow, just try, simplify, preparation,
// next activity in a transition, capacity in Organizar dia and routine durations.
import {test, expect, type Page} from '@playwright/test';
import {randomUUID} from 'node:crypto';

const headers = {Origin: 'http://127.0.0.1:4173', 'X-Ritmo-Client': 'web'};

async function signup(page: Page) {
  await page.goto('/');
  await page.getByRole('button', {name: 'Criar conta', exact: true}).click();
  await page.getByLabel('Como podemos chamar você?').fill('Pessoa de demonstração');
  await page.getByLabel('E-mail', {exact: true}).fill(`e2e-${randomUUID()}@example.invalid`);
  await page.getByLabel('Senha', {exact: true}).fill('senha-sintetica-de-teste-123');
  await page.getByRole('checkbox', {name: /Li e aceito os termos/}).check();
  await page.getByRole('button', {name: 'Criar meu espaço', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Seu dia, com intenção.', exact: true})).toBeVisible();
}
async function state(page: Page) {
  const response = await page.request.get('/api/state');
  expect(response.status()).toBe(200);
  return response.json();
}
async function addTask(page: Page, data: Record<string, unknown>) {
  const response = await page.request.post('/api/tasks', {headers, data: {minutes: 30, break_minutes: 5, ...data}});
  expect(response.status(), await response.text()).toBe(200);
  return (await response.json()) as {id: string};
}
async function dayMenu(page: Page, item: string) {
  await page.getByText('Mais opções do dia', {exact: true}).click();
  await page.getByRole('button', {name: item, exact: true}).click();
}

test('linha do próximo compromisso e escolha por tempo disponível sem iniciar o timer', async ({page}, testInfo) => {
  await signup(page);
  const serverNow = (await state(page)).server_time as number;
  // Keep the fixture within a single account day even near midnight in São Paulo.
  const timezone = new Date(serverNow * 1000).getUTCHours() < 20 ? 'UTC' : 'America/Los_Angeles';
  expect((await page.request.put('/api/assistant/profile', {headers, data: {timezone}})).status()).toBe(200);
  await addTask(page, {title: 'Reunião de equipe', scheduled_at: serverNow + 20 * 60 + 40, fixed_time: true});
  await addTask(page, {title: 'Arquivar recibos', minutes: 8});
  await addTask(page, {title: 'Revisar contrato', minutes: 25});
  await addTask(page, {title: 'Algo sem estimativa', minutes: 5, duration_unknown: true});
  await page.reload();
  const line = page.locator('.day-line');
  await expect(line).toContainText(/Reunião de equipe às \d+h(\d\d)? · faltam (19|20) min/);
  // Not a live region: the minute count is never announced on its own.
  expect(await line.evaluate(element => element.closest('[aria-live]'))).toBeNull();
  await page.getByText('Escolher outra atividade', {exact: true}).click();
  await page.getByRole('button', {name: 'Tenho só alguns minutos', exact: true}).click();
  const chooser = page.getByRole('group', {name: 'Escolher pelo tempo disponível'});
  await expect(chooser.getByLabel('Quantos minutos você tem?')).toHaveValue(/^(19|20)$/);
  await chooser.getByLabel('Quantos minutos você tem?').fill('10');
  await expect(chooser.getByText('Arquivar recibos', {exact: true})).toBeVisible();
  await expect(chooser.getByText('Revisar contrato')).toHaveCount(0);
  await expect(chooser.getByText('Algo sem estimativa')).toHaveCount(0);
  await expect(chooser.getByRole('button', {name: 'Ver outra'})).toHaveCount(0);
  await page.screenshot({path: testInfo.outputPath('tempo-disponivel.png')});
  await chooser.getByRole('button', {name: 'Escolher esta', exact: true}).click();
  await expect(page.getByRole('region', {name: 'Seu próximo passo'}).getByRole('heading', {name: 'Arquivar recibos', exact: true})).toBeVisible();
  expect((await state(page)).timer.phase).toBe('idle');
  await dayMenu(page, 'Ocultar o próximo compromisso');
  await expect(line).toBeHidden();
  await page.reload();
  await expect(page.locator('.day-line')).toBeHidden();
  await dayMenu(page, 'Mostrar o próximo compromisso');
  await expect(page.locator('.day-line')).toBeVisible();
});

test('preparo aparece na linha, sem sugestões durante o preparo, e o formulário guarda o campo', async ({page}) => {
  await signup(page);
  const serverNow = (await state(page)).server_time as number;
  await addTask(page, {title: 'Consulta', scheduled_at: serverNow + 50 * 60, fixed_time: true, prep_minutes: 30});
  await addTask(page, {title: 'Ida ao banco', scheduled_at: serverNow + 10 * 60, fixed_time: true, prep_minutes: 15});
  await addTask(page, {title: 'Arquivar recibos', minutes: 5});
  await page.reload();
  // The bank trip is already in its preparation: no activity is suggested for the window.
  await expect(page.locator('.day-line')).toContainText(/Hora de se preparar · Ida ao banco às/);
  await page.getByText('Escolher outra atividade', {exact: true}).click();
  await page.getByRole('button', {name: 'Tenho só alguns minutos', exact: true}).click();
  await expect(page.getByText(/Agora é hora de se preparar para Ida ao banco/)).toBeVisible();
  await expect(page.getByRole('group', {name: 'Escolher pelo tempo disponível'}).getByText('Arquivar recibos')).toHaveCount(0);
  await page.getByRole('button', {name: 'Editar Ida ao banco', exact: true}).click();
  const form = page.getByRole('dialog', {name: 'Editar atividade', exact: true});
  await expect(form.getByLabel('Quanto tempo antes você precisa começar a se preparar ou sair? (minutos, opcional)')).toHaveValue('15');
  await expect(form.getByRole('checkbox', {name: /É um compromisso com horário fixo/})).toBeChecked();
});

test('amanhã encaminhado conserva o texto na falha de rede e repetir não duplica o passo', async ({page}) => {
  await signup(page);
  await addTask(page, {title: 'Relatório mensal', minutes: 60});
  await page.reload();
  const calls: string[] = [];
  await page.route('**/api/day-intention', async route => {
    calls.push(route.request().postDataJSON().request_id);
    if (calls.length === 1) {await route.fetch(); await route.abort('connectionreset');}
    else await route.continue();
  });
  await dayMenu(page, 'Deixar amanhã encaminhado');
  const dialog = page.getByRole('dialog', {name: 'Deixar amanhã encaminhado', exact: true});
  await dialog.getByLabel('Primeiro passo (opcional)').fill('Abrir a planilha de outubro');
  await dialog.getByRole('button', {name: /Salvar para amanhã/}).click();
  await expect(dialog.getByRole('alert')).toBeVisible();
  await expect(dialog.getByLabel('Primeiro passo (opcional)')).toHaveValue('Abrir a planilha de outubro');
  await dialog.getByRole('button', {name: /Tentar novamente/}).click();
  await expect(dialog).toBeHidden();
  expect(calls).toHaveLength(2);
  expect(calls[1]).toBe(calls[0]);
  const saved = await state(page);
  expect(saved.day_intentions.tomorrow.step_text).toBe('Abrir a planilha de outubro');
  expect(saved.task_steps).toHaveLength(1);
  expect(saved.tasks[0].scheduled_at).toBeNull();
});

test('escolha do dia aparece uma vez, manter só destaca e o timer espera confirmação', async ({page}) => {
  await signup(page);
  const item = await addTask(page, {title: 'Ligar para o contador'});
  await addTask(page, {title: 'Outra atividade', priority: 1});
  const today = (await state(page)).account_today;
  expect((await page.request.put('/api/day-intention', {headers, data: {request_id: randomUUID(), day: today, task_id: item.id, step_text: 'Separar o número'}})).status()).toBe(200);
  await page.reload();
  const card = page.getByRole('region', {name: 'Escolha para hoje'});
  await expect(card.getByText('VOCÊ ESCOLHEU COMEÇAR POR AQUI')).toBeVisible();
  await expect(card).toContainText('Separar o número');
  await card.getByRole('button', {name: 'Manter', exact: true}).click();
  await expect(card).toBeHidden();
  await expect(page.getByRole('region', {name: 'Seu próximo passo'}).getByRole('heading', {name: 'Ligar para o contador', exact: true})).toBeVisible();
  expect((await state(page)).timer.phase).toBe('idle');
  await page.reload();
  await expect(page.getByRole('region', {name: 'Escolha para hoje'})).toBeHidden();
});

test('quero só experimentar salva um passo e permite parar sem concluir a atividade', async ({page}) => {
  await signup(page);
  await addTask(page, {title: 'Declarar imposto', minutes: 120});
  await page.reload();
  await page.getByRole('button', {name: 'Estou travado', exact: true}).click();
  const dialog = page.getByRole('dialog', {name: 'O que está travando?', exact: true});
  await dialog.getByRole('button', {name: 'Está grande demais.', exact: true}).click();
  await dialog.getByRole('checkbox', {name: /Quero só experimentar/}).check();
  await dialog.getByRole('button', {name: 'Abrir um recibo e localizar o valor', exact: true}).click();
  await dialog.getByRole('button', {name: 'Salvar passo', exact: true}).click();
  await expect(dialog).toBeHidden();
  await page.getByRole('button', {name: 'Marcar como feito: Abrir um recibo e localizar o valor', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Continuar com outro passo', exact: true})).toBeVisible();
  await page.getByRole('button', {name: 'Parar por aqui', exact: true}).click();
  await expect(page.getByText(/Você parou por aqui/)).toBeVisible();
  const saved = await state(page);
  expect(saved.tasks[0].status).toBe('pending');
  expect(saved.task_steps[0].origin).toBe('try');
  expect(saved.timer.phase).toBe('idle');
});

test('hoje quero simplificar mostra só o essencial e volta à visão completa', async ({page}, testInfo) => {
  await signup(page);
  await addTask(page, {title: 'Planilha do mês'});
  await page.reload();
  await expect(page.getByRole('region', {name: 'Sua agenda'})).toBeVisible();
  await dayMenu(page, 'Hoje quero simplificar');
  await expect(page.getByRole('region', {name: 'Sua agenda'})).toBeHidden();
  await expect(page.getByRole('region', {name: 'Seu próximo passo'})).toBeVisible();
  await page.reload();
  await expect(page.getByRole('region', {name: 'Sua agenda'})).toBeHidden();
  await page.screenshot({path: testInfo.outputPath('simplificar.png')});
  await page.getByRole('button', {name: 'Ver agenda completa', exact: true}).click();
  await expect(page.getByRole('region', {name: 'Sua agenda'})).toBeVisible();
  await page.getByRole('button', {name: 'Voltar à visão completa', exact: true}).click();
  await expect(page.getByRole('group', {name: 'Visão simplificada'})).toBeHidden();
  await expect(page.getByRole('region', {name: 'Sua agenda'})).toBeVisible();
});

test('encerrar com desfazer não oferece a próxima; encerrar de fato deixa a próxima escolhida sem timer', async ({page}) => {
  await signup(page);
  await addTask(page, {title: 'Primeira', priority: 1});
  await addTask(page, {title: 'Segunda'});
  await page.reload();
  await page.getByRole('button', {name: 'Começar a focar', exact: true}).click();
  await page.getByRole('button', {name: 'Confirmar alterações', exact: true}).click();
  await page.getByRole('button', {name: 'Encerrar timer e salvar tempo', exact: true}).click();
  await page.getByRole('button', {name: 'Desfazer', exact: true}).click();
  await page.waitForTimeout(7000);
  await expect(page.getByRole('region', {name: 'Próxima atividade'})).toHaveCount(0);
  expect((await state(page)).timer.running).toBe(true);
  await page.getByRole('button', {name: 'Encerrar timer e salvar tempo', exact: true}).click();
  const transition = page.getByRole('region', {name: 'Próxima atividade'});
  await transition.getByRole('button', {name: 'Deixar a próxima escolhida', exact: true}).click({timeout: 15000});
  await transition.getByLabel('Próxima atividade').selectOption({label: 'Segunda'});
  await transition.getByRole('button', {name: 'Escolher', exact: true}).click();
  const next = page.getByRole('region', {name: 'Seu próximo passo'});
  await expect(next.getByText('Você deixou esta escolhida')).toBeVisible();
  await expect(next.getByRole('heading', {name: 'Segunda', exact: true})).toBeVisible();
  const saved = await state(page);
  expect(saved.timer.phase).toBe('idle');
  expect(saved.focus_recovery_until).toBe(0); // False start: no recovery imposed.
  expect(saved.next_choice.task_id).toBe(saved.tasks.find((t: {title: string}) => t.title === 'Segunda').id);
});

test('organizar dia mostra a capacidade, permite tirar de hoje e descartar preserva a agenda', async ({page}, testInfo) => {
  await signup(page);
  await addTask(page, {title: 'Curta', minutes: 20, priority: 1});
  await addTask(page, {title: 'Longa', minutes: 40});
  await addTask(page, {title: 'Sem estimativa', duration_unknown: true});
  await page.reload();
  await page.getByRole('button', {name: 'Organizar dia', exact: true}).click();
  const dialog = page.getByRole('dialog', {name: 'Vamos confirmar?', exact: true});
  const capacity = dialog.getByRole('group', {name: 'Quanto cabe no dia'});
  await expect(capacity).toContainText('Você tem cerca de');
  await expect(capacity).toContainText('As atividades com estimativa somam 1h');
  await expect(capacity).toContainText('Há 1 atividade sem estimativa');
  await page.screenshot({path: testInfo.outputPath('capacidade.png')});
  await capacity.getByRole('listitem').filter({hasText: 'Longa'}).getByRole('button', {name: 'Tirar de hoje'}).click();
  await expect(capacity.getByRole('listitem').filter({hasText: 'Longa'})).toHaveCount(0);
  await expect(capacity).toContainText('Fora de hoje: Longa');
  await dialog.getByRole('button', {name: 'Cancelar', exact: true}).click();
  const saved = await state(page);
  expect(saved.tasks.every((t: {scheduled_at: number | null}) => t.scheduled_at === null)).toBe(true);
});

test('rotina acompanhada pergunta quanto tempo levou, sem timer, e guarda uma observação', async ({page}) => {
  await signup(page);
  const routine = await (await page.request.post('/api/routines', {headers, data: {name: 'Lavar a louça', track_duration: true}})).json();
  await addTask(page, {title: 'Lavar a louça', minutes: 20, routine_id: routine.id});
  await page.reload();
  await page.getByRole('button', {name: 'Concluir Lavar a louça', exact: true}).click();
  await page.getByRole('button', {name: 'Confirmar alterações', exact: true}).click();
  const question = page.getByRole('region', {name: 'Encerramento'});
  await question.getByLabel(/Quanto tempo levou desta vez/).fill('35');
  await question.getByRole('button', {name: 'Salvar', exact: true}).click();
  await expect(question).toContainText('Registrado: 35 min desta vez');
  const saved = await state(page);
  const history = saved.routine_observations[routine.id];
  expect(history).toHaveLength(1);
  expect(history[0]).toMatchObject({estimate_minutes: 20, reported_minutes: 35, focus_seconds: 0});
});

test('Lite V4 aparece em Meu dia e cancelar a revisão preserva o timer', async ({page}) => {
  await signup(page);
  const toggle = page.getByRole('button', {name: /Priorizar com o Ritmo Lite/});
  await expect(toggle).toBeVisible();
  await addTask(page, {title: 'Separar documentos', minutes: 15});
  await page.reload();
  await dayMenu(page, 'Hoje quero simplificar');
  await toggle.click();
  const panel = page.getByRole('region', {name: 'Ritmo Lite V4'});
  await expect(panel).toContainText('Separar documentos');
  await panel.getByRole('button', {name: 'Revisar início'}).click();
  const dialog = page.getByRole('dialog', {name: 'Vamos confirmar?', exact: true});
  await expect(dialog.getByRole('button', {name: 'Confirmar alterações'})).toBeVisible();
  await dialog.getByRole('button', {name: 'Cancelar', exact: true}).click();
  await expect(dialog).toBeHidden();
  expect((await state(page)).timer.phase).toBe('idle');
});

test('chat da V4 identifica o servidor e abre a priorização sem enviar mensagem', async ({page}) => {
  await signup(page);
  await addTask(page, {title: 'Arquivar papéis', minutes: 15});
  await page.route('**/api/state', async route => {
    const response = await route.fetch();
    const data = await response.json();
    data.ai_provider = data.assistant_settings.connection.provider = 'lite';
    await route.fulfill({response, json: data});
  });
  await page.reload();
  const chat = page.locator('.lite-chat');
  await expect(chat.getByRole('heading', {name: 'Ritmo Lite V4'})).toBeVisible();
  await expect(chat).not.toContainText('Groq');
  await chat.getByLabel('Mensagem ao assistente').fill('Tenho 20 minutos livres e pouca energia. Por onde começo?');
  await chat.getByRole('button', {name:'Enviar mensagem'}).click();
  await expect(page.getByLabel('Minutos livres')).toHaveValue('20');
  await expect(chat.getByRole('status')).toContainText('Arquivar papéis');
  await expect(chat.getByRole('status')).toContainText('15 min de foco + 5 min de pausa');
  await chat.getByLabel('Mensagem ao assistente').fill('Tenho 10 minutos disponíveis. Qual atividade cabe com a pausa?');
  await chat.getByRole('button', {name:'Enviar mensagem'}).click();
  await expect(chat.getByRole('status')).toContainText('Nenhum bloco cabe');
  await chat.getByLabel('Mensagem ao assistente').fill('Tenho 20 minutos disponíveis. Qual atividade cabe com a pausa?');
  await chat.getByRole('button', {name:'Enviar mensagem'}).click();
  await expect(chat.getByRole('status')).toContainText('Arquivar papéis');
  expect((await state(page)).timer.phase).toBe('idle');
  await expect(page.getByRole('region', {name:'Ritmo Lite V4'})).toContainText('15 min de foco + 5 min de pausa');
  await page.getByRole('button', {name: /Priorizar com o Ritmo Lite/}).click();
  await chat.getByRole('button', {name: 'Escolher pelo tempo e energia'}).click();
  await expect(page.getByRole('button', {name: /Priorizar com o Ritmo Lite/})).toHaveAttribute('aria-expanded', 'true');
});
