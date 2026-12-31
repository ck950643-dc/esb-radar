window.ESB31=(()=>{
'use strict'
const labels={focus:'優先研究',observe:'持續觀察',first:'極早期',early:'早期',catalyst:'催化候選',breakout:'突破初篩',risk:'風險提醒',review:'需複核'}
const keys=Object.keys(labels)
const sorts={turnoverWan:'成交額',chg1d:'日漲跌',chg20d:'20 日漲跌',revYoy:'營收年增',code:'代號'}
let group='focus',q='',order='turnoverWan',only=false,d=null,error=false,loading=false
function restore(x){
 group=keys.includes(x?.group)?x.group:'focus'
 q=typeof x?.q==='string'?x.q.slice(0,32):''
 order=Object.hasOwn(sorts,x?.order)?x.order:'turnoverWan'
 only=x?.only===true
}
const day=x=>typeof x==='string'&&/^\d{4}-\d\d-\d\d$/.test(x)&&Number.isFinite(Date.parse(x))
async function refresh(){
 if(loading)return
 loading=true
 try{
  const x=await readJSON('./public-results.json')
  if(!(x.v===1&&day(x.date)&&(!d||x.date>=d.date)&&Number.isInteger(x.size)&&keys.every(k=>x.groups[k].every(c=>typeof c==='string'&&/^\d{4,6}$/.test(c)))))throw Error()
  d=x;error=false
 }catch{error=true}
 loading=false
 document.querySelectorAll('[data-esb31]').forEach(el=>{el.innerHTML=inner(el.dataset.esb31)})
}
const b=(l,f,k='')=>`<button class="${k}" onclick="ESB31.${f}">${l}</button>`
const stamp=()=>`<span class="date31">分析 ${d.date}${d.date!==allData.meta.tradeDate?`　<b>行情 ${safe(allData.meta.tradeDate)}，日期不同</b>`:''}${error?'　更新失敗，保留前次結果':''}</span>`
const tags=(c,skip)=>keys.filter(k=>k!==skip&&d.groups[k].includes(String(c))).map(k=>b(labels[k],`choose('${k}')`,'tag31 '+k)).join('')
const value=()=>go(9)
function choose(k){go(8,()=>restore({group:k}),tab===8&&group!==k)}
function summary(){
 return `<div class="band31"><div><b>潛力研究</b>${stamp()}</div><div class="totals31">${['focus','first','early','breakout'].map(k=>b(`${labels[k]} <strong>${d.groups[k].length}</strong>`,`choose('${k}')`)).join('')}</div>${b('估值試算 →','value()','jump31')}</div>`
}
const head=l=>`<div class="head31"><div><small>ESB RADAR　/　3.1</small><h1>${l}</h1></div><div>${stamp()}　${b('更新結果','refresh()','jump31')}</div></div>`
const table=(cols,rows)=>`<div class="tablebox"><table class="tbl31"><thead><tr>${cols.split('|').map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
function list(){
 const stocks=d.groups[group].map(by).filter(Boolean)
 const rows=stocks.filter(s=>(!only||watch.includes(String(s.code)))&&`${s.code}${s.name}${s.sector||''}`.toLowerCase().includes(q.trim().toLowerCase()))
 rows.sort((a,b)=>order==='code'?String(a.code).localeCompare(String(b.code)):((b[order]??-Infinity)-(a[order]??-Infinity))||a.code-b.code)
 const n=d.groups[group].length-stocks.length
 return `<div class="sub31"><b>${labels[group]}　${rows.length} 檔</b><span>${n?n+' 檔已不在當期行情。':''}價格與營收採行情頁資料</span></div>`+(rows.length?table('公司|其他訊號|均價|日漲跌|20 日漲跌|營收年增|成交額',rows.map(s=>[
 `${star(s.code)}<button class="name31" onclick="openStock(${s.code})"><b>${safe(s.name)}</b><small>${s.code}　${safe(s.sector||'興櫃')}</small></button>`,tags(s.code,group)||'—',F(s.price),pct(s.chg1d),pct(s.chg20d),pct(s.revYoy),s.turnoverWan==null?'—':s.turnoverWan>=10000?F(s.turnoverWan/10000)+' 億':Math.round(s.turnoverWan).toLocaleString('en-US')+' 萬'
 ])):'<p class="empty31">沒有符合條件的公司。</p>')
}
function refine(k,v){
 if(k==='q')q=v.slice(0,32)
 if(k==='order'&&Object.hasOwn(sorts,v))order=v
 if(k==='only')only=v
 document.getElementById('list31').innerHTML=list()
}
function researchView(){
 return head('潛力研究')+`<div class="grid31">${keys.map(k=>b(`${labels[k]}<strong>${d.groups[k].length}</strong>`,`choose('${k}')`,k===group?'active31':'')).join('')}</div>
 <div class="filters31"><input type="search" aria-label="搜尋研究結果" placeholder="搜尋公司、代號或產業" maxlength="32" value="${safe(q)}" oninput="ESB31.refine('q',this.value)"><label><input type="checkbox" ${only?'checked':''} onchange="ESB31.refine('only',this.checked)"> 只看自選</label><select aria-label="研究排序" onchange="ESB31.refine('order',this.value)">${Object.keys(sorts).map(k=>`<option value="${k}" ${order===k?'selected':''}>依${sorts[k]}排序</option>`).join('')}</select>${b('估值試算 →','value()','jump31')}</div>
 <div id="list31">${list()}</div><p class="fine31">共分析 ${d.size} 檔，各組名單可能重疊。極早期與早期指價量訊號階段。突破初篩後仍可能回落，風險提醒及需複核的公司宜再核對公開資訊。以上僅供研究，並非買賣建議。</p>`
}
const estimates=new Map()
const price=s=>goodPrice(s.history.at(-1))?s.history.at(-1).p:null
const defaults=s=>[Math.max(1,Math.round((price(s)||100)/20*100)/100),20,15]
const factors=[.8,1,1.2]
function scenarios([e,pe,disc],p){
 const multiple=pe*(1-disc/100),base=e*multiple
 const cases=factors.map((k,i)=>{
  const change=p?+(100*(base*k/p-1)).toFixed(2):null
  return `<div class="case32"><span>${['悲觀 −20%','基準','樂觀 +20%'][i]}</span><div><div style="width:${100*k/1.2}%"></div></div><strong>${F(base*k)}</strong><span>${pct(change)}</span></div>`
 }).join('')
 const tiles=[['未折價（元）',e*pe],['折價後（元）',base],['現價隱含 EPS',p?p/multiple:null]]
 return `<div class="case32 legend32"><span>預估 EPS</span><span></span><span>估值（元）</span><span>較日均價</span></div>${cases}
 <div class="tiles32">${tiles.map(([l,n])=>`<div>${l}<strong>${F(n)}</strong></div>`).join('')}</div>
 <p class="fine31">${p?'隱含 EPS 由日均價、本益比與折價率反推。':'當日沒有有效成交，暫不計算價差和隱含 EPS。'}</p>`
}
function matrix([e,pe,disc]){
 const v=e*pe*(1-disc/100)
 return `<table aria-label="固定折價率下的估值"><thead><tr><th scope="col">EPS ／ PE</th>${factors.map(k=>`<th scope="col">${F(pe*k,1)}×</th>`).join('')}</tr></thead>
 <tbody>${factors.map(k=>`<tr><th scope="row">${F(e*k)}</th>${factors.map(j=>`<td${k===1&&j===1?' class="base32"':''}>${F(v*k*j)}</td>`).join('')}</tr>`).join('')}</tbody></table>`
}
const fields=[['e','預估 EPS（元）',.01,1000,.01],['pe','對應本益比（倍）',1,100,1],['disc','流動性折價（%）',0,90,1]]
function recalc(reset=false){
 const s=by(active),inputs=fields.map(([k])=>document.getElementById('v32'+k))
 if(reset)inputs.forEach((el,i)=>el.value=defaults(s)[i])
 const values=inputs.map(el=>el.valueAsNumber)
 const valid=inputs.map(el=>{
  const ok=el.validity.valid&&Number.isFinite(el.valueAsNumber)
  el.setAttribute('aria-invalid',String(!ok))
  return ok
 }).every(Boolean)
 if(valid)estimates.set(String(s.code),values)
 document.getElementById('cases32').innerHTML=valid?scenarios(values,price(s)):`<p class="error32">請輸入 0.01～${inputs[0].max} 元的 EPS（最多兩位小數）、1～100 倍的整數本益比及 0～90% 的整數折價率。</p>`
 document.getElementById('matrix32').innerHTML=valid?matrix(values):'—'
}
function switchStock(c){
 if(!by(c)||active==c)return
 go(9,()=>{active=+c;quoteState=null;dayFocus.key='';finType=0},true)
}
function matchStock(el,submit=false){
 const term=el.value.trim().toLowerCase(),box=document.getElementById('match32')
 const matches=term?allS.filter(s=>`${s.code} ${s.name}`.toLowerCase().includes(term)):[]
 const exact=matches.find(s=>s.code==term||s.name.toLowerCase()===term)
 if(submit&&(exact||matches.length===1)){
  box.innerHTML=''
  switchStock((exact||matches[0]).code)
  return
 }
 box.innerHTML=!term?'':matches.length?matches.slice(0,8).map(s=>b(`${s.code}　${safe(s.name)}`,`switchStock(${s.code})`)).join(''):'<span>找不到公司</span>'
}
function valuation(){
 const s=by(active),p=price(s),values=estimates.get(String(s.code))||defaults(s)
 return `<section class="esb31 val32">
 <div class="head31"><div><small>ESB RADAR　/　VALUATION</small><h1>估值試算</h1></div>
 <div class="find32"><input aria-label="切換公司" type="search" placeholder="輸入股票代號或公司名稱" autocomplete="off" maxlength="32" oninput="ESB31.matchStock(this)" onkeydown="if(event.key==='Enter')ESB31.matchStock(this,true);if(event.key==='Escape'){this.value='';ESB31.matchStock(this)}"><div id="match32"></div></div></div>
 <div class="company32"><div><b>${safe(s.name)}</b>　${s.code} ${star(s.code)}</div><div><span>${safe(allData.meta.tradeDate)} 日均價</span> <b>${p?F(p)+' 元':'無成交'}</b></div>${btn('個股研究 →',`openStock(${s.code})`,'jump31')}</div>
 <p class="fine31"><b>情境示例</b>　預設 EPS 取日均價 ÷ 20，最低 1 元。當日無成交時以 5 元示範。此處數值僅供試算，並非公司財測或目標價。</p>
 <div class="duo32"><div><div class="title32"><h2>估值假設</h2>${b('重設','recalc(true)','jump31')}</div>
 ${fields.map(([k,l,min,max,step],i)=>`<label for="v32${k}">${l}<input id="v32${k}" type="number" inputmode="${i?'numeric':'decimal'}" required min="${min}" max="${Math.max(max,defaults(s)[i])}" step="${step}" value="${values[i]}" oninput="ESB31.recalc()"></label>`).join('')}
 <p class="fine31">折價後價格 ＝ EPS × 本益比 ×（1 − 折價率）<br>適用正 EPS。各股假設分別暫存，重新整理即清除。</p></div>
 <div><div class="title32"><h2>三種估值情境</h2><span>固定本益比與折價率</span></div><div id="cases32" aria-live="polite">${scenarios(values,p)}</div></div></div>
 <div class="title32"><h2>敏感度分析</h2><span>固定折價率，單位為元</span></div>
 <div id="matrix32">${matrix(values)}</div><p class="fine31">縱列為預估 EPS，橫欄為本益比。兩項假設各增減 20%，深色格為基準估值。</p></section>`
}
function inner(k){
 if(!d)return `<p class="fine31">${error?'分析結果暫時無法載入。'+b('重試','refresh()','jump31'):'正在讀取分析結果…'}</p>`
 if(k==='home')return summary()
 if(k==='research')return researchView()
 const t=tags(k)
 return t?`<div class="stock31">${stamp()}${t}</div>`:''
}
return {section:k=>`<section class="esb31" data-esb31="${k}">${inner(k)}</section>`,refresh,choose,refine,value,valuation,recalc,switchStock,matchStock,snapshot:()=>({group,q,order,only}),restore}
})()
