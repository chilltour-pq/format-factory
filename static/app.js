"use strict";
const THEMES={
 "霧玫瑰":{bg:"#F4F0EB",side:"#E7E0D7",panel:"#FBF9F6",line:"#DDD4C9",ink:"#463F3A",mute:"#6F6660",accent:"#B0908B","accent-d":"#94736E",soft:"#EADBD7",accentText:"#7D5651",drop:"#F7F3EE",dropLine:"#C8B6A0",btnInk:"#fff",okBg:"#E2E8DC",okInk:"#5F7056",field:"#fff"},
 "奶茶杏":{bg:"#F5F0E8",side:"#EADFD0",panel:"#FCF9F4",line:"#E0D3C1",ink:"#4A4038",mute:"#75685B",accent:"#B89470","accent-d":"#9C7A58",soft:"#EFE2D2",accentText:"#7E6040",drop:"#F8F2EA",dropLine:"#CDB79B",btnInk:"#fff",okBg:"#E2E8DC",okInk:"#5F7056",field:"#fff"},
 "橄欖綠":{bg:"#F2F1EA",side:"#E2E3D6",panel:"#F9F9F4",line:"#D9DACB",ink:"#3F4238",mute:"#666A5C",accent:"#7F8B6A","accent-d":"#677256",soft:"#E2E6D8",accentText:"#4F5A3F",drop:"#F4F4EC",dropLine:"#B9BEA6",btnInk:"#fff",okBg:"#E2E8DC",okInk:"#5F7056",field:"#fff"},
 "霧藍":{bg:"#EEF1F3",side:"#DDE3E8",panel:"#F8FAFB",line:"#D3DAE0",ink:"#3A4048",mute:"#616973",accent:"#7E95A8","accent-d":"#647B8F",soft:"#DDE5EC",accentText:"#4A6074",drop:"#F1F4F6",dropLine:"#AFBDC9",btnInk:"#fff",okBg:"#DFE8E2",okInk:"#55705E",field:"#fff"},
 "灰紫":{bg:"#F1EEF1",side:"#E2DCE3",panel:"#FAF8FA",line:"#D9D1DA",ink:"#433D45",mute:"#6C6470",accent:"#9A8AA0","accent-d":"#7F6F86",soft:"#E6DEE8",accentText:"#655669",drop:"#F5F2F5",dropLine:"#BFB2C3",btnInk:"#fff",okBg:"#E2E8DC",okInk:"#5F7056",field:"#fff"},
 "黑金":{bg:"#1C1B19",side:"#23211D",panel:"#2A2823",line:"#3A362F",ink:"#EDE6D8",mute:"#A79F90",accent:"#C6A664","accent-d":"#D8BC7E",soft:"#3A3225",accentText:"#D8BC7E",drop:"#23211D",dropLine:"#6B5D3F",btnInk:"#1C1B19",okBg:"#2F3A2B",okInk:"#9DB08A",errBg:"#3F2A27",errInk:"#E09A90",field:"#23211D"}
};
const CATS={doc:"文檔",img:"圖片",social:"社群素材",vid:"影片／音訊",pdf:"PDF 工具箱",auto:"自動化與整理"};
const SUBS={doc:["Office 轉 PDF","Word","Excel","PPT","PDF 轉換","辦公工具","辨識與語音"],pdf:["壓縮","頁面","加工","安全"],vid:["轉檔","剪輯","音訊","字幕"]};
let ENV=null,cur="pdf",tool=null,files=[],page=null,ASSETS=[];
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const human=n=>n<1024?n+" B":n<1048576?(n/1024).toFixed(1)+" KB":n<1073741824?(n/1048576).toFixed(1)+" MB":(n/1073741824).toFixed(2)+" GB";
async function api(url,opt={}){const r=await fetch(url,opt);let j=null;try{j=await r.json()}catch(e){}
  if(!r.ok){if(j&&j.code==="need_activation")showActivation();if(j&&j.code==="need_pair")showPair();throw new Error((j&&j.error)||"失敗")}return j}
