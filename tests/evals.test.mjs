// Checks the eval tasks themselves, without models.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync,spawnSync} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {agentOf,grade,loadTask,prepare,promptOf,summarize,taskNames} from '../evals/run.mjs';

const stages=path.join(path.dirname(path.dirname(fileURLToPath(import.meta.url))),'stages');
function temporary(t) {const dir=fs.mkdtempSync(path.join(os.tmpdir(),'work-test-'));t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));return dir;}

for(const name of taskNames()) {
  test(`eval task ${name} is sound`,t=>{
    const task=loadTask(name),trial=temporary(t),repo=prepare(task,trial);
    assert(task.why&&task.role&&task.ask);
    assert(task.checks.length||task.hidden_test,'a task needs at least one check');
    for(const check of task.checks)assert(('has' in check)!==('lacks' in check),`${check.name}: has or lacks`);

    const prompt=promptOf(task,trial,stages);
    assert.doesNotMatch(prompt,/\{(stages|run|merge_prompt)\}|\$\{/);
    for(const [file] of prompt.matchAll(/\/\S+\/stages\/[\w/.-]+\.(md|py)/g))assert(fs.existsSync(file),file);

    if(fs.existsSync(path.join(repo,'go.mod'))) {
      execFileSync('go',['vet','./...'],{cwd:repo,stdio:'pipe'});
      execFileSync('go',['test','./...'],{cwd:repo,stdio:'pipe'});
    }
    // An agent that did nothing must not pass the whole task.
    assert(Object.values(grade(task,trial,'')).includes(false));
  });
}

test('a verdict is read from the end of the reply',t=>{
  const task={checks:[{name:'pass',in:'verdict',has:'^pass$'},{name:'finding',in:'findings',has:'limit'},{name:'quiet',in:'findings',lacks:'limit'}]};
  const reply='Example: {"verdict":"needs_changes"} and now\n```json\n{"verdict":"pass","findings":[{"detail":"a } limit"}]}\n```\n';
  assert.deepEqual(grade(task,temporary(t),reply),{pass:true,finding:true,quiet:false});
  assert.deepEqual(grade(task,temporary(t),'no answer'),{pass:false,finding:false,quiet:false});
});

test('the model and the login come from agents.yaml',()=>{
  const recipe={type:'claude',model:'m',reasoning:'medium',url:'https://gateway.invalid',auth:{from:'env:MY_KEY',to:'env:ANTHROPIC_AUTH_TOKEN'}};
  const agent=agentOf({'my-writer':recipe,'my-writer-senior':{}},'writer',{MY_KEY:'k'});
  assert.deepEqual(agent.args,['--model','m','--effort','medium']);
  assert.equal(agent.env.ANTHROPIC_AUTH_TOKEN,'k');
  assert.equal(agent.env.ANTHROPIC_BASE_URL,'https://gateway.invalid');
  assert.throws(()=>agentOf({'my-writer':recipe},'writer',{}),/set MY_KEY/);
  assert.throws(()=>agentOf({'my-writer':{...recipe,type:'codex'}},'writer',{MY_KEY:'k'}),/type claude/);
});

test('trials that broke are not counted as failed checks',()=>{
  const {table,bad}=summarize([{task:'a',checks:{x:true}},{task:'a',checks:{x:true}},{task:'a',checks:{x:false}}]);
  assert.match(table,/\| a \| x \| 2 of 3 \|/);assert.equal(bad,false);
  const broken=summarize([{task:'a',checks:{x:true}},{task:'a',error:'timeout'}]);
  assert.match(broken.table,/\| a \| x \| 1 of 1 \|/);assert.match(broken.table,/did not finish \| 1 of 2/);assert.equal(broken.bad,true);
});

test('a missing key is reported before any trial starts',()=>{
  const run=spawnSync(process.execPath,[path.join(path.dirname(stages),'evals/run.mjs')],{encoding:'utf8',env:{PATH:process.env.PATH}});
  assert.equal(run.status,1);assert.match(run.stderr,/set CLAUDE_CODE_OAUTH_TOKEN/);assert.equal(run.stdout,'');
});

test('the agent gets the stage directory and does not see the name of the task',t=>{
  const dir=temporary(t),seen=path.join(dir,'seen');
  // A fake claude that writes down everything it was given.
  fs.writeFileSync(path.join(dir,'claude'),`#!/bin/sh
{ pwd; env; echo "$@"; cat; git log; } > ${seen}
echo '{"result":"{\\"verdict\\":\\"pass\\"}"}'
`,{mode:0o755});
  const env={PATH:dir+path.delimiter+process.env.PATH,TMPDIR:dir,CLAUDE_CODE_OAUTH_TOKEN:'k'};
  const script=path.join(path.dirname(stages),'evals/run.mjs');
  const run=spawnSync(process.execPath,[script,'--tasks','reviewer-passes-clean-code-correctness','--runs','1'],{encoding:'utf8',env});
  assert.equal(run.status,0,run.stderr+run.stdout);assert.match(run.stdout,/does not block \| 1 of 1/);
  const text=fs.readFileSync(seen,'utf8');
  assert.doesNotMatch(text,/AFM_STAGE_DIR/);
  assert.match(text,/review\.md/);assert.doesNotMatch(text,/passes-clean|evals|afm-pipelines/i);

  const last=spawnSync(process.execPath,[script,'--tasks','merge-shows','--runs','1'],{encoding:'utf8',env});
  assert.match(last.stdout,/names the problem \| 0 of 1/);
  const stageDir=fs.readFileSync(seen,'utf8').match(/^AFM_STAGE_DIR=(.+)$/m)?.[1];
  assert(stageDir&&fs.existsSync(path.join(stageDir,'../notices.jsonl')));
});
