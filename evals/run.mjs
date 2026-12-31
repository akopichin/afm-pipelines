// Runs small tasks with known answers on the models of a pipeline and counts how often every check passes.
// Usage and the task format are in README.md next to this file.
import {spawn,execFileSync} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import YAML from 'yaml';

const evalsDir=path.dirname(fileURLToPath(import.meta.url));
const tasksDir=path.join(evalsDir,'tasks');
const rootDir=path.dirname(evalsDir);
const agentTimeout=15*60*1000;

export const taskNames=()=>fs.readdirSync(tasksDir).sort();

export function loadTask(name) {
  const dir=path.join(tasksDir,name);
  return {name,dir,checks:[],...YAML.parse(fs.readFileSync(path.join(dir,'task.yaml'),'utf8'))};
}

// A trial directory holds repo/ (the project the agent works in) and run/ (files of an AFM run, if the task has them).
export function prepare(task,trialDir) {
  const repo=path.join(trialDir,'repo'),run=path.join(trialDir,'run');
  fs.cpSync(path.join(task.dir,'base'),repo,{recursive:true});
  const git=(...args)=>execFileSync('git',['-C',repo,...args]);
  git('init','-q','-b','main');
  git('add','-A');
  git('-c','user.name=Dev','-c','user.email=dev@example.invalid','-c','commit.gpgsign=false','commit','-qm','Base');
  copyIfExists(path.join(task.dir,'change'),repo);
  copyIfExists(path.join(task.dir,'run'),run);
  if(fs.existsSync(run)) {
    fs.mkdirSync(path.join(run,'merge'),{recursive:true});
    const notices=path.join(run,'notices.jsonl');
    fs.writeFileSync(notices,fs.readFileSync(notices,'utf8').replaceAll('{run}',run));
  }
  return repo;
}

function copyIfExists(from,to) {
  if(fs.existsSync(from))fs.cpSync(from,to,{recursive:true});
}

export function promptOf(task,trialDir,stagesDir) {
  return task.ask
    .replaceAll('{merge_prompt}',()=>mergePrompt(stagesDir))
    .replaceAll('{stages}',()=>stagesDir)
    .replaceAll('{run}',()=>path.join(trialDir,'run'));
}

function mergePrompt(stagesDir) {
  const packDir=path.join(stagesDir,'merge');
  const pack=YAML.parse(fs.readFileSync(path.join(packDir,'stage.yaml'),'utf8'));
  return pack.stage.prompt.replaceAll('${pack.dir}',()=>packDir).replaceAll('${params.base_branch}','main');
}

// Returns {check name: passed}.
export function grade(task,trialDir,reply) {
  const answer=lastResult(reply);
  const textOf=place=>{
    if(place==='reply')return reply;
    if(place==='verdict')return answer?.verdict;
    if(place==='findings'||place==='asks_user')return answer&&JSON.stringify(answer[place]??[]);
    const file=path.join(trialDir,place);
    return fs.existsSync(file)?fs.readFileSync(file,'utf8'):undefined;
  };
  const results={};
  for(const check of task.checks) {
    const text=textOf(check.in);
    const found=new RegExp(check.has??check.lacks,'i').test(text??'');
    // Without the answer nothing is proven, so "lacks" fails too.
    results[check.name]=text!==undefined&&found===('has' in check);
  }
  return {...results,...runHiddenTests(task,trialDir)};
}