const post=(url,body)=>api(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body||{})});

function applyTheme(name){const t=THEMES[name]||THEMES["霧玫瑰"];for(const[k,v]of Object.entries(t))document.documentElement.style.setProperty("--"+k,v);
  $("#themeName").textContent=name;
  $("#swatches").innerHTML=Object.keys(THEMES).map(k=>`<button class="sw ${k===name?"on":""}" title="${k}" aria-label="${k}" style="background:${THEMES[k].accent}" onclick="setTheme('${k}')"></button>`).join("");
  try{localStorage.setItem("ff_theme",name)}catch(e){}}
async function setTheme(n){applyTheme(n);try{await post("/api/settings",{theme:n})}catch(e){}}

async function init(){
  try{applyTheme(localStorage.getItem("ff_theme")||"霧玫瑰")}catch(e){applyTheme("霧玫瑰")}
  ENV=await api("/api/env");
  applyTheme(ENV.settings.theme);
  $("#outdir").textContent=ENV.settings.output_dir;
  if(ENV.need_pair){showPair();return}
  if(!ENV.activated){showActivation();return}
  banners();renderCats();renderGrid();poll();loadAssets();
  api("/api/update-check").then(u=>{if(u.update){const b=document.createElement("div");b.className="banner";
    b.innerHTML=`有新版本 ${esc(u.latest)}（目前 ${esc(u.current)}）<a href="${esc(u.url)}" target="_blank">前往下載</a>`;$("#banners").prepend(b)}}).catch(()=>{});
}
function banners(){let b="";
  if(!ENV.soffice)b+=`<div class="banner">Office 轉換元件沒有找到，Word／Excel／PPT 相關功能暫時不能用。請重新安裝轉檔工廠。</div>`;
  if(!ENV.ffmpeg)b+=`<div class="banner">影片引擎沒有找到，影片相關功能暫時不能用。請重新安裝轉檔工廠。</div>`;
  $("#banners").innerHTML=b}
function renderCats(){const q=$("#q").value.trim();
  $("#cats").innerHTML=Object.entries(CATS).map(([k,v])=>`<div class="cat ${k===cur&&!q&&!page?"on":""}" onclick="pickCat('${k}')">${v}<span>${ENV.tools.filter(t=>t.cat===k).length}</span></div>`).join("");
  document.querySelectorAll(".cat[data-page]").forEach(e=>e.classList.toggle("on",e.dataset.page===page))}
function pickCat(k){cur=k;page=null;$("#q").value="";$("#pageView").style.display="none";$("#toolsView").style.display="";renderCats();renderGrid()}
$("#q").oninput=()=>{page=null;$("#pageView").style.display="none";$("#toolsView").style.display="";renderCats();renderGrid()};
function card(t){const dis=t.needs==="soffice"&&!ENV.soffice;
  return `<button class="tool ${tool&&tool.id===t.id?"on":""} ${dis?"dis":""}" onclick="openTool('${t.id}')">
   ${t.star?'<span class="badge star">推薦</span>':t.new?'<span class="badge new">新</span>':""}<div class="ic">${t.icon}</div><b>${esc(t.name)}</b><p>${esc(t.desc)}</p></button>`}
function renderGrid(){const q=$("#q").value.trim().toLowerCase();
  if(q){const list=ENV.tools.filter(t=>(t.name+t.desc+(t.accept||[]).join(" ")+(t.sub||"")).toLowerCase().includes(q));
    $("#catTitle").textContent=`搜尋「${$("#q").value}」`;$("#grid").innerHTML=list.length?`<div class="grid">${list.map(card).join("")}</div>`:'<div class="empty">找不到這個功能。</div>';return}
  $("#catTitle").textContent=CATS[cur];const list=ENV.tools.filter(t=>t.cat===cur);
  const subs=SUBS[cur];
  if(subs)$("#grid").innerHTML=subs.map(s=>{const l=list.filter(t=>t.sub===s);return l.length?`<h3 class="sub">${s}</h3><div class="grid">${l.map(card).join("")}</div>`:""}).join("");
  else $("#grid").innerHTML=`<div class="grid">${list.map(card).join("")}</div>`}

