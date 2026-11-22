import {cpSync} from 'node:fs';
import {spawn} from 'node:child_process';
import path from 'node:path';
const frontend=path.resolve('../frontend'),standalone=path.join(frontend,'.next/standalone');
cpSync(path.join(frontend,'.next/static'),path.join(standalone,'.next/static'),{recursive:true});
cpSync(path.join(frontend,'public'),path.join(standalone,'public'),{recursive:true});
const server=spawn(process.execPath,[path.join(standalone,'server.js')],{
  stdio:'inherit',env:{...process.env,HOSTNAME:'127.0.0.1',PORT:'4173'},
});
for(const signal of ['SIGTERM','SIGINT'])process.on(signal,()=>server.kill(signal));
server.on('exit',code=>process.exit(code??1));
