// Runs the refine pack in AFM with a fake agent: a plan that loses a requirement must go back to the author.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync,execFileSync} from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const refine=path.join(path.dirname(path.dirname(fileURLToPath(import.meta.url))),'stages/refine');
const fakeAgent=`#!/usr/bin/env python3
import json, os, sys
from pathlib import Path

stage, attempts = Path(os.environ["AFM_STAGE_DIR"]), Path("attempts")
attempts.mkdir(exist_ok=True)
number = len(list(attempts.iterdir())) + 1
(attempts / str(number)).write_text(" ".join(sys.argv) + ("" if sys.stdin.isatty() else sys.stdin.read()))
(stage / "brief.md").write_text("# Brief")
(stage / "delta.md").write_text("# Delta\\n## ADDED\\n### n/NOTE-R04 Tags\\n### n/NOTE-R05 Search\\n")
task = "NOTE-R04" if number == 1 else "NOTE-R04, NOTE-R05"
(stage / "stages.json").write_text(json.dumps({"version": 1, "stages": [{"id": "part", "template": "implement", "task": task}]}))
(stage / ".done").write_text("ok")
print(json.dumps({"type": "assistant", "message": {"model": "fake", "content": [{"type": "text", "text": "done"}]}}))
print(json.dumps({"type": "result", "subtype": "success", "result": "done", "session_id": "s", "model": "fake"}))
`;
const freePort=()=>new Promise(resolve=>{const server=net.createServer().listen(0,'127.0.0.1',()=>{const {port}=server.address();server.close(()=>resolve(port));});});

test('a plan that loses a requirement goes back to the author',async t=>{
  const project=fs.mkdtempSync(path.join(os.tmpdir(),'refine-plan-')),home=path.join(project,'home');
  t.after(()=>{execFileSync('chmod',['-R','u+w',project]);fs.rmSync(project,{recursive:true,force:true});});
  fs.mkdirSync(home);fs.mkdirSync(path.join(project,'.afm'));
  fs.writeFileSync(path.join(project,'agent'),fakeAgent,{mode:0o755});
  fs.writeFileSync(path.join(project,'.afm/config.yaml'),`server: {port: ${await freePort()}, open_browser: false}
docker: {enabled: false}
collaboration: {enabled: false}
client: {command: ./agent}
`);
  fs.writeFileSync(path.join(project,'flow.yaml'),`name: refine-plan
templates:
  implement: {description: Part, script: "echo built > built"}
stages:
  - {use: ${refine}, id: refine}
  - {id: build, depends_on: [refine], stages_from: refine/stages.json}
`);
  execFileSync('git',['init','-q',project]);

  const run=spawnSync(process.env.AFM_BIN||'afm',['run','flow.yaml'],{cwd:project,encoding:'utf8',timeout:90000,env:{PATH:process.env.PATH,HOME:home}});
  assert.equal(run.status,0,run.error?.message||run.stderr+run.stdout);
  assert.deepEqual(fs.readdirSync(path.join(project,'attempts')).sort(),['1','2']);
  assert.match(fs.readFileSync(path.join(project,'attempts/2'),'utf8'),/NOTE-R05/);
  assert(fs.existsSync(path.join(project,'built')));
});
