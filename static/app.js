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
  if(ENV.local&&!window._inbox)window._inbox=setInterval(checkInbox,1500);
  api("/api/update-check").then(u=>{if(!u.update)return;window.UPD=u;const b=document.createElement("div");b.className="banner";b.id="updBanner";
    b.innerHTML=`🎉 有新版本 ${esc(u.latest)}（目前 ${esc(u.current)}）${u.auto?`<button class="btn sm" onclick="showUpdate()">立即更新</button>`:""}<a href="${esc(u.url)}" target="_blank">${u.auto?"看更新內容":"前往下載"}</a>`;$("#banners").prepend(b)}).catch(()=>{});
}
function showUpdate(){const u=window.UPD;
  $("#overlay").innerHTML=`<div class="overlay"><div class="box" style="max-width:560px"><h2>更新到 ${esc(u.latest)}</h2>
   <div class="muted" style="white-space:pre-wrap;max-height:220px;overflow:auto;line-height:1.7;margin:8px 0 14px">${esc(u.notes||"")}</div>
   <p class="muted">會下載約 ${u.size_mb} MB。下載時可以繼續用；下載完按「安裝」，程式會關掉、裝好後自動重新打開。設定、素材、配方、已下載的模型都會保留。</p>
   <div class="bar" style="margin:14px 0 6px"><i id="ubar" style="width:0%"></i></div><div class="msg" id="umsg"></div>
   <div class="row" style="margin-top:14px;gap:8px"><button class="btn" id="ugo" onclick="updGo()">開始下載</button><button class="btn light" onclick="$('#overlay').innerHTML=''">稍後再說</button></div></div></div>`;
  updPoll()}
async function updGo(){const g=$("#ugo");if(g.dataset.ready){g.disabled=true;$("#umsg").textContent="準備安裝…";
    try{await post("/api/update/install");$("#umsg").textContent="安裝中，程式會自動關閉再重新打開（約 1 分鐘）。"}catch(e){$("#umsg").textContent=e.message;g.disabled=false}return}
  try{await post("/api/update/start");g.disabled=true;g.textContent="下載中…";updPoll()}catch(e){$("#umsg").textContent=e.message}}
async function updPoll(){clearTimeout(window._updT);let s;try{s=await api("/api/update/status")}catch(e){return}
  const bar=$("#ubar"),m=$("#umsg"),g=$("#ugo");if(!bar)return;
  bar.style.width=Math.round((s.progress||0)*100)+"%";m.textContent=s.msg||"";
  if(s.status==="downloading"){g.disabled=true;g.textContent="下載中…";window._updT=setTimeout(updPoll,1000)}
  else if(s.status==="ready"){g.disabled=false;g.dataset.ready="1";g.textContent="安裝並重新打開"}
  else if(s.status==="error"){g.disabled=false;g.textContent="重新下載"}}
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
  if(page){page=null;$("#pageView").style.display="none";$("#toolsView").style.display="";cur=t.cat;renderCats();renderGrid()}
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
  else if(o.type==="recipe")h=`<select id="${id}">${(ENV.recipes||[]).map(r=>`<option>${esc(r.name)}</option>`).join("")}</select><a class="muted" style="cursor:pointer;display:inline-block;margin-top:6px" onclick="showPage('recipes')">✏️ 新增／修改配方</a>`;
  else if(o.type==="folder")h=`<div class="row" style="gap:6px"><input type="text" id="${id}" value="${esc(dv)}" placeholder="貼上資料夾路徑，或按右邊「選擇」" style="flex:1"><button class="btn light sm" type="button" onclick="pickFolder('${id}')">選擇</button></div>`;
  else if(o.type==="mask")h=`<button class="btn light sm" type="button" onclick="openMask('${o.key}')">🖌️ 塗抹要消除的地方</button><div class="muted" id="xn_${o.key}">先放一張照片，再按這裡塗抹。</div>`;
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
async function pickFolder(id){const r=await api("/api/pick-folder",{method:"POST"}).catch(()=>null);
  if(r&&r.path){$("#"+id).value=r.path}else{alert("請直接把資料夾路徑貼到框裡。\nMac：在 Finder 對資料夾按右鍵，按住 Option 鍵選「拷貝…為路徑名稱」。\nWindows：對資料夾按 Shift＋右鍵 →「複製路徑」。")}}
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
  const fd=new FormData();fd.append("tool",tool.id);files.forEach(f=>f.path?fd.append("paths",f.path):fd.append("files",f,f.name));collectOpts(tool,fd);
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
function showPage(p){page=p;closeTool();$("#opts").innerHTML="";$("#toolsView").style.display="none";const v=$("#pageView");v.style.display="";renderCats();
  ({assets:pageAssets,settings:pageSettings,phone:pagePhone,watch:pageWatch,annotate:pageAnnotate,recipes:pageRecipes,record:pageRecord})[p](v)}