// ---------------- 工具面板
const ext=f=>f.name.split(".").pop().toLowerCase();
const accepts=f=>tool&&(tool.accept.includes("*")||tool.accept.includes(ext(f)));
function openTool(id){const t=ENV.tools.find(x=>x.id===id);if(t.page){showPage(t.page);return}
  tool=t;files=files.filter(accepts);
  $("#wIc").textContent=t.icon;$("#wName").textContent=t.name;
  $("#dropCol").style.display=t.nofiles?"none":"";
  $("#accept").textContent=t.accept.includes("*")?"任何檔案都可以":"可放："+t.accept.map(a=>a.toUpperCase()).join("、");
  $("#picker").accept=t.accept.includes("*")?"":t.accept.map(a=>"."+a).join(",");
  renderOpts();renderFiles();renderGrid();$("#work").classList.add("show");
  $("#work").scrollIntoView({behavior:"smooth",block:"nearest"})}
function closeTool(){tool=null;$("#work").classList.remove("show");renderGrid()}
function optHTML(o){const id="o_"+o.key,dv=o.default??"";
  if(o.type==="checkbox")return `<div class="opt chk" data-show="${o.show||""}"><label><input type="checkbox" id="${id}" ${dv?"checked":""}> ${esc(o.label)}</label></div>`;
  let h;
  if(o.type==="select")h=`<select id="${id}">${o.choices.map(([v,l])=>`<option value="${esc(v)}" ${String(v)===String(dv)?"selected":""}>${esc(l)}</option>`).join("")}</select>`;
  else if(o.type==="asset"){const list=ASSETS.filter(a=>a.kind===o.kind);
    h=`<div class="asset-row"><select id="${id}"><option value="">${list.length?"不使用／從我的素材選…":"（我的素材裡還沒有）"}</option>${list.map((a,i)=>`<option value="${esc(a.id)}" ${i===0&&!/可不選/.test(o.label)?"selected":""}>${esc(a.name)}${a.shared?"（共用）":""}</option>`).join("")}</select>
      <label class="btn light sm" style="cursor:pointer;white-space:nowrap">上傳<input type="file" hidden id="x_${o.key}" accept="${o.accept.map(a=>"."+a).join(",")}" onchange="pickedExtra('${o.key}',this)"></label></div><div class="muted" id="xn_${o.key}"></div>`}
  else if(o.type==="textarea")h=`<textarea id="${id}" rows="4" placeholder="${esc(o.placeholder||"")}">${esc(dv)}</textarea>`;
  else h=`<input type="${o.type}" id="${id}" value="${esc(dv)}" placeholder="${esc(o.placeholder||"")}" ${o.min!=null?`min="${o.min}"`:""} ${o.max!=null?`max="${o.max}"`:""} ${o.step?`step="${o.step}"`:""}>`;
  return `<div class="opt" data-show="${o.show||""}"><label for="${id}">${esc(o.label)}</label>${h}</div>`}
function renderOpts(){const basic=tool.opts.filter(o=>!o.adv),adv=tool.opts.filter(o=>o.adv);
  let h=basic.map(optHTML).join("");
  if(adv.length)h+=`<div class="adv-toggle" onclick="this.nextElementSibling.classList.toggle('open');this.textContent=this.nextElementSibling.classList.contains('open')?'▾ 進階設定':'▸ 進階設定'">▸ 進階設定</div><div class="adv">${adv.map(optHTML).join("")}</div>`;
  if(!tool.opts.length)h=`<div class="noopt">${tool.nofiles?"":"這個功能不用設定，放檔案後直接按開始。"}</div>`;
  $("#opts").innerHTML=h;$("#opts").querySelectorAll("select").forEach(s=>s.addEventListener("change",applyShow));applyShow();updateGo()}
