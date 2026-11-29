/* 設計室版型：每個版型是一個函式，依尺寸（W×H）和配色自動排版，所以任何尺寸都能套 */
"use strict";
function TB(W, H, P){
  const u = Math.min(W, H) / 100, L = W > H * 1.2, T = H > W * 1.45;
  const o = [];
  const api = {
    u, L, T, W, H, P, o,
    bg(fill, grad){ const r = new fabric.Rect({left: 0, top: 0, width: W, height: H, ffBg: true, selectable: false, evented: false, ffName: "背景"});
      r.set("fill", grad ? new fabric.Gradient({type: "linear", gradientUnits: "pixels", coords: {x1: 0, y1: 0, x2: 0, y2: H}, colorStops: grad.map((c, i) => ({offset: i / (grad.length - 1), color: c}))}) : fill); o.push(r); return r; },
    rect(x, y, w, h, fill, ex){ const r = new fabric.Rect({left: x, top: y, width: w, height: h, fill, ...ex}); o.push(r); return r; },
    circ(cx, cy, r, fill, ex){ const c = new fabric.Circle({left: cx - r, top: cy - r, radius: r, fill, ...ex}); o.push(c); return c; },
    grad(x, y, w, h, c1, c2){ const r = new fabric.Rect({left: x, top: y, width: w, height: h, ffName: "漸層遮罩"});
      r.set("fill", new fabric.Gradient({type: "linear", gradientUnits: "pixels", coords: {x1: 0, y1: 0, x2: 0, y2: h}, colorStops: [{offset: 0, color: c1}, {offset: 1, color: c2}]})); o.push(r); return r; },
    frame(x, y, w, h, rx, col){ const f = makeFrame(x, y, w, h, rx, col); o.push(f); return f; },
    text(s, x, y, w, size, ex){
      const t = new fabric.Textbox(s, {left: x, top: y, width: w, fontSize: size * u, fontFamily: "Noto Sans TC", fill: P.dark, lineHeight: 1.18, textAlign: "left", splitByGrapheme: true, ...ex});
      if(ex && ex.shadowOn) t.set("shadow", new fabric.Shadow({color: "rgba(0,0,0,.35)", blur: 2.2 * u, offsetX: 0, offsetY: .5 * u}));
      if(ex && ex.strokeW){ t.set({stroke: ex.strokeC || P.dark, strokeWidth: ex.strokeW * u, paintFirst: "stroke"}); }
      o.push(t); return t; },
    icon(k, x, y, size, fill){ const p = new fabric.Path(ICONS[k].d, {fill, ffName: "圖示 " + ICONS[k].n}); const s = size * u / 24; p.set({left: x, top: y, scaleX: s, scaleY: s}); o.push(p); return p; },
    poly(pts, fill, ex){ const p = new fabric.Polygon(pts, {fill, ...ex}); o.push(p); return p; },
  };
  return api;
}

