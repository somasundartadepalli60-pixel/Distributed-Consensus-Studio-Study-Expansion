"use strict";
const $ = id => document.getElementById(id);
const state = {modes: [], plan: null, report: null, busy: false};
function node(tag,text="",className="") {
    const element=document.createElement(tag);
    element.textContent=text;
    if(className) element.className=className;
    return element;
}
function label(text,control) {
    const el=node("label",text);
    el.append(control);
    return el;
}
function input(value,type="text") {
    const el=document.createElement("input");
    el.type=type;
    el.value=value;
    return el;
}
function selection(values,selected) {
    const el=document.createElement("select");
    for(const value of values) el.append(new Option(value,value));
    if(selected!==undefined) el.value=selected;
    return el;
}
function action(text,callback) {
    const button=node("button",text);
    button.type="button";
    button.addEventListener("click",callback);
    return button;
}
function pretty(value) { return JSON.stringify(value,null,2); }
function format(value) {
    return value===null || value===undefined ? "—" :
        typeof value==="number" ? value.toLocaleString(undefined,{maximumFractionDigits:4}) : String(value);
}
function mode() { return state.modes.find(item=>item.id===$("mode").value); }
function status(message,error=false) {
    $("status").textContent=message;
    $("status").classList.toggle("error",error);
}
async function request(path,method="GET",body=undefined) {
    const options={method};
    if(body!==undefined) {
        options.headers={"Content-Type":"application/json"};
        options.body=JSON.stringify(body);
    }
    const response=await fetch("/api/study"+path,options);
    const result=await response.json();
    if(!response.ok) throw new Error(result.error || "Request failed");
    return result;
}
async function work(callback) {
    if(state.busy) return;
    state.busy=true;
    status("Working…");
    const buttons=[...document.querySelectorAll("button")];
    const previous=buttons.map(button=>button.disabled);
    buttons.forEach(button=>button.disabled=true);
    try {
        await callback();
        status("Ready");
    } catch(error) { status(error.message,true); }
    finally {
        state.busy=false;
        buttons.forEach((button,index)=>button.disabled=previous[index]);
        $("revise").disabled=!state.plan;
        $("runSaved").disabled=!state.plan;
    }
}
function factorRow(row={path:"",values:[]}) {
    const container=node("div","","factor");
    const path=input(row.path);
    path.className="factor-path";
    path.placeholder="/workers";
    const values=input(JSON.stringify(row.values));
    values.className="factor-values";
    container.append(label("JSON pointer",path),label("Levels (JSON array)",values),
                     action("Remove",()=>container.remove()));
    $("factors").append(container);
}
function objectiveRow(row={metric:mode()?.metrics[0],direction:"min",target:0}) {
    const container=node("div","","objective");
    const metric=selection(mode().metrics,row.metric);
    metric.className="objective-metric";
    const direction=selection(["min","max"],row.direction);
    direction.className="objective-direction";
    const value=input(row.target,"number");
    value.step="any";
    value.className="objective-target";
    container.append(label("Metric",metric),label("Minimum / maximum",direction),label("Threshold",value),
        action("Remove",()=>container.remove()));
    $("objectives").append(container);
}
function objectives() {
    return [...$("objectives").children].map(row=>{
        const target=row.querySelector(".objective-target").value;
        if(target.trim()==="" || !Number.isFinite(Number(target))) throw Error("Enter a numeric objective threshold");
        return {metric:row.querySelector(".objective-metric").value,
            direction:row.querySelector(".objective-direction").value,target:Number(target)};
    });
}
function readPlan() {
    const seeds=$("seeds").value.split(",").map(value=>value.trim());
    if(seeds.some(value=>!/^[0-9]+$/.test(value))) throw Error("Enter comma-separated integer seeds");
    return {
        title:$("title").value,mode:$("mode").value,
        baseline:JSON.parse($("baseline").value),method:$("method").value,
        seeds:seeds.map(Number),
        factors:[...$("factors").children].map(row=>({
            path:row.querySelector(".factor-path").value,
            values:JSON.parse(row.querySelector(".factor-values").value)
        })),
        objectives:objectives()
    };
}
function setPlan(plan,saved=null) {
    if(!state.modes.some(item=>item.id===plan.mode)) throw Error("Plan belongs to a different simulator mode");
    $("mode").value=plan.mode;
    $("title").value=plan.title;
    $("method").value=plan.method;
    $("seeds").value=plan.seeds.join(", ");
    $("baseline").value=pretty(plan.baseline);
    $("factors").replaceChildren();
    $("objectives").replaceChildren();
    plan.factors.forEach(factorRow);
    plan.objectives.forEach(objectiveRow);
    $("preview").replaceChildren();
    state.plan=saved;
    $("revise").disabled=!saved;
    $("runSaved").disabled=!saved;
}
function table(target,headings,rows) {
    const table=document.createElement("table");
    const head=table.createTHead().insertRow();
    for(const heading of headings) head.append(node("th",heading));
    const body=table.createTBody();
    for(const values of rows) {
        const row=body.insertRow();
        for(const value of values) {
            const td=row.insertCell();
            if(value instanceof Node) td.append(value);
            else td.textContent=format(value);
        }
    }
    target.replaceChildren(table);
}
function metricBox(label,value) {
    const box=node("div","","metric");
    box.append(node("small",label),node("strong",String(value)));
    return box;
}
function variantName(row) {
    const entries=Object.entries(row.changes);
    return entries.length ? entries.map(([key,value])=>key+"="+JSON.stringify(value)).join("; ") : "Baseline";
}
function renderPreview(data) {
    table($("preview"),["Variant","Seed","Configuration"],
        data.configurations.map(item=>[variantName(item),item.seed,action("Inspect",()=>{
            const code=node("pre",pretty(item.configuration));
            $("preview").append(code);
        })]));
    $("preview").prepend(node("p",data.count+" planned runs"));
}
function renderVariants() {
    const report=state.report.body;
    const metric=$("metric").value;
    const rows=report.variants.map(item=>{
        const stats=item.metrics[metric] || {};
        return [variantName(item),item.passed+"/"+item.runs,stats.mean,stats.min,stats.max,stats.sd,
            stats.approximate_95_interval?.map(format).join(" – ") ?? "—"];
    });
    table($("variants"),["Variant","Passed","Mean","Min","Max","SD","Approx. 95% interval"],rows);
    const values=report.variants.map(item=>item.metrics[metric]?.mean).filter(value=>Number.isFinite(value));
    const low=Math.min(0,...values), high=Math.max(1,...values);
    const chart=[];
    for(const variant of report.variants) {
        const value=variant.metrics[metric]?.mean;
        if(!Number.isFinite(value)) continue;
        const row=node("div","","chart-row");
        const bar=document.createElement("progress");
        bar.max=high-low;
        bar.value=value-low;
        bar.setAttribute("aria-label",variantName(variant));
        row.append(node("span",variantName(variant)),bar,node("strong",format(value)));
        chart.push(row);
    }
    $("chart").replaceChildren(...chart);
    table($("effects"),["Factor","Level","Runs","Mean","SD"],report.factor_effects.map(item=>[
        item.path,item.level,item.runs,item.metrics[metric]?.mean,item.metrics[metric]?.sd
    ]));
}
function renderRuns() {
    const report=state.report.body;
    const filter=$("filter").value;
    const metric=$("metric").value;
    const rows=report.runs.filter(run=>filter==="all" ||
        filter==="pass" && run.passed || filter==="fail" && !run.passed || filter==="error" && run.error);
    table($("runs"),["Run","Variant","Seed","Metric","Outcome","Inspect"],rows.map(run=>[
        run.index,variantName(run),run.seed,run.metrics[metric],
        node("span",run.error?"Input error":run.passed?"Pass":"Fail",run.passed?"pass":"fail"),
        action("Inspect",()=>inspectRun(run))
    ]));
}
function inspectRun(run) {
    const panel=$("runDetail");
    panel.replaceChildren(node("h3","Run "+run.index),node("pre",pretty(run)));
    if(!run.error) panel.append(action("Replay and verify",()=>work(async()=>{
        const response=await request("/reports/"+state.report.id+"/replay","POST",{index:run.index});
        panel.append(node("p",response.matches?"Output checksum matches":"Output checksum differs",response.matches?"pass":"fail"),
                     node("pre",pretty(response.result)));
        renderDiagnostics(panel,response.diagnostics);
    })));
}
function renderDiagnostics(panel,diagnostics) {
    panel.append(node("h3","Trace diagnostics"),node("p",diagnostics.note||"No trace emitted."));
    const fields=Object.keys(diagnostics.series);
    if(!fields.length) return;
    const picker=selection(fields,fields[0]);
    const overview=node("div");
    const plot=node("div","","chart");
    const detail=node("div");
    panel.append(label("Trace metric",picker),overview,plot,detail);
    const draw=()=>{
        const series=diagnostics.series[picker.value];
        const stats=series.statistics;
        overview.replaceChildren(metricBox("Mean",format(stats.mean)),metricBox("Minimum",format(stats.min)),
            metricBox("Maximum",format(stats.max)),metricBox("Outliers",stats.outliers.length));
        overview.className="metrics";
        const points=series.points;
        const stride=Math.max(1,Math.ceil(points.length/25));
        const low=Math.min(0,stats.min), high=Math.max(1,stats.max);
        plot.replaceChildren(...points.filter((_,index)=>index%stride===0).map(point=>{
            const row=node("div","","chart-row");
            const bar=document.createElement("progress");
            bar.max=high-low;bar.value=point.value-low;
            bar.setAttribute("aria-label","Time "+point.time);
            row.append(node("span","Time "+point.time),bar,node("strong",format(point.value)));
            return row;
        }));
        table(detail,["Time","Value","Robust z"],stats.outliers.map(item=>[item.time,item.value,item.robust_z]));
    };
    picker.addEventListener("change",draw);
    draw();
    const counts=node("div","","scroll");
    panel.append(node("h3","Trace event frequencies"),counts);
    table(counts,["Field","Event","Count"],diagnostics.event_counts.map(item=>[item.field,item.value,item.count]));
}
function renderNotes() {
    $("notes").replaceChildren(...state.report.notes.map(item=>{
        const row=node("div","","note");
        row.append(node("small",new Date(item.created).toLocaleString()),node("p",item.body));
        return row;
    }));
}
function showReport(record) {
    state.report=record;
    const result=record.body;
    $("report").hidden=false;
    $("metrics").replaceChildren(metricBox("Study runs",result.runs.length),
        metricBox("Passed",result.passed_runs),metricBox("Input errors",result.failed_runs),
        metricBox("Variants",result.variants.length));
    const meta=state.modes.find(item=>item.id===result.plan.mode);
    $("metric").replaceChildren(...meta.metrics.map(key=>new Option(key,key)));
    $("runDetail").replaceChildren();
    $("comparison").replaceChildren();
    $("regressionResult").replaceChildren();
    $("intervalNote").textContent=result.interval_note;
    renderVariants();
    renderRuns();
    renderNotes();
}
function fillSelect(id,rows) {
    $(id).replaceChildren(...rows.map(item=>new Option("#"+item.id+" "+item.title+(item.version?" (v"+item.version+")":""),item.id)));
}
async function refresh() {
    const [plans,reports]=await Promise.all([request("/plans"),request("/reports")]);
    fillSelect("plans",plans);
    fillSelect("reports",reports);
    fillSelect("compareTarget",reports.filter(item=>item.id!==state.report?.id));
}
function selected(id) {
    const value=Number($(id).value);
    if(!Number.isInteger(value)||value<1) throw Error("Select a saved record");
    return value;
}
function download(filename,content,type) {
    const url=URL.createObjectURL(new Blob([content],{type}));
    const anchor=document.createElement("a");
    anchor.href=url;anchor.download=filename;anchor.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function csvCell(value) {
    let text=String(value??"");
    if(/^[=+@-]/.test(text)) text="'"+text;
    return '"'+text.replaceAll('"','""')+'"';
}
function exportCsv() {
    if(!state.report) return;
    const report=state.report.body;
    const metrics=state.modes.find(item=>item.id===report.plan.mode).metrics;
    const rows=[["run","variant","seed","passed",...metrics]];
    for(const run of report.runs) rows.push([run.index,variantName(run),run.seed,run.passed,...metrics.map(key=>run.metrics[key])]);
    download("study-runs.csv",rows.map(row=>row.map(csvCell).join(",")).join("\r\n"),"text/csv");
}
function wire(id,handler) { $(id).addEventListener("click",()=>work(handler)); }
wire("example",async()=>setPlan(mode().example));
$("mode").addEventListener("change",()=>setPlan(mode().example));
$("addFactor").onclick=()=>factorRow();
$("addObjective").onclick=()=>objectiveRow();
wire("validate",async()=>renderPreview(await request("/validate","POST",readPlan())));
wire("save",async()=>{
    const record=await request("/plans","POST",readPlan());
    setPlan(record.body,record); await refresh();
});
wire("revise",async()=>{
    const record=await request("/plans/"+state.plan.id,"PUT",{version:state.plan.version,body:readPlan()});
    setPlan(record.body,record);await refresh();
});
wire("openPlan",async()=>{
    const record=await request("/plans/"+selected("plans"));
    setPlan(record.body,record);
});
wire("deletePlan",async()=>{
    const id=selected("plans");
    if(!confirm("Delete this plan? Existing reports remain.")) return;
    await request("/plans/"+id,"DELETE");
    if(state.plan?.id===id) state.plan=null;
    await refresh();
});
wire("execute",async()=>{showReport(await request("/execute","POST",readPlan()));await refresh();});
wire("runSaved",async()=>{showReport(await request("/plans/"+state.plan.id+"/execute","POST",{}));await refresh();});
wire("openReport",async()=>{showReport(await request("/reports/"+selected("reports")));await refresh();});
wire("deleteReport",async()=>{
    const id=selected("reports");
    if(!confirm("Delete this report and its notes?")) return;
    await request("/reports/"+id,"DELETE");
    if(state.report?.id===id) {state.report=null;$("report").hidden=true;}
    await refresh();
});
$("metric").onchange=()=>{renderVariants();renderRuns();};
$("filter").onchange=renderRuns;
wire("exportPlan",async()=>download("study-plan.json",pretty(readPlan()),"application/json"));
$("exportReport").onclick=()=>download("study-report.json",pretty(state.report),"application/json");
$("exportCsv").onclick=exportCsv;
$("importPlan").addEventListener("change",event=>work(async()=>{
    const file=event.target.files[0];
    if(!file) return;
    if(file.size>262144) throw Error("Imported plan too large");
    const plan=JSON.parse(await file.text());
    await request("/validate","POST",plan);
    setPlan(plan);
    $("importPlan").value="";
}));
wire("addNote",async()=>{
    state.report=await request("/reports/"+state.report.id+"/notes","POST",{text:$("note").value});
    $("note").value="";renderNotes();
});
wire("regression",async()=>{
    const result=await request("/reports/"+state.report.id+"/regression","POST",{rules:objectives()});
    $("regressionResult").replaceChildren(node("p",result.passed?"All runs passed":"At least one run failed",result.passed?"pass":"fail"),
        node("pre",pretty(result.runs.filter(row=>!row.passed))));
});
wire("compare",async()=>{
    const result=await request("/compare","POST",{first:state.report.id,second:selected("compareTarget")});
    table($("comparison"),["Metric","First mean","Second mean","Difference","Relative %"],result.metrics.map(row=>[
        row.metric,row.first_mean,row.second_mean,row.difference,row.relative_percent]));
    $("comparison").prepend(node("p",result.note));
    const paired=node("div");
    $("comparison").append(node("h3","Matched runs ("+result.paired.matched_runs+")"),
        node("p",result.paired.note),paired);
    table(paired,["Metric","Mean difference","Larger","Smaller","Unchanged"],result.paired.metrics.map(row=>[
        row.metric,row.mean_difference,row.better_for_larger,row.smaller,row.unchanged]));
});
work(async()=>{
    state.modes=await request("/modes");
    $("mode").replaceChildren(...state.modes.map(item=>new Option(item.title,item.id)));
    setPlan(mode().example);
    await refresh();
});
