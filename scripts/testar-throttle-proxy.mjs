// Synthetic requests through the real Next.js proxy, restricted to isolated QA.
import {createRequire} from 'node:module';
import {readFileSync, writeFileSync} from 'node:fs';
import {randomUUID, randomBytes} from 'node:crypto';
const require=createRequire(import.meta.url),{request}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const meta=JSON.parse(readFileSync('test-results/audio-qa.json','utf8')),root=meta.url;
if(!/^ritmo-audio-qa-[a-f0-9]{8}$/.test(meta.project)||!/^http:\/\/127\.0\.0\.1:321[123]$/.test(root))throw new Error('Isolated QA required');
const client=await request.newContext({baseURL:root,extraHTTPHeaders:{Origin:root,'X-Ritmo-Client':'web'}});
const id=randomUUID(),first=`qa-throttle-a-${id}@example.invalid`,second=`qa-throttle-b-${id}@example.invalid`,password=randomBytes(24).toString('hex');
const register=email=>client.post('/api/auth/register',{data:{email,password,accept_terms_version:1}});
const login=(email,value=password,headers={})=>client.post('/api/auth/login',{data:{email,password:value},headers});
function expect(response,status){if(response.status()!==status)throw new Error(`Expected ${status}; received ${response.status()}`);}
try{
 expect(await register(first),200);expect(await register(second),200);
 expect(await client.post('/api/auth/logout',{data:{}}),200);
 for(let index=0;index<10;index++)expect(await login(first.toUpperCase(),'wrong-password-123',{'X-Forwarded-For':`192.0.2.${index}`}),401);
 expect(await login(first,'wrong-password-123',{'X-Forwarded-For':'198.51.100.10'}),429);
 expect(await login(second),200);
 const state=await client.get('/api/state');expect(state,200);if((await state.json()).user.email!==second)throw new Error('Wrong account');
 expect(await register(`qa-throttle-c-${id}@example.invalid`),200);
 writeFileSync('test-results/throttle-proxy.json',JSON.stringify({realNextProxy:true,syntheticOnly:true,normalizedEmailLimit:true,forwardedHeaderCannotBypass:true,otherAccountCanLogIn:true,registrationBucketSeparate:true,providerCalls:0,microphoneCalls:0},null,2));
 console.log('Real Next proxy: target blocked, other account logged in, registration available, no forwarded-IP bypass.');
}finally{await client.dispose();}
