'use strict';
(()=>{
const P='/enterprise',status=t=>$('entStatus').textContent=t;
let busy=false;
function wrap(fn){return async()=>{if(busy)return;busy=true;try{status('');await fn();}catch(e){status(e.message);}finally{busy=false;}};}
async function refresh(){const cfg=await api(P+'/status');$('entControls').hidden=!cfg.enabled;if(!cfg.enabled){status('Enterprise queue is disabled. Start with start-enterprise.cmd and configure a trusted worker.');return;}
const old=$('entModel').value;$('entModel').replaceChildren();for(const name of cfg.models){const o=node('option',name);o.value=name;$('entModel').append(o);}if(cfg.models.includes(old))$('entModel').value=old;
$('entCounts').textContent=(cfg.paused?'Paused':'Dispatch enabled')+' · '+(Object.entries(cfg.counts).map(([k,v])=>k+': '+v).join(' · ')||'No jobs');
if(!cfg.worker_configured)status('Worker secret is not configured. No worker can claim jobs.');
const list=$('entJobs');list.replaceChildren();for(const job of await api(P+'/jobs')){const b=node('div',undefined,'workspace-item');b.append(node('b',job.model+' · '+job.state),node('small','Attempts: '+job.attempts+(job.seconds===null?'':' · '+job.seconds.toFixed(2)+' s')),node('p',job.prompt));if(job.answer)b.append(node('pre',job.answer,'agent-output'));if(job.error)b.append(node('p',job.error));if(job.state==='queued')b.append(action('Cancel',wrap(async()=>{await api(P+'/jobs/'+job.id+'/cancel','POST',{});await refresh();})));if(['complete','failed','cancelled'].includes(job.state))b.append(action('Delete',wrap(async()=>{if(confirm('Delete this queue record?')){await api(P+'/jobs/'+job.id,'DELETE');await refresh();}})));list.append(b);}}
$('enterpriseOpen').onclick=wrap(async()=>{$('enterpriseDialog').showModal();await refresh();});$('entRefresh').onclick=wrap(refresh);
$('entSubmit').onclick=wrap(async()=>{const prompt=$('entPrompt').value.trim(),model=$('entModel').value;if(!prompt||!model)throw Error('Enter a prompt and choose a model.');if(!confirm('Send this prompt to a trusted inference worker?'))return;await api(P+'/jobs','POST',{prompt,model,approve:true});$('entPrompt').value='';await refresh();});
$('entPause').onclick=wrap(async()=>{await api(P+'/pause','POST',{paused:true});await refresh();});$('entResume').onclick=wrap(async()=>{await api(P+'/pause','POST',{paused:false});await refresh();});
})();
