import {createRequire} from 'node:module';
import {readFileSync,writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {randomUUID,randomBytes} from 'node:crypto';
const require=createRequire(import.meta.url),{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const meta=JSON.parse(readFileSync('test-results/audio-qa.json','utf8')),root=meta.url;
if(!/^ritmo-audio-qa-[a-f0-9]{8}$/.test(meta.project)||!root.startsWith('http://127.0.0.1:'))throw new Error('QA only');
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
const context=await browser.newContext({viewport:{width:390,height:844}});const headers={Origin:root,'X-Ritmo-Client':'web'};let page,aiCalls=0;const errors=[];
async function json(r){if(r.status()!==200)throw new Error('HTTP '+r.status()+': '+(await r.text()).slice(0,250));return r.json();}
const state=()=>context.request.get(root+'/api/state').then(json);
function finishPhase(taskId,phase){
  if(!/^[a-f0-9-]{36}$/.test(taskId)||!['focus','break'].includes(phase))throw new Error('Invalid QA target');
  const code=`import time\nfrom sqlmodel import Session\nfrom app.main import engine\nfrom app.models import Task,Timer,User,FocusRecovery\nwith Session(engine) as db:\n task=db.get(Task,'${taskId}'); assert db.get(User,task.user_id).email.endswith('@example.invalid'); timer=db.get(Timer,task.user_id); assert timer.phase=='${phase}' and timer.running\n end=time.time()-0.1; timer.started_at=end-timer.remaining; timer.ends_at=end; db.add(timer)\n if '${phase}'=='break':\n  rest=db.get(FocusRecovery,task.user_id); rest.until=end; db.add(rest)\n db.commit()`;
  execFileSync('docker',['compose','--env-file','test-results/audio-qa.env','-f','compose.audio-qa.yaml','-f','compose.registration-qa.yaml','-p',meta.project,'exec','-T','api','python','-c',code],{stdio:['ignore','pipe','pipe']});
}
try{
  await context.addInitScript(()=>{window.__mic=0;if(navigator.mediaDevices)navigator.mediaDevices.getUserMedia=async()=>{window.__mic++;throw new Error('No microphone in focus test');};});
  await json(await context.request.post(root+'/api/auth/register',{headers,data:{email:`qa-focus-${randomUUID()}@example.invalid`,password:randomBytes(24).toString('hex'),name:'QA blocos',accept_terms_version:1}}));
  page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(new URL(r.url()).pathname==='/api/assistant'&&r.method()==='POST')aiCalls++;});await page.goto(root);
  await page.getByRole('checkbox',{name:/Autorizo enviar meu objetivo/}).check();
  await page.getByRole('textbox',{name:'Mensagem ao assistente',exact:true}).fill('Quero registrar uma única atividade chamada Escrever capítulo sintético, dedicação total de 2 horas, sem rotina e sem horário. Aplique o padrão de blocos e pausas da plataforma e prepare o cartão de confirmação.');await page.getByRole('button',{name:'Enviar mensagem',exact:true}).click();
  const card=page.getByRole('region',{name:'Revisar registro da IA',exact:true});await card.waitFor({timeout:65000});const draft=(await state()).assistant_registration;
  if(draft.draft.activities.length!==1||draft.draft.activities[0].minutes!==120||draft.draft.activities[0].break_minutes<5)throw new Error('AI did not keep total planned dedication');
  await card.getByText(/120 min de dedicação prevista · 4 blocos de até 30 min/).waitFor();await card.screenshot({path:'test-results/foco-2h-proposta-mobile.png'});
  await card.getByRole('button',{name:'Confirmar registro',exact:true}).click();await card.waitFor({state:'detached'});const task=(await state()).tasks[0];if(task.focus_plan.blocks.join(',')!=='30,30,30,30')throw new Error('Incorrect focus plan');
  await page.getByRole('button',{name:'Iniciar '+task.title,exact:true}).click();await page.getByRole('button',{name:'Confirmar alterações',exact:true}).click();await page.locator('.focus-card').getByRole('button',{name:'Pausar',exact:true}).waitFor();
  for(let index=0;index<4;index++){
    await page.getByRole('button',{name:'Atualizar dados',exact:true}).click();let current=await state();if(current.timer.phase!=='focus'||current.timer.remaining!==1800)throw new Error('Focus is not capped at 30');
    finishPhase(task.id,'focus');await page.getByRole('button',{name:'Atualizar dados',exact:true}).click();await page.getByRole('heading',{name:'Respire. Descanse. Beba água.',exact:true}).waitFor();
    current=await state();if(current.timer.phase!=='break'||current.timer.remaining<300||current.focus_recovery_until<=current.server_time)throw new Error('Missing minimum break');
    if(index===0){await page.screenshot({path:'test-results/foco-pausa-mobile.png',fullPage:true});await page.reload();await page.getByRole('heading',{name:'Respire. Descanse. Beba água.',exact:true}).waitFor();}
    finishPhase(task.id,'break');await page.getByRole('button',{name:'Atualizar dados',exact:true}).click();
    const next=page.getByRole('button',{name:index===3?'Bloco extra (30 min)':'Continuar próximo bloco',exact:true});await next.waitFor();current=await state();if(current.timer.phase!=='ready'||current.timer.running)throw new Error('Automatic focus restart');
    if(index<3){await next.click();await page.locator('.focus-card').getByRole('button',{name:'Pausar',exact:true}).waitFor();}
  }
  const final=await state();if(final.tasks[0].minutes!==120||final.tasks[0].status!=='pending'||final.total_focus_seconds!==7200||final.logs.length!==4)throw new Error('Planned duration, effort or delivery changed incorrectly');
  if(aiCalls!==1||errors.length||await page.evaluate(()=>window.__mic))throw new Error('Unexpected request, error or microphone');
  writeFileSync('test-results/foco-blocos.json',JSON.stringify({oneRealGroqRequest:true,syntheticDataOnly:true,totalMinutes:120,focusBlocks:[30,30,30,30],minimumBreakMinutes:5,reservedMinutes:140,manualReturn:true,reloadKeepsBreak:true,loggedFocusSeconds:7200,deliveryNotAutomaticallyCompleted:true,noMicrophone:true,errors},null,2));console.log('Real Groq 2h suggestion, four simulated 30-minute focus blocks, persisted breaks, manual return and 7200s without automatic completion passed.');
}catch(error){if(page)await page.screenshot({path:'test-results/foco-blocos-falha.png',fullPage:true});throw error;}finally{await browser.close();}
