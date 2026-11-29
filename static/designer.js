/* 設計室（A 版：左側工具抽屜）— 用 Fabric.js 畫布 */
"use strict";
const DZ = {doc:null, cv:null, zoom:1, panel:"templates", hist:[], redo:[], loading:false, saveT:null, clip:null, palette:0, tplSize:"ig45"};
const PROPS = ["ffBg","ffFrame","ffName","ffRx","selectable","evented","lockMovementX","lockMovementY","lockScalingX","lockScalingY","lockRotation","hasControls","ffLock"];
const $d = s => document.querySelector("#designer " + s);

const SIZES = [
  {id:"ig45", name:"IG 貼文 4:5", w:1080, h:1350},
  {id:"ig11", name:"IG 方形貼文", w:1080, h:1080},
  {id:"story", name:"限時動態／Reels", w:1080, h:1920},
  {id:"fbpost", name:"FB 橫式貼文", w:1200, h:630},
  {id:"fbcover", name:"FB 粉專封面", w:1640, h:624},
  {id:"line", name:"LINE 長圖", w:1080, h:2400},
  {id:"yt", name:"YouTube 縮圖", w:1280, h:720},
  {id:"a4", name:"A4 直式 DM", w:2480, h:3508},
  {id:"a4l", name:"A4 橫式", w:3508, h:2480},
  {id:"card", name:"名片 9×5.4 cm", w:1063, h:638},
];
const FONTS = [
  ["Noto Sans TC","思源黑體（內建）"],
  ["PingFang TC, Microsoft JhengHei","系統黑體"],
  ["Songti TC, PMingLiU, serif","明體"],
  ["Kaiti TC, DFKai-SB, BiauKai, serif","楷體"],
  ["Arial Black, Arial, sans-serif","Arial 粗"],
  ["Georgia, serif","Georgia"],
];
const PALETTES = [
  {name:"海洋", a:"#2E86AB", b:"#9CC9DD", c:"#F1E3C8", d:"#E46F5C", ink:"#FFFFFF", dark:"#1F3B4D"},
  {name:"夕陽", a:"#E07A5F", b:"#F2CC8F", c:"#FFF4E6", d:"#3D405B", ink:"#FFFFFF", dark:"#3D405B"},
  {name:"森林", a:"#4F6F52", b:"#A3B899", c:"#F3F1E7", d:"#C08552", ink:"#FFFFFF", dark:"#2D3B2E"},
  {name:"霧玫瑰", a:"#B0908B", b:"#EADBD7", c:"#FBF9F6", d:"#7D5651", ink:"#FFFFFF", dark:"#463F3A"},
  {name:"黑金", a:"#1E1E1E", b:"#3A3A3A", c:"#F5EBD7", d:"#C9A54C", ink:"#F5EBD7", dark:"#1E1E1E"},
  {name:"喜慶紅", a:"#B71C1C", b:"#E53935", c:"#FFF3E0", d:"#F9C846", ink:"#FFF8E1", dark:"#7F0000"},
];

/* ---------------- 進出設計室 ---------------- */
function enterDesign(){
  if(!$("#designer")) buildDesigner();
  $("#designer").classList.add("show");
  if(!DZ.doc) dzHome();
}
function leaveDesign(){ dzSaveNow(); $("#designer").classList.remove("show"); }

function buildDesigner(){
  const d = document.createElement("div"); d.id = "designer";
  d.innerHTML = `
  <nav class="dz-rail">
    <button class="m" onclick="leaveDesign()"><i>🔄</i>轉檔</button>
    <button class="m" data-r="home" onclick="dzHome()"><i>🏠</i>設計室</button>
    <div class="sepx"></div>
    <div id="dzTools" style="display:flex;flex-direction:column;gap:4px;align-items:center">
    ${[["templates","🖼️","版型"],["text","T","文字"],["photos","📷","照片"],["stickers","✨","貼圖"],["shapes","◼︎","形狀"],["bg","🌄","背景"],["mine","⭐","我的素材"],["layers","🗂️","圖層"]].map(([k,i,l])=>`<button class="m" data-p="${k}" onclick="dzPanel('${k}')"><i>${i}</i>${l}</button>`).join("")}
    <button class="m" onclick="dzUploadPick()"><i>⬆️</i>上傳</button>
    </div>
  </nav>
  <aside class="dz-panel" id="dzPanel"></aside>
  <section class="dz-main" id="dzMain"></section>
  <input type="file" id="dzFile" accept="image/*,.heic,.heif" multiple hidden>`;
  document.body.appendChild(d);
  $("#dzFile").onchange = e => { dzUploadFiles([...e.target.files], DZ._fileCb); DZ._fileCb = null; e.target.value = ""; };
  document.addEventListener("keydown", dzKeys);
}

/* ---------------- 首頁 ---------------- */
async function dzHome(){
  if(DZ.doc){ await dzSaveNow(); DZ.doc = null; }
  if(DZ.cv){ DZ.cv.dispose(); DZ.cv = null; }
  $("#dzTools").style.display = "none"; $("#dzPanel").classList.add("hide");
  document.querySelectorAll("#designer .dz-rail .m").forEach(b => b.classList.toggle("on", b.dataset.r === "home"));
  const works = await api("/api/designs").catch(() => []);
  const sz = SIZES.map(s => { const r = Math.min(34 / s.w, 34 / s.h);
    return `<div class="dz-size" onclick="dzNew('${s.id}')"><div class="shape" style="width:${Math.round(s.w * r)}px;height:${Math.round(s.h * r)}px"></div><div><b>${s.name}</b><small>${s.w}×${s.h}</small></div></div>`; }).join("");
  $("#dzMain").innerHTML = `<div class="dz-home">
    <h2>🎨 設計室</h2><p class="muted">做社群貼文、限動、DM、名片。選一個尺寸從空白開始，或從版型開始。</p>
    ${works.length ? "<h3>我的作品</h3>" : ""}
    <div class="dz-works">${works.map(w => `<div class="dz-work" onclick="dzOpen('${w.id}')"><div class="im" style="background-image:url('${w.thumb}')"></div>
      <div class="cap"><b>${esc(w.name || "未命名")}</b><small>${w.w}×${w.h}${w.pages > 1 ? `・${w.pages} 頁` : ""}・${new Date(w.updated * 1000).getMonth() + 1}/${new Date(w.updated * 1000).getDate()}</small></div>
      <button class="del" title="刪除" onclick="event.stopPropagation();dzDelete('${w.id}')">✕</button></div>`).join("")}</div>
    <h3>建立新設計</h3><div class="dz-sizes">${sz}<div class="dz-size" onclick="dzCustom()"><div class="shape" style="width:30px;height:30px;border:1.5px dashed var(--line);background:none"></div><div><b>自訂尺寸</b><small>輸入寬高</small></div></div></div>
    <h3 style="display:flex;align-items:center;gap:10px">從版型開始 <select id="dzTplSize" class="dz-b sm" onchange="DZ.tplSize=this.value;dzHomeTpl()">${SIZES.map(s=>`<option value="${s.id}" ${s.id===DZ.tplSize?"selected":""}>${s.name}</option>`).join("")}</select></h3>
    <div class="dz-chips" id="dzHomeCats"></div><div class="dz-tgal" id="dzHomeTpl"></div></div>`;
  DZ.homeCat = DZ.homeCat || "全部"; dzHomeTpl();
}
function dzHomeTpl(){
  const cats = ["全部", ...new Set(TEMPLATES.map(t => t.cat))];
  $("#dzHomeCats").innerHTML = cats.map(c => `<span class="dz-chip ${c === DZ.homeCat ? "on" : ""}" onclick="DZ.homeCat='${c}';dzHomeTpl()">${c}</span>`).join("");
  const s = SIZES.find(x => x.id === DZ.tplSize);
  const list = TEMPLATES.filter(t => DZ.homeCat === "全部" || t.cat === DZ.homeCat);
  $("#dzHomeTpl").innerHTML = list.map(t => `<div class="dz-work" onclick="dzNew('${s.id}','${t.id}')"><div class="im" id="ht_${t.id}"></div><div class="cap"><b>${esc(t.name)}</b><small>${t.cat}</small></div></div>`).join("");
  list.forEach(t => tplThumb(t, s.w, s.h, 300).then(u => { const e = document.getElementById("ht_" + t.id); if(e) e.style.backgroundImage = `url(${u})`; }));
}
async function dzDelete(id){ if(!confirm("刪除這個作品？刪了就救不回來。")) return; await api("/api/designs/" + id, {method:"DELETE"}); dzHome(); }
function dzCustom(){
  const v = prompt("輸入寬×高（像素），例如 1080x1350", "1080x1350"); if(!v) return;
  const m = v.match(/(\d+)\s*[x×*,\s]\s*(\d+)/); if(!m) { alert("格式不對"); return; }
  const w = Math.min(+m[1], 8000), h = Math.min(+m[2], 8000); if(w < 50 || h < 50) { alert("太小了"); return; }
  dzNew(null, null, {w, h, name: `自訂 ${w}×${h}`});
}
function dzToday(){ const d = new Date(); return `${d.getMonth() + 1}-${d.getDate()}`; }
function dzNew(sizeId, tplId, custom){
  const s = custom || SIZES.find(x => x.id === sizeId);
  DZ.doc = {id: "d" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), name: (tplId ? TEMPLATES.find(t => t.id === tplId).name : s.name) + " " + dzToday(), w: s.w, h: s.h, pages: [null], cur: 0};
  dzEditor(() => { if(tplId) applyTemplate(tplId, true); else { dzEnsureBg(); dzCommit(); } });
}
async function dzOpen(id){
  const d = await api("/api/designs/" + id).catch(e => { alert(e.message); return null; }); if(!d) return;
  DZ.doc = {...d, id, cur: 0}; dzEditor();
}