function applyShow(){$("#opts").querySelectorAll(".opt").forEach(d=>{const s=d.dataset.show;if(!s)return;const[k,v]=s.split("=");const el=$("#o_"+k);d.style.display=el&&el.value===v?"":"none"})}
const EXTRA={};
function pickedExtra(k,inp){EXTRA[k]=inp.files[0];$("#xn_"+k).textContent=inp.files[0]?"這次使用："+inp.files[0].name:"";$("#o_"+k).value=""}
function addFiles(list){const bad=[];for(const f of list){if(accepts(f))files.push(f);else bad.push(f.name)}
  if(bad.length)alert("這些檔案這個功能不能處理，已略過：\n"+bad.join("\n"));renderFiles()}
function renderFiles(){const ord=tool&&tool.multi;
  $("#files").innerHTML=files.map((f,i)=>`<li draggable="${!!ord}" data-i="${i}">${ord?'<span class="grip" title="拖拉調整順序">⠿</span>':""}<span class="n">${i+1}</span>
   <span class="fn" title="${esc(f.name)}">${esc(f.name)}</span><span class="sz">${human(f.size)}</span>
   ${ord?`<button onclick="mv(${i},-1)" aria-label="往上">▲</button><button onclick="mv(${i},1)" aria-label="往下">▼</button>`:""}<button onclick="rm(${i})" aria-label="移除">✕</button></li>`).join("");
  if(ord)dragSort();updateGo()}
function updateGo(){if(!tool)return;const g=$("#go");
  if(tool.nofiles){g.disabled=false;g.textContent="產生";return}
  g.disabled=!files.length;
  g.textContent=!files.length?"開始":tool.multi?`開始（${files.length} 個檔案合成一份）`:`開始（${files.length} 個檔案）`}
function mv(i,d){const j=i+d;if(j<0||j>=files.length)return;[files[i],files[j]]=[files[j],files[i]];renderFiles()}
function rm(i){files.splice(i,1);renderFiles()}
function dragSort(){let from=null;$("#files").querySelectorAll("li").forEach(li=>{
  li.ondragstart=e=>{from=+li.dataset.i;e.dataTransfer.effectAllowed="move"};li.ondragover=e=>e.preventDefault();
  li.ondrop=e=>{e.preventDefault();e.stopPropagation();const to=+li.dataset.i;if(from==null||from===to)return;const[x]=files.splice(from,1);files.splice(to,0,x);renderFiles()}})}
const drop=$("#drop");drop.onclick=()=>$("#picker").click();
$("#picker").onchange=e=>{addFiles(e.target.files);e.target.value=""};
["dragenter","dragover"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add("over")}));
["dragleave","drop"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove("over")}));
drop.addEventListener("drop",e=>addFiles(e.dataTransfer.files));
window.addEventListener("dragover",e=>e.preventDefault());window.addEventListener("drop",e=>e.preventDefault());

function collectOpts(t,fd){t.opts.forEach(o=>{const el=$("#o_"+o.key);if(!el)return;fd.append("opt_"+o.key,o.type==="checkbox"?(el.checked?"1":"0"):el.value)})}
async function start(){
  if(tool.model&&!ENV.models[tool.model].ready){if(!await ensureModel(tool.model))return}
  const fd=new FormData();fd.append("tool",tool.id);files.forEach(f=>fd.append("files",f,f.name));collectOpts(tool,fd);
  for(const[k,f]of Object.entries(EXTRA))if(f&&tool.opts.some(o=>o.key===k))fd.append("extra_"+k,f,f.name);
  const g=$("#go");g.disabled=true;g.textContent="上傳中…";
  try{await api("/api/jobs",{method:"POST",body:fd});files=[];renderFiles();poll()}catch(e){alert(e.message);updateGo()}}