const TEMPLATES = [
 {id: "trip", name: "海島行程", cat: "旅遊行程", kw: "行程 套裝 小包團", build(b){
   const {W, H, u, L, P} = b; b.bg(P.c);
   if(L){ b.frame(0, 0, W * .55, H); const x = W * .6, w = W * .36;
     b.text("海島假期\n4 天 3 夜", x, H * .12, w, 11, {fontWeight: 700, fill: P.a});
     b.text("專車接送 ‧ 中文導遊 ‧ 小包團", x, H * .48, w, 3.6, {fill: P.dark});
     b.rect(x, H * .66, w * .7, 14 * u, P.d, {rx: 3 * u, ry: 3 * u}); b.text("每人 NT$ 18,900 起", x + 3 * u, H * .66 + 4.2 * u, w * .7 - 6 * u, 4.6, {fontWeight: 700, fill: "#fff"});
     b.text("@你的帳號", x, H * .9, w, 2.6, {fill: P.dark, opacity: .7}); return; }
   b.frame(0, 0, W, H * .6);
   b.rect(W * .06, H * .52, W * .88, H * .42, P.c, {rx: 3 * u, ry: 3 * u, shadow: new fabric.Shadow({color: "rgba(0,0,0,.12)", blur: 4 * u, offsetY: 1 * u})});
   b.text("海島假期 4 天 3 夜", W * .11, H * .56, W * .78, 9, {fontWeight: 700, fill: P.a});
   b.text("專車接送 ‧ 中文導遊 ‧ 小包團\n跳島浮潛 ‧ 夕陽纜車 ‧ 夜市美食", W * .11, H * .56 + 13 * u, W * .78, 3.8, {fill: P.dark, lineHeight: 1.5});
   b.rect(W * .5, H * .84, W * .4, 10 * u, P.d, {rx: 5 * u, ry: 5 * u}); b.text("NT$ 18,900 起", W * .5, H * .84 + 2 * u, W * .4, 5, {fontWeight: 700, fill: "#fff", textAlign: "center"});
   b.text("@你的帳號", W * .11, H * .855, W * .35, 2.8, {fill: P.dark, opacity: .7});
 }},
 {id: "city", name: "滿版照片大標題", cat: "旅遊行程", kw: "景點 滿版 封面", build(b){
   const {W, H, u, P} = b; b.bg(P.a); b.frame(0, 0, W, H);
   b.grad(0, H * .45, W, H * .55, "rgba(0,0,0,0)", "rgba(0,0,0,.6)");
   b.text("城市漫遊", W * .07, H * .66, W * .86, 13, {fontWeight: 700, fill: "#fff", shadowOn: true});
   b.text("走進巷弄，吃一碗最道地的早餐", W * .07, H * .66 + 17 * u, W * .86, 4.4, {fill: "#fff"});
   b.rect(W * .07, H * .66 - 6 * u, 16 * u, 1.2 * u, P.d);
 }},
 {id: "days", name: "每日行程表", cat: "旅遊行程", kw: "day1 行程表 時間軸", build(b){
   const {W, H, u, L, P} = b; b.bg(P.c);
   b.rect(0, 0, W, L ? H * .26 : H * .2, P.a);
   b.text("4 天 3 夜行程", W * .07, (L ? H * .26 : H * .2) / 2 - 6 * u, W * .86, 9, {fontWeight: 700, fill: P.ink});
   const days = [["Day 1", "抵達 ‧ 專車接機 ‧ 夜市晚餐"], ["Day 2", "跳島浮潛 ‧ 海鮮午餐 ‧ 夕陽酒吧"], ["Day 3", "纜車 ‧ 水上樂園 ‧ 按摩放鬆"], ["Day 4", "早市散步 ‧ 送機回家"]];
   const top = (L ? H * .32 : H * .26), gap = (H * .92 - top) / days.length;
   b.rect(W * .14 - .4 * u, top + 3 * u, .8 * u, gap * (days.length - 1), P.b);
   days.forEach(([d, t], i) => { const y = top + gap * i;
     b.circ(W * .14, y + 3 * u, 3.2 * u, P.d); b.text(d, W * .2, y, W * .3, 4.6, {fontWeight: 700, fill: P.a}); b.text(t, W * .2, y + 6.5 * u, W * .72, 3.6, {fill: P.dark}); });
 }},
 {id: "early", name: "早鳥優惠", cat: "優惠促銷", kw: "折扣 優惠 早鳥", build(b){
   const {W, H, u, L, P} = b; b.bg(null, [P.b, P.c]);
   b.circ(W * (L ? .78 : .5), H * (L ? .5 : .66), Math.min(W, H) * (L ? .36 : .3), "#fff", {opacity: .55});
   b.frame(W * (L ? .78 : .5) - Math.min(W, H) * (L ? .3 : .25), H * (L ? .5 : .66) - Math.min(W, H) * (L ? .3 : .25), Math.min(W, H) * (L ? .6 : .5), Math.min(W, H) * (L ? .6 : .5), Math.min(W, H) * (L ? .3 : .25));
   const x = W * .07, w = L ? W * .5 : W * .86;
   b.text("EARLY BIRD", x, H * (L ? .14 : .07), w, 3.4, {fill: P.a, charSpacing: 500, fontWeight: 700});
   b.text("早鳥優惠", x, H * (L ? .14 : .07) + 6 * u, w, L ? 14 : 15, {fontWeight: 700, fill: P.dark});
   b.rect(x, H * (L ? .14 : .07) + 25 * u, (L ? 40 : 52) * u, 11 * u, P.d, {rx: 2 * u, ry: 2 * u});
   b.text("每人立減 NT$2,000", x + 2.5 * u, H * (L ? .14 : .07) + 27.4 * u, (L ? 40 : 52) * u - 5 * u, 4.6, {fontWeight: 700, fill: "#fff", textAlign: "center"});
   b.text("12/31 前報名　名額有限", x, H * (L ? .14 : .07) + 40 * u, w, 3.8, {fill: P.dark});
 }},
 {id: "last", name: "限量名額", cat: "優惠促銷", kw: "限量 最後 名額 倒數", build(b){
   const {W, H, u, L, P} = b; b.bg(P.a);
   b.poly(starPts(18, Math.min(W, H) * .32, Math.min(W, H) * .28), P.d, {left: W / 2 - Math.min(W, H) * .32, top: H * (L ? .5 : .42) - Math.min(W, H) * .32});
   b.text("最後", 0, H * (L ? .5 : .42) - 15 * u, W, 6, {fill: "#fff", textAlign: "center", fontWeight: 700});
   b.text("3 位", 0, H * (L ? .5 : .42) - 7 * u, W, 16, {fill: "#fff", textAlign: "center", fontWeight: 700, fontFamily: "Arial Black, Arial, sans-serif"});
   b.text("1 月 18 日出發　海島 4 天 3 夜", W * .08, H * (L ? .86 : .8), W * .84, 4.6, {fill: P.ink, textAlign: "center", fontWeight: 700});
   b.text("私訊我們預留位置", W * .08, H * (L ? .86 : .8) + 8 * u, W * .84, 3.6, {fill: P.ink, textAlign: "center", opacity: .85});
 }},
 {id: "festival", name: "節慶祝賀", cat: "節慶", kw: "新年 春節 中秋 聖誕", build(b){
   const {W, H, u, P} = b; b.bg(null, [P.a, P.dark]);
   const fr = Math.min(W, H);
   b.rect(W * .05, H * .05, W * .9, H * .9, "rgba(0,0,0,0)", {stroke: P.d, strokeWidth: .8 * u});
   b.rect(W * .07, H * .07, W * .86, H * .86, "rgba(0,0,0,0)", {stroke: P.d, strokeWidth: .3 * u});
   b.text("新春快樂", 0, H * .3, W, 15, {fill: P.d, textAlign: "center", fontWeight: 700, fontFamily: "Kaiti TC, DFKai-SB, BiauKai, serif"});
   b.text("祝您 新的一年 出遊平安 處處好風景", W * .12, H * .3 + 22 * u, W * .76, 4.2, {fill: P.ink, textAlign: "center"});
   b.circ(W / 2, H * .3 - 9 * u, 4 * u, P.d);
   b.text("@你的帳號", 0, H * .86, W, 3, {fill: P.ink, textAlign: "center", opacity: .8});
 }},
 {id: "notice", name: "本週出團公告", cat: "公告", kw: "公告 通知 出團", build(b){
   const {W, H, u, P} = b; b.bg("#ffffff");
   b.rect(0, 0, W, 2.2 * u, P.a);
   b.text("本週出團", W * .08, H * .08, W * .84, 10, {fontWeight: 700, fill: P.dark});
   b.text("12/2 – 12/8", W * .08, H * .08 + 13 * u, W * .84, 4.4, {fill: P.a, fontWeight: 700});
   const rows = [["12/2", "海島 4 天 3 夜", "6 位"], ["12/4", "古城 5 天 4 夜", "4 位"], ["12/6", "高原 + 海灣 6 天", "8 位"]];
   rows.forEach((r, i) => { const y = H * .32 + i * 15 * u;
     b.rect(W * .08, y, W * .84, 12 * u, P.c, {rx: 2 * u, ry: 2 * u}); b.text(r[0], W * .11, y + 3.4 * u, 16 * u, 4.4, {fontWeight: 700, fill: P.a});
     b.text(r[1], W * .11 + 18 * u, y + 3.4 * u, W * .5, 4.4, {fill: P.dark}); b.text(r[2], W * .74, y + 3.4 * u, W * .14, 4.4, {fill: P.dark, textAlign: "right"}); });
   b.text("有問題請找負責的導遊或私訊我們", W * .08, H * .9, W * .84, 3.2, {fill: P.dark, opacity: .7});
 }},
 {id: "meeting", name: "說明會／活動", cat: "公告", kw: "說明會 活動 講座 時間 地點", build(b){
   const {W, H, u, L, P} = b; b.bg(P.c);
   b.text("行前說明會", W * .08, H * .1, W * .84, 11, {fontWeight: 700, fill: P.a});
   b.text("出發前一起來聽，行程、天氣、穿著一次講清楚", W * .08, H * .1 + 15 * u, W * .84, 3.8, {fill: P.dark});
   [["calendar", "12 月 20 日（六）"], ["clock", "下午 2:00 – 3:30"], ["pin", "公司會議室／線上同步"]].forEach(([ic, t], i) => {
     const y = H * (L ? .5 : .42) + i * 12 * u; b.circ(W * .08 + 4.5 * u, y + 4.5 * u, 4.5 * u, P.a); b.icon(ic, W * .08 + 1.5 * u, y + 1.5 * u, 6, "#fff");
     b.text(t, W * .08 + 13 * u, y + 1.2 * u, W * .7, 4.8, {fill: P.dark, fontWeight: 700}); });
   b.rect(W * .08, H * .86, W * .84, .5 * u, P.b);
   b.text("報名請私訊　名額 30 位", W * .08, H * .88, W * .84, 3.4, {fill: P.dark});
 }},
 {id: "food", name: "美食推薦（四宮格）", cat: "美食景點", kw: "美食 餐廳 四宮格 拼貼", build(b){
   const {W, H, u, L, P} = b; b.bg(P.c);
   const head = L ? 0 : H * .2, gx = L ? W * .4 : W * .05, gw = L ? W * .56 : W * .9, gy = L ? H * .06 : head, gh = L ? H * .88 : H * .74, g = 1.5 * u;
   const cw = (gw - g) / 2, ch = (gh - g) / 2;
   for(let i = 0; i < 4; i++) b.frame(gx + (i % 2) * (cw + g), gy + Math.floor(i / 2) * (ch + g), cw, ch, 2 * u);
   if(L){ b.text("在地美食\n必吃 4 家", W * .05, H * .2, W * .32, 9, {fontWeight: 700, fill: P.a}); b.text("海鮮 ‧ 河粉 ‧ 咖啡 ‧ 甜點", W * .05, H * .62, W * .32, 3.6, {fill: P.dark}); }
   else { b.text("在地美食 必吃 4 家", W * .05, H * .05, W * .9, 8.5, {fontWeight: 700, fill: P.a}); b.text("海鮮 ‧ 河粉 ‧ 咖啡 ‧ 甜點", W * .05, H * .05 + 11 * u, W * .9, 3.8, {fill: P.dark}); }
 }},
 {id: "spot", name: "景點介紹", cat: "美食景點", kw: "景點 介紹 標籤", build(b){
   const {W, H, u, L, P} = b; b.bg("#ffffff");
   if(L){ b.frame(W * .04, H * .07, W * .5, H * .86, 3 * u); } else b.frame(W * .05, W * .05, W * .9, H * .55, 3 * u);
   const x = L ? W * .58 : W * .05, y = L ? H * .12 : H * .55 + W * .05 + 5 * u, w = L ? W * .38 : W * .9;
   b.text("珍珠海灘", x, y, w, 9, {fontWeight: 700, fill: P.dark});
   b.text("白沙細軟、海水清澈，傍晚的夕陽是全島最美的一段。", x, y + 12 * u, w, 3.8, {fill: P.dark, lineHeight: 1.55});
   ["海灘", "夕陽", "親子"].forEach((t, i) => { b.rect(x + i * 17 * u, y + 25 * u, 15 * u, 7 * u, P.b, {rx: 3.5 * u, ry: 3.5 * u}); b.text("#" + t, x + i * 17 * u, y + 26.4 * u, 15 * u, 3.2, {fill: P.dark, textAlign: "center"}); });
 }},
 {id: "feedback", name: "客人回饋", cat: "其他", kw: "評價 回饋 心得", build(b){
   const {W, H, u, P} = b; b.bg(P.b);
   b.rect(W * .07, H * .12, W * .86, H * .72, "#fff", {rx: 4 * u, ry: 4 * u});
   b.text("“", W * .11, H * .12, 20 * u, 22, {fill: P.a, fontWeight: 700, fontFamily: "Georgia, serif"});
   b.text("在這裡貼上客人的真實回饋。\n（請換成客人同意分享的內容）", W * .12, H * .12 + 22 * u, W * .76, 5, {fill: P.dark, lineHeight: 1.5});
   b.text("— 客人稱呼／出團日期", W * .12, H * .72, W * .76, 3.6, {fill: P.a, textAlign: "right"});
   b.text("@你的帳號", 0, H * .9, W, 3, {fill: P.dark, textAlign: "center", opacity: .7});
 }},
 {id: "quote", name: "簡約大字", cat: "其他", kw: "金句 文字 簡約", build(b){
   const {W, H, u, P} = b; b.bg(P.a);
   b.text("出發，\n就是最好的禮物。", W * .1, H * .3, W * .8, 10, {fill: P.ink, fontWeight: 700, lineHeight: 1.35});
   b.rect(W * .1, H * .3 - 6 * u, 12 * u, 1 * u, P.d);
   b.text("@你的帳號", W * .1, H * .88, W * .8, 3, {fill: P.ink, opacity: .8});
 }},
 {id: "collage", name: "旅行相簿拼貼", cat: "美食景點", kw: "相簿 拼貼 回顧", build(b){
   const {W, H, u, L, P} = b; b.bg(P.c); const g = 1.6 * u, m = W * .05;
   if(L){ b.frame(m, m, W * .48, H - 2 * m, 2 * u); b.frame(m + W * .48 + g, m, W * .42 - g, (H - 2 * m - g) / 2, 2 * u); b.frame(m + W * .48 + g, m + (H - 2 * m + g) / 2, W * .42 - g, (H - 2 * m - g) / 2, 2 * u); return; }
   const top = H * .17, hh = H - top - m;
   b.text("旅行回顧", m, H * .05, W - 2 * m, 8, {fontWeight: 700, fill: P.a});
   b.frame(m, top, W - 2 * m, hh * .55, 2 * u); b.frame(m, top + hh * .55 + g, (W - 2 * m - g) / 2, hh * .45 - g, 2 * u); b.frame(m + (W - 2 * m + g) / 2, top + hh * .55 + g, (W - 2 * m - g) / 2, hh * .45 - g, 2 * u);
 }},
 {id: "card", name: "名片", cat: "其他", kw: "名片 聯絡", build(b){
   const {W, H, u, P} = b; b.bg("#ffffff");
   b.rect(0, 0, W * .06, H, P.a);
   b.text("王小明", W * .12, H * .16, W * .8, 11, {fontWeight: 700, fill: P.dark});
   b.text("業務經理｜旅遊規劃", W * .12, H * .16 + 14 * u, W * .8, 4.8, {fill: P.a});
   [["phone", "+886 912 345 678"], ["pin", "LINE ID：yourid"]].forEach(([ic, t], i) => { const y = H * .62 + i * 9 * u;
     b.icon(ic, W * .12, y, 5.2, P.a); b.text(t, W * .12 + 8 * u, y + .2 * u, W * .7, 4.2, {fill: P.dark}); });
 }},
];