/* ---------- 右鍵選單送來的檔案 ---------- */
let INB=[];
async function checkInbox(){let r;try{r=await api("/api/inbox")}catch(e){return}if(!r.length)return;
  INB=INB.concat(r);clearTimeout(window._inbT);window._inbT=setTimeout(showInbox,600)}
function showInbox(){const exts=[...new Set(INB.map(f=>ext(f)))];
  const ok=ENV.tools.filter(t=>!t.page&&!t.nofiles&&(t.accept.includes("*")||exts.every(e=>t.accept.includes(e))));
  $("#overlay").innerHTML=`<div class="overlay"><div class="box" style="max-width:640px"><h2>收到 ${INB.length} 個檔案，要做什麼？</h2>
   <p class="muted">${esc(INB.slice(0,4).map(f=>f.name).join("、"))}${INB.length>4?` 等 ${INB.length} 個`:""}</p>
   <input type="text" id="inbQ" placeholder="搜尋功能…" style="margin:8px 0">
   <div id="inbList" style="max-height:52vh;overflow:auto;display:grid;grid-template-columns:1fr 1fr;gap:8px"></div>
   <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn light" onclick="INB=[];$('#overlay').innerHTML=''">取消</button></div></div></div>`;
  const draw=()=>{const q=$("#inbQ").value.trim();$("#inbList").innerHTML=ok.filter(t=>!q||(t.name+t.desc).includes(q)).map(t=>
    `<div class="card" style="margin:0;padding:10px 12px;cursor:pointer" onclick="useInbox('${t.id}')"><b>${t.icon} ${esc(t.name)}</b><div class="muted" style="font-size:12px">${esc(t.desc||"")}</div></div>`).join("")||'<div class="muted">沒有適合的功能</div>'};
  $("#inbQ").oninput=draw;draw()}
function useInbox(id){$("#overlay").innerHTML="";page=null;$("#pageView").style.display="none";$("#toolsView").style.display="";
  const t=ENV.tools.find(x=>x.id===id);cur=t.cat;renderCats();openTool(id);files=INB.slice();INB=[];renderFiles()}

/* ---------- 懶人配方 ---------- */
let RED=null;
function stepName(st){const t=ENV.tools.find(x=>x.id===st.tool);return t?`${t.icon} ${t.name}`:st.tool}
function pageRecipes(v){const mine=(ENV.recipes||[]).filter(r=>!r.preset);
  v.innerHTML=`<h2>🧪 懶人配方</h2><p class="muted">把常做的幾個步驟存起來，之後在「懶人配方」功能放檔案、選配方，一次做完。上一步做出來的檔案會自動交給下一步。</p>
  ${(ENV.recipes||[]).map((r,i)=>`<div class="card"><div class="row"><b style="flex:1">${esc(r.name)}</b>${r.preset?'<span class="muted">內建</span>':""}
    <button class="btn light sm" onclick="editRecipe(${i},${!!r.preset})">${r.preset?"複製來改":"修改"}</button>${r.preset?"":`<button class="btn light sm" onclick="delRecipe(${i})">刪除</button>`}
    <button class="btn sm" onclick="runRecipe(${i})">使用</button></div>
    <div class="muted" style="margin-top:6px">${r.steps.map(stepName).map(esc).join("　→　")}</div></div>`).join("")}
  <button class="btn" onclick="editRecipe(-1)">＋ 新增配方</button><div id="rEdit"></div>`}
function runRecipe(i){page=null;$("#pageView").style.display="none";$("#toolsView").style.display="";cur="auto";renderCats();openTool("recipe_run");$("#o_recipe").value=ENV.recipes[i].name}
function editRecipe(i,copy){const r=i>=0?JSON.parse(JSON.stringify(ENV.recipes[i])):{name:"",steps:[]};
  RED={idx:(i>=0&&!copy)?i:-1,name:copy?r.name+"（我的）":r.name,steps:r.steps};drawRecipe()}