// ---------------- 模型下載
function ensureModel(name){const m=ENV.models[name];return new Promise(res=>{
  $("#overlay").innerHTML=`<div class="overlay"><div class="box"><h2>第一次使用要下載${esc(m.label)}</h2>
   <p class="muted">大約 ${m.size_mb} MB，只要下載一次，之後不用網路也能用。<br>會用到的功能：${esc(m.used_by)}</p>
   <div class="bar" style="margin:16px 0"><i id="mbar" style="width:0%"></i></div><div class="msg" id="mmsg"></div>
   <div class="row" style="margin-top:14px"><button class="btn" id="mgo">開始下載</button><button class="btn light" id="mno">先不要</button></div></div></div>`;
  $("#mno").onclick=()=>{$("#overlay").innerHTML="";res(false)};
  $("#mgo").onclick=async()=>{$("#mgo").disabled=true;await post(`/api/models/${name}/download`);
    const tick=async()=>{const s=(await api("/api/models"))[name];ENV.models[name]=s;const p=s.progress||{};
      $("#mbar").style.width=Math.round((p.frac||0)*100)+"%";$("#mmsg").textContent=p.state==="error"?p.msg:`下載中 ${Math.round((p.frac||0)*100)}%`;
      if(s.ready){$("#overlay").innerHTML="";res(true)}else if(p.state==="error"){$("#mgo").disabled=false;$("#mgo").textContent="再試一次"}else setTimeout(tick,800)};tick()}})}

// ---------------- 處理紀錄
let timer=null;
async function poll(){clearTimeout(timer);let jobs=[];try{jobs=await api("/api/jobs")}catch(e){return}
  const L={queued:"排隊中",running:"處理中",done:"完成",error:"失敗",need_password:"需要密碼",need_model:"需要下載"};
  $("#jobs").innerHTML=jobs.length?jobs.map(j=>`<div class="job"><div class="job-top"><span class="t">${esc(j.tool)}</span><span class="f">${esc(j.files.join("、"))}</span><span class="st ${j.status}">${L[j.status]}</span></div>
   ${j.status==="running"||j.status==="queued"?`<div class="bar"><i style="width:${Math.round(j.progress*100)}%"></i></div>`:""}
   <div class="msg ${j.status==="error"?"error":""}">${esc(j.msg||"")}</div>
   ${j.status==="need_password"?`<div class="inline"><input type="password" id="pw_${j.id}" placeholder="輸入 PDF 密碼"><button class="btn sm" onclick="retryPw('${j.id}')">繼續</button></div>`:""}
   ${j.status==="need_model"?`<div class="inline"><button class="btn sm" onclick="retryModel('${j.id}','${j.model}')">下載並繼續</button></div>`:""}
   ${(j.notes||[]).map(n=>`<div class="note">✓ ${esc(n)}</div>`).join("")}
   ${j.outputs.length?`<div class="outs">${j.outputs.map((o,i)=>`<a href="/api/download/${j.id}/${i}">⬇ ${esc(o.name)}${o.dir?"（zip）":""} · ${human(o.size)}</a>`).join("")}${ENV.local?`<a onclick='openFolder(${JSON.stringify(j.outputs[0].path)})'>📂 在資料夾中顯示</a>`:""}</div>`:""}
  </div>`).join(""):'<div class="empty">還沒有處理紀錄。</div>';
  if(jobs.some(j=>j.status==="running"||j.status==="queued"))timer=setTimeout(poll,700)}
async function retryPw(id){await post(`/api/jobs/${id}/retry`,{password:$("#pw_"+id).value});poll()}
async function retryModel(id,m){if(await ensureModel(m)){await post(`/api/jobs/${id}/retry`,{});poll()}}
async function openFolder(p){try{await post("/api/open",{path:p||null})}catch(e){}}
async function clearJobs(){await post("/api/clear");poll()}

// ---------------- 頁面：我的素材、設定、手機、自動資料夾
async function loadAssets(){try{ASSETS=await api("/api/assets")}catch(e){ASSETS=[]}}
function showPage(p){page=p;closeTool();$("#toolsView").style.display="none";const v=$("#pageView");v.style.display="";renderCats();
  ({assets:pageAssets,settings:pageSettings,phone:pagePhone,watch:pageWatch})[p](v)}
