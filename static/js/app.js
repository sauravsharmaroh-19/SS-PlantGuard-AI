"use strict";
const $ = (id) => document.getElementById(id);
const iconPaths = {
 dashboard:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 scan:'<path d="M4 8V5a1 1 0 0 1 1-1h3m8 0h3a1 1 0 0 1 1 1v3m0 8v3a1 1 0 0 1-1 1h-3m-8 0H5a1 1 0 0 1-1-1v-3M7 12h10"/>',
 library:'<path d="M4 5h6v15H4zM10 5h6v15h-6zM17 6l4-1 3 14-4 1z"/>',
 history:'<path d="M3 11a9 9 0 1 1 2.5 7M3 4v7h7m2-4v5l3 2"/>',
 analytics:'<path d="M4 4v16h16M8 16v-5m5 5V7m5 9v-7"/>',
 about:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>',
 menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 shield:'<path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3Z"/><path d="m9 12 2 2 4-4"/>',
 leaf:'<path d="M20 4c-9 1-15 2-15 10a6 6 0 0 0 6 6c7 0 8-7 9-16ZM4 21l11-11"/>',
 arrow:'<path d="M5 12h14m-5-5 5 5-5 5"/>',
 check:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
 sprout:'<path d="M12 21v-8M12 14c-6 0-8-4-8-8 5 0 8 3 8 8ZM12 14c0-6 3-9 8-9 0 5-3 9-8 9Z"/>',
 layers:'<path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5"/>',
 brain:'<rect x="6" y="6" width="12" height="12" rx="3"/><path d="M9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4M10 12h4"/>',
 upload:'<path d="M12 16V4m-5 5 5-5 5 5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
 camera:'<rect x="3" y="6" width="18" height="15" rx="2"/><path d="m8 6 2-3h4l2 3"/><circle cx="12" cy="13" r="4"/>',
 moon:'<path d="M20.9 13.35A9 9 0 0 1 10.65 3.1a9 9 0 1 0 10.25 10.25Z"/>',
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.5 1.5m11.2 11.2 1.5 1.5M4.9 19.1l1.5-1.5M17.6 6.4l1.5-1.5"/>',
 search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
 trash:'<path d="M4 6h16M9 6V3h6v3m3 0-1 15H7L6 6m4 4v7m4-7v7"/>',
 alert:'<path d="m12 3 10 18H2L12 3Zm0 6v5m0 3h.01"/>',
 chart:'<path d="M4 4v16h16M7 15l4-5 4 3 5-7"/>'
};
function icon(name){const span=document.createElement("span");span.setAttribute("aria-hidden","true");span.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+(iconPaths[name]||iconPaths.leaf)+'</svg>';return span;}
document.querySelectorAll("[data-icon]").forEach(el=>{el.append(icon(el.dataset.icon))});
function node(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
function errorToast(message){const toast=$("toast");toast.textContent=message;toast.hidden=false;clearTimeout(errorToast.timer);errorToast.timer=setTimeout(()=>toast.hidden=true,5000)}
function empty(title,body){const div=node("div","empty");const mark=node("span","empty-icon");mark.append(icon("history"));div.append(mark,node("h3","",title));if(body)div.append(node("p","",body));return div;}
function menu(open){$("sidebar").classList.toggle("open",open);$("backdrop").classList.toggle("show",open);$("menuToggle").setAttribute("aria-expanded",String(open));}
$("menuToggle")?.addEventListener("click",()=>menu(!$("sidebar").classList.contains("open")));
$("backdrop")?.addEventListener("click",()=>menu(false));
document.addEventListener("keydown",e=>{if(e.key==="Escape")menu(false)});

const db = new Promise((resolve,reject)=>{
  if(!("indexedDB" in window)){reject(new Error("Browser storage unavailable"));return;}
  const req=indexedDB.open("ss-plantguard-ai",1);
  req.onupgradeneeded=()=>req.result.createObjectStore("scans",{keyPath:"id"});
  req.onsuccess=()=>{req.result.onversionchange=()=>req.result.close();resolve(req.result)};
  req.onerror=()=>reject(req.error);req.onblocked=()=>reject(new Error("Storage blocked"));
});
db.catch(()=>{});
async function storeOp(mode,action){
  const database=await db;
  return new Promise((resolve,reject)=>{
    const tx=database.transaction("scans",mode);
    const req=action(tx.objectStore("scans"));
    tx.oncomplete=()=>resolve(req.result);
    tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error);
  });
}
async function records(){return (await storeOp("readonly",s=>s.getAll())).sort((a,b)=>b.created-a.created)}
const statusName={validated:"Validated",classified:"Classified",retake:"Retake needed",uncertain:"Uncertain"};
function recordSummary(r){return r.result.prediction?r.result.prediction.plant+" · "+r.result.prediction.condition:statusName[r.result.status]||"Scan";}
function rowFor(r,actions=false){const row=node("div","record");const mark=node("span","metric-icon");mark.append(icon("leaf"));row.append(mark);const info=node("div","record-info");info.append(node("strong","",r.name),node("small","",recordSummary(r)+" · "+new Date(r.created).toLocaleString()));row.append(info);const tag=node("span","tag "+(r.result.status==="classified"?"green":""),statusName[r.result.status]||"Scan");row.append(tag);if(actions){const act=node("div","record-actions");const report=node("button","","Report");report.addEventListener("click",()=>reportScan(r));const del=node("button","","Delete");del.addEventListener("click",async()=>{if(confirm("Delete this scan?")){await storeOp("readwrite",s=>s.delete(r.id));await renderHistory();}});const dl=node("button","","Download");dl.addEventListener("click",()=>downloadReport(r));act.append(report,dl,del);row.append(act);}return row;}
function percent(value){return (Math.max(0,Math.min(1,Number(value)))*100).toFixed(1)+"%";}
function reportLines(r){
 const q=r.result.quality,p=r.result.prediction,lines=[
 ["h1","SS PlantGuard AI"],["p","Leaf scan report · Developed by Saurav Kumar"],
 ["p",new Date(r.created).toLocaleString()],["h2",recordSummary(r)],["p","File: "+r.name],["p",r.result.message]];
 if(p)lines.push(["p","Model confidence: "+percent(p.confidence)]);
 if(r.result.alternatives?.length){lines.push(["h3","Model scores"]);for(const a of r.result.alternatives)lines.push(["p",a.plant+" · "+a.condition+" — "+percent(a.confidence)]);}
 if(p?.guidance){lines.push(["h3","Reference guidance"],["p","Typical signs: "+p.guidance.symptoms],["p","Care: "+p.guidance.care]);if(p.guidance.source)lines.push(["p","Reference: "+p.guidance.source]);}
 lines.push(["h3","Image quality"],["p",q.width+" × "+q.height+" px · "+q.format],["p","Brightness: "+q.brightness+" / 255 · Focus: "+q.sharpness],["p",q.warnings.length?q.warnings.join(" | "):"No image quality warnings."],["p","AI prediction only. Confidence is not disease severity; image quality does not establish that a leaf is present."]);
 return lines;
}
const escHTML=value=>String(value).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function downloadReport(r){
 const lines=reportLines(r).map(([tag,value])=>`<${tag}>${escHTML(value)}</${tag}>`).join("");
 const html='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>PlantGuard AI · Scan report</title><style>body{font:16px/1.6 system-ui,sans-serif;color:#19382a;max-width:760px;margin:32px auto;padding:24px}h1{color:#265d48;border-bottom:2px solid #b9d1bb}h2{margin-top:28px}h3{margin-top:25px}p{overflow-wrap:anywhere} @media print{body{margin:0;padding:12px}}</style><main>'+lines+'</main></html>';
 const url=URL.createObjectURL(new Blob([html],{type:"text/html;charset=utf-8"}));
 const link=node("a");link.href=url;link.download="PlantGuard_Report_"+new Date(r.created).toISOString().slice(0,10)+".html";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function reportScan(r){
 const win=window.open("","_blank");if(!win){errorToast("Allow pop-ups to open the report, or download it instead.");return;}
 const doc=win.document;doc.title="PlantGuard AI · Scan report";
 const css=doc.createElement("link");css.rel="stylesheet";css.href=new URL("/static/css/report.css",location.origin).href;doc.head.append(css);
 const main=doc.createElement("main");for(const [tag,value] of reportLines(r)){const el=doc.createElement(tag);el.textContent=value;main.append(el);}
 doc.body.append(main);const bar=doc.createElement("div");bar.className="report-actions";
 const print=doc.createElement("button");print.textContent="Print / Save as PDF";print.addEventListener("click",()=>win.print());
 const download=doc.createElement("button");download.textContent="Download HTML";download.addEventListener("click",()=>downloadReport(r));bar.append(print,download);doc.body.append(bar);
}
async function dashboard(){const all=await records();$("metricTotal").textContent=all.length;$("metricClassified").textContent=all.filter(r=>r.result.status==="classified").length;if(all.length){const target=$("recentHistory");target.classList.remove("empty");target.replaceChildren(...all.slice(0,4).map(r=>rowFor(r)));}}
async function renderHistory(){const all=await records(), q=$("historySearch").value.trim().toLowerCase(), f=$("statusFilter").value;const filtered=all.filter(r=>(r.name+" "+recordSummary(r)).toLowerCase().includes(q)&&(!f||r.result.status===f));$("historyRows").replaceChildren(...(filtered.length?filtered.map(r=>rowFor(r,true)):[empty("No scans found","")]));$("clearHistory").disabled=!all.length}
async function analytics(){const all=await records(), classified=all.filter(r=>r.result.status==="classified"), counts=Object.keys(statusName).map(k=>[k,all.filter(r=>r.result.status===k).length]);$("aTotal").textContent=all.length;$("aClassified").textContent=classified.length;$("aWarnings").textContent=all.filter(r=>r.result.quality.warnings.length).length;$("aPlants").textContent=new Set(classified.map(r=>r.result.prediction?.plant).filter(Boolean)).size;const target=$("outcomeChart");target.replaceChildren();if(!all.length){target.append(empty("No scan data",""));return;}for(const [k,count] of counts){const wrap=node("div","outcome"),label=node("div","outcome-label"),bar=node("div","bar"),progress=node("progress");label.append(node("span","",statusName[k]),node("span","",String(count)));progress.max=all.length;progress.value=count;progress.setAttribute("aria-label",statusName[k]);bar.append(progress);wrap.append(label,bar);target.append(wrap);}}
function catalog(){const q=$("catalogSearch").value.trim().toLowerCase(),plant=$("plantFilter").value,health=$("healthFilter").value;let n=0;document.querySelectorAll(".catalog-card").forEach(card=>{const show=card.dataset.search.includes(q)&&(!plant||card.dataset.plant===plant)&&(!health||card.dataset.healthy===health);card.hidden=!show;n+=Number(show);});$("catalogCount").textContent=n+" categories";$("catalogEmpty").hidden=n!==0;}
function scanSetup(){
 let file=null, previewURL=null, stream=null, busy=false, cameraRequest=0;
 const setMessage=msg=>$("scanMessage").textContent=msg;
 function stopCamera(){cameraRequest++;stream?.getTracks().forEach(t=>t.stop());stream=null;$("camera").srcObject=null;$("cameraWrap").hidden=true;}
 function remove(){if(busy)return;file=null;if(previewURL)URL.revokeObjectURL(previewURL);previewURL=null;$("preview").removeAttribute("src");$("fileInput").value="";$("previewWrap").hidden=true;$("dropzone").hidden=false;$("analyze").disabled=true;setMessage("");$("result").className="empty";$("result").replaceChildren(node("h3","","No image analyzed"));}
 function selectFile(selected){if(busy||!selected)return;if(!["image/jpeg","image/png","image/webp"].includes(selected.type)){setMessage("Please select a JPEG, PNG or WEBP image.");return;}if(selected.size>8*1024*1024||selected.size===0){setMessage("Choose a non-empty image up to 8 MB.");return;}stopCamera();if(previewURL)URL.revokeObjectURL(previewURL);file=selected;previewURL=URL.createObjectURL(file);$("preview").src=previewURL;$("fileName").textContent=file.name;$("previewWrap").hidden=false;$("dropzone").hidden=true;$("analyze").disabled=false;setMessage("");$("result").className="empty";$("result").replaceChildren(node("p","muted","Ready to analyze"));}
 $("browseFile").onclick=e=>{e.stopPropagation();$("fileInput").click()};
 $("dropzone").onclick=()=>$("fileInput").click();
 $("dropzone").onkeydown=e=>{if(e.target===$("dropzone")&&(e.key==="Enter"||e.key===" ")){e.preventDefault();$("fileInput").click();}};
 $("fileInput").onchange=e=>selectFile(e.target.files[0]);
 $("dropzone").ondragover=e=>{e.preventDefault();$("dropzone").classList.add("dragging")};
 $("dropzone").ondragleave=()=>$("dropzone").classList.remove("dragging");
 $("dropzone").ondrop=e=>{e.preventDefault();$("dropzone").classList.remove("dragging");selectFile(e.dataTransfer.files[0])};
 $("removeFile").onclick=remove;$("closeCamera").onclick=stopCamera;
 $("openCamera").onclick=async()=>{if(busy)return;if(!navigator.mediaDevices?.getUserMedia){setMessage("Camera access requires HTTPS or localhost.");return;}stopCamera();const request=++cameraRequest;try{const next=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"},width:{ideal:1280}},audio:false});if(request!==cameraRequest){next.getTracks().forEach(t=>t.stop());return;}stream=next;$("camera").srcObject=stream;$("cameraWrap").hidden=false;setMessage("");}catch{setMessage("Camera unavailable. Check your camera permission or upload a file.");}};
 $("capture").onclick=()=>{const v=$("camera");if(!v.videoWidth){setMessage("Wait for the camera preview.");return;}const canvas=document.createElement("canvas");canvas.width=v.videoWidth;canvas.height=v.videoHeight;canvas.getContext("2d").drawImage(v,0,0);canvas.toBlob(blob=>{if(blob)selectFile(new File([blob],"camera-"+Date.now()+".jpg",{type:"image/jpeg"}));},"image/jpeg",.9);};
 window.addEventListener("pagehide",()=>{stopCamera();if(previewURL)URL.revokeObjectURL(previewURL)});
 function showResult(r){
  const root=$("result"),p=r.prediction;root.className="result-box";root.replaceChildren();
  const kind=p?(p.healthy?"healthy":"condition"):"caution";
  const resultCard=node("div","prediction-card "+kind),heading=node("div","prediction-heading"),mark=node("span","prediction-icon");
  mark.append(icon(p?.healthy?"check":p?"alert":"scan"));const title=node("div","prediction-title");
  title.append(node("span","prediction-label",p?(p.healthy?"Healthy prediction":"Potential condition"):statusName[r.status]||"Scan result"),node("h3","",p?p.plant+" · "+p.condition:r.status==="uncertain"?"Prediction uncertain":r.status==="retake"?"Retake recommended":"Image validated"));heading.append(mark,title);resultCard.append(heading);
  if(p){const confidence=node("div","prediction-confidence");confidence.append(node("span","","Model confidence"),node("strong","",percent(p.confidence)));resultCard.append(confidence,scoreBar(p.confidence,"Model confidence"));}
  resultCard.append(node("p","prediction-note",r.message));root.append(resultCard);
  if(r.alternatives?.length){const section=node("div","score-section");section.append(node("h3","","Model scores"));for(const a of r.alternatives){const row=node("div","score-row"),label=node("div","score-label");label.append(node("span","",a.plant+" · "+a.condition),node("strong","",percent(a.confidence)));row.append(label,scoreBar(a.confidence,a.plant+" "+a.condition));section.append(row);}root.append(section);}
  if(p?.guidance){const guide=node("section","care-guide");guide.append(node("h3","","Reference guidance"),node("small","muted","Typical signs · not detected symptoms"),node("p","",p.guidance.symptoms),node("strong","","Suggested care"),node("p","",p.guidance.care));if(p.guidance.source){const ref=node("a","text-link","Read reference ↗");ref.href=p.guidance.source;ref.target="_blank";ref.rel="noopener noreferrer";guide.append(ref);}root.append(guide);}
  const q=r.quality,details=node("details","quality-details"),summary=node("summary","",q.warnings.length?"Image quality · warnings":"Image quality · passed"),grid=node("div","quality-list");
  for(const [label,v] of [["Resolution",q.width+" × "+q.height],["File format",q.format],["Brightness",q.brightness+" / 255"],["Focus heuristic",String(q.sharpness)]]){const box=node("div","");box.append(node("span","muted",label),node("strong","",v));grid.append(box);}details.append(summary,grid,node("p","muted","Quality checks do not verify leaf presence."));root.append(details);
  if(q.warnings.length){details.open=true;const warn=node("div","notice");const ul=node("ul","");q.warnings.forEach(w=>ul.append(node("li","",w)));warn.append(ul);root.append(warn);}
 }
 function scoreBar(value,label){const wrap=node("div","score-meter"),progress=node("progress");progress.max=100;progress.value=Math.max(0,Math.min(100,Number(value)*100));progress.setAttribute("aria-label",label);wrap.append(progress);return wrap;}
 $("analyze").onclick=async()=>{if(!file||busy)return;busy=true;const originalText=$("analyze").textContent;const btn=$("analyze");btn.disabled=true;btn.textContent="Processing…";$("openCamera").disabled=true;$("removeFile").disabled=true;setMessage("");try{stopCamera();const form=new FormData();form.append("image",file);const res=await fetch("/api/scan",{method:"POST",body:form});const r=await res.json();if(!res.ok)throw new Error(r.error||"Unable to process image");showResult(r);const record={id:crypto.randomUUID?.()||String(Date.now())+"-"+Math.random(),created:Date.now(),name:file.name,result:r};try{await storeOp("readwrite",s=>s.put(record));setMessage("Scan saved to this browser.");}catch{setMessage("Result complete; browser history could not be saved.");}const actions=node("div","report-button-row");const report=node("button","button outline","Print / PDF");report.onclick=()=>reportScan(record);const download=node("button","button","Download report");download.onclick=()=>downloadReport(record);actions.append(report,download);$("result").append(actions);}catch(err){setMessage(err.message||"Scan failed. Try again.");$("result").className="empty";$("result").replaceChildren(node("h3","","Could not analyze image"));}finally{busy=false;btn.disabled=!file;btn.textContent=originalText.trim();$("openCamera").disabled=false;$("removeFile").disabled=false}};
}
const page=document.body.dataset.page;
const storageFailure=()=>errorToast("Browser storage is unavailable. Scans may not be retained.");
if(page==="dashboard")dashboard().catch(storageFailure);
if(page==="scan")scanSetup();
if(page==="library"){["catalogSearch","plantFilter","healthFilter"].forEach(id=>$(id).addEventListener(id==="catalogSearch"?"input":"change",catalog));catalog();}
if(page==="history"){renderHistory().catch(storageFailure);$("historySearch").oninput=()=>renderHistory().catch(storageFailure);$("statusFilter").onchange=()=>renderHistory().catch(storageFailure);$("clearHistory").onclick=async()=>{if(confirm("Remove all scan history from this browser?")){try{await storeOp("readwrite",s=>s.clear());await renderHistory();}catch{storageFailure()}}};}
if(page==="analytics")analytics().catch(storageFailure);