function drawRecipe(){const usable=ENV.tools.filter(t=>!t.page&&!t.nofiles&&t.id!=="recipe_run");
  $("#rEdit").innerHTML=`<div class="card" style="margin-top:14px"><h3>${RED.idx>=0?"修改配方":"新增配方"}</h3>
   <div class="opt"><label>配方名稱</label><input type="text" id="rName" value="${esc(RED.name)}" placeholder="例如：照片發 IG"></div>
   ${RED.steps.map((st,j)=>`<div class="row" style="gap:6px;margin:6px 0"><span class="n">${j+1}</span><span style="flex:1">${esc(stepName(st))}</span>
     <button class="btn light sm" onclick="mvStep(${j},-1)">▲</button><button class="btn light sm" onclick="mvStep(${j},1)">▼</button><button class="btn light sm" onclick="RED.steps.splice(${j},1);drawRecipe()">✕</button></div>`).join("")||'<div class="muted">還沒有步驟</div>'}
   <div class="card" style="background:transparent;margin-top:10px"><div class="opt"><label>加一個步驟</label><select id="rTool" onchange="rForm()">${usable.map(t=>`<option value="${t.id}">${t.icon} ${esc(t.name)}</option>`).join("")}</select></div>
    <div id="rOpts"></div><button class="btn light sm" onclick="addStep()">加入這個步驟</button></div>
   <div class="row" style="gap:8px;margin-top:12px"><button class="btn" onclick="saveRecipe()">儲存配方</button><button class="btn light" onclick="$('#rEdit').innerHTML=''">取消</button></div></div>`;
  rForm();$("#rName").oninput=e=>RED.name=e.target.value;$("#rEdit").scrollIntoView({behavior:"smooth"})}
function rForm(){const t=ENV.tools.find(x=>x.id===$("#rTool").value);$("#rOpts").innerHTML=t.opts.filter(o=>!["mask","recipe"].includes(o.type)).map(optHTML).join("")}
function addStep(){const t=ENV.tools.find(x=>x.id===$("#rTool").value);const opts={};
  t.opts.forEach(o=>{const el=$("#rOpts #o_"+o.key);if(el)opts[o.key]=o.type==="checkbox"?el.checked:el.value});RED.steps.push({tool:t.id,opts});drawRecipe()}
function mvStep(j,d){const k=j+d;if(k<0||k>=RED.steps.length)return;[RED.steps[j],RED.steps[k]]=[RED.steps[k],RED.steps[j]];drawRecipe()}
async function saveRecipe(){RED.name=$("#rName").value.trim();if(!RED.name){alert("請取個名字");return}if(!RED.steps.length){alert("至少要一個步驟");return}
  const mine=(ENV.recipes||[]).filter(r=>!r.preset);const npre=(ENV.recipes||[]).length-mine.length;
  if(RED.idx>=0)mine[RED.idx-npre]={name:RED.name,steps:RED.steps};else mine.push({name:RED.name,steps:RED.steps});
  ENV.recipes=await post("/api/recipes",{recipes:mine});pageRecipes($("#pageView"))}
async function delRecipe(i){if(!confirm("刪除這個配方？"))return;const npre=ENV.recipes.filter(r=>r.preset).length;
  const mine=ENV.recipes.filter(r=>!r.preset);mine.splice(i-npre,1);ENV.recipes=await post("/api/recipes",{recipes:mine});pageRecipes($("#pageView"))}

