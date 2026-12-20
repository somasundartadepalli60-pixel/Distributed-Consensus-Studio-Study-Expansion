'use strict';
const $ = id => document.getElementById(id);
const modes = {
  replication: ['Leader replication','Observe write acknowledgements, failover and replica lag.'],
  quorum: ['Quorum consistency','Compare read and write quorum sizes, stale reads and read repair.'],
  consensus: ['Consensus rounds','Explore majority election, committed prefixes and partition recovery.'],
  history: ['Saved experiments','Open or remove experiments stored in your local session.']
};
const policies = {
  replication: [['async','Asynchronous'],['majority','Majority acknowledgement'],['all','All replicas']],
  quorum: [['weak','R=1, W=1'],['balanced','Majority R and W'],['strong','R=1, W=N'],['custom','Custom R and W']],
  consensus: [['majority','Majority commit'],['all','All-node commit (comparison)']]
};
let mode = 'replication', result = null, index = 0, timer = null, busy = false;
const pretty = s => s.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
function element(tag,text) {
  const el=document.createElement(tag);
  if(text!==undefined) el.textContent=text;
  return el;
}
function status(message,error=false) {
  $('status').textContent=message;
  $('status').classList.toggle('error',error);
}
function field(name,label,value,min,max) {
  const l=element('label',label), input=element('input');
  Object.assign(input,{name,type:'number',value,min,max,required:true});
  l.append(input); $('fields').append(l);
}
function selection(name,label,choices,value) {
  const l=element('label',label), select=element('select');
  select.name=name;
  for(const [key,text] of choices){const opt=element('option',text);opt.value=key;select.append(opt);}
  select.value=value; l.append(select); $('fields').append(l);
}
function buildForm(c={}) {
  $('fields').replaceChildren();
  selection('strategy','Policy',policies[mode],c.strategy??policies[mode][0][0]);
  field('nodes','Replica count',c.nodes??5,3,9);
  field('seed','Random seed',c.seed??7,0,4294967295);
  field('steps','Operation rounds',c.steps??48,8,150);
  field('keys','Database keys',c.keys??3,1,8);
  field('write_percent','Write workload (%)',c.write_percent??55,0,100);
  field('repair_interval','Reconciliation interval',c.repair_interval??4,1,30);
  selection('scenario','Failure scenario',[['healthy','Healthy cluster'],['crash','Leader/node crash'],['partition','Network partition'],['chaos','Random faults and recovery']],c.scenario??'partition');
  if(mode==='quorum'){
    field('read_quorum','Custom read quorum R',c.read_quorum??3,1,9);
    field('write_quorum','Custom write quorum W',c.write_quorum??3,1,9);
  }
}
function readConfig() {
  if(!$('config').reportValidity()) throw Error('Check configuration values.');
  const c={mode};
  for(const [key,value] of new FormData($('config'))){
    c[key]=['strategy','scenario'].includes(key)?value:Number(value);
  }
  if(mode==='quorum'&&(c.read_quorum>c.nodes||c.write_quorum>c.nodes)) {
    throw Error('Quorums must not exceed the replica count.');
  }
  return c;
}
function stop(){
  clearInterval(timer);timer=null;$('play').textContent='Play';
}
function switchMode(next,c={}){
  if(busy)return;
  stop();
  mode=next;result=null;index=0;
  for(const b of document.querySelectorAll('.nav')) {
    b.classList.toggle('active',b.dataset.mode===mode);
    b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
  }
  $('heading').textContent=modes[mode][0];$('description').textContent=modes[mode][1];
  $('workspace').hidden=mode==='history';$('history').hidden=mode!=='history';
  $('comparison').hidden=true;
  status('Ready.');
  if(mode==='history'){loadHistory();return;}
  buildForm(c);render();
}
async function api(path,method='GET',body){
  const options={method};
  if(body!==undefined){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
  const response=await fetch(path,options);
  const data=await response.json();
  if(!response.ok)throw Error(data.error??'Request failed.');
  return data;
}
function setBusy(value){
  busy=value;
  for(const b of document.querySelectorAll('#config button,.nav'))b.disabled=value;
}
async function run(compare=false){
  if(busy)return;
  try{
    const c=readConfig();setBusy(true);stop();status(compare?'Comparing algorithms…':'Running simulation…');
    const data=await api(compare?'/api/compare':'/api/run','POST',c);
    if(compare){table($('compareTable'),['strategy',...Object.keys(data[0].summary)],data.map(r=>({strategy:r.strategy,...r.summary})));$('comparison').hidden=false;}
    else{result=data;index=0;$('comparison').hidden=true;render();}
    status(compare?'Comparison complete.':'Simulation saved to experiment history.');
  }catch(e){status(e.message,true);}
  finally{setBusy(false);}
}
function table(target,keys,rows){
  const head=element('thead'),tr=element('tr');
  keys.forEach(k=>tr.append(element('th',pretty(k))));
  head.append(tr);
  const body=element('tbody');
  rows.forEach(row=>{
    const r=element('tr');keys.forEach(k=>r.append(element('td',row[k]===null?'—':String(row[k]??'—'))));
    if(row.step===index+1&&target===$('events'))r.classList.add('selected');
    if(target===$('events'))r.addEventListener('click',()=>{index=row.step-1;render();});
    body.append(r);
  });target.replaceChildren(head,body);
}
function canvas(id){
  const el=$(id),ctx=el.getContext('2d');
  ctx.clearRect(0,0,el.width,el.height);ctx.font='15px system-ui';
  return [el,ctx];
}
const palette=['#079789','#4274c7','#d45963'];
function topology(event){
  const [el,ctx]=canvas('topology');
  $('nodes').replaceChildren();
  if(!event){ctx.fillStyle='#8494aa';ctx.fillText('Run a simulation to view the replica network.',24,130);return;}
  const groups=[...new Set(event.nodes.map(n=>n.group))];
  const positions=new Map();
  groups.forEach((g,idx)=>{
    const nodes=event.nodes.filter(n=>n.group===g);
    const width=el.width/groups.length;
    const center=width*(idx+.5);
    const rx=Math.min(width*.38,210);
    nodes.forEach((n,i)=>{
      const a=2*Math.PI*i/nodes.length-Math.PI/2;
      positions.set(n.id,[center+Math.cos(a)*rx,el.height/2+Math.sin(a)*85]);
    });
    if(groups.length>1 && idx>0){
      ctx.strokeStyle='#c0cbd7';ctx.setLineDash([5,5]);ctx.beginPath();ctx.moveTo(width*idx,0);ctx.lineTo(width*idx,el.height);ctx.stroke();ctx.setLineDash([]);
    }
  });
  for(const a of event.nodes)for(const b of event.nodes){
    if(a.id>=b.id||!a.up||!b.up||a.group!==b.group)continue;
    const [x,y]=positions.get(a.id),[xx,yy]=positions.get(b.id);
    ctx.strokeStyle='#b9cbd2';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(xx,yy);ctx.stroke();
  }
  event.nodes.forEach(n=>{
    const [x,y]=positions.get(n.id);
    ctx.fillStyle=n.up?(n.role==='leader'?palette[0]:palette[1]):palette[2];
    ctx.beginPath();ctx.arc(x,y,27,0,Math.PI*2);ctx.fill();
    ctx.fillStyle='white';ctx.font='bold 15px system-ui';ctx.textAlign='center';ctx.fillText('N'+n.id,x,y+5);
    ctx.fillStyle='#41536b';ctx.font='12px system-ui';ctx.fillText(n.up?n.role:'offline',x,y+43);
    const card=element('div');card.className='nodecard'+(n.up?'':' offline')+(n.role==='leader'?' leader':'');
    card.append(element('strong','Node '+n.id+' · '+(n.up?n.role:'offline')),element('small','Partition '+n.group+' · Lag '+n.lag),
      element('div',n.versions.map((v,i)=>'K'+i+': v'+v).join(' | ')),element('small','Log entries: '+n.log_length));
    $('nodes').append(card);
  });ctx.textAlign='left';
}
function chart(){
  const [el,ctx]=canvas('chart');
  if(!result){ctx.fillStyle='#8494aa';ctx.fillText('No performance data yet.',24,110);return;}
  const max=result.events.length,x=45,y=20,w=el.width-65,h=el.height-56;
  const series=[['Successful',e=>e.writes+e.reads],['Blocked',e=>e.blocked_reads+e.blocked_writes],['Stale reads',e=>e.stale_reads]];
  ctx.font='12px system-ui';ctx.strokeStyle='#dce5ef';ctx.fillStyle='#607189';
  for(let i=0;i<=4;i++){const yy=y+h*i/4;ctx.beginPath();ctx.moveTo(x,yy);ctx.lineTo(x+w,yy);ctx.stroke();ctx.fillText(String(Math.round(max*(4-i)/4)),6,yy+4);}
  series.forEach(([label,get],i)=>{
    ctx.strokeStyle=palette[i];ctx.lineWidth=3;ctx.beginPath();
    result.events.forEach((e,j)=>{const xx=x+w*j/Math.max(1,result.events.length-1),yy=y+h*(1-get(e)/max);if(j===0)ctx.moveTo(xx,yy);else ctx.lineTo(xx,yy);});ctx.stroke();
    ctx.fillStyle=palette[i];ctx.fillText(label,x+i*130,el.height-6);
  });
  ctx.lineWidth=1;ctx.strokeStyle='#637487';const xx=x+w*index/Math.max(1,result.events.length-1);
  ctx.beginPath();ctx.moveTo(xx,y);ctx.lineTo(xx,y+h);ctx.stroke();
}
function render(){
  const keys=['availability','writes','reads','blocked_writes','blocked_reads','stale_reads',mode==='quorum'?'repairs':'elections',mode==='consensus'?'committed':'divergent',mode==='replication'?'lost_writes':'messages'];
  $('metrics').replaceChildren(...keys.map(k=>{const box=element('div');box.className='metric';box.append(element('span',pretty(k)),element('strong',result?String(result.summary[k])+(k==='availability'?'%':''):'—'));return box;}));
  for(const id of ['play','prev','next','step','json','csv'])$(id).disabled=!result;
  const e=result?.events[index];
  $('stepLabel').textContent=e?'Round '+(index+1)+' / '+result.events.length:'No run';
  $('stepAction').textContent=e?.action??'Run an experiment to view the replicas.';
  $('step').max=result?.events.length??1;$('step').value=index+1;
  $('details').textContent=e?('Client N'+e.client+' · Term '+e.term+' · Acknowledgements '+e.acks+' · Online '+e.online+'\n'+e.notice):'';
  topology(e);chart();
  table($('events'),['step','operation','action','notice','online','term','acks','divergent','stale_reads'],result?.events??[]);
}
function move(delta){if(result){index=Math.min(result.events.length-1,Math.max(0,index+delta));render();}}
function download(format){
  if(!result)return;
  let body;
  if(format==='json')body=JSON.stringify(result,null,2);
  else {
    const keys=['step','operation','action','notice','online','term','acks','divergent','stale_reads'];
    body=[keys.join(','),...result.events.map(e=>keys.map(k=>'"'+String(e[k]??'').replaceAll('"','""')+'"').join(','))].join('\r\n');
  }
  const url=URL.createObjectURL(new Blob([body],{type:format==='json'?'application/json':'text/csv'}));
  const a=element('a');a.href=url;a.download='replicalab-'+mode+'.'+format;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function loadHistory(){
  try {
    const rows=await api('/api/history');
    if(mode!=='history')return;
    $('historyList').replaceChildren();
    if(!rows.length)$('historyList').append(element('p','No saved experiments yet.'));
    for(const row of rows){
      const line=element('div');line.className='historyrow';
      const left=element('div');left.append(element('strong','Experiment #'+row.id),element('p',row.created+' UTC'));
      const right=element('div'),open=element('button','Open'),remove=element('button','Delete');
      open.onclick=async()=>{try{const r=await api('/api/history/'+row.id);if(mode!=='history')return;switchMode(r.config.mode,r.config);result=r;render();status('Saved experiment loaded.');}catch(e){status(e.message,true);}};
      remove.onclick=async()=>{if(!confirm('Delete this experiment?'))return;try{await api('/api/history/'+row.id,'DELETE');loadHistory();}catch(e){status(e.message,true);}};
      right.append(open,remove);line.append(left,right);$('historyList').append(line);
    }
  }catch(e){status(e.message,true);}
}
document.querySelectorAll('.nav').forEach(b=>b.onclick=()=>switchMode(b.dataset.mode));
$('config').onsubmit=e=>{e.preventDefault();run();};
$('compare').onclick=()=>run(true);
$('preset').onclick=()=>{buildForm({strategy:policies[mode][0][0],scenario:'partition',nodes:5,steps:48,seed:7,write_percent:70,repair_interval:8});status('Partition example loaded. Run to inspect.');};
$('step').oninput=()=>{stop();index=Number($('step').value)-1;render();};
$('prev').onclick=()=>{stop();move(-1);};$('next').onclick=()=>{stop();move(1);};
$('play').onclick=()=>{if(timer){stop();return;}if(!result)return;if(index===result.events.length-1){index=0;render();} $('play').textContent='Pause';timer=setInterval(()=>{move(1);if(index===result.events.length-1)stop();},500);};
$('json').onclick=()=>download('json');$('csv').onclick=()=>download('csv');$('refresh').onclick=loadHistory;
switchMode('replication');
