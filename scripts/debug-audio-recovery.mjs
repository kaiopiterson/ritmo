import {navigate} from './test-navigation.mjs';
import {createRequire} from 'node:module';import {readFileSync} from 'node:fs';import {execFileSync} from 'node:child_process';import {randomUUID,randomBytes} from 'node:crypto';
const require=createRequire(import.meta.url);const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const meta=JSON.parse(readFileSync('test-results/audio-qa.json','utf8'));if(!meta.project.startsWith('ritmo-audio-qa-'))throw new Error('QA only');const root=meta.url,headers={Origin:root,'X-Ritmo-Client':'web'};
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});const a=await browser.newContext(),b=await browser.newContext();await a.addInitScript(()=>{window.__micCalls=0;navigator.mediaDevices.getUserMedia=async()=>{window.__micCalls++;throw new Error('No microphone in metadata recovery test');};});
async function json(response){if(response.status()!==200)throw new Error(`HTTP ${response.status()}`);return response.json();}
try{
for(const ctx of [a,b])await json(await ctx.request.post(root+'/api/auth/register',{headers,data:{accept_terms_version:1,email:randomUUID()+'@example.invalid',password:randomBytes(24).toString('hex'),name:'QA recovery'}}));
const id=(await json(await a.request.post(root+'/api/conversations',{headers,data:{request_id:randomUUID(),participant_a:'A',participant_b:'B',topic:'QA lease diagnostic'}}))).id;
const token=(await json(await a.request.post(root+`/api/conversations/${id}/invitation`,{headers,data:{owner_slot:0,expected_version:0,confirm_shared_access:true}}))).token;await json(await b.request.post(root+'/api/conversations/invitations/accept',{headers,data:{token,confirm_shared_access:true}}));
for(const ctx of [a,b])await json(await ctx.request.post(root+`/api/conversations/${id}/audio-consent`,{headers,data:{expected_access_version:2,expected_consent_version:0,policy_version:2,allow_recording:true,allow_transcription:true,confirm_policy:true}}));
await json(await a.request.post(root+`/api/conversations/${id}/control`,{headers,data:{action:'start',expected_version:2}}));
const rid=randomUUID();await json(await a.request.post(root+`/api/conversations/${id}/recordings`,{headers,data:{recording_id:rid,writer_token:randomBytes(32).toString('base64url'),mime_type:'audio/webm;codecs=opus'}}));
const page=await a.newPage();await page.goto(root);await navigate(page, 'Conversa a dois');
const before=await json(await a.request.get(root+'/api/state'));
execFileSync('docker',['compose','--env-file','test-results/audio-qa.env','-f','compose.audio-qa.yaml','exec','-T','db','psql','-U','rotinas','-d','ritmo_audio_qa','-c',`UPDATE conversationrecording SET last_seen_at=last_seen_at-90 WHERE id='${rid}'`],{stdio:'ignore',windowsHide:true});
const snapshot=await json(await a.request.get(root+'/api/state'));const item=snapshot.conversations.find(row=>row.id===id);
let calls=0;await page.route(root+'/api/state',async route=>{const index=++calls;await new Promise(resolve=>setTimeout(resolve,index===1?800:20));await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(index===1?before:snapshot)});});
await page.getByRole('button',{name:'Atualizar dados',exact:true}).click();await page.getByRole('button',{name:'Atualizar dados',exact:true}).click();await page.waitForTimeout(1200);
if(await page.getByRole('button',{name:'Continuar conversa com áudio e transcrição',exact:true}).isDisabled())throw new Error('Older state response restored an expired recording');
await page.unroute(root+'/api/state');
let release,observed;const gate=new Promise(resolve=>{release=resolve;});const received=new Promise(resolve=>{observed=resolve;});
await page.route(root+'/api/state',async route=>{observed();await gate;await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(snapshot)});});
await page.getByRole('button',{name:'Atualizar dados',exact:true}).click();await received;await page.getByRole('button',{name:'Sair',exact:true}).click();await page.getByLabel('E-mail',{exact:true}).waitFor();release();await page.waitForTimeout(500);
if(!(await page.getByLabel('E-mail',{exact:true}).isVisible()))throw new Error('Pending response restored authenticated view after logout');
if(await page.evaluate(()=>window.__micCalls)!==0)throw new Error('Metadata recovery activated microphone');
console.log('Metadata recovery passed: stale responses ignored, expired capture can be restarted explicitly, logout stays logged out. No microphone.');
}finally{await browser.close();}