/* ---------- 螢幕錄影 ---------- */
async function pageRecord(v){const s=await api("/api/record");const mac=ENV.platform==="darwin";
  v.innerHTML=`<h2>⏺️ 螢幕錄影</h2><p class="muted">把整個螢幕錄成 MP4，適合做系統操作教學。按開始後可以把這個視窗縮小，錄完回來按「停止」。</p>
  <div class="card">${s.recording?`<div style="font-size:42px;font-weight:700;color:#e0315b">● <span id="recT">${fmtT(s.seconds)}</span></div><p class="muted">錄影中…</p>
     <button class="btn" onclick="recStop()">■ 停止並存檔</button>`:
    `<label class="row" style="gap:6px;margin-bottom:10px"><input type="checkbox" id="recMic" checked> 同時錄麥克風（講解用）</label>
     <div class="opt"><label>畫面流暢度</label><select id="recFps"><option value="30">一般（30 格）</option><option value="15">檔案小（15 格，適合操作教學）</option><option value="60">很順（60 格，電腦要夠力）</option></select></div>
     <button class="btn" onclick="recStart()">● 開始錄影（倒數 3 秒）</button>`}
   <div class="muted" id="recMsg" style="margin-top:10px">${esc(s.error||"")}</div></div>
  <div class="card"><h3>第一次使用</h3><p class="muted">${mac?"Mac 第一次錄會跳出「螢幕與系統錄音」權限：請到 系統設定 → 隱私權與安全性 → 螢幕與系統錄音，打開「轉檔工廠」，然後把轉檔工廠完全關掉再重開。要錄麥克風也要允許「麥克風」。<br>Mac 不能直接錄電腦本身播放的聲音，只能錄麥克風。":"Windows 不需要額外設定。錄的是主螢幕；只能錄麥克風，不包含電腦本身播放的聲音。"}</p></div>`;
  clearInterval(window._recI);if(s.recording)window._recI=setInterval(async()=>{const x=await api("/api/record");if(!x.recording){clearInterval(window._recI);pageRecord(v);return}const e=$("#recT");if(e)e.textContent=fmtT(x.seconds)},1000)}
