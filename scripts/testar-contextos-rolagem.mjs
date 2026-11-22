import {navigate} from './test-navigation.mjs';
import {createRequire} from 'node:module';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {randomUUID,randomBytes} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const require=createRequire(import.meta.url),{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const meta=JSON.parse(readFileSync('test-results/audio-qa.json','utf8')),root=meta.url;
if(!/^ritmo-audio-qa-[a-f0-9]{8}$/.test(meta.project)||!root.startsWith('http://127.0.0.1:'))throw new Error('QA only');
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'}),ctx=await browser.newContext({viewport:{width:1440,height:950}});
const headers={Origin:root,'X-Ritmo-Client':'web'},email=`qa-context-${randomUUID()}@example.invalid`;let page;const errors=[],bodies=[];let release,networkReply;
async function json(r){if(r.status()!==200)throw new Error('HTTP '+r.status()+': '+(await r.text()).slice(0,250));return r.json();}
const state=()=>ctx.request.get(root+'/api/state').then(json);
async function view(name){await navigate(page,name);}
try{
 await ctx.addInitScript(()=>{window.__mic=0;window.__automaticScrolls=0;const original=Element.prototype.scrollIntoView;Element.prototype.scrollIntoView=function(...args){window.__automaticScrolls++;return original.apply(this,args);};if(navigator.mediaDevices)navigator.mediaDevices.getUserMedia=async()=>{window.__mic++;throw new Error('No microphone in menu test');};});
 await json(await ctx.request.post(root+'/api/auth/register',{headers,data:{email,password:randomBytes(24).toString('hex'),name:'Demonstração',accept_terms_version:1}}));
 const seed=`from sqlmodel import Session,select\nfrom app.main import engine\nfrom app.models import User,AssistantMessage\nwith Session(engine) as db:\n u=db.exec(select(User).where(User.email=='${email}')).one(); assert u.email.endswith('@example.invalid')\n for i in range(24):db.add(AssistantMessage(user_id=u.id,role='assistant',content='Mensagem de demonstração para verificar a leitura sem movimento automático. '+str(i),surface='overview'))\n db.commit()`;
 execFileSync('docker',['compose','--env-file','test-results/audio-qa.env','-f','compose.audio-qa.yaml','-f','compose.registration-qa.yaml','-p',meta.project,'exec','-T','api','python','-c',seed]);
 await json(await ctx.request.post(root+'/api/ideas',{headers,data:{title:'Escrever um livro',description:'Uma possibilidade para explorar com calma.',request_id:randomUUID()}}));
 const project=await json(await ctx.request.post(root+'/api/projects',{headers,data:{name:'Meu livro',outcome:'Primeiro capítulo revisado',starts_on:'2026-11-22',due_on:'2027-02-20',timezone:'America/Sao_Paulo'}}));
 const conversation=await json(await ctx.request.post(root+'/api/conversations',{headers,data:{request_id:randomUUID(),participant_a:'Pessoa A',participant_b:'Pessoa B',topic:'Um assunto de cada vez',minutes_a:15,minutes_b:15}}));
 page=await ctx.newPage();page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(new URL(r.url()).pathname==='/api/assistant'&&r.method()==='POST')bodies.push(r.postDataJSON());});
 await page.goto(root);await page.getByRole('heading',{name:'Seu dia, com intenção.',exact:true}).waitFor();await page.waitForTimeout(600);
 if(await page.evaluate(()=>window.scrollY)>4)throw new Error('Initial automatic page scroll');
 await page.evaluate(()=>window.scrollTo(0,120));const position=await page.evaluate(()=>window.scrollY);await page.waitForTimeout(9500);if(Math.abs(await page.evaluate(()=>window.scrollY)-position)>4)throw new Error('Synchronization moved page');
 const last=page.getByRole('button',{name:'Ver últimas mensagens',exact:true});await last.click();const y=await page.evaluate(()=>window.scrollY);await page.waitForTimeout(150);if(Math.abs(await page.evaluate(()=>window.scrollY)-y)>3)throw new Error('Manual chat scroll moved outer page');
 mkdirSync('docs/divulgacao/assets',{recursive:true});await page.locator('.next-step,.focus-card').first().screenshot({path:'docs/divulgacao/assets/meu-dia.png'});
 await view('Minhas ideias');await page.getByRole('heading',{name:'IA para explorar ideias',exact:true}).waitFor();await page.locator('.ideas-workspace').screenshot({path:'docs/divulgacao/assets/ideias.png'});
 await page.getByRole('checkbox',{name:/Autorizo enviar meu objetivo/}).check();
 const gate=new Promise(resolve=>{release=resolve;});let sawReplyResolve;const sawReply=new Promise(resolve=>{sawReplyResolve=resolve;});
 await page.route('**/api/assistant',async route=>{const response=await route.fetch();networkReply=await response.json();sawReplyResolve();await gate;await route.fulfill({response,json:{...networkReply,reply:'RESPOSTA-SOMENTE-IDEIAS'}});},{times:1});
 await page.getByRole('textbox',{name:'Mensagem ao assistente',exact:true}).fill('Quero explorar a possibilidade de escrever um livro um dia, sem criar tarefa ou prazo. Faça uma pergunta curta para eu refletir.');await page.getByRole('button',{name:'Enviar mensagem',exact:true}).click();await sawReply;
 if(networkReply.registration)throw new Error('Ideas created registration');
 await view('Meus projetos');release();await page.getByRole('button',{name:'Retomar projeto',exact:true}).click();await page.getByRole('heading',{name:'IA para avançar no projeto',exact:true}).waitFor();await page.waitForTimeout(600);
 if(await page.getByText('RESPOSTA-SOMENTE-IDEIAS',{exact:true}).count())throw new Error('Late response leaked to another menu');
 await page.locator('.projects-workspace').screenshot({path:'docs/divulgacao/assets/projetos.png'});
 await page.getByRole('textbox',{name:'Mensagem ao assistente',exact:true}).fill('Prepare o registro de uma única atividade de 30 minutos para revisar o primeiro capítulo deste projeto, sem rotina e sem horário. Vou revisar e confirmar no cartão.');await page.getByRole('button',{name:'Enviar mensagem',exact:true}).click();
 const card=page.getByRole('region',{name:'Revisar registro da IA',exact:true});await card.waitFor({timeout:65000});await card.getByText('Meu livro',{exact:true}).waitFor();await card.getByRole('button',{name:'Confirmar registro',exact:true}).click();await card.waitFor({state:'detached'});
 const after=await state();if(after.task_projects[0]?.project_id!==project.id)throw new Error('Confirmed activity not linked to current project');
 for(const [menu,title,primary] of [['Minhas rotinas','IA para organizar rotinas','Simplificar uma rotina'],['Categorias','IA para organizar categorias','Rever meus agrupamentos'],['Meu progresso','IA para entender o progresso','Entender meu progresso']]){await view(menu);await page.getByRole('heading',{name:title,exact:true}).waitFor();await page.getByRole('button',{name:primary,exact:true}).waitFor();if(await card.count())throw new Error('Unrelated registration card visible');}
 await view('Conversa a dois');await page.getByRole('button',{name:'Abrir conversa',exact:true}).click();await page.locator('.conversation-start').screenshot({path:'docs/divulgacao/assets/conversa.png'});if(await page.getByRole('textbox',{name:'Mensagem ao assistente',exact:true}).count())throw new Error('Organization AI in private conversation');
 if(bodies.length!==2||bodies[0].surface!=='ideas'||bodies[1].surface!=='projects'||bodies[1].project_id!==project.id)throw new Error('Incorrect UI context sent');
 if(await page.evaluate(()=>window.__automaticScrolls)||await page.evaluate(()=>window.__mic)||errors.length)throw new Error('Automatic scrolling, microphone or JS errors');
 writeFileSync('test-results/contextos-rolagem.json',JSON.stringify({initialPositionPreserved:true,syncPositionPreserved:true,manualChatScrollIsContained:true,lateResponseDoesNotCrossAreas:true,menuLabelsAndCommands:true,realGroqRequests:2,syntheticDataOnly:true,ideasDoNotRegister:true,selectedProjectConfirmedLink:true,coupleModuleIsolated:true,noMicrophone:true,errors},null,2));console.log('Contextual menu flows, scoped real Groq replies, confirmed project link and no automatic scrolling passed.');
}catch(error){if(page)await page.screenshot({path:'test-results/contextos-falha.png',fullPage:true});throw error;}finally{release?.();await browser.close();}
