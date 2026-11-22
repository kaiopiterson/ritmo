import {createRequire} from 'node:module';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {randomUUID,randomBytes} from 'node:crypto';
const require=createRequire(import.meta.url),{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const meta=JSON.parse(readFileSync('test-results/audio-qa.json','utf8')),root=meta.url;
if(!root.startsWith('http://127.0.0.1:')||!meta.project.startsWith('ritmo-audio-qa-'))throw new Error('QA only');
const wav=resolve('test-results/transcricao-local/amostra-sintetica.wav').replaceAll('\\','/');
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',`--use-file-for-fake-audio-capture=${wav}`]});
const owner=await browser.newContext({viewport:{width:390,height:844}}),peer=await browser.newContext({viewport:{width:390,height:844}});
const headers={Origin:root,'X-Ritmo-Client':'web'};const errors=[];let ai=0,a,b;
async function json(response){if(response.status()!==200)throw new Error(`HTTP ${response.status()}: ${(await response.text()).slice(0,250)}`);return response.json();}
async function state(ctx){return json(await ctx.request.get(root+'/api/state'));}
async function init(ctx){await ctx.addInitScript(()=>{window.__mic=0;window.__streams=[];const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=async options=>{window.__mic++;const stream=await original(options);if(stream.getAudioTracks().some(track=>!track.label.toLowerCase().includes('fake'))){stream.getTracks().forEach(track=>track.stop());throw new Error('Synthetic device only');}window.__streams.push(stream);return stream;};});}
async function poll(fn,timeout=90000){const end=Date.now()+timeout;while(Date.now()<end){const value=await fn();if(value)return value;await new Promise(resolve=>setTimeout(resolve,700));}throw new Error('QA condition timeout');}
try{
  await init(owner);await init(peer);a=await owner.newPage();b=await peer.newPage();
  for(const page of [a,b]){page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());page.on('request',r=>{if(new URL(r.url()).pathname==='/api/assistant')ai++;});}
  // Actual signup UI must require terms; no audio permission is requested here.
  await a.goto(root);await a.getByRole('button',{name:'Criar conta',exact:true}).click();
  await a.getByLabel('Como podemos chamar você?',{exact:true}).fill('QA início conjunto');
  await a.getByLabel('E-mail',{exact:true}).fill(`qa-live-${randomUUID()}@example.invalid`);
  await a.getByLabel('Senha',{exact:true}).fill(randomBytes(24).toString('hex'));
  const terms=a.getByRole('checkbox',{name:'Li e aceito os termos de uso e privacidade do Ritmo.',exact:true});await terms.waitFor();
  if(await terms.isChecked())throw new Error('Account terms prechecked');await terms.check();
  await a.getByRole('button',{name:'Criar meu espaço',exact:true}).click();await a.getByRole('button',{name:'Conversa a dois',exact:true}).waitFor();
  if(!(await state(owner)).account_terms.accepted)throw new Error('Terms not recorded');
  // Legacy-account presentation: backend preservation is tested independently.
  await a.route('**/api/state',async route=>{const response=await route.fetch();const value=await response.json();value.account_terms.accepted=false;await route.fulfill({response,json:value});},{times:1});
  await a.reload();await a.getByRole('heading',{name:'Termos da sua conta',exact:true}).waitFor();
  const legacyTerms=a.getByRole('checkbox',{name:'Li e aceito os termos de uso e privacidade do Ritmo.',exact:true});
  if(await legacyTerms.isChecked()||!(await a.getByRole('button',{name:'Aceitar e continuar',exact:true}).isDisabled()))throw new Error('Legacy terms inferred');
  await a.screenshot({path:'test-results/termos-conta-mobile.png',fullPage:true});await legacyTerms.check();await a.getByRole('button',{name:'Aceitar e continuar',exact:true}).click();await a.getByRole('button',{name:'Conversa a dois',exact:true}).waitFor();
  await json(await peer.request.post(root+'/api/auth/register',{headers,data:{name:'QA outra pessoa',email:`qa-peer-${randomUUID()}@example.invalid`,password:randomBytes(24).toString('hex'),accept_terms_version:1}}));
  await json(await owner.request.post(root+'/api/tasks',{headers,data:{title:'QA tarefa preservada no backup'}}));
  const conv=await json(await owner.request.post(root+'/api/conversations',{headers,data:{request_id:randomUUID(),participant_a:'Pessoa A sintética',participant_b:'Pessoa B sintética',topic:'QA simultâneo',minutes_a:15,minutes_b:15}}));
  await a.getByRole('button',{name:'Conversa a dois',exact:true}).click();await a.getByRole('button',{name:'Abrir conversa',exact:true}).click();
  const sharing=a.locator('.conversation-sharing');await sharing.locator(':scope > summary').click();await sharing.getByRole('button',{name:'Convidar outra conta',exact:true}).click();
  const dialog=a.getByRole('dialog');await dialog.getByRole('checkbox').nth(0).check();
  if(await dialog.getByRole('checkbox').nth(1).isChecked())throw new Error('Session permission prechecked');await dialog.getByRole('checkbox').nth(1).check();
  await dialog.getByRole('button',{name:'Gerar convite',exact:true}).click();const link=await a.getByLabel('Link de convite',{exact:true}).inputValue();await a.getByRole('button',{name:'Fechar convite',exact:true}).click();
  await b.goto(link);await b.getByRole('heading',{name:'Convite para conversa a dois',exact:true}).waitFor();
  const invite=b.getByRole('dialog');await invite.getByRole('checkbox').nth(0).check();if(await invite.getByRole('checkbox').nth(1).isChecked())throw new Error('Peer audio prechecked');await invite.getByRole('checkbox').nth(1).check();await invite.getByRole('button',{name:'Aceitar e abrir conversa',exact:true}).click();await invite.waitFor({state:'detached'});
  await a.getByRole('button',{name:'Atualizar dados',exact:true}).click();await a.getByRole('button',{name:'Iniciar com áudio e transcrição',exact:true}).waitFor();
  if(await a.evaluate(()=>window.__mic)||await b.evaluate(()=>window.__mic))throw new Error('Link or terms started microphone');
  await a.getByRole('button',{name:'Iniciar com áudio e transcrição',exact:true}).click();await a.getByText('● Microfone ativo',{exact:true}).waitFor();
  const partial=await poll(async()=>{const item=(await state(owner)).conversations.find(row=>row.id===conv.id);const recording=item.access.audio.recordings[0];if(!recording)return;const value=await json(await owner.request.get(root+`/api/conversations/${conv.id}/recordings/${recording.id}/transcript`));return value.content?.partial&&value.content.segments.length?{recording,value}:null;});
  await a.getByText('Transcrição durante a conversa · texto provisório',{exact:true}).waitFor();
  if(!(await a.getByText('● Microfone ativo',{exact:true}).isVisible()))throw new Error('Microphone stopped before live text');
  if(!(await a.getByRole('button',{name:'Corrigir este trecho',exact:true}).first().isDisabled()))throw new Error('Provisional text can be edited');
  await b.getByRole('button',{name:'Atualizar dados',exact:true}).click();await b.getByText('Transcrição durante a conversa · texto provisório',{exact:true}).waitFor();
  await a.screenshot({path:'test-results/conversa-simultanea-mobile.png',fullPage:true});
  const base=`/api/conversations/${conv.id}/recordings/${partial.recording.id}`;
  await a.getByRole('button',{name:'Pausar turno',exact:true}).click();await a.getByLabel('Gravação em andamento',{exact:true}).waitFor({state:'detached',timeout:30000});
  const final=await poll(async()=>{const value=await json(await owner.request.get(root+base+'/transcript'));return value.status==='ready'&&value.content&&!value.content.partial?value:null;});
  await a.getByRole('button',{name:'Atualizar dados',exact:true}).click();await a.getByText('Transcrição final · pronta para revisão',{exact:true}).waitFor();
  if(final.content.segments.some(s=>s.speaker!==null))throw new Error('Speaker inferred');
  if(await a.evaluate(()=>window.__streams.some(s=>s.getAudioTracks().some(t=>t.readyState==='live'))))throw new Error('Stop left microphone live');
  if(await a.getByRole('button',{name:'Gravar esta conversa',exact:true}).count())throw new Error('Separate recording button remains');
  if((await state(owner)).conversations.find(row=>row.id===conv.id).status!=='paused')throw new Error('Pause stopped only microphone');
  await a.getByRole('button',{name:'Continuar turno',exact:true}).click();await a.getByText('● Microfone ativo',{exact:true}).waitFor();await a.waitForTimeout(4500);
  await a.getByRole('button',{name:'Meu dia',exact:true}).click();
  const bar=a.getByRole('region',{name:'Conversa em andamento',exact:true});await bar.getByRole('button',{name:'Pausar conversa',exact:true}).click();await a.getByLabel('Gravação em andamento',{exact:true}).waitFor({state:'detached',timeout:30000});
  await bar.getByRole('button',{name:'Continuar conversa',exact:true}).click();await a.getByText('● Microfone ativo',{exact:true}).waitFor();await a.waitForTimeout(4500);
  await a.getByRole('button',{name:'Pausar tudo',exact:true}).click();await a.getByLabel('Gravação em andamento',{exact:true}).waitFor({state:'detached',timeout:30000});await bar.getByRole('button',{name:'Continuar conversa',exact:true}).click();await a.getByText('● Microfone ativo',{exact:true}).waitFor();
  await a.getByRole('button',{name:'Conversa a dois',exact:true}).click();await a.getByRole('button',{name:'Encerrar este turno',exact:true}).click();await a.getByLabel('Gravação em andamento',{exact:true}).waitFor({state:'detached',timeout:30000});
  await b.bringToFront();await b.getByRole('button',{name:'Atualizar dados',exact:true}).click();await b.getByRole('button',{name:'Passar a vez para Pessoa B sintética',exact:true}).click();await b.getByText('● Microfone ativo',{exact:true}).waitFor();await b.waitForTimeout(4500);
  await a.bringToFront();await a.getByRole('button',{name:'Atualizar dados',exact:true}).click();await a.getByRole('button',{name:'Pausar turno',exact:true}).click();
  await b.getByLabel('Gravação em andamento',{exact:true}).waitFor({state:'detached',timeout:25000});if(await b.evaluate(()=>window.__streams.some(stream=>stream.getAudioTracks().some(track=>track.readyState==='live'))))throw new Error('Remote pause left microphone active');
  await a.getByRole('button',{name:'Continuar turno',exact:true}).click();await a.getByText('● Microfone ativo',{exact:true}).waitFor();
  const permission=a.locator('.conversation-audio');if(!(await permission.evaluate(el=>el.open)))await permission.locator(':scope > summary').click();await permission.getByRole('button',{name:'Retirar minha autorização de áudio',exact:true}).click();await a.getByLabel('Gravação em andamento',{exact:true}).waitFor({state:'detached',timeout:25000});
  await a.reload();if(await a.evaluate(()=>window.__mic))throw new Error('Reload started microphone');
  const previous=(await state(owner)).conversations.find(row=>row.id===conv.id);
  await json(await owner.request.post(root+`/api/conversations/${conv.id}/control`,{headers,data:{action:'end',expected_version:previous.version}}));
  const denied=await json(await owner.request.post(root+'/api/conversations',{headers,data:{request_id:randomUUID(),participant_a:'A',participant_b:'B',topic:'QA microfone negado'}}));
  const deniedInvite=await json(await owner.request.post(root+`/api/conversations/${denied.id}/invitation`,{headers,data:{expected_version:0,owner_slot:0,confirm_shared_access:true,authorize_audio:true}}));
  await json(await peer.request.post(root+'/api/conversations/invitations/accept',{headers,data:{token:deniedInvite.token,confirm_shared_access:true,authorize_audio:true}}));
  await a.reload();await a.getByRole('button',{name:'Conversa a dois',exact:true}).click();await a.locator('.conversation-card').filter({has:a.getByRole('heading',{name:'QA microfone negado',exact:true})}).getByRole('button',{name:'Abrir conversa',exact:true}).click();
  await a.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('QA denied','NotAllowedError');};});
  await a.getByRole('button',{name:'Iniciar com áudio e transcrição',exact:true}).click();await a.getByText('Microfone não autorizado. Nenhuma gravação foi iniciada.',{exact:true}).waitFor();
  const notStarted=(await state(owner)).conversations.find(row=>row.id===denied.id);if(notStarted.status!=='draft'||notStarted.access.audio.recordings.length)throw new Error('Permission denial started timer/capture');
  if(ai||errors.length)throw new Error('AI call or JS error');
  writeFileSync('test-results/conversa-simultanea.json',JSON.stringify({accountTermsAtSignup:true,uncheckedTerms:true,legacyAccountTermsPresentation:true,individualAudioApprovalAtLink:true,noCaptureAtAcceptance:true,explicitCombinedStart:true,unifiedPauseAndResume:true,continuityBarControlsAudio:true,globalPauseControlsTimerAndAudio:true,explicitTurnSwitchStartsAudio:true,remotePauseStopsMicrophone:true,noSeparateRecordingButton:true,syntheticDeviceOnly:true,realLocalTextWhileRecording:true,peerSeesLiveText:true,provisionalCannotBeEdited:true,automaticFinalization:true,speakersUnknown:true,withdrawalStopsCapture:true,reloadDoesNotRestart:true,deniedMicrophoneDoesNotStartTimer:true,noExternalAI:true,errors},null,2));
  console.log('Signup terms, bilateral link permission, explicit combined start, real live local text for both accounts, finalization and withdrawal passed. Synthetic audio only.');
}catch(error){if(a)await a.screenshot({path:'test-results/simultanea-falha.png',fullPage:true});throw error;}finally{await browser.close();}