function fmtT(s){return String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")}
async function recStart(){const b=event.target;for(let i=3;i>0;i--){b.textContent=`${i}…`;await new Promise(r=>setTimeout(r,1000))}
  try{const r=await post("/api/record",{action:"start",mic:$("#recMic").checked,fps:$("#recFps").value});pageRecord($("#pageView"))}
  catch(e){$("#recMsg").textContent=e.message;b.textContent="● 開始錄影（倒數 3 秒）"}}
async function recStop(){$("#recMsg").textContent="存檔中…";try{const r=await post("/api/record",{action:"stop"});clearInterval(window._recI);
  await pageRecord($("#pageView"));$("#recMsg").innerHTML=`✅ 已存好：${esc(r.name)}（${fmtT(r.seconds)}）　<a href="#" onclick='openFolder(${JSON.stringify(r.path)});return false'>打開資料夾</a>`}
  catch(e){$("#recMsg").textContent=e.message}}

/* ---------- 消除路人：塗抹遮罩 ---------- */
function loadImg(file){return new Promise((ok,bad)=>{const im=new Image();im.onload=()=>ok(im);im.onerror=bad;im.src=URL.createObjectURL(file)})}
async function openMask(key){
  if(!files.length){alert("請先放一張照片");return}
  const im=await loadImg(files[0]).catch(()=>null);if(!im){alert("這張照片在預覽裡打不開，請先轉成 JPG");return}
  const ov=document.createElement("div");ov.className="overlay show";ov.id="maskOv";
  ov.innerHTML=`<div class="modal" style="max-width:min(1100px,96vw);width:auto">
   <h3>把要消除的東西塗起來</h3><p class="muted">塗得比東西稍微大一點效果最好。</p>
   <div class="row" style="gap:10px;margin:8px 0;flex-wrap:wrap">筆刷大小 <input type="range" id="mkSize" min="5" max="150" value="40">
    <label><input type="radio" name="mkMode" value="draw" checked> 塗抹</label><label><input type="radio" name="mkMode" value="erase"> 橡皮擦</label>
    <button class="btn light sm" id="mkUndo">↶ 復原</button><button class="btn light sm" id="mkClear">全部清掉</button></div>
   <div style="position:relative;display:inline-block;max-width:100%;touch-action:none"><img id="mkImg" style="display:block;max-width:100%;max-height:68vh">
    <canvas id="mkCv" style="position:absolute;inset:0;width:100%;height:100%;cursor:crosshair"></canvas></div>
   <div class="row" style="justify-content:flex-end;gap:8px;margin-top:12px"><button class="btn light" id="mkCancel">取消</button><button class="btn" id="mkOk">用這個範圍</button></div></div>`;
  document.body.appendChild(ov);
  const img=$("#mkImg"),cv=$("#mkCv");img.src=im.src;cv.width=im.naturalWidth;cv.height=im.naturalHeight;
  const g=cv.getContext("2d");const hist=[];let down=false,last=null;
  const pt=e=>{const r=cv.getBoundingClientRect();return[(e.clientX-r.left)*cv.width/r.width,(e.clientY-r.top)*cv.height/r.height]};
  const brush=()=>+$("#mkSize").value*cv.width/cv.getBoundingClientRect().width;
  const line=(a,b)=>{g.globalCompositeOperation=document.querySelector("[name=mkMode]:checked").value==="erase"?"destination-out":"source-over";
    g.strokeStyle="rgba(255,40,80,.55)";g.lineCap=g.lineJoin="round";g.lineWidth=brush();g.beginPath();g.moveTo(...a);g.lineTo(...b);g.stroke()};
  cv.onpointerdown=e=>{down=true;cv.setPointerCapture(e.pointerId);hist.push(g.getImageData(0,0,cv.width,cv.height));if(hist.length>20)hist.shift();last=pt(e);line(last,last)};
  cv.onpointermove=e=>{if(!down)return;const p=pt(e);line(last,p);last=p};
  cv.onpointerup=()=>{down=false};
  $("#mkUndo").onclick=()=>{const h=hist.pop();if(h)g.putImageData(h,0,0)};
  $("#mkClear").onclick=()=>{hist.push(g.getImageData(0,0,cv.width,cv.height));g.clearRect(0,0,cv.width,cv.height)};
  $("#mkCancel").onclick=()=>ov.remove();
  $("#mkOk").onclick=()=>{const d=g.getImageData(0,0,cv.width,cv.height).data;let n=0;
    const m=document.createElement("canvas");m.width=cv.width;m.height=cv.height;const mg=m.getContext("2d");const md=mg.createImageData(cv.width,cv.height);
    for(let i=0;i<d.length;i+=4){const v=d[i+3]>20?255:0;if(v)n++;md.data[i]=md.data[i+1]=md.data[i+2]=v;md.data[i+3]=255}
    if(!n){alert("還沒塗到任何地方");return}
    mg.putImageData(md,0,0);m.toBlob(b=>{EXTRA[key]=new File([b],"mask.png",{type:"image/png"});$("#xn_"+key).textContent="✅ 已塗好範圍（可再按一次修改）";ov.remove()},"image/png")}}

/* ---------- 截圖標註 ---------- */
let AN=null;
function pageAnnotate(v){
  v.innerHTML=`<h2>✏️ 截圖標註</h2><p class="muted">放一張截圖或照片，加上箭頭、框框、文字、編號、馬賽克，做教學 SOP。也可以直接按 Ctrl+V（Mac 是 ⌘V）貼上剛截的圖。</p>
  <div class="card"><div class="row" style="gap:8px;flex-wrap:wrap" id="anBar">
   <label class="btn light sm" style="cursor:pointer">開啟圖片<input type="file" hidden accept="image/*" onchange="anOpen(this.files[0])"></label>
   ${[["arrow","➜ 箭頭"],["rect","▭ 框框"],["ellipse","◯ 圓圈"],["text","T 文字"],["num","① 編號"],["mosaic","▦ 馬賽克"],["pen","✎ 畫筆"]].map(([k,l],i)=>`<button class="btn ${i?"light":""} sm an-t" data-t="${k}">${l}</button>`).join("")}
   <input type="color" id="anColor" value="#ff2d55" title="顏色"> 粗細 <input type="range" id="anW" min="2" max="20" value="6" style="width:90px">
   <button class="btn light sm" onclick="anUndo()">↶ 復原</button>
   <button class="btn sm" onclick="anSave()">💾 存成圖片</button><button class="btn light sm" onclick="anCopy()">📋 複製</button></div>
   <div id="anWrap" style="margin-top:12px;overflow:auto;max-height:72vh;border-radius:10px;background:var(--bg2,#eee);touch-action:none">
    <div class="empty" id="anEmpty" style="padding:60px">把圖片拖到這裡，或按「開啟圖片」</div><canvas id="anCv" style="display:none;max-width:100%;cursor:crosshair"></canvas></div>
   <div class="muted" id="anMsg" style="margin-top:8px"></div></div>`;
  AN={tool:"arrow",shapes:[],img:null,n:1,name:"截圖"};
  v.querySelectorAll(".an-t").forEach(b=>b.onclick=()=>{AN.tool=b.dataset.t;v.querySelectorAll(".an-t").forEach(x=>x.classList.toggle("light",x!==b))});
  const wrap=$("#anWrap");wrap.ondragover=e=>e.preventDefault();wrap.ondrop=e=>{e.preventDefault();e.stopPropagation();if(e.dataTransfer.files[0])anOpen(e.dataTransfer.files[0])};
  document.onpaste=e=>{if(page!=="annotate")return;const it=[...e.clipboardData.items].find(i=>i.type.startsWith("image"));if(it)anOpen(it.getAsFile())};
  const cv=$("#anCv");let cur=null;
  const pt=e=>{const r=cv.getBoundingClientRect();return[(e.clientX-r.left)*cv.width/r.width,(e.clientY-r.top)*cv.height/r.height]};
  cv.onpointerdown=e=>{if(!AN.img)return;const p=pt(e);const k=AN.tool,c=$("#anColor").value,w=+$("#anW").value*AN.scale;
    if(k==="text"){const t=prompt("輸入文字");if(t){AN.shapes.push({k,p,t,c,w});anDraw()}return}
    if(k==="num"){AN.shapes.push({k,p,t:String(AN.n++),c,w});anDraw();return}
    cur={k,a:p,b:p,c,w,pts:[p]};cv.setPointerCapture(e.pointerId)};
  cv.onpointermove=e=>{if(!cur)return;cur.b=pt(e);if(cur.k==="pen")cur.pts.push(cur.b);anDraw(cur)};
  cv.onpointerup=()=>{if(cur){if(Math.hypot(cur.b[0]-cur.a[0],cur.b[1]-cur.a[1])>4)AN.shapes.push(cur);cur=null;anDraw()}}}
async function anOpen(f){if(!f)return;const im=await loadImg(f).catch(()=>null);if(!im){alert("這個檔案打不開");return}
  AN.img=im;AN.shapes=[];AN.n=1;AN.name=(f.name||"截圖").replace(/\.[^.]+$/,"");AN.scale=Math.max(1,im.naturalWidth/1000);
  const cv=$("#anCv");cv.width=im.naturalWidth;cv.height=im.naturalHeight;cv.style.display="";$("#anEmpty").style.display="none";anDraw()}
function anDraw(extra){const cv=$("#anCv"),g=cv.getContext("2d");g.drawImage(AN.img,0,0);
  for(const s of [...AN.shapes,...(extra?[extra]:[])]){g.strokeStyle=g.fillStyle=s.c;g.lineWidth=s.w;g.lineCap=g.lineJoin="round";
    if(s.k==="rect"){g.strokeRect(s.a[0],s.a[1],s.b[0]-s.a[0],s.b[1]-s.a[1])}
    else if(s.k==="ellipse"){g.beginPath();g.ellipse((s.a[0]+s.b[0])/2,(s.a[1]+s.b[1])/2,Math.abs(s.b[0]-s.a[0])/2,Math.abs(s.b[1]-s.a[1])/2,0,0,7);g.stroke()}
    else if(s.k==="arrow"){const[x0,y0]=s.a,[x1,y1]=s.b,an=Math.atan2(y1-y0,x1-x0),h=s.w*4;
      g.beginPath();g.moveTo(x0,y0);g.lineTo(x1-Math.cos(an)*h*.6,y1-Math.sin(an)*h*.6);g.stroke();
      g.beginPath();g.moveTo(x1,y1);g.lineTo(x1-h*Math.cos(an-.45),y1-h*Math.sin(an-.45));g.lineTo(x1-h*Math.cos(an+.45),y1-h*Math.sin(an+.45));g.closePath();g.fill()}
    else if(s.k==="pen"){g.beginPath();s.pts.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p));g.stroke()}
    else if(s.k==="mosaic"){const x=Math.min(s.a[0],s.b[0]),y=Math.min(s.a[1],s.b[1]),w=Math.abs(s.b[0]-s.a[0]),h=Math.abs(s.b[1]-s.a[1]);if(w<2||h<2)continue;
      const k=Math.max(8,Math.round(Math.min(w,h)/8)),t=document.createElement("canvas");t.width=Math.max(1,w/k);t.height=Math.max(1,h/k);
      t.getContext("2d").drawImage(cv,x,y,w,h,0,0,t.width,t.height);g.imageSmoothingEnabled=false;g.drawImage(t,0,0,t.width,t.height,x,y,w,h);g.imageSmoothingEnabled=true}
    else if(s.k==="text"){const fs=s.w*5;g.font=`bold ${fs}px "Noto Sans TC",sans-serif`;g.lineWidth=fs/6;g.strokeStyle="#fff";g.strokeText(s.t,s.p[0],s.p[1]);g.fillText(s.t,s.p[0],s.p[1])}
    else if(s.k==="num"){const r=s.w*2.6;g.beginPath();g.arc(s.p[0],s.p[1],r,0,7);g.fill();g.lineWidth=r/6;g.strokeStyle="#fff";g.stroke();
      g.fillStyle="#fff";g.font=`bold ${r*1.2}px sans-serif`;g.textAlign="center";g.textBaseline="middle";g.fillText(s.t,s.p[0],s.p[1]+r*.05);g.textAlign="start";g.textBaseline="alphabetic"}}}
