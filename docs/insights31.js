window.ESB31=(()=>{
'use strict'
const labels={focus:'優先研究',observe:'持續觀察',first:'極早期',early:'早期',catalyst:'催化候選',breakout:'突破初篩',risk:'風險提醒',review:'需複核'}
const keys=Object.keys(labels),names=['積極型','均衡型','趨勢型','加權指數','興櫃等權'],colors=['#b17a14','#127770','#7061a6','#416789','#b25f52']
const sorts={turnoverWan:'成交額',chg1d:'日漲跌',chg20d:'20 日漲跌',revYoy:'營收年增',code:'代號'}
let group='focus',q='',order='turnoverWan',only=false,at=-1,d=null,error=false,loading=false
function restore(x){
 group=keys.includes(x?.group)?x.group:'focus'
 q=typeof x?.q==='string'?x.q.slice(0,32):''
 order=Object.hasOwn(sorts,x?.order)?x.order:'turnoverWan'
 only=x?.only===true
 at=Number.isInteger(x?.at)?x.at:-1
}
const day=x=>typeof x==='string'&&/^\d{4}-\d\d-\d\d$/.test(x)&&Number.isFinite(Date.parse(x))
async function refresh(){
 if(loading)return
 loading=true
 try{
  const x=await readJSON('./public-results.json')
  if(!(x.v===1&&day(x.date)&&(!d||x.date>=d.date)&&Number.isInteger(x.size)&&keys.every(k=>x.groups[k].every(c=>typeof c==='string'&&/^\d{4,6}$/.test(c)))&&x.nav.at(-1)[0]===x.date&&x.nav.every((r,i)=>r.length===6&&day(r[0])&&(!i||x.nav[i-1][0]<r[0])&&r.slice(1).every((v,j)=>v===null&&j===3||Number.isFinite(v)&&v>0))&&x.held.length===3&&x.held.every(Number.isInteger)&&x.past.length===3&&x.past.every(r=>r.length===3&&r.every(Number.isFinite))))throw Error()
  if(d?.date!==x.date)at=-1
  d=x;error=false
 }catch{error=true}
 loading=false
 document.querySelectorAll('[data-esb31]').forEach(el=>{el.innerHTML=inner(el.dataset.esb31)})
}
const b=(l,f,k='')=>`<button class="${k}" onclick="ESB31.${f}">${l}</button>`
const stamp=()=>`<span class="date31">分析 ${d.date}${d.date!==allData.meta.tradeDate?`　<b>行情 ${safe(allData.meta.tradeDate)}，日期不同</b>`:''}${error?'　更新失敗，保留前次結果':''}</span>`
const tags=(c,skip)=>keys.filter(k=>k!==skip&&d.groups[k].includes(String(c))).map(k=>b(labels[k],`choose('${k}')`,'tag31 '+k)).join('')
const portfolio=()=>go(9,()=>{at=-1})
function choose(k){go(8,()=>restore({group:k}),tab===8&&group!==k)}
function summary(){
 return `<div class="band31"><div><b>潛力研究</b>${stamp()}</div><div class="totals31">${['focus','first','early','breakout'].map(k=>b(`${labels[k]} <strong>${d.groups[k].length}</strong>`,`choose('${k}')`)).join('')}</div>${b('三策略績效 →','portfolio()','jump31')}</div>`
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
 <div class="filters31"><input type="search" aria-label="搜尋研究結果" placeholder="搜尋公司、代號或產業" maxlength="32" value="${safe(q)}" oninput="ESB31.refine('q',this.value)"><label><input type="checkbox" ${only?'checked':''} onchange="ESB31.refine('only',this.checked)"> 只看自選</label><select aria-label="研究排序" onchange="ESB31.refine('order',this.value)">${Object.keys(sorts).map(k=>`<option value="${k}" ${order===k?'selected':''}>依${sorts[k]}排序</option>`).join('')}</select>${b('模擬績效 →','portfolio()','jump31')}</div>
 <div id="list31">${list()}</div><p class="fine31">共分析 ${d.size} 檔，各組名單可能重疊。極早期與早期指價量訊號階段。突破初篩後仍可能回落，風險提醒及需複核的公司宜再核對公開資訊。以上僅供研究，並非買賣建議。</p>`
}
function plot(){
 const a=d.nav,n=a.length-1
 if(!n)return `<div class="start31">起始基準日 ${a[0][0]}　／　淨值指數 100<br>待下一個交易日資料到齊後顯示走勢。</div>`
 const values=a.flatMap(r=>r.slice(1)).filter(Number.isFinite),min=Math.min(99,...values),max=Math.max(101,...values)
 const x=i=>52+925*i/n,y=v=>20+(max-v)*188/(max-min),i=at<0?n:Math.min(n,at)
 return `<svg class="plot31" viewBox="0 0 1000 240" role="img" aria-label="三策略和兩個市場基準的淨值走勢" onclick="ESB31.move(Math.round(((event.clientX-this.getBoundingClientRect().left)/this.getBoundingClientRect().width*1000-52)*${n}/925))">${[0,.25,.5,.75,1].map(k=>`<path d="M52 ${20+k*188}H978" stroke="#dedacf"/><text x="46" y="${25+k*188}" fill="#526479" text-anchor="end" font-size="14">${(max-k*(max-min)).toFixed(1)}</text>`).join('')}${colors.map((c,j)=>`<path stroke="${c}" stroke-width="${j<3?3:2}" ${j<3?'':'stroke-dasharray="6 4"'} fill="none" d="${a.map((r,i)=>r[j+1]===null?'':`${i&&a[i-1][j+1]!==null?'L':'M'}${x(i).toFixed(2)} ${y(r[j+1]).toFixed(2)}`).join(' ')}"/>`).join('')}<path id="marker31" d="M0 10V220" transform="translate(${x(i)} 0)" stroke="#19374f" stroke-dasharray="3 2"/></svg><div class="slide31"><span>${a[0][0]}</span><input aria-label="查看交易日" type="range" id="pos31" min="0" max="${n}" value="${i}" oninput="ESB31.move(+this.value)"><span>${d.date}</span></div>`
}
function move(i){
 const n=d.nav.length-1
 at=Math.max(0,Math.min(n,i))
 document.getElementById('pos31').value=at
 document.getElementById('marker31').setAttribute('transform',`translate(${52+925*at/n} 0)`)
 document.getElementById('comparison31').innerHTML=comparison()
}
function comparison(){
 const i=at<0?d.nav.length-1:Math.min(at,d.nav.length-1),r=d.nav[i],p=d.nav[i-1]
 return `<div class="sub31"><b>${r[0]}　淨值比較</b><span>相對表現以百分點表示</span></div>`+table('策略與基準|淨值指數|單日|累計|較大盤|較興櫃',names.map((name,j)=>{
  const v=r[j+1],pp=base=>i&&j<3&&base!=null?(v>base?'+':'')+F(v-base):'—'
  return [`<i class="dot31" style="background:${colors[j]}"></i>${name}`,v==null?'待補':F(v),pct(v!=null&&p?.[j+1]?(v/p[j+1]-1)*100:null),pct(i&&v!=null?v-100:null),pp(r[4]),pp(r[5])]
 }))
}
function portfolioView(){
 const a=d.nav.at(-1)
 return head('三策略模擬績效')+`<div class="port31">${names.slice(0,3).map((name,j)=>`<article style="border-color:${colors[j]}"><b>${name}</b><strong>${(a[j+1]*10).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})} <small>萬元</small></strong><span>持股 ${d.held[j]} 檔　累計 ${d.nav.length>1?pct(a[j+1]-100):'—'}</span></article>`).join('')}</div>
 ${plot()}<div id="comparison31">${comparison()}</div>
 <p class="fine31">每組模擬本金 1,000 萬元。大盤採發行量加權股價指數，興櫃採前一交易日名單等權計算均價變化，缺價當日計零。兩個基準皆為價格報酬，模擬淨值扣除交易成本並計入已登錄的股息。未執行真實交易。</p>
 <details class="past31"><summary>另看歷史回測　2024/10/16 – 2026/12/29</summary><p>回測結果未併入前瞻績效。個別公司可能顯著影響結果，過往報酬不代表未來表現。</p>${table('策略|累計報酬|年化報酬|最大回撤',d.past.map((r,j)=>[names[j],...r.map(pct)]))}</details>`
}
function inner(k){
 if(!d)return `<p class="fine31">${error?'分析結果暫時無法載入。'+b('重試','refresh()','jump31'):'正在讀取分析結果…'}</p>`
 if(k==='home')return summary()
 if(k==='research')return researchView()
 if(k==='portfolio')return portfolioView()
 const t=tags(k)
 return t?`<div class="stock31">${stamp()}${t}</div>`:''
}
return {section:k=>`<section class="esb31" data-esb31="${k}">${inner(k)}</section>`,refresh,choose,refine,portfolio,move,snapshot:()=>({group,q,order,only,at}),restore}
})()
