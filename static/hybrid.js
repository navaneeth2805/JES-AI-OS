'use strict';
async function hybridRefresh(){
 const data=await api('/hybrid/status');
 $('hybridControls').hidden=!data.enabled;
 $('hybridStatus').textContent=data.enabled?(data.models.length?'Configured cloud models: '+data.models.join(', '):'No cloud models configured. Restart using start-hybrid.ps1.'):'Disabled. Use start-hybrid.ps1 in personal mode.';
 if(!data.enabled)return;
 const local=await api('/health'); const opts=$('hybridModels'); opts.replaceChildren();
 for(const m of [...local.models,...data.models]){const o=node('option',m);o.value=m;opts.append(o);}
 const role=$('hybridRole');role.replaceChildren();for(const r of data.roles){const o=node('option',r.name);o.value=r.id;role.append(o);}
 $('hybridLimits').textContent=`${data.limits.daily_calls} calls/day · ${data.limits.monthly_calls} calls/month · ${data.limits.max_output_tokens} max output tokens`;
 $('hybridUsage').textContent=JSON.stringify(data.usage,null,2);
}
$('hybridOpen').onclick=()=>{$('hybridDialog').showModal();safe(hybridRefresh);};
$('hybridRefresh').onclick=()=>safe(hybridRefresh);
$('hybridRun').onclick=()=>safe(async()=>{
 const models=[...$('hybridModels').selectedOptions].map(o=>o.value),prompt=$('hybridPrompt').value.trim();
 if(!prompt||models.length<1||models.length>3){$('hybridStatus').textContent='Select 1–3 models and enter a prompt.';return;}
 if(!confirm('Send this prompt to '+models.join(', ')+'? Cloud providers may charge for each call.'))return;
 $('hybridRun').disabled=true;$('hybridResults').textContent='Running…';
 try{const r=await api('/hybrid/council','POST',{models,prompt,role:$('hybridRole').value,approve:true});$('hybridResults').textContent=r.results.map(x=>x.model+' · '+x.status+'\n'+x.text).join('\n\n');await hybridRefresh();}catch(e){$('hybridResults').textContent=e.message;}finally{$('hybridRun').disabled=false;}
});