let assetKind="logo";
async function pageAssets(v){await loadAssets();const K=ENV.asset_kinds;const list=ASSETS.filter(a=>a.kind===assetKind);
  const img=n=>/\.(png|jpe?g|webp|gif|svg)$/i.test(n);
  v.innerHTML=`<h2>我的素材</h2><p class="muted">Logo、印章、簽名、片頭片尾、背景音樂放在這裡，各功能都能直接選用。</p>
  <div class="tabs">${Object.entries(K).map(([k,l])=>`<span class="${k===assetKind?"on":""}" onclick="assetKind='${k}';pageAssets($('#pageView'))">${l}</span>`).join("")}</div>
  <div class="card"><div class="row"><label class="btn sm" style="cursor:pointer">上傳${K[assetKind]}<input type="file" hidden multiple onchange="uploadAssets(this)"></label></div>
  <div class="assets" style="margin-top:14px">${list.map(a=>`<div class="asset"><div class="thumb" style="${img(a.name)?`background-image:url('/api/assets/file?id=${encodeURIComponent(a.id)}')`:""}">${img(a.name)?"":esc(a.name.split(".").pop().toUpperCase())}</div>
   <div class="nm" title="${esc(a.name)}">${esc(a.name)}</div><div class="muted">${a.shared?"共用":human(a.size)}</div>${a.shared?"":`<button class="del" onclick="delAsset('${esc(a.id)}')" aria-label="刪除">✕</button>`}</div>`).join("")||'<div class="empty">還沒有素材。</div>'}</div></div>
  <div class="card"><h3>分享給同事</h3><p class="muted">方法一：匯出「素材包」傳給同事，同事按「匯入素材包」。<br>方法二：設一個共用資料夾（Google Drive 或 NAS 同步資料夾），裡面的素材大家都看得到。</p>
   <div class="row"><a class="btn light sm" href="/api/assets/export">匯出素材包</a><label class="btn light sm" style="cursor:pointer">匯入素材包<input type="file" hidden accept=".ffpack,.zip" onchange="importPack(this)"></label></div>
   <div class="opt" style="margin-top:14px"><label>共用資料夾位置（貼上資料夾路徑，留空＝不用）</label><div class="row"><input type="text" id="sharedDir" value="${esc(ENV.settings.shared_assets_dir)}" style="flex:1"><button class="btn sm" onclick="saveShared()">儲存</button></div>
   <div class="muted">共用資料夾裡要照分類建子資料夾：${Object.keys(K).join("、")}</div></div></div>`}
async function uploadAssets(inp){const fd=new FormData();fd.append("kind",assetKind);[...inp.files].forEach(f=>fd.append("files",f,f.name));await api("/api/assets",{method:"POST",body:fd});pageAssets($("#pageView"))}
async function delAsset(id){if(!confirm("確定刪除這個素材？"))return;await post("/api/assets/delete",{id});pageAssets($("#pageView"))}
async function importPack(inp){const fd=new FormData();fd.append("file",inp.files[0]);const r=await api("/api/assets/import",{method:"POST",body:fd});alert(`已匯入 ${r.count} 個素材`);pageAssets($("#pageView"))}
async function saveShared(){ENV.settings=await post("/api/settings",{shared_assets_dir:$("#sharedDir").value.trim()});pageAssets($("#pageView"))}
async function pageSettings(v){
  v.innerHTML=`<h2>設定</h2>
  <div class="card"><h3>轉好的檔案放在哪裡</h3><div class="row"><input type="text" id="outDirIn" value="${esc(ENV.settings.output_dir)}" style="flex:1"><button class="btn sm" onclick="saveOut()">儲存</button></div></div>
  <div class="card"><h3>主題色</h3><div class="row">${Object.keys(THEMES).map(k=>`<button class="btn sm ${k===ENV.settings.theme?"":"light"}" onclick="setTheme('${k}');ENV.settings.theme='${k}';pageSettings($('#pageView'))">${k}</button>`).join("")}</div></div>
  <div class="card"><h3>關於</h3><div class="muted">轉檔工廠 版本 ${esc(ENV.version)}</div>
   <div class="muted" style="margin-top:10px">已下載的模型：${Object.values(ENV.models).filter(m=>m.ready).map(m=>m.label).join("、")||"無"}</div></div>
  ${ENV.admin?`<div class="card"><h3>授權產生器（管理員）</h3><p class="muted">同事傳來機器碼後，在這裡產生激活碼回傳給他。激活碼綁定那台電腦、永久有效。</p>
   <div class="row"><input type="text" id="admName" placeholder="同事名字" style="max-width:160px"><input type="text" id="admMc" placeholder="機器碼，例如 A1B2-C3D4-E5F6-7890" style="flex:1"><button class="btn sm" onclick="issue()">產生</button></div>
   <div id="admOut" style="margin-top:10px"></div><div id="admLog" style="margin-top:14px"></div></div>`:""}`;
  if(ENV.admin)renderIssued(await api("/api/admin/issued"))}