const _thumbCache = {};
function tplObjects(t, W, H){ const b = TB(W, H, PALETTES[DZ.palette]); t.build(b); return b.o; }
function tplThumb(t, W, H, px){
  const key = [t.id, W, H, DZ.palette, px].join("_");
  if(_thumbCache[key]) return Promise.resolve(_thumbCache[key]);
  return new Promise(ok => {
    const sc = new fabric.StaticCanvas(null, {width: W, height: H, backgroundColor: "#fff", renderOnAddRemove: false});
    tplObjects(t, W, H).forEach(o => sc.add(o));
    sc.renderAll(); const u = sc.toDataURL({format: "jpeg", quality: .82, multiplier: px / Math.max(W, H)}); sc.dispose();
    _thumbCache[key] = u; ok(u);
  });
}
function applyTemplate(id, fresh){
  const t = TEMPLATES.find(x => x.id === id), cv = DZ.cv;
  if(!fresh && cv.getObjects().some(o => !o.ffBg) && !confirm("套用版型會取代這一頁的內容（可以按 ↶ 復原）。要繼續嗎？")) return;
  DZ.loading = true; cv.clear(); cv.backgroundColor = "#ffffff";
  tplObjects(t, DZ.doc.w, DZ.doc.h).forEach(o => cv.add(o));
  DZ.loading = false; cv.renderAll(); dzCommit(fresh); if(fresh) dzSaveSoon();
}
