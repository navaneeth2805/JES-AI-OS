'use strict';
(() => {
 let catalog=null, draft=[], currentRun=null, working=false;
 const el=id=>document.getElementById(id);
 const make=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
 function button(text,fn,cls){const n=make('button',text,cls);n.type='button';n.onclick=fn;return n;}
 function status(text){el('agentStatus').textContent=text;}
 function option(value,label){const o=make('option',label);o.value=value;return o;}
 function renderDraft(){const target=el('agentDraft');target.replaceChildren();draft.forEach((s,i)=>{
  const box=make('div',undefined,'agent-step'), header=make('div',undefined,'agent-actions');header.append(make('b',`Step ${i+1}`));
  const kind=make('select');kind.setAttribute('aria-label',`Step ${i+1} kind`);kind.append(option('agent','AI specialist'));for(const key of Object.keys(catalog.tools))kind.append(option(key,key));kind.value=s.kind;kind.onchange=()=>{s.kind=kind.value;s.instruction='';renderDraft();};header.append(kind);
  header.append(button('↑',()=>{if(i){[draft[i-1],draft[i]]=[draft[i],draft[i-1]];renderDraft();}}),button('↓',()=>{if(i<draft.length-1){[draft[i+1],draft[i]]=[draft[i],draft[i+1]];renderDraft();}}),button('Remove',()=>{draft.splice(i,1);renderDraft();}));box.append(header);
  if(s.kind==='agent'){const role=make('select');role.setAttribute('aria-label',`Step ${i+1} specialist`);for(const r of catalog.roles)role.append(option(r.id,r.name));role.value=s.agent;role.onchange=()=>{s.agent=role.value;renderDraft();};box.append(role,make('p',catalog.roles.find(r=>r.id===s.agent)?.description,'muted'));}
  else box.append(make('p',catalog.tools[s.kind],'muted'));
  if(s.kind!=='memory'){const input=make('textarea');input.rows=3;input.maxLength=s.kind==='artifact'?100:4000;input.value=s.instruction;input.placeholder=s.kind==='calculate'?'(15*4)+8':s.kind==='artifact'?'project-plan.md':'Instruction or tool input';input.setAttribute('aria-label',`Step ${i+1} instruction`);input.oninput=()=>{s.instruction=input.value;};box.append(input);}
  target.append(box);
 });}
 function setBusy(value){working=value;for(const b of el('agentsDialog').querySelectorAll('button,select,textarea'))if(!b.hasAttribute('data-close'))b.disabled=value;}
 async function work(fn){if(working)return;setBusy(true);try{await fn();}catch(e){status(e.message);}finally{setBusy(false);}}
 async function refresh(){const runs=await api('/agents/runs');const target=el('agentRuns');target.replaceChildren();for(const r of runs){const row=make('div',undefined,'agent-step');row.append(button(r.goal.slice(0,100),()=>work(async()=>{currentRun=await api('/agents/runs/'+r.id);renderRun();status('Workflow loaded.');})),make('small',r.model,'muted'),button('Delete',()=>{if(confirm('Delete this workflow, all outputs and saved artifacts?'))work(async()=>{await api('/agents/runs/'+r.id,'DELETE');if(currentRun?.id===r.id){currentRun=null;renderRun();}await refresh();status('Deleted.');});}));target.append(row);}if(!runs.length)target.append(make('p','No saved workflows.','muted'));}
 function download(name,text){const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));const a=make('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 function renderRun(){const target=el('agentExecution');target.replaceChildren();if(!currentRun){target.append(make('p','Choose or create a workflow.','muted'));return;}target.append(make('h3',currentRun.goal),make('p',`${currentRun.model} · ${currentRun.steps.filter(s=>s.status==='complete').length}/${currentRun.steps.length} complete`,'muted'));
  for(const s of currentRun.steps){const box=make('div',undefined,'agent-step');const name=s.kind==='agent'?catalog.roles.find(r=>r.id===s.agent)?.name:s.kind;box.append(make('b',`${s.idx+1}. ${name} · ${s.status}`),make('p',s.instruction||catalog.tools[s.kind],'agent-text'));
   if(s.status==='pending'&&currentRun.steps.slice(0,s.idx).every(p=>p.status==='complete'))box.append(button(s.kind==='agent'?'Approve & run agent':'Approve tool action',()=>work(async()=>{status('Running approved step…');currentRun=await api(`/agents/runs/${currentRun.id}/steps/${s.idx}`,'POST',{approve:true});renderRun();status(currentRun.steps[s.idx].status==='complete'?'Step complete. Review output before approving the next step.':'Step failed. See details below.');}),'primary'));
   if(s.output)box.append(make('pre',s.output,'agent-output'));if(s.status==='running')box.append(make('p','Running or interrupted by a server restart. Refresh or delete the workflow if the server is no longer running the step.','muted'));target.append(box);
  }
  for(const a of currentRun.artifacts)target.append(button('Download artifact: '+a.name,()=>work(async()=>{const f=await api(`/agents/runs/${currentRun.id}/artifacts/${a.id}`);download(f.name,f.content);})));target.append(button('Export full workflow (JSON)',()=>download('jes-workflow.json',JSON.stringify(currentRun,null,2))));
  target.append(button('Refresh execution',()=>work(async()=>{currentRun=await api('/agents/runs/'+currentRun.id);renderRun();status('Refreshed.');})));
 }
 el('agentsOpen').onclick=()=>{el('agentsDialog').showModal();work(async()=>{catalog=await api('/agents/catalog');renderDraft();renderRun();await refresh();status('Choose a workflow or draft a new one.');});};
 el('agentAdd').onclick=()=>{if(draft.length>=8){status('Maximum eight steps.');return;}draft.push({kind:'agent',agent:'planner',instruction:''});renderDraft();};
 el('agentTemplate').onclick=()=>{draft=[['planner','Define requirements and acceptance criteria.'],['architect','Design the system and file structure.'],['developer','Draft implementation and setup instructions.'],['qa','Review the code and propose tests.'],['security','Review privacy and security risks.'],['reviewer','Combine previous results and identify remaining work.']].map(([agent,instruction])=>({kind:'agent',agent,instruction}));renderDraft();};
 el('agentPlan').onclick=()=>work(async()=>{const goal=el('agentGoal').value.trim(),model=el('model').value;if(!goal||!model)throw new Error('Enter a goal and select an installed local chat model.');status('Drafting plan with local AI…');const result=await api('/agents/plan','POST',{goal,model});draft=result.steps;renderDraft();status('Review or edit the suggested plan before saving.');});
 el('agentSave').onclick=()=>work(async()=>{const goal=el('agentGoal').value.trim(),model=el('model').value;if(!goal||!model||!draft.length)throw new Error('Enter a goal, choose a model and add at least one step.');if(draft.some(s=>s.kind!=='memory'&&!s.instruction.trim()))throw new Error('Fill in all step instructions.');currentRun=await api('/agents/runs','POST',{goal,model,steps:draft});renderRun();await refresh();status('Saved. Nothing runs until you approve a step.');});
})();