async function saveOut(){try{ENV.settings=await post("/api/settings",{output_dir:$("#outDirIn").value.trim()});$("#outdir").textContent=ENV.settings.output_dir;alert("已儲存")}catch(e){alert(e.message)}}
async function issue(){try{const r=await post("/api/admin/issue",{name:$("#admName").value.trim(),machine:$("#admMc").value.trim()});
  $("#admOut").innerHTML=`<div class="muted">激活碼（複製傳給同事）：</div><div class="code">${esc(r.code)}</div><button class="btn sm light" style="margin-top:6px" onclick="navigator.clipboard.writeText('${esc(r.code)}');this.textContent='已複製'">複製</button>`;renderIssued(r.issued)}catch(e){alert(e.message)}}
function renderIssued(rows){if(!rows.length)return;$("#admLog").innerHTML=`<table class="t"><tr><th>日期</th><th>同事</th><th>機器碼</th></tr>${rows.map(r=>`<tr><td>${esc(r.date)}</td><td>${esc(r.name)}</td><td>${esc(r.machine)}</td></tr>`).join("")}</table>`}
async function pagePhone(v){const s=await api("/api/phone");
  v.innerHTML=`<h2>手機也能用</h2><div class="card"><p class="muted">打開後，手機連同一個 Wi-Fi，掃下面的 QR Code，輸入配對碼就能用。電腦上的轉檔工廠要開著。</p>
   <div class="row"><button class="btn ${s.enabled?"light":""}" onclick="togglePhone(${!s.enabled})">${s.enabled?"關閉手機連線":"打開手機連線"}</button></div>
   ${s.enabled?`<div class="row" style="margin-top:16px;align-items:flex-start;gap:24px"><img src="/api/phone/qr?t=${Date.now()}" width="180" height="180" alt="手機連線 QR Code" style="border-radius:10px;background:#fff;padding:6px">
   <div><div class="muted">網址</div><div class="code">${esc(s.url)}</div><div class="muted" style="margin-top:10px">配對碼</div><div class="code" style="font-size:26px;letter-spacing:6px">${esc(s.pin)}</div>
   <p class="muted">配對碼每次打開都會換新的。第一次打開時，電腦可能會問「是否允許連入」，請按允許。</p></div></div>`:""}</div>`}
