import {test,after} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync, execFileSync} from 'node:child_process';
import YAML from 'yaml';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const read=file=>YAML.parse(fs.readFileSync(file,'utf8'));
const afm=process.env.AFM_BIN||'afm';
// Pipelines take stage packs from GitHub by tag. Here that address leads to this checkout's stages/, so the
// tests need no network and check the packs together with the pipelines. AFM drops GIT_* variables: use HOME.
const home=fs.mkdtempSync(path.join(os.tmpdir(),'pipelines-home-'));
// dev-spec and dev-spec-split stay on the previous packs.
const stagesTag='stages-v1.2.0',previousTag='stages-v1.1.0',stagesURL='https://github.com/akopichin/afm-pipelines.git';
const commitAll=repo=>{for(const args of [['init','-q'],['add','.'],['-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-qm','Fixture']])execFileSync('git',['-C',repo,...args]);};
{
  const repo=path.join(home,'stages-repo');fs.cpSync(path.join(root,'stages'),path.join(repo,'stages'),{recursive:true});
  commitAll(repo);for(const tag of [stagesTag,previousTag])execFileSync('git',['-C',repo,'tag',tag]);
  fs.writeFileSync(path.join(home,'.gitconfig'),`[url "file://${repo}"]\n\tinsteadOf = ${stagesURL}\n`);
}
after(()=>{execFileSync('chmod',['-R','u+w',home]);fs.rmSync(home,{recursive:true,force:true});});
const env={...process.env,HOME:home};
function temporary(t) {const p=fs.mkdtempSync(path.join(os.tmpdir(),'pipeline v2 '));t.after(()=>fs.rmSync(p,{recursive:true,force:true}));return p;}
function inspect(project,source,options) {
  const args=['--dir',project,'pipelines','inspect',source,'--json'];
  if(options)args.push('--pipeline-options',options);
  const result=spawnSync(afm,args,{encoding:'utf8',timeout:60000,env});
  assert.equal(result.status,0,result.error?.message||result.stderr||result.stdout);
  return JSON.parse(result.stdout);
}
for(const name of ['dev-pipeline','dev-spec','dev-spec-split','dev-spec-lite','refactor','review']) {
  test(`${name} v2 resolves complete roles and options without installation`,t=>{
    const project=temporary(t),source=path.join(root,'pipelines',name),manifest=read(path.join(source,'pipeline.yaml'));
    const config=read(path.join(source,'agents.yaml')),flow=read(path.join(source,'flow.yaml'));
    assert.equal(manifest.schema_version,2);assert.equal(manifest.version,JSON.parse(fs.readFileSync(path.join(source,'package.json'),'utf8')).version);
    assert.deepEqual(Object.keys(config).sort(),['collaboration','docker']);
    for(const section of ['docker','collaboration']) assert.deepEqual(Object.keys(config[section]),[section==='docker'?'agents':'profiles']);
    const report=inspect(project,source);
    assert.equal(report.package.name,name);assert.equal(report.roles.length,Object.keys(manifest.roles).length);
    for(const [id,role] of Object.entries(manifest.roles)) {
      assert(role.command.startsWith(name+'-'));assert(role.profile.startsWith(name+'-'));
      assert.equal(config.collaboration.profiles[role.profile].command,role.command);
      assert.equal(report.roles.find(r=>r.id===id).model,config.docker.agents[role.command].model);
    }
    for(const member of flow.team || [])assert(config.collaboration.profiles[member.profile]);
    const chosen=Object.values(manifest.roles)[0].command,options=path.join(project,'options.yaml');
    fs.writeFileSync(options,YAML.stringify({docker:{agents:{[chosen]:{type:'codex',model:'test-override-model',reasoning:'high'}}}}));
    const customized=inspect(project,source,options);
    assert.equal(customized.roles.find(r=>r.command===chosen).model,'test-override-model');
    assert.equal(customized.snapshot.sha256,report.snapshot.sha256);
    assert(!fs.existsSync(path.join(project,'.afm/config.yaml')));assert(!fs.existsSync(path.join(project,'pipelines')));
    assert(!JSON.stringify(flow).match(/__[A-Z_]+__/));
  });
}
test('Git loading pins a revision and includes runtime resources without catalog dependencies',t=>{
  const repo=temporary(t),project=temporary(t),name='dev-pipeline';
  const source=path.join(root,'pipelines',name),manifest=read(path.join(source,'pipeline.yaml'));
  const pkg=path.join(repo,'pipelines',name);fs.mkdirSync(pkg,{recursive:true});
  for(const file of ['pipeline.yaml',manifest.entrypoint,manifest.agents,...manifest.resources])fs.cpSync(path.join(source,file),path.join(pkg,file),{recursive:true});
  const git=(...args)=>execFileSync('git',['-C',repo,...args],{encoding:'utf8'}).trim();
  git('init','-q');git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-qm','Fixture');
  const commit=git('rev-parse','HEAD'),report=inspect(project,`file://${repo}//pipelines/${name}@${commit}`);
  assert.equal(report.commit,commit);assert.equal(report.package.schema_version,2);
  assert(report.snapshot.dir);assert(!fs.existsSync(path.join(project,'pipelines')));
});
test('dev escalation binds Fabula separately and bounds its change from verifier to writer',t=>{
  const source=path.join(root,'pipelines/dev-pipeline');
  const config=read(path.join(source,'agents.yaml')),flow=read(path.join(source,'flow.yaml'));
  const report=inspect(temporary(t),source);
  const role=report.roles.find(r=>r.id==='escalation_verifier');
  assert(role,'inspect must expose the escalation verifier for pipeline options');
  assert.equal(role.model,'claude-fable-5-1');
  const recipe=config.docker.agents[role.command];
  assert.equal(recipe.type,'claude');assert.equal(recipe.reasoning,'medium');
  assert.deepEqual(recipe.auth,{from:'env:CLAUDE_CODE_OAUTH_TOKEN',to:'env:CLAUDE_CODE_OAUTH_TOKEN'});
  const member=flow.team.find(m=>m.id==='fabula');
  assert.equal(member.profile,'dev-pipeline-escalation-verifier');assert.equal(member.title,'Фабула');
  assert.notEqual(member.profile,flow.team.find(m=>m.id==='rescue-architect').profile);
  assert.notEqual(member.profile,flow.team.find(m=>m.id==='opus').profile);
  assert.match(member.instruction,/Do not edit product files during verification/);
  assert.match(member.instruction,/ONE\s+bounded repair/);
  assert.match(member.instruction,/post_escalation_rejected_rounds >= 2/);
  assert.match(member.instruction,/first escalation and the first rejected/);
  assert.match(member.instruction,/fresh independent reviewers who did not author/);
  const protocol=fs.readFileSync(path.join(source,'skills/afm-dev-coordinator/references/diagnosis.md'),'utf8');
  assert.match(protocol,/review\.escalation_profiles\.findings_verifier/);
  assert.match(protocol,/Set\s+`escalation\.fabula_repair_used` before dispatch/);
  assert.match(protocol,/once per logical task across stages/);
  assert.match(protocol,/Infrastructure failure alone does not activate the residual repair/);
  assert.match(protocol,/Activate `fabula` ONLY when `escalation\.post_escalation_rejected_rounds >= 2`/);
  assert.match(protocol,/On the FIRST rejected post-escalation candidate,[\s\S]*?Do not activate Fabula/);
  assert.match(protocol,/Multiple\s+reviewers, findings or gates rejecting the same candidate count once/);
  for(const id of ['plan','implement','live-run']) {
    const stage=flow.stages.find(s=>s.id===id);
    assert.match(stage.prompt,/fabula/);
  }
});
test('dev coordinator snapshots contain bounded health waits and safe early replacement rules',t=>{
  const source=path.join(root,'pipelines/dev-pipeline');
  const flow=read(path.join(source,'flow.yaml'));
  const report=inspect(temporary(t),source);
  const relative='skills/afm-dev-coordinator/references/health.md';
  const health=fs.readFileSync(path.join(report.snapshot.dir,relative),'utf8');
  const coordinator=fs.readFileSync(path.join(source,'skills/afm-dev-coordinator/SKILL.md'),'utf8');
  assert.match(coordinator,/references\/health\.md/);
  assert.match(coordinator,/--deadline-seconds <1-to-300>/);
  assert(!coordinator.includes('--deadline-seconds <finite-budget>'));
  assert.match(flow.prompt,/wait windows of at most 300 seconds/);
  assert.match(flow.prompt,/absolute task deadline separate/);
  for(const id of ['implement','live-run']) {
    assert.match(flow.stages.find(s=>s.id===id).prompt,/windows <= 300 seconds/);
  }
  assert.match(health,/min\(300, remaining task budget\)/);
  assert.match(health,/never register a zero-second wait/);
  assert.match(health,/After a window expires,[\s\S]*?one NEW window for still-unanswered requests/);
  assert.match(health,/do not resend or restart the healthy work/);
  assert.match(health,/Window expiry is a health checkpoint, not a task timeout/);
  assert.match(health,/five minutes of silence alone does not prove a hang/);
  assert.match(health,/Confirm the old writer AND its modifying\s+commands have stopped/);
  assert.match(health,/One automatic replacement per logical assignment/);
  assert.match(health,/Infrastructure failures are not product rejection rounds/);
});
for (const name of ['dev-pipeline', 'dev-spec', 'dev-spec-split']) {
  test(`${name} bootstrap runs in a linked worktree with only AFM_PIPELINE_DIR`,t=>{
    const project=temporary(t),run=path.join(project,'.afm/runs/test'),stage=path.join(run,'bootstrap');
    const git=(...args)=>execFileSync('git',['-C',project,...args],{encoding:'utf8'}).trim();
    git('init','-q');fs.writeFileSync(path.join(project,'README.md'),'Fixture');git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-qm','Fixture');
    const worktree=path.join(project,'linked worktree');git('worktree','add','-qb','fixture',worktree);fs.mkdirSync(stage,{recursive:true});
    const source=path.join(root,'pipelines',name),flow=read(path.join(source,'flow.yaml'));
    const result=spawnSync('sh',['-c',flow.stages[0].script],{cwd:worktree,env:{...process.env,AFM_PIPELINE_DIR:source,AFM_STAGE_DIR:stage},encoding:'utf8',timeout:30000});
    assert.equal(result.status,0,result.error?.message||result.stderr||result.stdout);
    for(const file of ['helper.py','flow.yaml','metadata.json','project-contract.md','planning/workbench.mjs'])assert(fs.existsSync(path.join(stage,file)),file);
    if (name !== 'dev-pipeline') assert(fs.existsSync(path.join(stage,'spec_contract.py')));
    assert(!fs.existsSync(path.join(project,'pipelines')));
  });
}
for (const [name, packs, templates] of [['dev-spec-lite', ['refine', 'docs', 'merge'], ['implement', 'integrate']], ['dev-spec', ['implement'], []], ['dev-spec-split', [], ['implement']]]) {
  test(`${name} runs on the shared stage packs`,t=>{
    const ref=name==='dev-spec-lite'?stagesTag:previousTag;
    const project=temporary(t),source=path.join(root,'pipelines',name);
    const flow=read(path.join(source,'flow.yaml')),used=flow.stages.filter(s=>s.use);
    assert.deepEqual(used.map(s=>s.id),packs);
    for(const stage of used)assert.deepEqual(stage.use,{git:stagesURL,ref,path:`stages/${stage.id}`});
    assert.deepEqual(Object.keys(flow.templates||{}).filter(id=>flow.templates[id].use),templates);
    for(const id of templates)assert.deepEqual(flow.templates[id].use,{git:stagesURL,ref,path:`stages/${id}`});
    // validate reads one flow file, not the package: hand it the package's recipes as the project's own.
    fs.mkdirSync(path.join(project,'.afm'));fs.copyFileSync(path.join(source,'agents.yaml'),path.join(project,'.afm/config.yaml'));
    const result=spawnSync(afm,['--dir',project,'validate','--show-resolved',path.join(source,'flow.yaml')],{encoding:'utf8',timeout:60000,env});
    assert.equal(result.status,0,result.error?.message||result.stderr||result.stdout);
    const resolved=YAML.parse(result.stdout),profiles=read(path.join(source,'agents.yaml')).collaboration.profiles;
    assert.equal(resolved.stages.length,flow.stages.length);
    // Every file a pack prompt names exists in its snapshot.
    const files=[...result.stdout.matchAll(/\/[^\s"`]*\/snapshots\/[0-9a-f]{64}\/contracts\/[\w-]+\.md/g)].map(m=>m[0]);
    assert(files.length>=packs.length+templates.length-1);for(const file of files)assert(fs.existsSync(file),file);
    if(name!=='dev-spec-lite')return;
    const rules=fs.readFileSync(path.join(root,'stages/implement/contracts/perspectives.md'),'utf8');
    const perspectives=[...rules.split('\nThe stage prompt')[0].matchAll(/`([a-z]+)`/g)].map(m=>m[1]);
    assert.deepEqual(perspectives,['correctness','tests','spec','reliability','simplicity','security']);
    for(const id of perspectives)assert(profiles[`dev-spec-lite-reviewer-${id}`],id);
  });
}
test('dev-spec-split adds the approved split and keeps the final evidence in implement',()=>{
  const flow=read(path.join(root,'pipelines/dev-spec-split/flow.yaml')),stage=id=>flow.stages.find(s=>s.id===id);
  assert.deepEqual(Object.keys(flow.templates),['implement','integrate']);
  assert.equal(stage('build').stages_from,'plan/stages.json');assert.deepEqual(stage('live-run').depends_on,['plan','build']);
  assert(!stage('implement'),'the id belongs to the last stage of the split');
  assert.equal(flow.templates.implement.verify.steps[0].run,flow.templates.integrate.verify.steps[0].run);
});
test('dev-spec-lite adds the approved parts before docs, whatever their order',t=>{
  const project=temporary(t),source=path.join(root,'pipelines/dev-spec-lite'),flow=read(path.join(source,'flow.yaml'));
  const point=flow.stages.find(s=>s.stages_from);
  assert.deepEqual(point.depends_on,['refine']);assert.deepEqual(flow.stages.find(s=>s.id==='docs').depends_on,[point.id]);
  fs.mkdirSync(path.join(project,'.afm'));fs.copyFileSync(path.join(source,'agents.yaml'),path.join(project,'.afm/config.yaml'));
  const part=(id,...after)=>({id,template:'implement',name:id,task:`Part ${id}`,depends_on:after});
  const join=(...after)=>({id:'integrate',template:'integrate',task:'Check the parts together',depends_on:after});
  const plans={one:[part('a')],ordered:[part('a'),part('b','a'),join('a','b')],parallel:[part('a'),part('b'),join('a','b')]};
  for(const [name,stages] of Object.entries(plans)) {
    const file=path.join(project,`${name}.json`);fs.writeFileSync(file,JSON.stringify({version:1,stages}));
    const result=spawnSync(afm,['--dir',project,'validate','--stage-plan',file,path.join(source,'flow.yaml')],{encoding:'utf8',timeout:60000,env});
    assert.equal(result.status,0,`${name}: ${result.stderr||result.stdout}`);
  }
});
test('files shared by two stage packs are identical',()=>{
  execFileSync('bash',[path.join(root,'stages/sync-copies.sh'),'--check'],{encoding:'utf8'});
});
test('stage packs equal their published tag',t=>{
  const git=(...args)=>spawnSync('git',['-C',root,...args],{encoding:'utf8'});
  if(git('rev-parse','-q','--verify',`refs/tags/${stagesTag}`).status!==0)return t.skip(`${stagesTag} is not here yet`);
  assert.equal(git('diff','--stat',stagesTag,'--','stages/*/').stdout,'','stages/ changed: publish a new stages-v* tag and update ref in the flows');
});
