import {rankLite} from '../frontend/app/lite-engine.ts';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const t=(id,options={})=>({id,title:id,minutes:25,break_minutes:5,priority:2,scheduled_at:null,...options});
const rank=(tasks,options={},energy=2,time=45,window=null)=>rankLite(tasks,options,energy,time,100000,window).rows;
const a=t('a'),b=t('b'),c=t('c');
assert.equal(rank([a,b],{b:{due:101800}})[0].task.id,'b');
assert.equal(rank([a,b],{b:{effort:1}},1)[0].task.id,'b');
assert.equal(rank([a,b],{a:{after:'b'}})[0].task.id,'b');
assert.ok(rank([a,b],{a:{after:'b'},b:{after:'a'}}).every(r=>r.blocked.length));
assert.equal(rank([a,b,c],{a:{after:'c',due:102000}})[0].task.id,'c');
assert.ok(rank([a],{},2,29)[0].blocked.length);
assert.equal(rank([a],{},2,30)[0].blocked.length,0);
assert.ok(rank([t('a',{scheduled_at:103600})])[0].blocked.length);
assert.ok(rank([a,t('b',{scheduled_at:100900})]).every(r=>r.blocked.length));
assert.ok(rank([a],{},2,45,{task_id:'b',preparing:true,window_until:101900})[0].blocked.length);
assert.ok(rank([t('a',{focus_plan:{extra_block:true,remaining_seconds:0,next_block_seconds:1800}})])[0].blocked.length);
assert.equal(rank([a,t('b',{scheduled_at:1})])[0].task.id,'a');
assert.equal(rank([t('x',{minutes:120})])[0].block,30);
assert.equal(rank([t('x',{minutes:120,focus_plan:{remaining_seconds:2700,extra_block:false,next_block_seconds:900}})])[0].total,55);
assert.equal(rank([]).length,0);
const ui=readFileSync('frontend/app/lite.tsx','utf8');
assert.doesNotMatch(ui,/fetch\(|localStorage|sessionStorage|\/confirm|\/timer|\.innerHTML/);
assert.match(ui,/onClick=\{\(\)=>review\(first.task.id\)\}/);
assert.match(readFileSync('frontend/app/page.tsx','utf8'),/review=\{id=>\{const task=pending.find\(t=>t.id===id\);if\(task\)void action\(task,'start'\);/);
assert.ok(rank([t('a',{fixed_time:true})])[0].blocked.length);
assert.ok(rank([t('a',{duration_unknown:true})])[0].blocked.length);
assert.ok(rank([a,t('b',{scheduled_at:102100,prep_minutes:10})]).every(r=>r.blocked.length));
console.log('21 checks passed');
if(process.argv[2]){
  const source=JSON.parse(process.argv[2]).map(([minutes,break_minutes,priority,scheduled_at],i)=>t(String(i),{minutes,break_minutes,priority,scheduled_at}));
  const before=JSON.stringify(source);
  for(const duration of [10,20,30,35,45]){
    const result=rankLite(source,{},2,duration,Date.now()/1000);
    const eligible=result.rows.filter(x=>!x.blocked.length);
    assert.ok(eligible.every(r=>r.block+r.rest<=duration));
    console.log(JSON.stringify({duration,eligible:eligible.length,chosen:eligible[0]?.task.id,focus:eligible[0]?.block,rest:eligible[0]?.rest}));
  }
  assert.equal(JSON.stringify(source),before);
}