async function togglePhone(on){try{await post("/api/phone",{enabled:on})}catch(e){alert(e.message)}pagePhone($("#pageView"))}
let watchEdit=null;
function pageWatch(v){const rules=ENV.settings.watch_rules||[];const usable=ENV.tools.filter(t=>!t.page&&!t.multi&&!t.nofiles);
  v.innerHTML=`<h2>自動轉檔資料夾</h2><p class="muted">把檔案丟進指定資料夾，就會自動處理。轉好的檔案放在那個資料夾裡的「轉好的」，原檔移到「_原始檔」。轉檔工廠要開著才會運作。</p>
  ${rules.map((r,i)=>{const t=ENV.tools.find(x=>x.id===r.tool);return `<div class="card"><div class="row"><b style="flex:1">${esc(t?t.name:r.tool)}</b>
   <label class="row muted"><input type="checkbox" ${r.enabled?"checked":""} onchange="toggleRule(${i},this.checked)"> 啟用</label><button class="btn light sm" onclick="delRule(${i})">刪除</button></div>
   <div class="muted" style="margin-top:6px">資料夾：${esc(r.folder)}</div>${ENV.local?`<a class="muted" style="cursor:pointer" onclick='openFolder(${JSON.stringify(r.folder)})'>📂 打開</a>`:""}</div>`}).join("")}
  <div class="card"><h3>新增規則</h3><div class="opt"><label>要監看的資料夾（貼上路徑）</label><input type="text" id="wFolder" placeholder="例如 /Users/你的名字/Desktop/丟這裡轉JPG"></div>
   <div class="opt"><label>要做什麼</label><select id="wTool" onchange="watchForm()">${usable.map(t=>`<option value="${t.id}">${esc(t.name)}</option>`).join("")}</select></div>
   <div id="wOpts"></div><button class="btn" onclick="addRule()">新增</button></div>`;watchForm()}
function watchForm(){const t=ENV.tools.find(x=>x.id===$("#wTool").value);watchEdit=t;$("#wOpts").innerHTML=t.opts.filter(o=>o.type!=="asset").map(optHTML).join("")}
async function saveRules(r){ENV.settings=await post("/api/settings",{watch_rules:r});pageWatch($("#pageView"))}
function addRule(){const f=$("#wFolder").value.trim();if(!f){alert("請填資料夾路徑");return}const opts={};
  watchEdit.opts.forEach(o=>{const el=$("#o_"+o.key);if(el)opts[o.key]=o.type==="checkbox"?el.checked:el.value});
  saveRules([...(ENV.settings.watch_rules||[]),{folder:f,tool:watchEdit.id,opts,enabled:true}])}
function toggleRule(i,on){const r=[...ENV.settings.watch_rules];r[i]={...r[i],enabled:on};saveRules(r)}
function delRule(i){const r=[...ENV.settings.watch_rules];r.splice(i,1);saveRules(r)}

// ---------------- 開通、配對
function showActivation(){$("#overlay").innerHTML=`<div class="overlay"><div class="box"><h2>開通轉檔工廠</h2>
  <p class="muted">請把下面的「機器碼」傳給管理員，拿到激活碼後貼在下方。激活碼只能用在這台電腦。</p>
  <div class="muted">這台電腦的機器碼</div><div class="row" style="margin:6px 0 16px"><div class="code" style="flex:1">${esc(ENV?ENV.machine:"")}</div>
  <button class="btn light sm" onclick="navigator.clipboard.writeText('${esc(ENV?ENV.machine:"")}');this.textContent='已複製'">複製</button></div>
  <div class="muted">激活碼</div><textarea id="actCode" rows="3" style="margin:6px 0 12px" placeholder="貼上激活碼"></textarea>
  <button class="btn" onclick="activate()">開通</button><div class="msg error" id="actErr"></div></div></div>`}
async function activate(){try{await post("/api/license",{code:$("#actCode").value});$("#overlay").innerHTML="";init()}catch(e){$("#actErr").textContent=e.message}}
function showPair(){$("#overlay").innerHTML=`<div class="overlay"><div class="box"><h2>手機連線</h2><p class="muted">請輸入電腦上「手機也能用」頁面顯示的 6 位數配對碼。</p>
  <input type="text" inputmode="numeric" id="pin" maxlength="6" style="font-size:24px;letter-spacing:6px;text-align:center;margin:10px 0"><button class="btn" onclick="doPair()">連線</button><div class="msg error" id="pinErr"></div></div></div>`}
async function doPair(){try{await post("/pair",{pin:$("#pin").value.trim()});$("#overlay").innerHTML="";init()}catch(e){$("#pinErr").textContent=e.message}}
init();
