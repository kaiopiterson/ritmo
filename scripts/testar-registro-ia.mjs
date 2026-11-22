import {createRequire} from 'node:module';
import {readFileSync,writeFileSync} from 'node:fs';
import {randomUUID,randomBytes} from 'node:crypto';
const require=createRequire(import.meta.url),{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const meta=JSON.parse(readFileSync('test-results/audio-qa.json','utf8')),root=meta.url;
if(!root.startsWith('http://127.0.0.1:')||!meta.project.startsWith('ritmo-audio-qa-'))throw new Error('QA only');
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
const context=await browser.newContext({viewport:{width:390,height:844}});let page;let calls=0;const errors=[];
async function json(r){if(r.status()!==200)throw new Error('HTTP '+r.status()+': '+(await r.text()).slice(0,200));return r.json();}
const state=()=>context.request.get(root+'/api/state').then(json);
try{
  await context.addInitScript(()=>{window.__mic=0;if(navigator.mediaDevices)navigator.mediaDevices.getUserMedia=async()=>{window.__mic++;throw new Error('No microphone in registration test');};});
  await json(await context.request.post(root+'/api/auth/register',{headers:{Origin:root,'X-Ritmo-Client':'web'},data:{email:`qa-register-${randomUUID()}@example.invalid`,password:randomBytes(24).toString('hex'),name:'QA registro',accept_terms_version:1}}));
  page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(new URL(r.url()).pathname==='/api/assistant'&&r.method()==='POST')calls++;});await page.goto(root);
  await page.getByRole('checkbox',{name:/Autorizo enviar meu objetivo/}).check();
  await page.getByRole('textbox',{name:'Mensagem ao assistente',exact:true}).fill('Quero registrar uma rotina chamada Manhã de teste sintético com duas atividades: Ler capítulo de teste por 20 minutos e Alongar de teste por 10 minutos. Pausa de 5 minutos, prioridade normal, sem data nem horário. Prepare o cartão para eu confirmar.');
  await page.getByRole('button',{name:'Enviar mensagem',exact:true}).click();
  const card=page.getByRole('region',{name:'Revisar registro da IA',exact:true});await card.waitFor({timeout:65000});
  let before=await state();if(before.tasks.length||before.routines.length||before.timer.running)throw new Error('Model wrote before confirmation');
  const proposal=before.assistant_registration;if(!proposal||proposal.draft.activities.length!==2)throw new Error('Expected two suggested activities');
  await page.reload();await card.waitFor();if((await state()).assistant_registration.id!==proposal.id)throw new Error('Draft lost after reload');
  await card.getByLabel('Nome da atividade 1',{exact:true}).fill('Leitura revisada no QA');await card.getByLabel('Foco da atividade 1',{exact:true}).fill('15');
  await card.screenshot({path:'test-results/registro-ia-mobile.png'});
  await card.getByRole('button',{name:'Confirmar registro',exact:true}).click();await card.waitFor({state:'detached',timeout:20000});
  const after=await state();if(after.tasks.length!==2||after.routines.length!==1||after.timer.running||after.assistant_registration)throw new Error('Confirmation did not create the expected records');
  if(!after.tasks.some(t=>t.title==='Leitura revisada no QA'&&t.minutes===15))throw new Error('Edited values were not saved');
  if(after.tasks.some(t=>t.routine_id!==after.routines[0].id))throw new Error('Routine relation lost');
  const duplicate=await context.request.post(root+`/api/assistant/registrations/${proposal.id}/confirm`,{headers:{Origin:root,'X-Ritmo-Client':'web'},data:proposal.draft});if(duplicate.status()!==409)throw new Error('Confirmation replay allowed');
  if(calls!==1||await page.evaluate(()=>window.__mic)||errors.length)throw new Error('Extra AI call, microphone or JS errors');
  writeFileSync('test-results/registro-ia.json',JSON.stringify({realGroqRequest:true,syntheticDataOnly:true,aiRequests:calls,noWriteBeforeConfirmation:true,persistedDraft:true,editableReview:true,atomicRoutineAndTasks:true,confirmationReplayDenied:true,noTimerStart:true,noMicrophone:true,errors},null,2));
  console.log('One real Groq request with synthetic context, persisted editable draft, explicit registration and replay protection passed.');
}catch(error){if(page)await page.screenshot({path:'test-results/registro-ia-falha.png',fullPage:true});throw error;}finally{await browser.close();}
