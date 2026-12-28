const INDUSTRIES=["AI工具","电商/跨境","找工作/职场","财务/记账","内容创作/自媒体","软件开发","教育/学习","医疗健康","本地生活/门店","其他/新奇"];
const VERDICT_LABEL={"变现文案":"能卖钱","纯分享":"纯分享","避坑":"避坑"};
const VERDICT_CLASS={"变现文案":"sell","纯分享":"share","避坑":"avoid"};
const MARKS=[["saved","收藏"],["todo","待写"],["written","已写过"],["ignored","不感兴趣"]];
// 中文词 -> 英文关键词，搜索时一起匹配
const ZH_EN={"客服":["support","chat","helpdesk","crm"],"记账":["accounting","finance","budget","invoice"],"电商":["ecommerce","shop","store","commerce"],"跨境":["cross-border","shopify","amazon"],"视频":["video"],"图片":["image","photo"],"翻译":["translate","translation"],"简历":["resume","cv"],"找工作":["job","career","interview"],"医院":["medical","health","hospital"],"健身":["fitness","workout","exercise"],"教育":["education","learning","course"],"学习":["learning","study"],"门店":["store","restaurant","pos"],"收银":["pos","cashier"],"库存":["inventory"],"订单":["order"],"聊天":["chat"],"写作":["writing","blog"],"音乐":["music"],"地图":["map"],"天气":["weather"],"密码":["password"],"笔记":["note"],"待办":["todo","task"],"日历":["calendar"],"邮件":["email","mail"],"数据":["data","analytics"],"报表":["report","dashboard"],"自动化":["automation","workflow"],"爬虫":["crawler","scraper","spider"]};
let DATA=null,tab="picks",industry="",shown=30;
const $=id=>document.getElementById(id);
const marks=()=>JSON.parse(localStorage.getItem("ghol-marks")||"{}");
const setMark=(name,m)=>{const all=marks();if(all[name]===m)delete all[name];else all[name]=m;localStorage.setItem("ghol-marks",JSON.stringify(all));render();};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=n=>n==null?"—":Number(n).toLocaleString("zh-CN");
const daysAgo=d=>d?Math.floor((Date.now()-new Date(d))/864e5):null;
function maintainedText(r){const d=daysAgo(r.pushedAt);if(d==null)return"更新时间未知";if(d<=1)return"今天刚更新";if(d<30)return d+" 天前更新";if(d<365)return Math.floor(d/30)+" 个月前更新";return "停更 "+(d/365).toFixed(1)+" 年";}
function licenseInfo(r){
  const l=(r.license||"").toUpperCase();
  if(!r.license)return["🔴","没写协议","仓库没标协议。没写不等于能随便用，默认是作者保留全部权利，商用前必须先问作者。"];
  if(/MIT|APACHE|BSD|ISC|UNLICENSE|CC0/.test(l))return["🟢",r.license,"宽松协议：可以商用、可以改、可以收费帮人装。保留作者的版权声明就行，别拿作者商标当自己品牌。"];
  if(/AGPL/.test(l))return["🟡",r.license,"AGPL：收服务费可以，但你改过的源码必须开源，连放在网上给别人用也算。闭源卖软件不行。"];
  if(/GPL|LGPL|MPL|EPL/.test(l))return["🟡",r.license,"传染性协议：改了再分发要把源码一起开源。收部署、培训、维护的服务费一般没问题，闭源卖改过的软件不行。"];
  if(/CC-BY-NC|NONCOMMERCIAL|非商用/.test(l))return["🔴",r.license,"非商用协议：不能拿来赚钱，只能自己用或纯分享。"];
  return["🟡",r.license,"自定义协议：每家规矩不一样，卖之前把仓库里的 LICENSE 文件看完，重点看能不能商用、企业版功能是不是单独收费。"];
}
function score(r){
  let s=Math.log10((r.stars||0)+10)*20;
  if(r.verdict==="变现文案")s+=18; if(r.verdict==="避坑")s-=30;
  const d=daysAgo(r.pushedAt); if(d!=null){if(d<30)s+=14;else if(d<90)s+=8;else if(d>365)s-=16;}
  if(r.starsToday)s+=Math.min(20,r.starsToday/60);
  if(r.plain)s+=6;
  return s;
}
function pool(){
  if(tab==="picks")return DATA.picks||[];
  if(tab==="trending")return DATA.trending||[];
  if(tab==="latest")return DATA.latest||[];
  if(tab==="pool"){const m=marks();const all=[...(DATA.library||[]),...(DATA.trending||[]),...(DATA.latest||[])];
    const seen=new Set(),out=[];for(const r of all){if(seen.has(r.fullName))continue;seen.add(r.fullName);
      if(m[r.fullName]==="saved"||m[r.fullName]==="todo")out.push(r);}return out;}
  return DATA.library||[];
}
function filtered(){
  let list=pool().slice();
  const q=$("q").value.trim().toLowerCase();
  if(q){const extra=[];for(const k in ZH_EN)if(q.includes(k))extra.push(...ZH_EN[k]);
    list=list.filter(r=>{const hay=r._hay||(r._hay=[r.fullName,r.description,r.plain,r.industry,r.language,(r.topics||[]).join(" ")].join(" ").toLowerCase());
      return hay.includes(q)||extra.some(e=>hay.includes(e));});}
  if(industry)list=list.filter(r=>r.industry===industry);
  const v=$("verdict").value; if(v)list=list.filter(r=>r.verdict===v);
  const mt=$("maintained").value;
  if(mt!=="all")list=list.filter(r=>{const d=daysAgo(r.pushedAt);if(d==null)return false;
    return mt==="month"?d<=30:mt==="quarter"?d<=90:mt==="half"?d<=180:mt==="year"?d<=365:d>365;});
  const sort=$("sort").value;
  if(tab==="picks"||tab==="trending"||tab==="latest"){if(sort==="recommended")list.sort((a,b)=>(a.rank||99)-(b.rank||99));}
  if(sort==="stars")list.sort((a,b)=>(b.stars||0)-(a.stars||0));
  else if(sort==="newest")list.sort((a,b)=>new Date(b.createdAt||0)-new Date(a.createdAt||0));
  else if(sort==="maintained")list.sort((a,b)=>new Date(b.pushedAt||0)-new Date(a.pushedAt||0));
  else if(tab==="library"||tab==="pool")list.sort((a,b)=>(b._score??(b._score=score(b)))-(a._score??(a._score=score(a))));
  return list;
}
function titles(r){
  const star=r.stars>=10000?(r.stars/10000).toFixed(1).replace(/\.0$/,"")+" 万星":fmt(r.stars)+" 星";
  const plain=(r.plain||r.description||"").split(/[。；]/)[0];
  if(r.verdict==="避坑")return[
    `这个 ${star} 的项目别乱碰：${r.fullName} 到底坑在哪？`,
    `粉丝问我能不能用 ${r.fullName}，我的回答是先别`,
    `${star} 不等于能赚钱，这个项目我劝你绕开`];
  return[
    `${plain}？${star} 开源项目实测`,
    `你还在手动干这事，有人已经用 ${r.fullName.split("/")[1]} 自动干了`,
    `这事到底要花多少钱？${star} 开源替代：软件费 0 元`,
    `我自己装了个 ${star} 的开源工具，${plain}`,
    `${r.industry||"这个行业"}的人看过来：${star} 的 ${r.fullName.split("/")[1]} 值得一试`];
}
function copyText(t,msg){navigator.clipboard.writeText(t).then(()=>toast(msg||"已复制"));}
function toast(t){const el=$("toast");el.textContent=t;el.hidden=false;setTimeout(()=>el.hidden=true,1800);}
function showModal(html){$("modalBody").innerHTML=html;$("modal").hidden=false;}
function card(r){
  const m=marks()[r.fullName];
  const [light,licName]=licenseInfo(r);
  const d=daysAgo(r.pushedAt);
  return `<article class="card" data-name="${esc(r.fullName)}">
    <h3>${r.rank&&tab!=="library"&&tab!=="pool"?`<span style="color:#ffb020">#${r.rank}</span> `:""}<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.fullName)}</a></h3>
    <div class="badges">
      ${r.industry?`<span class="badge">${esc(r.industry)}</span>`:""}
      ${r.verdict?`<span class="badge ${VERDICT_CLASS[r.verdict]||""}">${VERDICT_LABEL[r.verdict]||esc(r.verdict)}</span>`:""}
      ${d!=null&&d>365?`<span class="badge stale">停更超 1 年</span>`:""}
      ${r.starsToday?`<span class="badge">今日 +${fmt(r.starsToday)} 星</span>`:""}
    </div>
    <p class="plain">${esc(r.plain||r.description||"这个项目没写介绍。")}</p>
    ${r.reason?`<p class="reason">为什么推荐：${esc(r.reason)}</p>`:""}
    ${r.verdictReason?`<p class="reason">判断理由：${esc(r.verdictReason)}</p>`:""}
    <div class="meta-line"><span>★ ${fmt(r.stars)}</span><span>⑂ ${fmt(r.forks)}</span>
      <span class="lic" data-lic="${esc(r.fullName)}">${light} ${esc(licName)}</span>
      <span>${esc(maintainedText(r))}</span>${r.language?`<span>${esc(r.language)}</span>`:""}</div>
    <div class="actions">
      ${MARKS.map(([k,label])=>`<button data-mark="${k}" class="${m===k?"on":""}">${label}</button>`).join("")}
      <button data-act="expand">展开全文</button>
      <button data-act="titles">爆款标题</button>
      <button data-act="copy">复制写全文指令</button>
    </div></article>`;
}
function findRepo(name){return [...(DATA.library||[]),...(DATA.trending||[]),...(DATA.latest||[]),...(DATA.picks||[])].find(r=>r.fullName===name);}
function render(){
  const list=filtered();
  $("count").textContent=`共 ${fmt(list.length)} 个项目`+(tab==="library"&&DATA.libraryNote?`（${DATA.libraryNote}）`:"");
  $("grid").innerHTML=list.slice(0,shown).map(card).join("");
  $("more").hidden=list.length<=shown;
  const empty=$("empty");
  if(!list.length){empty.hidden=false;empty.innerHTML=tab==="pool"
    ?"选题池还是空的。<br>在项目卡片上点「收藏」或「待写」，就会收进这里，只存在你自己浏览器里。"
    :"没找到符合的项目，换个词或放宽筛选试试。";}
  else empty.hidden=true;
  const m=marks();const n=Object.values(m).filter(x=>x==="saved"||x==="todo").length;
  $("poolCount").textContent=n?`(${n})`:"";
}
async function init(){
  try{DATA=await (await fetch("data.json")).json();}
  catch(e){$("empty").hidden=false;$("empty").textContent="数据没加载出来。如果你是双击打开的这个文件，浏览器不让读数据文件，请用任意静态服务器打开（比如 npx serve .），或部署到 GitHub Pages。";return;}
  $("meta").textContent=`数据更新于 ${DATA.generatedAt||"—"} · 项目库快照 ${fmt((DATA.library||[]).length)} 个 · 热榜 ${fmt((DATA.trending||[]).length)} 个 · 最新开源 ${fmt((DATA.latest||[]).length)} 个`;
  $("industries").innerHTML=`<button data-ind="" class="on">全部行业</button>`+INDUSTRIES.map(i=>`<button data-ind="${i}">${i}</button>`).join("");
  render();
}
$("tabs").addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;
  tab=b.dataset.tab;shown=30;document.querySelectorAll("#tabs button").forEach(x=>x.classList.toggle("on",x===b));render();});
$("industries").addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;
  industry=b.dataset.ind;shown=30;document.querySelectorAll("#industries button").forEach(x=>x.classList.toggle("on",x===b));render();});
let searchTimer=null;
["q","verdict","maintained","sort"].forEach(id=>$(id).addEventListener("input",()=>{shown=30;
  if(id==="q"){clearTimeout(searchTimer);searchTimer=setTimeout(render,120);}else render();}));
$("more").addEventListener("click",()=>{shown+=30;render();});
$("modalClose").addEventListener("click",()=>$("modal").hidden=true);
$("modal").addEventListener("click",e=>{if(e.target.id==="modal")$("modal").hidden=true;});
$("grid").addEventListener("click",e=>{
  const cardEl=e.target.closest(".card");if(!cardEl)return;
  const name=cardEl.dataset.name,r=findRepo(name);if(!r)return;
  const lic=e.target.closest("[data-lic]");
  if(lic){const [light,licName,desc]=licenseInfo(r);
    showModal(`<h3><span class="light">${light}</span> ${esc(licName)}</h3><p>${esc(desc)}</p><p>项目：<a href="${esc(r.url)}" target="_blank" rel="noopener" style="color:#8fb0ff">${esc(r.fullName)}</a>，最终以仓库里的 LICENSE 文件为准。</p>`);return;}
  const mb=e.target.closest("[data-mark]");if(mb){setMark(name,mb.dataset.mark);return;}
  const act=e.target.closest("[data-act]");if(!act)return;
  if(act.dataset.act==="expand"){cardEl.classList.toggle("open");act.textContent=cardEl.classList.contains("open")?"收起":"展开全文";}
  if(act.dataset.act==="titles"){const ts=titles(r);
    showModal(`<h3>爆款标题（点一条复制）</h3>`+ts.map(t=>`<p><button class="title-btn" data-t="${esc(t)}" style="background:#1a2347;color:#fff;border:1px solid #2e3a6e;border-radius:10px;padding:10px 14px;cursor:pointer;text-align:left;width:100%">${esc(t)}</button></p>`).join(""));
    document.querySelectorAll(".title-btn").forEach(b=>b.onclick=()=>copyText(b.dataset.t,"标题已复制"));}
  if(act.dataset.act==="copy"){
    const kind=r.verdict==="变现文案"?"变现文案":r.verdict==="避坑"?"避坑提醒，绝不包装成能卖钱":"纯分享";
    copyText(`帮我按我的格式写一篇 GitHub 开源项目文案，全文大白话、傻子都能看懂，短段落、口语化。\n\n项目：${r.fullName}\nGitHub：${r.url}\n星星：${fmt(r.stars)}（抓取时数字，写之前再核实一遍）\n协议：${r.license||"未标注"}（写之前核实，商用提醒按协议来）\n行业：${r.industry||""}\n大白话：${r.plain||r.description||""}\n选题判断：${VERDICT_LABEL[r.verdict]||""}——${r.verdictReason||""}\n最近维护：${maintainedText(r)}\n\n标题要求：适合 GEO（真实提问+具体数字+直接结论），带对立扎心，不要功能罗列。\n文案类型：${kind}。\n铁律：只写核实过的事实，星星和协议以 GitHub 页面为准；没核实的功能、收入数字一律不许编；协议不让商用的绝不写成能卖钱。`,"写全文指令已复制，粘贴给你的 AI 就行");}
});
init();