function anUndo(){if(!AN||!AN.img)return;const s=AN.shapes.pop();if(s&&s.k==="num")AN.n--;anDraw()}
function anBlob(){return new Promise(ok=>$("#anCv").toBlob(ok,"image/png"))}
async function anSave(){if(!AN||!AN.img){alert("請先開啟圖片");return}const fd=new FormData();fd.append("file",await anBlob(),"a.png");fd.append("name",AN.name);
  const r=await api("/api/save-image",{method:"POST",body:fd});
  if(r.ok){AN.last=r.path;$("#anMsg").innerHTML=`✅ 已存到輸出資料夾：${esc(r.name)}　<a href="#" onclick="anDir();return false">打開資料夾</a>`}}
function anDir(){api("/api/open",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({path:AN.last})})}
async function anCopy(){if(!AN||!AN.img)return;try{await navigator.clipboard.write([new ClipboardItem({"image/png":await anBlob()})]);$("#anMsg").textContent="✅ 已複製，可以直接貼到 LINE、Word"}catch(e){$("#anMsg").textContent="這個視窗不能直接複製，請按「存成圖片」"}}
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
  <div class="card" id="ctxCard"><h3>右鍵選單</h3><p class="muted">開啟後，在檔案上按右鍵就有「用轉檔工廠開啟」，選好要做的事就開始。</p><div id="ctxBody" class="muted">讀取中…</div></div>
  <div class="card"><h3>關於</h3><div class="muted">轉檔工廠 版本 ${esc(ENV.version)}</div>
   <div class="muted" style="margin-top:10px">已下載的模型：${Object.values(ENV.models).filter(m=>m.ready).map(m=>m.label).join("、")||"無"}</div></div>
  ${ENV.admin?`<div class="card"><h3>授權產生器（管理員）</h3><p class="muted">同事傳來機器碼後，在這裡產生激活碼回傳給他。激活碼綁定那台電腦、永久有效。</p>
   <div class="row"><input type="text" id="admName" placeholder="同事名字" style="max-width:160px"><input type="text" id="admMc" placeholder="機器碼，例如 A1B2-C3D4-E5F6-7890" style="flex:1"><button class="btn sm" onclick="issue()">產生</button></div>
   <div id="admOut" style="margin-top:10px"></div><div id="admLog" style="margin-top:14px"></div></div>`:""}`;
  ctxDraw(await api("/api/context-menu").catch(()=>({supported:false})));
  if(ENV.admin)renderIssued(await api("/api/admin/issued"))}
function ctxDraw(c){const b=$("#ctxBody");if(!b)return;if(!c.supported){$("#ctxCard").style.display="none";return}
  b.innerHTML=`<div class="row" style="gap:10px"><b>${c.on?"✅ 已開啟":"未開啟"}</b><button class="btn sm ${c.on?"light":""}" onclick="ctxSet(${!c.on})">${c.on?"關閉":"開啟右鍵選單"}</button></div>${c.on?`<div style="margin-top:8px">${esc(c.where)}</div>`:""}`}
async function ctxSet(on){try{ctxDraw(await post("/api/context-menu",{on}))}catch(e){alert(e.message)}}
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