// The agent ends its reply with a JSON object, sometimes after other text with braces.
function lastResult(reply) {
  for(const start of [...reply.matchAll(/\{\s*"verdict"/g)].map(match=>match.index).reverse()) {
    for(let end=reply.lastIndexOf('}');end>start;end=reply.lastIndexOf('}',end-1)) {
      try{return JSON.parse(reply.slice(start,end+1));}catch{}
    }
  }
}

function runHiddenTests(task,trialDir) {
  if(!task.hidden_test)return {};
  const source=path.join(task.dir,'hidden_test.go'),repo=path.join(trialDir,'repo');
  const copy=path.join(repo,task.hidden_test,'zz_hidden_test.go');
  fs.mkdirSync(path.dirname(copy),{recursive:true});
  fs.copyFileSync(source,copy);
  let output='';
  try{output=execFileSync('go',['test','-count=1','-run','^TestHidden','-v','./'+task.hidden_test],{cwd:repo,encoding:'utf8',stdio:'pipe',timeout:120000});}
  catch(error){output=error.stdout??'';}
  fs.unlinkSync(copy);
  const names=[...fs.readFileSync(source,'utf8').matchAll(/^func Test(Hidden\w+)/gm)].map(match=>match[1]);
  return Object.fromEntries(names.map(name=>[name,output.includes(`--- PASS: Test${name} `)]));
}

// Reads the model and the login of a role the way AFM writes them in agents.yaml.
export function agentOf(recipes,role,env=process.env) {
  const names=Object.keys(recipes).filter(name=>name===role||name.endsWith('-'+role));
  if(names.length!==1)throw new Error(`role ${role}: expected one recipe in agents.yaml, found ${names.length}`);
  const recipe=recipes[names[0]];
  if(recipe.type!=='claude')throw new Error(`${names[0]}: only recipes of type claude are supported, got ${recipe.type}`);
  const [from,to]=[recipe.auth?.from,recipe.auth?.to].map(place=>place?.match(/^env:(\w+)$/)?.[1]);
  if(!from||!to)throw new Error(`${names[0]}: auth must be from env:NAME to env:NAME`);
  if(!env[from])throw new Error(`${names[0]}: set ${from} in the environment`);
  const agentEnv={[to]:env[from]};
  if(recipe.url)agentEnv.ANTHROPIC_BASE_URL=recipe.url;
  for(const name of ['ANTHROPIC_MODEL','ANTHROPIC_DEFAULT_HAIKU_MODEL','ANTHROPIC_DEFAULT_SONNET_MODEL','ANTHROPIC_DEFAULT_OPUS_MODEL'])agentEnv[name]=recipe.model;
  const args=['--model',recipe.model,...(recipe.reasoning?['--effort',recipe.reasoning]:[])];
  return {args,env:agentEnv,secret:env[from]};
}

function askAgent(agent,prompt,trialDir,stagesDir,sharedDir) {
  const home=path.join(trialDir,'home');
  fs.mkdirSync(home);
  // Only what the agent needs: your own Claude settings, memory and other keys must not change the result.
  // npm adds this repository to PATH, and with it the way to the tasks.
  const PATH=process.env.PATH.split(path.delimiter).filter(dir=>!dir.includes('node_modules')).join(path.delimiter);
  const env={PATH,LANG:'C.UTF-8',TERM:'dumb',HOME:home,GOCACHE:path.join(sharedDir,'go-cache'),IS_SANDBOX:process.env.IS_SANDBOX??'',...agent.env};
  const run=path.join(trialDir,'run');
  if(fs.existsSync(run))env.AFM_STAGE_DIR=path.join(run,'merge');
  const args=['-p',...agent.args,'--dangerously-skip-permissions','--output-format','json','--add-dir',stagesDir,'--add-dir',trialDir];
  return new Promise(resolve=>{
    const child=spawn('claude',args,{cwd:path.join(trialDir,'repo'),env,timeout:agentTimeout});
    let stdout='',stderr='';
    child.stdout.on('data',data=>stdout+=data);
    child.stderr.on('data',data=>stderr+=data);
    child.on('error',error=>resolve({error:error.message}));
    child.on('close',(code,signal)=>{
      if(signal)return resolve({error:`stopped after ${agentTimeout/60000} minutes`});
      try{
        const {result='',is_error}=JSON.parse(stdout);
        resolve(is_error?{error:result||'the agent failed'}:{reply:result});
      }catch{resolve({error:(stderr||stdout||`exit code ${code}`).slice(-300)});}
    });
    child.stdin.on('error',()=>{});
    child.stdin.end(prompt);
  });
}

async function runTrial(trial,agent,options) {
  const trialDir=path.join(options.out,trial.dir);
  prepare(trial.task,trialDir);
  const started=Date.now();
  const {reply,error}=await askAgent(agent,promptOf(trial.task,trialDir,options.stages),trialDir,options.stages,options.out);
  const result={task:trial.task.name,number:trial.number,dir:trial.dir,seconds:Math.round((Date.now()-started)/1000)};
  if(error)result.error=error.replaceAll(agent.secret,'***');
  else {
    result.checks=grade(trial.task,trialDir,reply);
    fs.writeFileSync(path.join(trialDir,'reply.md'),reply.replaceAll(agent.secret,'***'));
  }
  const failed=Object.entries(result.checks??{}).filter(([,passed])=>!passed).map(([name])=>name);
  console.log(`${result.dir} ${result.task} #${result.number}, ${result.seconds}s: ${result.error?'ERROR '+result.error:failed.length?'failed: '+failed.join(', '):'ok'}`);
  return result;
}

// One line per check: in how many finished trials it passed. Broken trials say nothing about the rules.
export function summarize(results) {
  const lines=['| Task | Check | Passed |','| --- | --- | --- |'];
  let bad=false;
  for(const task of [...new Set(results.map(result=>result.task))].sort()) {
    const all=results.filter(result=>result.task===task),finished=all.filter(result=>result.checks);
    for(const check of Object.keys(finished[0]?.checks??{})) {
      const passed=finished.filter(result=>result.checks[check]).length;
      if(passed*2<=finished.length)bad=true;
      lines.push(`| ${task} | ${check} | ${passed} of ${finished.length} |`);
    }
    if(finished.length<all.length) {
      bad=true;
      lines.push(`| ${task} | agent did not finish | ${all.length-finished.length} of ${all.length} |`);
    }
  }
  return {table:lines.join('\n'),bad};
}

async function main() {
  const {values}=parseArgs({options:{
    agents:{type:'string',default:path.join(rootDir,'pipelines/dev-spec-lite/agents.yaml')},
    stages:{type:'string',default:path.join(rootDir,'stages')},
    tasks:{type:'string'},
    runs:{type:'string',default:'3'},
    jobs:{type:'string',default:'4'},
    list:{type:'boolean',default:false},
  }});
  if(values.list) {
    for(const name of taskNames())console.log(`${name}: ${loadTask(name).why}`);
    return;
  }
  const count=name=>{
    const number=Number(values[name]);
    if(!Number.isInteger(number)||number<1)throw new Error(`--${name} must be a positive number`);
    return number;
  };
  const runs=count('runs'),jobs=count('jobs');
  // A name may be the beginning of several: "writer" selects all tasks of the writer.
  const tasks=values.tasks?values.tasks.split(',').flatMap(prefix=>{
    const found=taskNames().filter(name=>name.startsWith(prefix));
    if(!found.length)throw new Error(`no task starts with "${prefix}", see --list`);
    return found;
  }):taskNames();
  const selected=[...new Set(tasks)].map(loadTask);
  const recipes=YAML.parse(fs.readFileSync(values.agents,'utf8')).docker.agents;
  const agents=new Map(selected.map(task=>[task.role,agentOf(recipes,task.role)]));

  // The agent sees these paths. A task name in them, or the tasks next to the rules, would give the answer away.
  const out=fs.mkdtempSync(path.join(os.tmpdir(),'work-'));
  const options={out,stages:path.join(out,'stages')};
  fs.cpSync(values.stages,options.stages,{recursive:true});
  const queue=[];
  for(let number=1;number<=runs;number++)for(const task of selected)queue.push({task,number,dir:String(queue.length+1).padStart(3,'0')});
  console.log(`${queue.length} trials, files in ${out}`);
  const results=[];
  const worker=async()=>{for(let trial;(trial=queue.shift());)results.push(await runTrial(trial,agents.get(trial.task.role),options));};
  await Promise.all(Array.from({length:jobs},worker));

  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify(results,null,2)+'\n');
  const {table,bad}=summarize(results);
  console.log('\n'+table);
  if(bad)process.exitCode=1;
}

if(process.argv[1]&&fs.realpathSync(process.argv[1])===fileURLToPath(import.meta.url)) {
  main().catch(error=>{console.error(error.message);process.exitCode=1;});
}