/* ---------------- 編輯器 ---------------- */
function dzEditor(after){
  $("#dzTools").style.display = "flex"; $("#dzPanel").classList.remove("hide");
  document.querySelectorAll("#designer .dz-rail .m[data-r]").forEach(b => b.classList.remove("on"));
  $("#dzMain").innerHTML = `
   <div class="dz-top">
     <button class="dz-b sm" onclick="dzHome()" title="回設計室首頁">←</button>
     <button class="dz-b sm" id="dzUndo" onclick="dzUndo()" title="復原（⌘Z／Ctrl+Z）">↶</button>
     <button class="dz-b sm" id="dzRedo" onclick="dzRedo()" title="重做">↷</button>
     <input class="nm" id="dzName" value="${esc(DZ.doc.name)}" onchange="DZ.doc.name=this.value;dzSaveSoon()">
     <span class="muted" id="dzSizeLbl">${DZ.doc.w}×${DZ.doc.h}</span>
     <span class="dz-sp"></span>
     <span class="dz-pages" id="dzPages"></span>
     <span class="muted" id="dzSaved"></span>
     <button class="dz-b s" onclick="dzResizeDlg()">📐 一鍵換尺寸</button>
     <button class="dz-b p" onclick="dzExportDlg()">⬇ 匯出</button>
   </div>
   <div class="dz-stage" id="dzStage">
     <div class="dz-float" id="dzFloat"></div><div class="dz-pop" id="dzPop"></div>
     <div class="wrap"><canvas id="dzCanvas"></canvas></div>
     <div class="dz-zoom"><button onclick="dzZoom(-1)">−</button><span id="dzZoomLbl">100%</span><button onclick="dzZoom(1)">＋</button><button onclick="dzFit()" title="符合畫面" style="font-size:13px;width:auto">符合</button></div>
   </div>`;
  const cv = DZ.cv = new fabric.Canvas("dzCanvas", {preserveObjectStacking: true, backgroundColor: "#ffffff", stopContextMenu: true, fireRightClick: false, targetFindTolerance: 6});
  fabric.Object.prototype.set({borderColor: "#3B82F6", cornerColor: "#ffffff", cornerStrokeColor: "#3B82F6", transparentCorners: false, cornerSize: 11, cornerStyle: "circle", borderScaleFactor: 1.6, padding: 2});
  cv.on("selection:created", dzSel); cv.on("selection:updated", dzSel); cv.on("selection:cleared", dzSel);
  ["object:modified", "object:added", "object:removed"].forEach(ev => cv.on(ev, () => { if(!DZ.loading) dzCommit(); }));
  cv.on("text:changed", () => { clearTimeout(DZ.txtT); DZ.txtT = setTimeout(dzCommit, 600); });
  cv.on("mouse:dblclick", e => { const t = e.target; if(t && (t.ffFrame || (t.type === "image" && !t.ffBg))) dzReplacePhoto(t); });
  cv.on("object:moving", dzSnap); cv.on("mouse:up", () => { DZ.guides = null; cv.requestRenderAll(); });
  cv.on("after:render", dzDrawGuides);
  const st = $("#dzStage");
  st.addEventListener("wheel", e => { if(e.ctrlKey || e.metaKey){ e.preventDefault(); dzZoom(e.deltaY < 0 ? 1 : -1); } }, {passive: false});
  st.addEventListener("dragover", e => { e.preventDefault(); st.classList.add("dz-drop"); });
  st.addEventListener("dragleave", () => st.classList.remove("dz-drop"));
  st.addEventListener("drop", e => { e.preventDefault(); e.stopPropagation(); st.classList.remove("dz-drop");
    const files = [...e.dataTransfer.files].filter(f => /^image\//.test(f.type) || /\.(heic|heif)$/i.test(f.name)); if(!files.length) return;
    const p = cv.getPointer(e); const hit = cv.getObjects().slice().reverse().find(o => !o.ffBg && (o.ffFrame || o.type === "image") && o.containsPoint(new fabric.Point(p.x * DZ.zoom, p.y * DZ.zoom)));
    dzUploadFiles(files, hit ? (u => fillFrame(hit, u)) : null); });
  DZ.hist = []; DZ.redo = [];
  dzPanel(DZ.panel === "layers" ? "templates" : DZ.panel);
  document.fonts.load('700 40px "Noto Sans TC"').then(() => document.fonts.load('400 40px "Noto Sans TC"')).finally(() => {
    dzFit(); dzLoadPage(DZ.doc.cur, () => { if(after) after(); else dzCommit(true); });
  });
  window.onresize = () => { if(DZ.cv) dzFit(); };
}
function dzEnsureBg(){
  const cv = DZ.cv; if(cv.getObjects().some(o => o.ffBg)) return;
  const r = new fabric.Rect({left: 0, top: 0, width: DZ.doc.w, height: DZ.doc.h, fill: "#ffffff", ffBg: true, selectable: false, evented: false, ffName: "背景"});
  DZ.loading = true; cv.insertAt(r, 0); DZ.loading = false;
}
function pageJSON(){ return DZ.cv.toJSON(PROPS); }
function dzLoadPage(i, cb){
  DZ.doc.cur = i; DZ.loading = true;
  const j = DZ.doc.pages[i];
  const done = () => { DZ.loading = false; dzEnsureBg(); DZ.cv.renderAll(); dzPagesBar(); dzSel(); if(cb) cb(); };
  if(j) DZ.cv.loadFromJSON(j, done); else { DZ.cv.clear(); DZ.cv.backgroundColor = "#ffffff"; done(); }
}
function dzPagesBar(){
  const n = DZ.doc.pages.length, i = DZ.doc.cur;
  $d("#dzPages").innerHTML = `<button class="dz-b sm" ${i ? "" : "disabled"} onclick="dzGoPage(${i - 1})">◀</button> 第 ${i + 1}／${n} 頁 <button class="dz-b sm" ${i < n - 1 ? "" : "disabled"} onclick="dzGoPage(${i + 1})">▶</button>
    <button class="dz-b sm" onclick="dzAddPage()" title="新增一頁（複製這一頁）">＋頁</button>${n > 1 ? `<button class="dz-b sm" onclick="dzDelPage()" title="刪除這一頁">－頁</button>` : ""}`;
}
function dzGoPage(i){ DZ.doc.pages[DZ.doc.cur] = pageJSON(); DZ.hist = []; DZ.redo = []; dzLoadPage(i, () => dzCommit(true)); }
function dzAddPage(){ DZ.doc.pages[DZ.doc.cur] = pageJSON(); DZ.doc.pages.splice(DZ.doc.cur + 1, 0, JSON.parse(JSON.stringify(DZ.doc.pages[DZ.doc.cur]))); dzGoPage(DZ.doc.cur + 1); dzSaveSoon(); }
function dzDelPage(){ if(!confirm("刪除這一頁？")) return; DZ.doc.pages.splice(DZ.doc.cur, 1); DZ.hist = []; dzLoadPage(Math.min(DZ.doc.cur, DZ.doc.pages.length - 1), () => dzCommit(true)); dzSaveSoon(); }

/* ---------------- 縮放 ---------------- */
function dzSetZoom(z){
  DZ.zoom = Math.max(0.05, Math.min(z, 4));
  DZ.cv.setDimensions({width: Math.round(DZ.doc.w * DZ.zoom), height: Math.round(DZ.doc.h * DZ.zoom)});
  DZ.cv.setZoom(DZ.zoom); $d("#dzZoomLbl").textContent = Math.round(DZ.zoom * 100) + "%";
}
function dzFit(){ const st = $d("#dzStage"); if(!st) return; dzSetZoom(Math.min((st.clientWidth - 80) / DZ.doc.w, (st.clientHeight - 130) / DZ.doc.h)); }
function dzZoom(d){ dzSetZoom(DZ.zoom * (d > 0 ? 1.15 : 1 / 1.15)); }

/* ---------------- 復原／存檔 ---------------- */
function dzCommit(reset){
  if(!DZ.cv || DZ.loading) return;
  const j = JSON.stringify(pageJSON());
  if(reset){ DZ.hist = [j]; DZ.redo = []; }
  else if(DZ.hist[DZ.hist.length - 1] !== j){ DZ.hist.push(j); if(DZ.hist.length > 60) DZ.hist.shift(); DZ.redo = []; dzSaveSoon(); }
  dzUndoBtns();
}
function dzUndoBtns(){ const u = $d("#dzUndo"), r = $d("#dzRedo"); if(u) u.disabled = DZ.hist.length < 2; if(r) r.disabled = !DZ.redo.length; }
function dzRestore(j){ DZ.loading = true; DZ.cv.loadFromJSON(JSON.parse(j), () => { DZ.loading = false; DZ.cv.renderAll(); dzSel(); dzUndoBtns(); dzSaveSoon(); }); }
function dzUndo(){ if(DZ.hist.length < 2) return; DZ.redo.push(DZ.hist.pop()); dzRestore(DZ.hist[DZ.hist.length - 1]); }
function dzRedo(){ if(!DZ.redo.length) return; const j = DZ.redo.pop(); DZ.hist.push(j); dzRestore(j); }
function dzSaveSoon(){ clearTimeout(DZ.saveT); const s = $d("#dzSaved"); if(s) s.textContent = "…"; DZ.saveT = setTimeout(dzSaveNow, 1200); }
async function dzSaveNow(){
  clearTimeout(DZ.saveT); if(!DZ.doc || !DZ.cv) return;
  DZ.doc.pages[DZ.doc.cur] = pageJSON();
  let thumb = null;
  try{ thumb = await renderPage(0, 360 / DZ.doc.w, "jpeg"); }catch(e){}
  const body = {name: DZ.doc.name, w: DZ.doc.w, h: DZ.doc.h, pages: DZ.doc.pages, thumb};
  try{ await api("/api/designs/" + DZ.doc.id, {method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    const s = $d("#dzSaved"); if(s) s.textContent = "✓ 已自動儲存"; }catch(e){ const s = $d("#dzSaved"); if(s) s.textContent = "⚠ 儲存失敗"; }
}
function renderPage(i, mult, format, forExport){
  return new Promise(ok => {
    const sc = new fabric.StaticCanvas(null, {width: DZ.doc.w, height: DZ.doc.h, backgroundColor: "#ffffff"});
    sc.loadFromJSON(DZ.doc.pages[i] || {objects: []}, () => {
      if(forExport) sc.getObjects().filter(o => o.ffFrame).forEach(o => { DZ.emptyFrames = (DZ.emptyFrames || 0) + 1; sc.remove(o); }); // 沒放照片的框不要印出來
      sc.renderAll(); const u = sc.toDataURL({format: format || "png", quality: .95, multiplier: mult || 1}); sc.dispose(); ok(u); });
  });
}

/* ---------------- 側邊抽屜 ---------------- */
function dzPanel(k){
  DZ.panel = k;
  document.querySelectorAll("#designer .dz-rail .m[data-p]").forEach(b => b.classList.toggle("on", b.dataset.p === k));
  const p = $("#dzPanel"); p.classList.remove("hide");
  ({templates: pTemplates, text: pText, photos: pPhotos, stickers: pStickers, shapes: pShapes, bg: pBg, mine: pMine, layers: pLayers})[k](p);
}
function head(t){ return `<h4>${t}<button class="dz-x" onclick="$('#dzPanel').classList.add('hide')" title="收起">«</button></h4>`; }

function pTemplates(p){
  p.innerHTML = head("版型") + `<input class="dz-search" id="dzTq" placeholder="搜尋版型，例如：行程、優惠">
   <div class="dz-chips" id="dzTc"></div>
   <h5>配色</h5><div class="dz-chips">${PALETTES.map((x, i) => `<span class="dz-chip ${i === DZ.palette ? "on" : ""}" onclick="DZ.palette=${i};pTemplates($('#dzPanel'))"><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${x.a};margin-right:4px"></span>${x.name}</span>`).join("")}</div>
   <div class="dz-hint">點一下套用到這一頁。版型會自動配合目前的尺寸（${DZ.doc.w}×${DZ.doc.h}）。</div><div class="dz-thumbs" id="dzTl"></div>`;
  DZ.tcat = DZ.tcat || "全部";
  const draw = () => {
    const q = $d("#dzTq").value.trim();
    $d("#dzTc").innerHTML = ["全部", ...new Set(TEMPLATES.map(t => t.cat))].map(c => `<span class="dz-chip ${c === DZ.tcat ? "on" : ""}" onclick="DZ.tcat='${c}';pTemplates($('#dzPanel'))">${c}</span>`).join("");
    const list = TEMPLATES.filter(t => (DZ.tcat === "全部" || t.cat === DZ.tcat) && (!q || (t.name + t.cat + (t.kw || "")).includes(q)));
    $d("#dzTl").innerHTML = list.map(t => `<div><img id="tt_${t.id}" alt="${esc(t.name)}" onclick="applyTemplate('${t.id}')"><div class="dz-tcap">${esc(t.name)}</div></div>`).join("");
    list.forEach(t => tplThumb(t, DZ.doc.w, DZ.doc.h, 260).then(u => { const e = document.getElementById("tt_" + t.id); if(e) e.src = u; }));
  };
  $d("#dzTq").oninput = draw; draw();
}
function pText(p){
  p.innerHTML = head("文字") + `
   <button class="dz-tbtn" onclick="addText('title')"><b style="font-size:22px">加大標題</b></button>
   <button class="dz-tbtn" onclick="addText('sub')"><b style="font-size:16px">加副標題</b></button>
   <button class="dz-tbtn" onclick="addText('body')"><span style="font-size:13px">加一段內文</span></button>
   <h5>文字樣式（點了直接加入）</h5>
   ${TEXT_STYLES.map((s, i) => `<button class="dz-tbtn" onclick="addText('style',${i})" style="text-align:center;${s.preview}">${s.label}</button>`).join("")}
   <div class="dz-hint">雙擊文字可以直接修改。選取文字後，上方工具列可以換字型、大小、顏色、描邊、陰影。</div>`;
}
const TEXT_STYLES = [
  {label: "描邊大字", preview: "font-weight:800;font-size:20px;color:#fff;-webkit-text-stroke:1px #333;background:#9CC9DD", o: {fontWeight: 700, fill: "#ffffff", stroke: "#1F3B4D", strokeWidth: 8, paintFirst: "stroke", fs: 9}},
  {label: "陰影標題", preview: "font-weight:800;font-size:20px;color:#fff;text-shadow:0 3px 8px rgba(0,0,0,.5);background:#B9A99A", o: {fontWeight: 700, fill: "#ffffff", shadow: {color: "rgba(0,0,0,.45)", blur: 18, offsetX: 0, offsetY: 6}, fs: 9}},
  {label: "色塊標籤", preview: "font-weight:700;color:#fff;background:#E46F5C;border-radius:6px", o: {fontWeight: 700, fill: "#ffffff", backgroundColor: "#E46F5C", fs: 5, label: true}},
  {label: "大數字價格", preview: "font-weight:900;font-size:22px;color:#E46F5C", o: {fontWeight: 700, fill: "#E46F5C", fs: 11, text: "NT$ 18,900", fontFamily: "Arial Black, Arial, sans-serif"}},
  {label: "優雅明體", preview: "font-family:serif;font-size:19px;letter-spacing:3px", o: {fill: "#463F3A", fontFamily: "Songti TC, PMingLiU, serif", charSpacing: 200, fs: 6}},
  {label: "英文寬字距", preview: "font-size:13px;letter-spacing:6px", o: {fill: "#463F3A", charSpacing: 600, fs: 3.2, text: "ISLAND HOLIDAY"}},
];
function addText(kind, i){
  const W = DZ.doc.w, H = DZ.doc.h, u = Math.min(W, H) / 100;
  let o = {fontFamily: "Noto Sans TC", fill: "#333333", textAlign: "center"}, txt = "雙擊修改文字", fs = 4;
  if(kind === "title"){ o.fontWeight = 700; fs = 9; txt = "大標題"; }
  if(kind === "sub"){ o.fontWeight = 700; fs = 5.5; txt = "副標題"; }
  if(kind === "body"){ fs = 3.4; txt = "在這裡輸入內文，可以按 Enter 換行。"; o.textAlign = "left"; }
  if(kind === "style"){ const s = TEXT_STYLES[i].o; fs = s.fs; txt = s.text || (s.label ? " 限時優惠 " : "標題文字");
    Object.assign(o, s); delete o.fs; delete o.text; delete o.label; if(s.shadow) o.shadow = new fabric.Shadow(s.shadow); if(s.strokeWidth) o.strokeWidth = s.strokeWidth * u / 10; }
  const t = new fabric.Textbox(txt, {...o, fontSize: fs * u, width: Math.min(W * 0.8, Math.max(fs * u * txt.length * 1.05, W * 0.3)), lineHeight: 1.2});
  dzAdd(t);
}
async function pPhotos(p){
  p.innerHTML = head("照片") + `<button class="dz-b p" style="width:100%;margin-bottom:10px" onclick="dzUploadPick()">⬆️ 上傳照片</button>
   <div class="dz-hint">可以直接把照片從桌面拖到畫布上。拖到「照片框」上就會填進框裡；雙擊照片可以換一張。</div>
   <h5>照片框（先放框，再放照片）</h5>
   <div class="dz-grid6">${[["rect", "▭"], ["round", "▢"], ["circle", "◯"], ["wide", "▬"], ["tall", "▮"]].map(([k, i]) => `<button title="照片框" onclick="addFrame('${k}')">${i}</button>`).join("")}</div>
   <h5>最近上傳</h5><div class="dz-media" id="dzMedia"><div class="muted">讀取中…</div></div>`;
  const m = await api("/api/design-media-list").catch(() => []);
  $d("#dzMedia").innerHTML = m.map(x => `<div style="background-image:url('${x.url}')" onclick="dzUsePhoto('${x.url}')" title="點一下加入"></div>`).join("") || '<div class="muted">還沒有上傳過照片。</div>';
}
function pStickers(p){
  p.innerHTML = head("貼圖") + `<h5>圖示（可換顏色）</h5><div class="dz-grid6">${Object.entries(ICONS).map(([k, v]) => `<button title="${v.n}" onclick="addIcon('${k}')">${iconSVG(k, "#463F3A")}</button>`).join("")}</div>
   <h5>表情符號</h5><div class="dz-grid6">${EMOJI.map(e => `<button onclick="addEmoji('${e}')">${e}</button>`).join("")}</div>`;
}
function pShapes(p){
  p.innerHTML = head("形狀") + `<div class="dz-grid6">${[["rect", "■"], ["round", "▢"], ["circle", "●"], ["tri", "▲"], ["star", "★"], ["line", "─"], ["arrow", "➜"], ["bubble", "💬"], ["badge", "✹"], ["ribbon", "🎀"]].map(([k, i]) => `<button title="${k}" onclick="addShape('${k}')" style="color:var(--accent)">${i}</button>`).join("")}</div>
   <div class="dz-hint">選取形狀後，上方可以改顏色、外框、透明度、圓角。</div>`;
}
function pBg(p){
  const cols = ["#FFFFFF", "#F4F0EB", "#FBF3E4", "#FDE2E4", "#E2ECE9", "#DCEBF5", "#EFE7F7", "#FFF1C1", "#1E1E1E", "#1F3B4D", "#4F6F52", "#B71C1C", "#E07A5F", "#2E86AB", "#C9A54C", "#B0908B", "#7D5651", "#3D405B"];
  const grads = [["#9CC9DD", "#F1E3C8"], ["#F2CC8F", "#E07A5F"], ["#A3B899", "#F3F1E7"], ["#EADBD7", "#B0908B"], ["#1E1E1E", "#3A3A3A"], ["#E53935", "#B71C1C"], ["#89F7FE", "#66A6FF"], ["#FDFCFB", "#E2D1C3"], ["#FAD0C4", "#FFD1FF"], ["#0F2027", "#2C5364"], ["#FFE29F", "#FF719A"], ["#D4FC79", "#96E6A1"]];
  p.innerHTML = head("背景") + `<h5>純色</h5><div class="dz-sw">${cols.map(c => `<button style="background:${c}" onclick="setBg('${c}')"></button>`).join("")}<button style="background:conic-gradient(red,yellow,lime,cyan,blue,magenta,red)" onclick="this.nextElementSibling.click()" title="自訂顏色"></button><input type="color" hidden onchange="setBg(this.value)"></div>
   <h5>漸層</h5><div class="dz-sw">${grads.map(g => `<button style="background:linear-gradient(180deg,${g[0]},${g[1]})" onclick="setBg(null,['${g[0]}','${g[1]}'])"></button>`).join("")}</div>
   <h5>照片當背景</h5><button class="dz-b" style="width:100%" onclick="DZ._fileCb=u=>setBgPhoto(u);$('#dzFile').multiple=false;$('#dzFile').click()">選一張照片當背景</button>
   <div class="dz-hint">背景會固定在最底層、不會被誤點移動。</div>`;
}
async function pMine(p){
  await loadAssets();
  const imgs = (ASSETS || []).filter(a => /\.(png|jpe?g|webp|gif|svg)$/i.test(a.name));
  p.innerHTML = head("我的素材") + `<div class="dz-hint">「轉檔工具 → 我的素材」裡的 Logo、印章、簽名都可以在這裡直接用。</div>
   <div class="dz-media">${imgs.map(a => `<div style="background-image:url('/api/assets/file?id=${encodeURIComponent(a.id)}');background-size:contain;background-repeat:no-repeat;background-color:#fff" title="${esc(a.name)}" onclick="dzUsePhoto('/api/assets/file?id=${encodeURIComponent(a.id)}',true)"></div>`).join("") || '<div class="muted">還沒有素材，先到「我的素材」上傳 Logo。</div>'}</div>`;
}
function pLayers(p){
  const objs = DZ.cv.getObjects().slice().reverse(), act = DZ.cv.getActiveObjects();
  const nm = o => o.ffName || (o.type === "textbox" ? "T " + (o.text || "").slice(0, 14) : o.ffFrame ? "▭ 照片框" : o.type === "image" ? "🖼 照片" : o.type === "group" ? "✨ 圖示" : "◼︎ 形狀");
  p.innerHTML = head("圖層") + `<div class="dz-hint">上面的會蓋住下面的。點一下選取，拖不動的是背景。</div>` + objs.map((o, i) => `<div class="dz-tbtn" style="display:flex;gap:6px;align-items:center;padding:7px 10px;${act.includes(o) ? "border-color:var(--accent);background:var(--soft)" : ""}" onclick="dzPick(${objs.length - 1 - i})">
    <span style="flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(nm(o))}</span>${o.ffBg ? "🔒" : `<span onclick="event.stopPropagation();dzLayerMove(${objs.length - 1 - i},1)">▲</span><span onclick="event.stopPropagation();dzLayerMove(${objs.length - 1 - i},-1)">▼</span>`}</div>`).join("");
}
function dzPick(i){ const o = DZ.cv.item(i); if(!o || o.ffBg) return; DZ.cv.setActiveObject(o); DZ.cv.requestRenderAll(); dzSel(); }
function dzLayerMove(i, d){ const o = DZ.cv.item(i); const n = i + d; if(n < 1 || n >= DZ.cv.getObjects().length) return; o.moveTo(n); DZ.cv.requestRenderAll(); dzCommit(); pLayers($("#dzPanel")); }

/* ---------------- 加入物件 ---------------- */
function dzAdd(o, keepPos){
  const W = DZ.doc.w, H = DZ.doc.h;
  if(!keepPos){ const w = o.getScaledWidth(), h = o.getScaledHeight(); o.set({left: (W - w) / 2, top: (H - h) / 2}); }
  DZ.cv.add(o); DZ.cv.setActiveObject(o); DZ.cv.requestRenderAll();
}
function addFrame(k){
  const W = DZ.doc.w, H = DZ.doc.h, m = Math.min(W, H);
  const sz = {rect: [m * .6, m * .45], round: [m * .6, m * .45], circle: [m * .45, m * .45], wide: [W * .9, m * .4], tall: [m * .4, m * .6]}[k];
  const f = makeFrame(0, 0, sz[0], sz[1], k === "circle" ? sz[0] / 2 : k === "round" ? m * .04 : 0);
  dzAdd(f);
}
function makeFrame(x, y, w, h, rx, color){
  const r = new fabric.Rect({left: 0, top: 0, width: w, height: h, rx: rx || 0, ry: rx || 0, fill: color || "rgba(176,144,139,.22)", stroke: "rgba(125,86,81,.45)", strokeWidth: Math.max(2, Math.min(w, h) / 200), strokeDashArray: [Math.min(w, h) / 40, Math.min(w, h) / 60]});
  const fs = Math.max(14, Math.min(w, h) / 9);
  const t = new fabric.Text("＋ 拖照片進來", {fontFamily: "Noto Sans TC", fontSize: fs, fill: "rgba(125,86,81,.8)", originX: "center", originY: "center", left: w / 2, top: h / 2});
  return new fabric.Group([r, t], {left: x, top: y, ffFrame: true, ffRx: rx || 0, ffName: "照片框", subTargetCheck: false});
}
function dzUploadPick(cb){ DZ._fileCb = cb || null; $("#dzFile").multiple = !cb; $("#dzFile").click(); }
async function dzUploadFiles(files, cb){
  for(const f of files){
    const fd = new FormData(); fd.append("file", f, f.name);
    try{ const r = await api("/api/design-media", {method: "POST", body: fd});
      if(cb) cb(r.url); else dzUsePhoto(r.url); }catch(e){ alert(f.name + "：" + e.message); }
  }
  if(DZ.panel === "photos") pPhotos($("#dzPanel"));
}
function dzUsePhoto(url, isAsset){
  const a = DZ.cv.getActiveObject();
  if(a && !isAsset && (a.ffFrame || (a.type === "image" && !a.ffBg))){ fillFrame(a, url); return; }
  fabric.Image.fromURL(url, img => {
    if(!img || !img.width){ alert("這張圖片打不開"); return; }
    const W = DZ.doc.w, H = DZ.doc.h, s = Math.min(W * (isAsset ? .3 : .7) / img.width, H * (isAsset ? .3 : .7) / img.height);
    img.set({scaleX: s, scaleY: s, ffName: isAsset ? "我的素材" : "照片"});
    dzAdd(img);
  });
}
function fillFrame(target, url){
  const bw = target.getScaledWidth(), bh = target.getScaledHeight(), left = target.left, top = target.top, angle = target.angle || 0;
  const rx = target.ffRx || 0;
  fabric.Image.fromURL(url, img => {
    if(!img || !img.width){ alert("這張圖片打不開"); return; }
    const iw = img.width, ih = img.height, s = Math.max(bw / iw, bh / ih), vw = bw / s, vh = bh / s;
    img.set({cropX: (iw - vw) / 2, cropY: (ih - vh) / 2, width: vw, height: vh, scaleX: s, scaleY: s, left, top, angle, ffName: "照片", ffRx: rx});
    if(rx) img.clipPath = new fabric.Rect({width: vw, height: vh, rx: rx / s, ry: rx / s, originX: "center", originY: "center"});
    const idx = DZ.cv.getObjects().indexOf(target);
    DZ.loading = true; DZ.cv.remove(target); DZ.cv.insertAt(img, idx); DZ.loading = false;
    DZ.cv.setActiveObject(img); DZ.cv.requestRenderAll(); dzCommit();
  });
}
function dzReplacePhoto(t){ dzUploadPick(u => fillFrame(t, u)); }
function setBg(color, grad){
  const bg = DZ.cv.getObjects().find(o => o.ffBg);
  const W = DZ.doc.w, H = DZ.doc.h;
  const r = new fabric.Rect({left: 0, top: 0, width: W, height: H, ffBg: true, selectable: false, evented: false, ffName: "背景"});
  r.set("fill", grad ? new fabric.Gradient({type: "linear", gradientUnits: "pixels", coords: {x1: 0, y1: 0, x2: 0, y2: H}, colorStops: [{offset: 0, color: grad[0]}, {offset: 1, color: grad[1]}]}) : color);
  DZ.loading = true; if(bg) DZ.cv.remove(bg); DZ.cv.insertAt(r, 0); DZ.loading = false; DZ.cv.requestRenderAll(); dzCommit();
}
function setBgPhoto(url){
  fabric.Image.fromURL(url, img => {
    const W = DZ.doc.w, H = DZ.doc.h, iw = img.width, ih = img.height, s = Math.max(W / iw, H / ih), vw = W / s, vh = H / s;
    img.set({cropX: (iw - vw) / 2, cropY: (ih - vh) / 2, width: vw, height: vh, scaleX: s, scaleY: s, left: 0, top: 0, ffBg: true, selectable: false, evented: false, ffName: "背景照片"});
    const bg = DZ.cv.getObjects().find(o => o.ffBg);
    DZ.loading = true; if(bg) DZ.cv.remove(bg); DZ.cv.insertAt(img, 0); DZ.loading = false; DZ.cv.requestRenderAll(); dzCommit();
  });
}
function addShape(k){
  const m = Math.min(DZ.doc.w, DZ.doc.h), c = PALETTES[DZ.palette].a, s = m * .3;
  let o;
  if(k === "rect") o = new fabric.Rect({width: s, height: s * .7, fill: c});
  if(k === "round") o = new fabric.Rect({width: s, height: s * .7, fill: c, rx: s * .12, ry: s * .12});
  if(k === "circle") o = new fabric.Circle({radius: s / 2, fill: c});
  if(k === "tri") o = new fabric.Triangle({width: s, height: s * .87, fill: c});
  if(k === "star") o = new fabric.Polygon(starPts(5, s / 2, s / 4.6), {fill: c});
  if(k === "badge") o = new fabric.Polygon(starPts(16, s / 2, s / 2.4), {fill: c});
  if(k === "line") o = new fabric.Rect({width: s * 1.6, height: Math.max(3, m / 160), fill: c, ffName: "線條"});
  if(k === "arrow") o = new fabric.Path("M0 40 L120 40 L120 10 L180 60 L120 110 L120 80 L0 80 Z", {fill: c});
  if(k === "bubble") o = new fabric.Path("M20 0 H180 Q200 0 200 20 V110 Q200 130 180 130 H70 L35 165 L42 130 H20 Q0 130 0 110 V20 Q0 0 20 0 Z", {fill: c});
  if(k === "ribbon") o = new fabric.Path("M0 0 H260 L230 40 L260 80 H0 L30 40 Z", {fill: c});
  if(o.type === "path"){ const r = s * 1.1 / Math.max(o.width, o.height); o.set({scaleX: r, scaleY: r}); }
  dzAdd(o);
}
function starPts(n, R, r){ const p = []; for(let i = 0; i < n * 2; i++){ const a = Math.PI * i / n - Math.PI / 2, rr = i % 2 ? r : R; p.push({x: R + rr * Math.cos(a), y: R + rr * Math.sin(a)}); } return p; }
function addEmoji(e){ const m = Math.min(DZ.doc.w, DZ.doc.h); dzAdd(new fabric.Text(e, {fontSize: m * .16, ffName: "貼圖 " + e})); }
const EMOJI = ["🌴", "🏝️", "☀️", "🌊", "✈️", "🧳", "📸", "🍹", "🦐", "🐠", "🍜", "☕", "🛵", "🗺️", "📍", "⭐", "❤️", "🔥", "🎉", "🎁", "💰", "🧧", "🏮", "🎆", "👍", "😍", "🥳", "⏰", "✅", "❗"];
const ICONS = {
  plane: {n: "飛機", d: "M2 13l8-2V5.5a2 2 0 1 1 4 0V11l8 2v2l-8-1.5V18l2.5 1.5V21L12 20l-4.5 1v-1.5L10 18v-4.5L2 15z"},
  pin: {n: "定位", d: "M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"},
  star: {n: "星星", d: "M12 2l3 6.9 7.5.6-5.7 5 1.8 7.4L12 18l-6.6 3.9 1.8-7.4-5.7-5 7.5-.6z"},
  heart: {n: "愛心", d: "M12 21s-8-5.4-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.6-8 11-8 11z"},
  check: {n: "打勾", d: "M9 16.2l-3.5-3.5L4 14.2l5 5 11-11-1.5-1.4z"},
  clock: {n: "時間", d: "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 10.6l4 2.4-.8 1.3L11 13V6h2z"},
  phone: {n: "電話", d: "M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"},
  camera: {n: "相機", d: "M9 3L7.2 5H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3.2L15 3zm3 15a5 5 0 1 1 0-10 5 5 0 0 1 0 10zm0-2.2a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6z"},
  sun: {n: "太陽", d: "M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10zM11 1h2v3h-2zm0 19h2v3h-2zM1 11h3v2H1zm19 0h3v2h-3zM4.2 5.6l1.4-1.4 2.1 2.1-1.4 1.4zm12.1 12.1l1.4-1.4 2.1 2.1-1.4 1.4zM4.2 18.4l2.1-2.1 1.4 1.4-2.1 2.1zM16.3 6.3l2.1-2.1 1.4 1.4-2.1 2.1z"},
  wave: {n: "海浪", d: "M2 14c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 5 2v2c-2.5 0-2.5-2-5-2s-2.5 2-5 2-2.5-2-5-2-2.5 2-5 2zm0-5c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 5 2v2c-2.5 0-2.5-2-5-2s-2.5 2-5 2-2.5-2-5-2-2.5 2-5 2z"},
  bus: {n: "專車", d: "M4 16c0 .9.4 1.7 1 2.2V20a1 1 0 0 0 1 1h1a1 1 0 0 0 1-1v-1h8v1a1 1 0 0 0 1 1h1a1 1 0 0 0 1-1v-1.8c.6-.5 1-1.3 1-2.2V6c0-3.5-3.6-4-8-4S4 2.5 4 6zm3.5 1a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm9 0a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zM6 11V6h12v5z"},
  food: {n: "美食", d: "M11 2v7c0 1.7-1.3 3-3 3v10H6V12c-1.7 0-3-1.3-3-3V2h1.5v7h1V2H7v7h1V2h1.5v7h.5V2zm5 0c2.2 0 4 2.2 4 6v6h-2v8h-2z"},
  gift: {n: "禮物", d: "M20 7h-2.2A3 3 0 0 0 12 3.8 3 3 0 0 0 6.2 7H4a1 1 0 0 0-1 1v3h8V7h2v4h8V8a1 1 0 0 0-1-1zM9 7a1 1 0 1 1 1-1v1zm5 0V6a1 1 0 1 1 1 1zM4 13v7a1 1 0 0 0 1 1h6v-8zm9 8h6a1 1 0 0 0 1-1v-7h-7z"},
  tag: {n: "標籤", d: "M21.4 11.6l-9-9A2 2 0 0 0 11 2H4a2 2 0 0 0-2 2v7c0 .6.2 1.1.6 1.4l9 9a2 2 0 0 0 2.8 0l7-7a2 2 0 0 0 0-2.8zM6.5 8A1.5 1.5 0 1 1 6.5 5a1.5 1.5 0 0 1 0 3z"},
  calendar: {n: "日期", d: "M19 4h-1V2h-2v2H8V2H6v2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zm0 16H5V9h14zM7 11h5v5H7z"},
  hotel: {n: "住宿", d: "M7 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm12-6h-8v7H3V5H1v15h2v-3h18v3h2v-9a4 4 0 0 0-4-4z"},
  boat: {n: "船", d: "M20 21c-1.4 0-2.8-.5-4-1.3a7 7 0 0 1-8 0c-1.2.8-2.6 1.3-4 1.3H2v2h2c1.4 0 2.7-.3 4-1a8.8 8.8 0 0 0 8 0c1.3.7 2.6 1 4 1h2v-2zM3.9 19H4c1.6 0 3-.9 4-2 1 1.1 2.4 2 4 2s3-.9 4-2c1 1.1 2.4 2 4 2h.1l1.9-6.7c.1-.3 0-.6-.1-.8-.2-.2-.4-.3-.7-.4L20 10.6V6a2 2 0 0 0-2-2h-3V1H9v3H6a2 2 0 0 0-2 2v4.6l-1.3.5c-.3.1-.5.2-.7.4-.1.2-.2.5-.1.8zM6 6h12v4l-6-2-6 2z"},
  arrowr: {n: "箭頭", d: "M12 4l-1.4 1.4 5.6 5.6H4v2h12.2l-5.6 5.6L12 20l8-8z"},
};
function iconSVG(k, color){ return `<svg viewBox="0 0 24 24"><path d="${ICONS[k].d}" fill="${color}"/></svg>`; }
function addIcon(k){
  const p = new fabric.Path(ICONS[k].d, {fill: PALETTES[DZ.palette].a, ffName: "圖示 " + ICONS[k].n});
  const m = Math.min(DZ.doc.w, DZ.doc.h), s = m * .15 / Math.max(p.width, p.height); p.set({scaleX: s, scaleY: s}); dzAdd(p);
}

/* ---------------- 浮動工具列 ---------------- */
function dzSel(){
  const f = $d("#dzFloat"), pop = $d("#dzPop"); if(!f) return; pop.classList.remove("show");
  const cv = DZ.cv, a = cv.getActiveObject();
  if(DZ.panel === "layers") pLayers($("#dzPanel"));
  if(!a){ f.classList.remove("show"); return; }
  const many = a.type === "activeSelection";
  let h = "";
  if(many){
    h += `<span class="muted">已選 ${a.size()} 個</span><span class="sepv"></span>` + [["left", "⇤ 靠左"], ["hc", "↔ 置中"], ["right", "⇥ 靠右"], ["top", "⤒ 靠上"], ["vc", "↕ 置中"], ["bottom", "⤓ 靠下"]].map(([k, l]) => `<button class="ib" onclick="dzAlign('${k}')">${l}</button>`).join("");
  } else if(a.type === "textbox" || a.type === "text"){
    const ff = FONTS.find(x => x[0] === a.fontFamily) ? a.fontFamily : FONTS[0][0];
    h += `<select onchange="dzSet('fontFamily',this.value)">${FONTS.map(([v, l]) => `<option value="${v}" ${v === ff ? "selected" : ""}>${l}</option>`).join("")}</select>
      <input type="number" min="6" max="2000" value="${Math.round(a.fontSize * (a.scaleX || 1))}" onchange="dzFontSize(+this.value)" title="字級">
      <input type="color" value="${toHex(a.fill)}" oninput="dzSet('fill',this.value)" title="文字顏色">
      <button class="ib ${a.fontWeight == 700 || a.fontWeight === "bold" ? "on" : ""}" onclick="dzSet('fontWeight',(DZ.cv.getActiveObject().fontWeight==700||DZ.cv.getActiveObject().fontWeight==='bold')?400:700);dzSel()"><b>B</b></button>
      <button class="ib" onclick="dzCycleAlign()" title="對齊">${{left: "⇤", center: "≡", right: "⇥", justify: "☰"}[a.textAlign || "left"]} 對齊</button>
      <button class="ib" onclick="dzPop('text')">✦ 效果</button>`;
  } else if(a.type === "image"){
    h += `<button class="ib" onclick="dzReplacePhoto(DZ.cv.getActiveObject())">🔁 換照片</button>
      <button class="ib" onclick="dzPop('filter')">🎨 濾鏡</button>
      <button class="ib" onclick="dzRemoveBg()">✂️ 去背</button>
      <button class="ib" onclick="dzFlip()">⇋ 翻轉</button>`;
  } else if(a.ffFrame){
    h += `<button class="ib" onclick="dzReplacePhoto(DZ.cv.getActiveObject())">📷 放照片</button>`;
  } else {
    const fill = typeof a.fill === "string" ? a.fill : "#cccccc";
    h += `<label class="muted">填色 <input type="color" value="${toHex(fill)}" oninput="dzSet('fill',this.value)"></label>
      <label class="muted">外框 <input type="color" value="${toHex(a.stroke || "#000000")}" oninput="dzSet('stroke',this.value);if(!DZ.cv.getActiveObject().strokeWidth)dzSet('strokeWidth',Math.min(DZ.doc.w,DZ.doc.h)/200)"></label>
      ${a.stroke ? `<button class="ib" onclick="dzSet('stroke',null);dzSet('strokeWidth',0);dzSel()">無外框</button>` : ""}
      ${a.type === "rect" ? `<label class="muted">圓角 <input type="number" min="0" value="${Math.round(a.rx || 0)}" onchange="dzSet('rx',+this.value);dzSet('ry',+this.value)"></label>` : ""}`;
  }
  if(!many) h += `<span class="sepv"></span><label class="muted" title="透明度">透明 <input type="number" min="0" max="100" step="10" value="${Math.round((a.opacity ?? 1) * 100)}" onchange="dzSet('opacity',this.value/100)" style="width:52px"></label>`;
  h += `<span class="sepv"></span><button class="ib" onclick="dzOrder(1)" title="往上一層">⬆</button><button class="ib" onclick="dzOrder(-1)" title="往下一層">⬇</button>
    <button class="ib" onclick="dzDup()" title="複製（⌘D）">⧉</button><button class="ib" onclick="dzLock()" title="鎖定位置">${a.ffLock ? "🔒" : "🔓"}</button><button class="ib" onclick="dzDel()" title="刪除（Delete）">🗑</button>`;
  f.innerHTML = h; f.classList.add("show");
}
function toHex(c){ if(!c || typeof c !== "string") return "#000000"; if(/^#[0-9a-f]{6}$/i.test(c)) return c; try{ return "#" + new fabric.Color(c).toHex(); }catch(e){ return "#000000"; } }
function dzSet(k, v){
  const a = DZ.cv.getActiveObject(); if(!a) return;
  const apply = o => { if(o.ffFrame && k === "fill") return; o.set(k, v); if(o.type === "textbox" && o.isEditing) o.setSelectionStyles({[k]: v}); };
  if(a.type === "activeSelection") a.getObjects().forEach(apply); else apply(a);
  if(k === "fontFamily") document.fonts.load(`40px ${v.split(",")[0]}`).finally(() => { a.initDimensions && a.initDimensions(); DZ.cv.requestRenderAll(); });
  DZ.cv.requestRenderAll(); clearTimeout(DZ.setT); DZ.setT = setTimeout(dzCommit, 300);
}
function dzFontSize(v){ const a = DZ.cv.getActiveObject(); if(!a || !v) return; a.set({fontSize: v / (a.scaleX || 1)}); DZ.cv.requestRenderAll(); dzCommit(); }
function dzCycleAlign(){ const a = DZ.cv.getActiveObject(); const o = ["left", "center", "right"]; a.set("textAlign", o[(o.indexOf(a.textAlign) + 1) % 3]); DZ.cv.requestRenderAll(); dzCommit(); dzSel(); }
function dzPop(kind){
  const pop = $d("#dzPop"), a = DZ.cv.getActiveObject(); if(!a) return;
  if(pop.classList.contains("show") && pop.dataset.k === kind){ pop.classList.remove("show"); return; }
  pop.dataset.k = kind;
  const u = Math.min(DZ.doc.w, DZ.doc.h) / 100;
  if(kind === "text"){
    const sh = a.shadow;
    pop.innerHTML = `<b>文字效果</b>
     <label>描邊 <input type="color" value="${toHex(a.stroke || "#1F3B4D")}" oninput="dzSet('stroke',this.value);dzSet('paintFirst','stroke')"><input type="range" min="0" max="30" value="${Math.round((a.strokeWidth || 0) / u * 10)}" oninput="dzSet('strokeWidth',this.value*${u}/10);dzSet('paintFirst','stroke')"></label>
     <label>陰影 <input type="checkbox" ${sh ? "checked" : ""} onchange="dzSet('shadow',this.checked?new fabric.Shadow({color:'rgba(0,0,0,.45)',blur:${u * 2},offsetX:0,offsetY:${u * .6}}):null)"></label>
     <label>底色 <input type="checkbox" ${a.backgroundColor ? "checked" : ""} onchange="dzSet('backgroundColor',this.checked?'#E46F5C':'')"><input type="color" value="${toHex(a.backgroundColor || "#E46F5C")}" oninput="dzSet('backgroundColor',this.value)"></label>
     <label>字距 <input type="range" min="-50" max="1000" value="${a.charSpacing || 0}" oninput="dzSet('charSpacing',+this.value)"></label>
     <label>行距 <input type="range" min="80" max="250" value="${Math.round((a.lineHeight || 1.2) * 100)}" oninput="dzSet('lineHeight',this.value/100)"></label>`;
  } else if(kind === "filter"){
    pop.innerHTML = `<b>濾鏡</b><div class="dz-chips" style="margin-top:8px">${Object.keys(FILTERS).map(k => `<span class="dz-chip ${a.ffFilter === k ? "on" : ""}" onclick="dzFilter('${k}')">${k}</span>`).join("")}</div>
     <label>亮度 <input type="range" min="-40" max="40" value="${a.ffBright || 0}" oninput="dzAdj('ffBright',+this.value)"></label>
     <label>對比 <input type="range" min="-40" max="40" value="${a.ffContrast || 0}" oninput="dzAdj('ffContrast',+this.value)"></label>
     <label>飽和 <input type="range" min="-60" max="60" value="${a.ffSat || 0}" oninput="dzAdj('ffSat',+this.value)"></label>`;
  }
  const f = $d("#dzFloat"); pop.style.top = (f.offsetTop + f.offsetHeight + 8) + "px";
  pop.classList.add("show");
}
const F = fabric.Image.filters;
const FILTERS = {
  "原圖": () => [], "黑白": () => [new F.Grayscale()], "復古": () => [new F.Sepia(), new F.Contrast({contrast: .05})],
  "明亮": () => [new F.Brightness({brightness: .08}), new F.Saturation({saturation: .15})],
  "鮮豔": () => [new F.Saturation({saturation: .45}), new F.Contrast({contrast: .1})],
  "冷色": () => [new F.ColorMatrix({matrix: [0.9, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1.12, 0, 0.02, 0, 0, 0, 1, 0]})],
  "暖色": () => [new F.ColorMatrix({matrix: [1.12, 0, 0, 0, 0.02, 0, 1.03, 0, 0, 0, 0, 0, 0.88, 0, 0, 0, 0, 0, 1, 0]})],
  "柔和": () => [new F.Contrast({contrast: -0.12}), new F.Brightness({brightness: .05}), new F.Saturation({saturation: -.1})],
};
function dzApplyFilters(a){
  const list = (FILTERS[a.ffFilter || "原圖"] || FILTERS["原圖"])();
  if(a.ffBright) list.push(new F.Brightness({brightness: a.ffBright / 100}));
  if(a.ffContrast) list.push(new F.Contrast({contrast: a.ffContrast / 100}));
  if(a.ffSat) list.push(new F.Saturation({saturation: a.ffSat / 100}));
  a.filters = list; a.applyFilters(); DZ.cv.requestRenderAll(); clearTimeout(DZ.setT); DZ.setT = setTimeout(dzCommit, 300);
}
function dzFilter(k){ const a = DZ.cv.getActiveObject(); a.ffFilter = k; dzApplyFilters(a); dzPop("filter"); dzPop("filter"); }
function dzAdj(k, v){ const a = DZ.cv.getActiveObject(); a[k] = v; dzApplyFilters(a); }
["ffFilter", "ffBright", "ffContrast", "ffSat"].forEach(k => PROPS.push(k));
async function dzRemoveBg(){
  const a = DZ.cv.getActiveObject(); if(!a || a.type !== "image") return;
  const src = a.getSrc(); const m = src.match(/\/api\/design-media\/([^?#]+)/);
  if(!m){ alert("這張圖要先用「上傳」放進來才能去背"); return; }
  const st = $d("#dzStage"); const busy = document.createElement("div"); busy.className = "dz-busy"; busy.textContent = "去背中，大約 5～20 秒…"; st.appendChild(busy);
  try{
    let r = await fetch(`/api/design-media/${m[1]}/removebg`, {method: "POST"}); let j = await r.json();
    if(!r.ok && j.model){ busy.remove(); if(!await ensureModel(j.model)) return; st.appendChild(busy); r = await fetch(`/api/design-media/${m[1]}/removebg`, {method: "POST"}); j = await r.json(); }
    if(!r.ok) throw new Error(j.error || "去背失敗");
    const box = {w: a.getScaledWidth(), h: a.getScaledHeight(), left: a.left, top: a.top, angle: a.angle};
    fabric.Image.fromURL(j.url, img => {
      const s = Math.min(box.w / img.width, box.h / img.height);
      img.set({scaleX: s, scaleY: s, left: box.left + (box.w - img.width * s) / 2, top: box.top + (box.h - img.height * s) / 2, angle: box.angle, ffName: "去背照片"});
      const idx = DZ.cv.getObjects().indexOf(a); DZ.loading = true; DZ.cv.remove(a); DZ.cv.insertAt(img, idx); DZ.loading = false;
      DZ.cv.setActiveObject(img); DZ.cv.requestRenderAll(); dzCommit();
    });
  }catch(e){ alert(e.message); } finally { busy.remove(); }
}
function dzFlip(){ const a = DZ.cv.getActiveObject(); a.set("flipX", !a.flipX); DZ.cv.requestRenderAll(); dzCommit(); }
function dzOrder(d){ const a = DZ.cv.getActiveObject(); if(!a) return; const i = DZ.cv.getObjects().indexOf(a); const n = Math.max(1, Math.min(i + d, DZ.cv.getObjects().length - 1)); a.moveTo(n); DZ.cv.requestRenderAll(); dzCommit(); }
function dzDup(){
  const a = DZ.cv.getActiveObject(); if(!a) return;
  a.clone(c => { DZ.cv.discardActiveObject(); const d = Math.min(DZ.doc.w, DZ.doc.h) * .03;
    c.set({left: c.left + d, top: c.top + d, evented: true});
    if(c.type === "activeSelection"){ c.canvas = DZ.cv; c.forEachObject(o => DZ.cv.add(o)); c.setCoords(); } else DZ.cv.add(c);
    DZ.cv.setActiveObject(c); DZ.cv.requestRenderAll(); }, PROPS);
}
function dzLock(){ const a = DZ.cv.getActiveObject(); if(!a) return; const l = !a.ffLock;
  a.set({ffLock: l, lockMovementX: l, lockMovementY: l, lockScalingX: l, lockScalingY: l, lockRotation: l, hasControls: !l}); DZ.cv.requestRenderAll(); dzCommit(); dzSel(); }
function dzDel(){ const a = DZ.cv.getActiveObjects(); if(!a.length) return; DZ.loading = true; a.forEach(o => { if(!o.ffBg) DZ.cv.remove(o); }); DZ.loading = false; DZ.cv.discardActiveObject(); DZ.cv.requestRenderAll(); dzCommit(); dzSel(); }
function dzAlign(k){
  const a = DZ.cv.getActiveObject(); if(!a || a.type !== "activeSelection") return;
  // 用整組座標對齊（activeSelection 內的物件座標以群組中心為原點）
  a.getObjects().forEach(o => {
    const w = o.getScaledWidth(), h = o.getScaledHeight(), hw = a.width / 2, hh = a.height / 2;
    if(k === "left") o.set("left", -hw); if(k === "right") o.set("left", hw - w); if(k === "hc") o.set("left", -w / 2);
    if(k === "top") o.set("top", -hh); if(k === "bottom") o.set("top", hh - h); if(k === "vc") o.set("top", -h / 2);
    o.setCoords();
  });
  DZ.cv.requestRenderAll(); dzCommit();
}

/* ---------------- 對齊輔助線 ---------------- */
function dzSnap(e){
  const o = e.target, W = DZ.doc.w, H = DZ.doc.h, th = 8 / DZ.zoom;
  const w = o.getScaledWidth(), h = o.getScaledHeight(), cx = o.left + w / 2, cy = o.top + h / 2; DZ.guides = [];
  if(o.originX !== "left" || o.angle) return;
  if(Math.abs(cx - W / 2) < th){ o.set("left", W / 2 - w / 2); DZ.guides.push(["v", W / 2]); }
  if(Math.abs(cy - H / 2) < th){ o.set("top", H / 2 - h / 2); DZ.guides.push(["h", H / 2]); }
}
function dzDrawGuides(){
  if(!DZ.guides || !DZ.guides.length) return; const c = DZ.cv.getSelectionContext(), z = DZ.zoom;
  c.save(); c.strokeStyle = "#EC4899"; c.lineWidth = 1; c.setLineDash([5, 4]);
  DZ.guides.forEach(([t, v]) => { c.beginPath(); if(t === "v"){ c.moveTo(v * z, 0); c.lineTo(v * z, DZ.doc.h * z); } else { c.moveTo(0, v * z); c.lineTo(DZ.doc.w * z, v * z); } c.stroke(); });
  c.restore();
}

/* ---------------- 鍵盤 ---------------- */
function dzKeys(e){
  if(!$("#designer") || !$("#designer").classList.contains("show") || !DZ.cv) return;
  const tag = (document.activeElement || {}).tagName; if(["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
  const a = DZ.cv.getActiveObject(); if(a && a.isEditing) return;
  const mod = e.metaKey || e.ctrlKey;
  if(mod && e.key.toLowerCase() === "z"){ e.preventDefault(); e.shiftKey ? dzRedo() : dzUndo(); return; }
  if(mod && e.key.toLowerCase() === "y"){ e.preventDefault(); dzRedo(); return; }
  if(mod && e.key.toLowerCase() === "d"){ e.preventDefault(); dzDup(); return; }
  if(mod && e.key.toLowerCase() === "c" && a){ a.clone(c => DZ.clip = c, PROPS); return; }
  if(mod && e.key.toLowerCase() === "v" && DZ.clip){ e.preventDefault(); const s = DZ.cv.getActiveObject(); DZ.cv.setActiveObject(DZ.clip); dzDup(); return; }
  if((e.key === "Delete" || e.key === "Backspace") && a){ e.preventDefault(); dzDel(); return; }
  if(a && e.key.startsWith("Arrow")){ e.preventDefault(); const d = (e.shiftKey ? 10 : 1) / DZ.zoom * 2;
    if(e.key === "ArrowLeft") a.left -= d; if(e.key === "ArrowRight") a.left += d; if(e.key === "ArrowUp") a.top -= d; if(e.key === "ArrowDown") a.top += d;
    a.setCoords(); DZ.cv.requestRenderAll(); clearTimeout(DZ.setT); DZ.setT = setTimeout(dzCommit, 400); }
  if(e.key === "Escape"){ DZ.cv.discardActiveObject(); DZ.cv.requestRenderAll(); dzSel(); }
}

/* ---------------- 一鍵換尺寸 ---------------- */
function dzResizeDlg(){
  const m = document.createElement("div"); m.className = "dz-modal";
  m.innerHTML = `<div class="box"><h3>📐 一鍵換尺寸</h3><p class="muted">會複製一份新的作品，自動把內容排到新尺寸，原本這份不會動。換完再微調一下位置就好。</p>
   <div class="opts">${SIZES.filter(s => s.w !== DZ.doc.w || s.h !== DZ.doc.h).map(s => `<div class="opt2" data-id="${s.id}">${s.name}<small>${s.w}×${s.h}</small></div>`).join("")}</div>
   <div class="row" style="display:flex;gap:8px;justify-content:flex-end;margin-top:12px"><button class="dz-b" onclick="this.closest('.dz-modal').remove()">取消</button><button class="dz-b p" id="dzRsGo" disabled>建立新尺寸</button></div></div>`;
  document.body.appendChild(m); let pick = null;
  m.querySelectorAll(".opt2").forEach(o => o.onclick = () => { m.querySelectorAll(".opt2").forEach(x => x.classList.toggle("on", x === o)); pick = o.dataset.id; m.querySelector("#dzRsGo").disabled = false; });
  m.querySelector("#dzRsGo").onclick = async () => { const s = SIZES.find(x => x.id === pick); m.remove(); await dzSaveNow(); dzResizeTo(s); };
}
function dzResizeTo(s){
  const W1 = DZ.doc.w, H1 = DZ.doc.h, W2 = s.w, H2 = s.h, sx = W2 / W1, sy = H2 / H1, k = Math.min(sx, sy);
  const pages = DZ.doc.pages.map(p => { const j = JSON.parse(JSON.stringify(p || {objects: []}));
    j.objects = (j.objects || []).map(o => {
      const w = (o.width || 0) * (o.scaleX || 1), h = (o.height || 0) * (o.scaleY || 1);
      if(o.ffBg){
        if(o.type === "image"){ const iw = o.width / 1, ih = o.height / 1; const full = {w: (o.cropX || 0) * 2 + o.width, h: (o.cropY || 0) * 2 + o.height};
          const sc = Math.max(W2 / full.w, H2 / full.h), vw = W2 / sc, vh = H2 / sc; return {...o, cropX: (full.w - vw) / 2, cropY: (full.h - vh) / 2, width: vw, height: vh, scaleX: sc, scaleY: sc, left: 0, top: 0}; }
        const fill = o.fill && o.fill.coords ? {...o.fill, coords: {x1: 0, y1: 0, x2: 0, y2: H2}} : o.fill;
        return {...o, width: W2, height: H2, scaleX: 1, scaleY: 1, left: 0, top: 0, fill};
      }
      const cx = o.left + w / 2, cy = o.top + h / 2;
      if(w >= W1 * .95 && o.type === "image"){ // 滿版寬的照片：重新裁切填滿新寬度
        const full = {w: (o.cropX || 0) * 2 + o.width, h: (o.cropY || 0) * 2 + o.height}, bw = W2, bh = h * sy;
        const sc = Math.max(bw / full.w, bh / full.h), vw = bw / sc, vh = bh / sc;
        return {...o, cropX: (full.w - vw) / 2, cropY: (full.h - vh) / 2, width: vw, height: vh, scaleX: sc, scaleY: sc, left: 0, top: cy * sy - bh / 2, clipPath: o.clipPath ? {...o.clipPath, width: vw, height: vh} : o.clipPath};
      }
      if(w >= W1 * .95 && o.type === "rect") return {...o, left: 0, width: W2 / (o.scaleX || 1), top: cy * sy - h * k / 2, height: o.height * k};
      const nw = w * k, nh = h * k;
      const n = {...o, left: cx * sx - nw / 2, top: cy * sy - nh / 2};
      if(o.type === "textbox"){ n.fontSize = o.fontSize * k; n.width = o.width * k; if(o.strokeWidth) n.strokeWidth = o.strokeWidth * k; }
      else { n.scaleX = (o.scaleX || 1) * k; n.scaleY = (o.scaleY || 1) * k; }
      if(n.left < 0 && n.left + nw > 0 && nw < W2) n.left = Math.max(0, n.left); if(n.left + nw > W2 && nw < W2) n.left = W2 - nw;
      if(n.top + nh > H2 && nh < H2) n.top = H2 - nh; if(n.top < 0 && nh < H2) n.top = 0;
      return n;
    }); return j; });
  DZ.doc = {id: "d" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), name: DZ.doc.name.replace(/（.*?）$/, "") + `（${s.name}）`, w: W2, h: H2, pages, cur: 0};
  if(DZ.cv){ DZ.cv.dispose(); DZ.cv = null; }
  dzEditor(() => { dzCommit(true); dzSaveNow(); });
}

/* ---------------- 匯出 ---------------- */
function dzExportDlg(){
  const n = DZ.doc.pages.length, m = document.createElement("div"); m.className = "dz-modal";
  const print = DZ.doc.w >= 2000;
  m.innerHTML = `<div class="box"><h3>⬇ 匯出</h3>
   <div class="muted">格式</div><div class="opts" id="exF">
    <div class="opt2 ${print ? "" : "on"}" data-v="png">PNG<small>畫質最好，發社群推薦</small></div><div class="opt2" data-v="jpg">JPG<small>檔案比較小</small></div>
    <div class="opt2 ${print ? "on" : ""}" data-v="pdf">PDF<small>列印、傳檔用${n > 1 ? "，多頁合成一份" : ""}</small></div><div class="opt2" data-v="clip">複製到剪貼簿<small>直接貼到 LINE、Word</small></div></div>
   ${n > 1 ? `<div class="muted">頁面</div><div class="opts" id="exP"><div class="opt2 on" data-v="all">全部 ${n} 頁</div><div class="opt2" data-v="cur">只要這一頁</div></div>` : ""}
   <div class="muted">尺寸</div><div class="opts" id="exS"><div class="opt2 on" data-v="1">原尺寸<small>${DZ.doc.w}×${DZ.doc.h}</small></div><div class="opt2" data-v="2">2 倍（更清楚）<small>${DZ.doc.w * 2}×${DZ.doc.h * 2}</small></div></div>
   <div class="msg" id="exMsg" style="margin-top:6px"></div>
   <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:12px"><button class="dz-b" onclick="this.closest('.dz-modal').remove()">關閉</button><button class="dz-b p" id="exGo">匯出</button></div></div>`;
  document.body.appendChild(m);
  m.querySelectorAll(".opts").forEach(g => g.querySelectorAll(".opt2").forEach(o => o.onclick = () => g.querySelectorAll(".opt2").forEach(x => x.classList.toggle("on", x === o))));
  const val = id => { const e = m.querySelector(`#${id} .opt2.on`); return e ? e.dataset.v : null; };
  m.querySelector("#exGo").onclick = async () => {
    const fmt = val("exF"), mult = +val("exS"), which = val("exP") || "all", msg = m.querySelector("#exMsg"), go = m.querySelector("#exGo");
    go.disabled = true; msg.textContent = "產生中…"; await dzSaveNow();
    try{
      const idx = (which === "cur" || fmt === "clip") ? [DZ.doc.cur] : DZ.doc.pages.map((_, i) => i);
      DZ.emptyFrames = 0;
      const pages = []; for(const i of idx) pages.push(await renderPage(i, mult, fmt === "jpg" ? "jpeg" : "png", true));
      const warn = DZ.emptyFrames ? `（有 ${DZ.emptyFrames} 個照片框還沒放照片，匯出時先拿掉了）` : "";
      if(fmt === "clip"){ const b = await (await fetch(pages[0])).blob(); await navigator.clipboard.write([new ClipboardItem({"image/png": b})]); msg.textContent = "✅ 已複製，可以直接貼上" + warn; }
      else { const r = await post("/api/design-export", {format: fmt, name: DZ.doc.name, pages, dpi: DZ.doc.w >= 2000 ? 300 : 150});
        msg.innerHTML = `✅ 已存好：${esc(r.name)}${warn}　<a href="#" onclick='openFolder(${JSON.stringify(r.path)});return false'>打開資料夾</a>`; }
    }catch(e){ msg.textContent = (fmt === "clip" ? "這個視窗不能直接複製，請改用 PNG：" : "匯出失敗：") + e.message; }
    go.disabled = false;
  };
}
