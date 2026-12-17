const BANK = __BANK__;
const CFG = __CFG__;
const VG = __VG__;
const CL = __CL__;
const CN = ['一','二','三','四','五','六'];
const DEFAULT_SUBJ = {s1:{name:'大数据采集与预处理技术A',short:'大数据采集',c:'c1'}, s2:{name:'Spark 大数据计算',short:'Spark',c:'c2'}, s3:{name:'神经网络与深度学习',short:'神经网络',c:'c3'}, s4:{name:'Python程序设计',short:'Python',c:'c4'}};
// 科目注册表（含内置四科 + 用户自定义科），存 localStorage
const LS_SUBJ='fx_subjects';
/* 用户主动移除的内置科目：记下来后不再自动补回，随时可在「公共科目」里重新添加 */
const LS_REMOVED_SUBJ='fx_removed_subj';
function removedSubjList(){
  const a=jget(LS_REMOVED_SUBJ,[]);
  return Array.isArray(a)?a:[];
}
function markSubjRemoved(sid){ const a=removedSubjList(); if(a.indexOf(sid)<0){ a.push(sid); jset(LS_REMOVED_SUBJ,a); } }
function unmarkSubjRemoved(sid){ const a=removedSubjList().filter(x=>x!==sid); jset(LS_REMOVED_SUBJ,a); }
function getSubjects(){
  const rm=removedSubjList();
  let s=jget(LS_SUBJ,null);
  if(!s||typeof s!=='object'){
    s={};
    Object.keys(DEFAULT_SUBJ).forEach(sid=>{ if(rm.indexOf(sid)<0) s[sid]=Object.assign({},DEFAULT_SUBJ[sid]); });
    jset(LS_SUBJ,s); return s;
  }
  // 内置科目自动补齐：老用户升级后 fx_subjects 里没有新内置科（如 s4 Python），补进来且不动自建科与已有数据；
  // 但用户明确选过「不需要」的科目不再补回，否则永远删不掉。
  let changed=false;
  Object.keys(DEFAULT_SUBJ).forEach(sid=>{ if(!(sid in s)&&rm.indexOf(sid)<0){ s[sid]=Object.assign({},DEFAULT_SUBJ[sid]); changed=true; } });
  if(changed) jset(LS_SUBJ,s);
  return s;
}
function saveSubjects(s){ jset(LS_SUBJ,s); }
// 兼容旧引用：SUBJ 动态刷新，SUBJ_IDS 动态获取
let SUBJ=getSubjects();
function refreshSUBJ(){ SUBJ=getSubjects(); }
function subjIds(){ return Object.keys(SUBJ); }
// 内置三科的题库是构建时注入常量；自定义科的题库存在 localStorage
const BANK_SEED = BANK;
const CFG_SEED = CFG;
function bankOf(sid){ return (sid in BANK_SEED)?BANK_SEED[sid]:(jget('fx_bank_'+sid,{sections:[]})); }
function cfgOf(sid){ return (sid in CFG_SEED)?CFG_SEED[sid]:(jget('fx_cfg_'+sid,[])); }
const state = {};

// 等级定义：L1 初试（原题）→ L2 进阶（少量变体）→ L3 冲刺（高比例变体+错题）
const TIERS = {
 1:{name:'初试',desc:'只用题库基础题，不含变式，熟悉考点',variantRatio:0, color:'#0ea5e9'},
 2:{name:'进阶',desc:'混入少量变式题（换汤不换药），检验真掌握',variantRatio:0.30, color:'#f59e0b'},
 3:{name:'冲刺',desc:'高比例变式题 + 错题强化，考前拔高',variantRatio:0.6, color:'#e11d48'},
};

const LS = {
 cur: sid=>'fx_cur_'+sid,        // 当前卷
 log:'fx_log',                   // 做题记录
 wrong:'fx_wrong',               // 错题本
 prof:'fx_profile',              // 熟练度/统计
 cfg:'fx_config',                // 考试配置
 daily:'fx_daily',               // 每日任务
 ai:'fx_ai_cfg',                 // AI 阅卷接口配置
};

/* ---------------- AI 阅卷配置 ---------------- */
const AI_PRESETS = [
  {name:'通义千问(qwen-vl)', endpoint:'https://dashscope.aliyuncs.com/compatible-mode/v1', model:'qwen-vl-max-latest'},
  {name:'豆包/火山方舟', endpoint:'https://ark.cn-beijing.volces.com/api/v3', model:'doubao-1.5-vision-pro'},
  {name:'DeepSeek(需支持视觉)', endpoint:'https://api.deepseek.com/v1', model:'deepseek-chat'},
  {name:'OpenAI', endpoint:'https://api.openai.com/v1', model:'gpt-4o-mini'},
  {name:'智谱 GLM-4V', endpoint:'https://open.bigmodel.cn/api/paas/v4', model:'glm-4v-plus'},
];
/* 每个账号的 AI 配置单独存在本机：登录、退出、切换账号都不会丢失，也不会串到别的账号；
   仍不上传云端、不写进备份文件。旧版全局配置会在登录后自动迁到当前账号名下。 */
function aiCfgStorageKey(){
  try{ if(typeof AUTH_UID!=='undefined'&&AUTH_UID) return LS.ai+'_'+AUTH_UID; }catch(e){}
  return LS.ai;
}
function isAIStoreKey(k){ return k===LS.ai||(typeof k==='string'&&k.indexOf(LS.ai+'_')===0); }
function migrateAIStore(){
  try{
    if(typeof AUTH_UID==='undefined'||!AUTH_UID) return;
    const legacy=localStorage.getItem(LS.ai); if(!legacy) return;
    const mine=LS.ai+'_'+AUTH_UID;
    if(!localStorage.getItem(mine)) localStorage.setItem(mine,legacy);
    localStorage.removeItem(LS.ai);
  }catch(e){}
}
function getAI(){ return jget(aiCfgStorageKey(), {endpoint:'',apikey:'',model:''}); }
function saveAI(c){ jset(aiCfgStorageKey(),c); }
function clearAISettings(){
  if(!confirm('清空当前账号在本机保存的 AI 接口和 API Key？')) return;
  try{ localStorage.removeItem(aiCfgStorageKey()); }catch(e){}
  openAISettings();
}
function aiReady(){ const c=getAI(); return !!(c.endpoint&&c.apikey&&c.model); }

/* ---------------- 工具 ---------------- */
function uid(q){ return (q.stem||'').replace(/\s+/g,'').slice(0,50); }
function shuffle(a){ a=a.slice(); for(let i=a.length-1;i>0;i--){ const j=Math.floor(Math.random()*(i+1)); [a[i],a[j]]=[a[j],a[i]]; } return a; }
/* 单选/多选题：题干不变，只把选项顺序随机重排，并把正确答案字母同步映射到新位置。
   目的：同一道原题反复复考时，正确答案不再固定在某个字母（这次 A、下次可能 C），
   防止死记字母位置。用「原索引→新字母」映射，避免选项文本重复导致歧义。
   返回克隆题，绝不改题库原始数据；judgeObj 读映射后的 q.ans，判分照常正确。 */
function shuffleChoices(q,type){
  if(type!=='single'&&type!=='multiple') return q;
  const opts=q.options||[];
  if(opts.length<2) return q;
  const ans=String(q.ans||'').toUpperCase().replace(/[^A-Z]/g,'');
  if(!ans) return q;
  const letterIdx={}; opts.forEach((o,i)=>{ letterIdx[String(o.k).toUpperCase()]=i; });
  const ansSet=ans.split('').sort().join('');
  let order,newOpts,newAns,tries=0;
  do{
    order=shuffle(opts.map((_,i)=>i));            // order[新位置]=原索引
    newOpts=order.map((oldIdx,newPos)=>({k:String.fromCharCode(65+newPos),t:opts[oldIdx].t}));
    const oldIdx2new={}; order.forEach((oldIdx,newPos)=>{ oldIdx2new[oldIdx]=String.fromCharCode(65+newPos); });
    let s=''; for(const ch of ans){ const oi=letterIdx[ch]; s+=(oi!==undefined&&oldIdx2new[oi]!==undefined)?oldIdx2new[oi]:ch; }
    newAns=(type==='multiple')?s.split('').sort().join(''):s;
    tries++;
  }while(newAns===ansSet && ans.length<opts.length && tries<20);  // 非全选题尽量让答案字母真的变化
  return Object.assign({},q,{options:newOpts,ans:newAns,shuffled:true,type:type});
}
function esc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function norm(s){ return String(s==null?'':s).replace(/\s+/g,'').replace(/[（）()]/g,'').replace(/[。．\.]$/,'').toLowerCase(); }
/* ---- 答案「按文本对齐」工具 ----
   选项乱序（shuffleChoices）后，正确答案的字母会跟着变；但旧版勘误同步曾把字母强行
   改回题库原始字母，导致「选项顺序变了、答案字母没变」而判分全错。这里统一按选项
   *内容* 对齐：只有答案文本真的变了（题库勘误）才重新定位字母，仅字母不同则不动。 */
function ansTextsOf(options, ans){
  const m={}; (options||[]).forEach(o=>{ m[String(o.k).toUpperCase()]=norm(o.t); });
  return String(ans||'').toUpperCase().replace(/[^A-Z]/g,'').split('')
    .map(L=>m[L]).filter(x=>x!==undefined&&x!=='').sort();
}
function optsSameOrder(a,b){
  a=a||[]; b=b||[]; if(a.length!==b.length) return false;
  for(let i=0;i<a.length;i++){ if(norm(a[i].t)!==norm(b[i].t)) return false; }
  return true;
}
function optsHaveDupText(options){
  const s=new Set();
  for(const o of (options||[])){ const t=norm(o.t); if(!t) continue; if(s.has(t)) return true; s.add(t); }
  return false;
}
// 一组答案文本 → 在给定选项顺序里对应的字母（多选已排序拼接）；无法可靠定位返回 null
function ansLettersFor(options, texts){
  if(!texts||!texts.length) return null;
  if(optsHaveDupText(options)) return null;   // 选项文本重复 → 无法可靠定位，宁可不改
  const used={}, out=[];
  for(const t of texts){
    let hit='';
    for(const o of (options||[])){
      const k=String(o.k).toUpperCase();
      if(!used[k]&&norm(o.t)===t){ hit=k; break; }
    }
    if(!hit) return null;
    used[hit]=1; out.push(hit);
  }
  return out.sort().join('');
}
// 把答案渲染成「字母. 选项内容」，便于按内容核对（解析里的字母是题库原文，可能与乱序后不符）
function ansLabel(options, ans){
  const letters=String(ans||'').toUpperCase().replace(/[^A-Z]/g,'');
  if(!letters) return esc(ans||'见解析');
  const m={}; (options||[]).forEach(o=>{ m[String(o.k).toUpperCase()]=o.t; });
  const parts=letters.split('').map(L=>m[L]!==undefined?(L+'. '+m[L]):L);
  return esc(parts.join('　'));
}
// 按题型渲染答案：选择题显示「字母. 内容」；判断/填空/主观题原样显示
function ansDisplay(q){
  if(q&&(q.type==='single'||q.type==='multiple')) return ansLabel(q.options,q.ans);
  return esc((q&&q.ans)||'见解析');
}
function todayStr(){ const d=new Date(); return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); }
function nowStr(){ const d=new Date(); return todayStr()+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }
function jget(k,def){ try{ const r=localStorage.getItem(k); return r?JSON.parse(r):def; }catch(e){ return def; } }
function jset(k,v){ try{ localStorage.setItem(k,JSON.stringify(v)); window.__fxDirty=true; window.__fxRev=(window.__fxRev||0)+1; }catch(e){} }
/* 旧卷子/历史记录里可能存着旧版题干（复习资料把「正确答案」连题目一起带进来），
   展示时统一截掉答案段、去掉内联的「A. 对 B. 错」，避免题目里提前把答案说一遍。 */
function cleanStem(s){
  s=String(s||'');
  s=s.replace(/(?:<br\s*\/?>|\n|\s)*正确答案\s*[:：][\s\S]*$/,'');
  s=s.replace(/(?:<br\s*\/?>|\n|\s)*A[.、]\s*对(?:\s|\/|／|\n|<br\s*\/?>)*B[.、]\s*错\s*$/i,'');
  return s;
}
function isAIVarQ(q){ return !!(q&&(q.aiVariant===true||q.aiGen===true||(q.origin==='adapted'&&q.tier==='variant'))); }
function isVariantQ(q){ return !!(q&&(isAIVarQ(q)||q.tier==='variant'||q.origin==='adapted'||q.origin==='variant')); }
/* AI 现场编题返回纯文本（含 markdown 围栏代码块和换行）；
   转成与原题解析一致的富文本：代码进 <pre><code> 深色块，普通文字保留换行、支持行内 `code`。 */
function plainRich(s){
  let t=String(s==null?'':s).replace(/\r\n?/g,'\n');
  const out=[]; const inl=seg=>{
    let e=esc(seg);
    e=e.replace(/`([^`\n]+)`/g,'<code>$1</code>');
    return e.replace(/\n/g,'<br>');
  };
  const re=/```([A-Za-z0-9_+\-]*)[ \t]*\n?([\s\S]*?)```/g;
  let last=0,m;
  while((m=re.exec(t))){
    if(m.index>last) out.push(inl(t.slice(last,m.index)));
    const code=String(m[2]||'').replace(/\n$/,'');
    out.push('<pre><code>'+esc(code)+'</code></pre>');
    last=re.lastIndex;
  }
  let rest=t.slice(last);
  const op=rest.indexOf('```');
  if(op>=0){
    if(op>0) out.push(inl(rest.slice(0,op)));
    let code=rest.slice(op+3).replace(/^[A-Za-z0-9_+\-]*[ \t]*\n?/,'').replace(/\n$/,'');
    out.push('<pre><code>'+esc(code)+'</code></pre>');
  }else if(rest){ out.push(inl(rest)); }
  return out.join('');
}
/* 题库原题 / 资料题的题干与解析排版整理：
   1) 小问（1）（2）… 各自单独一行（悬挂缩进），不再挤成一大段；
   2) 原有 <pre> 代码块原样保留；纯文本里的程序行自动收进深色代码块，保留换行缩进；
   3) 正文换行/<br> 都按行显示。 */
function richTextHTML(raw){
  let s=String(raw==null?'':raw).replace(/\r\n?/g,'\n');
  if(!s) return '';
  s=s.replace(/<br\s*\/?>/gi,'\n');
  const holders=[]; const hold=function(html){ const k='\u0001'+(holders.length)+'\u0002'; holders.push(html); return k; };
  // 已有 <pre> 块整体保护（包括内部换行、标签）
  s=s.replace(/<pre\b[^>]*>[\s\S]*?<\/pre>/gi,m=>'\n'+hold(m)+'\n');
  // 单行 <code> 整体保护，避免被拆行/转义
  s=s.replace(/<code\b[^>]*>([^\n]*?)<\/code>/gi,m=>hold(m));
  // 其余 HTML 标签用占位符保护
  const tags=[];
  s=s.replace(/<[^>]+>/g,m=>{ const k='\u0003'+(tags.length)+'\u0004'; tags.push(m); return k; });
  const escTxt=function(x){ return x.replace(/&(?!#?\d+;|#x[0-9a-fA-F]+;|[a-zA-Z]+;)/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); };
  // 1) 行内小问编号前断行
  let out=''; let pos=0; const markRe=/（\s*\d+\s*）|\(\s*\d+\s*\)/g; let mm;
  while((mm=markRe.exec(s))){
    const mk=mm[0], idx=mm.index;
    if(idx>0){
      const prev=s.slice(0,idx).replace(/[ \t]+$/,'');
      const pc=prev.slice(-1);
      const full=/（/.test(mk);
      const atStart=!pc||pc==='\n';
      if(!atStart && (full || /[；;。：:，,、!?！？）)]/.test(pc))){
        out+=s.slice(pos,idx).replace(/[ \t]+$/,'')+'\n';
        pos=idx;
      }
    }
  }
  out+=s.slice(pos); s=out;
  // 2) 逐行判断：代码行 / 正文行
  const isCode=function(ln){
    const t=ln.replace(/\u0003\d+\u0004/g,'').replace(/\u0001\d+\u0002/g,'').trim();
    if(!t) return false;
    if(/^(?:\/\/|#include\b|#!|import\s|from\s+\S+\s+import\b|package\s|using\s|public\s|private\s|protected\s|def\s|class\s|function\s|var\s|val\s|let\s|const\s|if\s*\(|for\s*\(|while\s*\(|return\b|print\s*\(|println\s*\(|System\.out|\}\)|assert\b|SELECT\b|CREATE\b)/.test(t)) return true;
    if(/[{};]\s*$/.test(t)) return true;
    if(/^[A-Za-z_$][\w$]*(?:\s*\([^)]*\)|\.[A-Za-z_$][\w$]*)+;?$/.test(t)) return true;
    const indent=(ln.match(/^[ \t]+/)||[''])[0].length;
    const cjk=(t.match(/[\u4e00-\u9fa5]/g)||[]).length;
    if(indent>=2 && cjk===0) return true;
    const sym=(t.match(/[{}();=<>\[\]+\-*\/]/g)||[]).length;
    if(cjk===0 && sym>=3 && /[A-Za-z]/.test(t)) return true;
    return false;
  };
  const lines=s.split('\n');
  let h=''; let codeBuf=[]; let hasPrev=false;
  const flushCode=function(){
    if(!codeBuf.length) return;
    const code=codeBuf.map(x=>x.replace(/\u0003\d+\u0004/g,'').replace(/\u0001\d+\u0002/g,'')).join('\n');
    h+='<pre><code>'+escTxt(code)+'</code></pre>';
    codeBuf=[]; hasPrev=true;
  };
  lines.forEach(function(ln){
    if(!ln.trim()){
      flushCode();
      if(hasPrev) h+='<div class="stem-gap"></div>';
      return;
    }
    if(/\u0001\d+\u0002/.test(ln)){ flushCode(); }
    else if(isCode(ln)){ codeBuf.push(ln); return; }
    else { flushCode(); }
    const plain=ln.replace(/\u0001\d+\u0002/g,'').replace(/\u0003\d+\u0004/g,'').trim();
    let html=escTxt(ln).replace(/\u0003(\d+)\u0004/g,(_,i)=>tags[+i]||'').replace(/\u0001(\d+)\u0002/g,(_,i)=>holders[+i]||'');
    const isSub=/^[（(]\s*\d+\s*[）)]/.test(plain);
    h+='<div class="'+(isSub?'stem-sub':'stem-line')+'">'+html.trim()+'</div>';
    hasPrev=true;
  });
  flushCode();
  return h;
}
function stemHTML(q){
  const raw=cleanStem(String((q&&q.stem)||''));
  if(isAIVarQ(q)||(q&&q.origin==='adapted')) return plainRich(raw);
  return richTextHTML(raw);
}
function explainHTML(q){
  if(isAIVarQ(q)||(q&&q.origin==='adapted')) return plainRich(q&&q.explain||'');
  return richTextHTML(safeRich(q&&q.explain||''));
}
function qtext(q){
  if(isAIVarQ(q)||(q&&q.origin==='adapted')){
    return cleanStem(String(q.stem||'').replace(/```[A-Za-z0-9_+\-]*\n?/g,'').replace(/```/g,'')).replace(/\s+/g,' ').trim();
  }
  return cleanStem(String(q.stem||'').replace(/<br\s*\/?>/gi,' ').replace(/<[^>]+>/g,''));
}
/* AI 生成过的变式题按科目+题型保存在本机：切换题型 / 换范围 / 刷新后仍然在，不会消失 */
function aiVarsKey(sid){ return 'fx_aivars_'+sid; }
function aiVarsOf(sid){ const o=jget(aiVarsKey(sid),{}); return (o&&typeof o==='object')?o:{}; }
function savedAIVariants(sid,type){
  const arr=(aiVarsOf(sid)||{})[type];
  if(!arr||!Array.isArray(arr.questions)) return [];
  return arr.questions.filter(q=>q&&q.stem).map(q=>Object.assign({},q,{type:type,origin:'adapted',tier:'variant',aiVariant:true,aiGen:true,subjective:true}));
}
function saveAIVariants(sid,type,questions){
  if(!type||!questions||!questions.length) return;
  const o=aiVarsOf(sid);
  o[type]={at:Date.now(),questions:questions.map(q=>Object.assign({},q,{type:type,origin:'adapted',tier:'variant',aiVariant:true,aiGen:true,subjective:true}))};
  jset(aiVarsKey(sid),o);
}

/* ---------------- 档案：等级 / 熟练度 ---------------- */
function getProfile(){
  const p = jget(LS.prof, {});
  subjIds().forEach(sid=>{ if(!p[sid]) p[sid]={level:1, best:0, history:[], kp:{}}; });
  return p;
}
function saveProfile(p){ jset(LS.prof,p); }
// 历史成绩折算成得分率（0-100）：新记录带 pct，旧记录只有 score（按满分100）
function histPct(x){ if(!x) return 0; if(x.pct!=null) return Number(x.pct)||0; const full=Number(x.full)||100; return Math.round((Number(x.score)||0)/full*100); }
// 有效成绩：0 分空卷（模拟考没作答就交卷等）不计入等级，避免一次空考把等级打回 L1
function isValidHist(x){
  if(!x) return false;
  return histPct(x)>0;
}
// 每科最近3次【有效】成绩的平均分决定等级；空卷不参与
function calcLevel(sid){
  const p=getProfile(); const valid=(p[sid].history||[]).filter(isValidHist);
  if(!valid.length) return 1;
  const recent=valid.slice(-3);
  const avg=recent.reduce((s,x)=>s+histPct(x),0)/recent.length;
  if(avg>=85) return 3;
  if(avg>=70) return 2;
  return 1;
}
// 一次性迁移：清掉历史里的 0 分空卷记录，重算 best / level。
// 用 fx_prof_clean 标记只跑一次；清完随同一链接云同步，双端一致。
function cleanZeroHistory(force){
  if(!force&&jget('fx_prof_clean',0)) return;
  const p=getProfile(); let changed=false;
  subjIds().forEach(sid=>{
    const h=p[sid].history||[]; const kept=h.filter(isValidHist);
    if(kept.length!==h.length){ p[sid].history=kept; changed=true; }
  });
  if(changed){
    subjIds().forEach(sid=>{ p[sid].best=(p[sid].history||[]).reduce((m,x)=>Math.max(m,histPct(x)),0); });
    saveProfile(p);
    refreshLevels();
  }
  jset('fx_prof_clean',1);
}
function refreshLevels(){
  const p=getProfile(); let changed=false;
  subjIds().forEach(sid=>{ const lv=calcLevel(sid); if(p[sid].level!==lv){ p[sid].level=lv; changed=true; } });
  if(changed) saveProfile(p);
  return p;
}
// 熟练度：按知识点 0-100（正确率加权）
// 口径：只要该题「已判分」就计入（客观题自动判分、主观题自评后判分）；
// 不能用 selfScore 判断——客观题没有自评分，旧写法会把选择题/判断题全部漏掉。
function updateMastery(sid, detail){
  const p=getProfile(); const kp=p[sid].kp||{};
  detail.forEach(q=>{
    if(!q || !q.graded) return;              // 未交卷 / 主观题未自评 -> 不计入
    const k=q.kp||'综合';
    if(!kp[k]) kp[k]={right:0,total:0,streak:0};
    kp[k].total++;
    if(!q.wrong) kp[k].right++;
  });
  p[sid].kp=kp; saveProfile(p);
}
function masteryOf(sid,kp){
  const p=getProfile(); const m=(p[sid].kp||{})[kp];
  if(!m||!m.total) return null;
  return Math.round(m.right/m.total*100);
}

/* ---------------- 考试配置 / 倒计时（每科独立） ---------------- */
// 每科一个考试安排：{name, examDate, dailyGoal, goalAuto}
// dailyGoal=手动设定的每日题数；goalAuto=true 表示按倒计时自动推荐（缺省兼容老数据）
let currentView='dash';      // 当前视图（供顶栏考试倒计时判断用）
let activeSubj=null;         // 做题页当前选中的科目
function getExamCfg(sid){
  const all=jget('fx_exams',{});
  const c=all[sid]||{name:'',examDate:'',dailyGoal:20};
  if(c.dailySets===undefined) c.dailySets=0;
  // 老数据兼容：没存过 setsMode 时，填了套数视为「固定」，否则按题数
  if(c.setsMode===undefined) c.setsMode=((c.dailySets||0)>0?'fixed':'off');
  return c;
}
function saveExamCfg(sid,c){ const all=jget('fx_exams',{}); all[sid]=c; jset('fx_exams',all); }
// 兼容：getConfig() 返回全部（用于旧调用）；有 sid 时返回单科
function getConfig(sid){ if(sid) return getExamCfg(sid); return jget(LS.cfg,{examDate:'',dailyGoal:20,name:'期末考试'}); }
function saveConfig(c){ jset(LS.cfg,c); }
function daysLeft(sid){
  const c=sid?getExamCfg(sid):getConfig(); if(!c.examDate) return null;
  const exam=new Date(c.examDate+'T00:00:00'); const now=new Date();
  exam.setHours(0,0,0,0); now.setHours(0,0,0,0);
  return Math.round((exam-now)/86400000);
}
// 最近的一场考试（含倒计时），用于顶栏
function nearestExam(){
  let best=null;
  subjIds().forEach(sid=>{ const c=getExamCfg(sid); if(!c.examDate) return; const d=daysLeft(sid);
    if(d===null) return; if(!best||d<best.days) best={sid,name:c.name||SUBJ[sid].short,days:d}; });
  return best;
}
// 根据某科剩余天数推荐每日任务量
function recommendedGoal(sid){
  const c=sid?getExamCfg(sid):getConfig();
  // 用户手动指定了每日题数时优先使用；老数据没有 goalAuto 字段，维持自动推荐
  if(c.goalAuto===false && c.dailyGoal>0) return c.dailyGoal;
  const d=sid?daysLeft(sid):daysLeft();
  if(d===null) return c.dailyGoal||20;
  if(d<=0) return 30;
  if(d<=3) return 40;
  if(d<=7) return 30;
  if(d<=14) return 20;
  return 12;
}

/* ---------------- 判分 ---------------- */
function judgeObj(sec,q,val){
  if(val===undefined||val===null||val==='') return false;
  if(Array.isArray(val)&&val.length===0) return false;
  const ans=q.ans||'';
  if(sec.type==='single'){ const v=norm(val),a=norm(ans); return v===a||(a.length===1&&ans.toUpperCase().includes(v.toUpperCase())); }
  if(sec.type==='multiple'){
    let v=Array.isArray(val)?val.slice().sort().join(''):String(val).replace(/[^A-Da-d]/g,'').toUpperCase().split('').sort().join('');
    const a=ans.replace(/[^A-Da-d]/g,'').toUpperCase().split('').sort().join('');
    return v===a&&a.length>0;
  }
  if(sec.type==='judge'){
    const mp={'对':'对','正确':'对','√':'对','是':'对','T':'对','错':'错','错误':'错','×':'错','否':'错','F':'错'};
    return (mp[norm(val)]||val)===(mp[norm(ans)]||ans);
  }
  if(sec.type==='blank'){
    const accepts=norm(ans).split(/[\/、;；,，|]/).map(x=>x.trim()).filter(Boolean); const v=norm(val);
    return accepts.some(a=>v===a||(a.length>=2&&v.includes(a))||(v.length>=2&&a.includes(v)));
  }
  return false;
}
// 判定一道题是否"已评价"与"对错"；主观题未自评=不评价（不算错！）
// 填空题机器判分可能误伤（表述不同但意思对）：交卷后允许手动改判，改判分覆盖机器判定。
function evalQ(sec,q,key,st){
  const sv=st.selfScore[key];
  const hasSelf=(sv!==undefined&&sv!==null&&sv!=='');
  if(q.subjective){
    if(!hasSelf) return {graded:false, wrong:false};
    return {graded:true, wrong:(Number(sv)<sec.per)};
  }
  if(sec.type==='blank'&&hasSelf){
    return {graded:true, wrong:(Number(sv)<sec.per)};
  }
  return {graded:true, wrong:(st.correct[key]===false)};
}
// 自评 / 改判带来的分数增减：主观题加分，填空题用改判分替换机器分（可能减）
function selfAdjust(st){
  let add=0;
  (st.sections||[]).forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const key=si+'_'+qi; const v=st.selfScore[key];
    if(v===undefined||v===null||v==='') return;
    if(q.subjective){ add+=Number(v)||0; }
    else if(sec.type==='blank'){ add+=Number(v)||0; if(st.correct&&st.correct[key]) add-=sec.per; }
  }));
  return add;
}

/* ---------------- 原题复考 + 变式混合（Spark / 神经网络） ----------------
   规则（按题型区分）：
   · 客观题（单选/多选/判断/填空）：永远只在资料库原题上反复复考，不做任何变式；
     优先抽做得少、错过、薄弱知识点对应的原题。
   · 开放题（简答/思考/综合/编程）：「换汤不换药」变式题始终开放，不再要求原题做满 3 遍；
     按客观题累计正确率决定变式比例——掌握越好，变式越多。
   注意：客观题「全对」与「做满三遍」都不再是变式门槛，仅做进度展示。 */
const OBJ_TYPES=['single','multiple','blank','judge'];
const GATE_SUBJ=['s1','s2','s3','s4'];
const GATE_NEED=3;
const LS_GATE=sid=>'fx_origin_'+sid;

/* ---------------- 刷题范围（整体 / 只刷主观题 / 只刷开放题） ----------------
   用户口径：主观题＝选择题＋判断题（单选/多选/判断，可自动判分）；
            开放题＝其余所有题型（填空/简答/思考/综合/编程）。
   学习路线：先把各门主观题每道练满 2 遍、且累计正确率 ≥80%，才解锁「只刷开放题」。 */
const SUBJ_TYPES=['single','multiple','judge'];                       // 主观题（选择+判断）
const OPEN_TYPES=['blank','short','think','comprehensive','coding'];  // 开放题（其余）
// 需自评的开放题板块（不含填空：填空属机器判分，归整体刷）。用于「只刷开放题」的板块二级选择
const OPEN_PART_TYPES=['short','think','comprehensive','coding'];
const LS_OPEN_PART=sid=>'fx_openpart_'+sid;
function openPartOf(sid){ return jget(LS_OPEN_PART(sid),'all'); }
function setOpenPart(sid,v){ jset(LS_OPEN_PART(sid),v); }
const SCOPE_KEYS=['all','subj','open','sweep'];
const LS_SCOPE=sid=>'fx_scope_'+sid;
const OPEN_NEED=2;      // 主观题每道至少练满 2 遍
const OPEN_ACC=0.8;     // 且累计正确率需达到 80%
function scopeOf(sid){ const v=jget(LS_SCOPE(sid),'all'); return SCOPE_KEYS.indexOf(v)>=0?v:'all'; }
function setScope(sid,v){ jset(LS_SCOPE(sid),v); }
function scopeLabel(v){ return v==='subj'?'只刷主观题':(v==='open'?'只刷开放题':(v==='sweep'?'通刷客观题':'整体刷')); }

/* ---------------- 通刷客观题（逐题即时判分，引导而非强制） ----------------
   把该科所有选择/判断题（单选题+多选题+判断题的原题）逐道过一遍：
   一屏一题，选完立刻判分、看正确答案与解析；进度按科单独存，刷新保留，
   不写进套卷成绩/每日套数/卷号，随时可以切回原来的三档刷题。 */
const LS_SWEEP=sid=>'fx_sweep_'+sid;
let sweepSession={};    // sid -> {list,idx,chosen,checked,lastOk}
function sweepPool(sid){
  const bank=bankOf(sid), arr=[];
  (bank.sections||[]).forEach(sec=>{
    if(SUBJ_TYPES.indexOf(sec.type)<0) return;
    (sec.questions||[]).forEach(q=>{
      if(q.origin==='adapted'||q.tier==='variant') return;
      arr.push(Object.assign({type:sec.type,per:sec.per},q));
    });
  });
  return arr;
}
function sweepRec(sid){ return jget(LS_SWEEP(sid),{}); }
function sweepStat(sid){
  const pool=sweepPool(sid), rec=sweepRec(sid);
  let done=0,right=0,wrong=0;
  pool.forEach(q=>{ const r=rec[uid(q)]; if(r){ done++; if(r.ok) right++; else wrong++; } });
  return {all:pool.length,done,right,wrong,pct:pool.length?Math.round(done/pool.length*100):100,
          acc:done?Math.round(right/done*100):0};
}
/* 错题巩固：把通刷里做错（ok:false）的原题单独拿出来再练。
   连对 REINF_NEED 次才算攻克、从待巩固列表移出；中途答错连对次数归零。
   巩固记录独立存 fx_reinf_<sid>，不改动通刷记录，也不写套卷成绩/每日任务/卷号。 */
const LS_REINF=sid=>'fx_reinf_'+sid;
const REINF_NEED=2;
function reinfPool(sid){                       // 通刷做错过的原题 = 巩固题源
  const rec=jget(LS_SWEEP(sid),{});
  return sweepPool(sid).filter(q=>{ const r=rec[uid(q)]; return r&&!r.ok; });
}
function reinfRec(sid){ return jget(LS_REINF(sid),{}); }
function reinfStat(sid){
  const pool=reinfPool(sid), rec=reinfRec(sid);
  let mastered=0,pending=0,streak1=0;
  pool.forEach(q=>{ const r=rec[uid(q)]; if(r&&r.mastered) mastered++; else { pending++; if(r&&(r.streak||0)>=1) streak1++; } });
  return {all:pool.length,mastered,pending,streak1,pct:pool.length?Math.round(mastered/pool.length*100):100};
}
function enterSweep(sid,mode){
  mode=mode||'all';
  let pool;
  if(mode==='reinf'){                          // 只保留未攻克的错题
    const rr=reinfRec(sid);
    pool=reinfPool(sid).filter(q=>!(rr[uid(q)]&&rr[uid(q)].mastered));
  } else pool=sweepPool(sid);
  const list=pool.map(q=>shuffleChoices(q,q.type));
  const rk=mode==='reinf'?reinfRec(sid):sweepRec(sid);
  let idx=list.findIndex(q=>{ const r=rk[uid(q)]; return mode==='reinf'? !(r&&(r.streak||0)>0) : !r; });
  if(idx<0) idx=0;
  sweepSession[sid]={list:list,idx:idx,chosen:null,checked:false,lastOk:null,mode:mode,
                     round:1,done:{}};   // round=第几轮（巩固要刷两遍），done=本轮内已判分的题
}
/* 巩固是「刷两遍才算攻克」：一轮刷完不算结束——
   点「下一轮」把还没攻克的题（只答对 1 次的、答错归零的）重新组成一轮继续刷，
   如此循环，直到 pending 归零（全科错题都连对 2 次）为止。 */
function reinfNextRound(sid){
  const ss=sweepSession[sid]; if(!ss||ss.mode!=='reinf') return false;
  const rr=reinfRec(sid);
  const pool=reinfPool(sid).filter(q=>!(rr[uid(q)]&&rr[uid(q)].mastered));
  if(!pool.length) return false;
  // 连对 0 次（刚答错的）优先，只答对 1 次的排后面
  pool.sort((a,b)=>((rr[uid(a)]||{}).streak||0)-((rr[uid(b)]||{}).streak||0));
  ss.round=(ss.round||1)+1;
  ss.list=pool.map(q=>shuffleChoices(q,q.type));
  ss.idx=0; ss.chosen=null; ss.checked=false; ss.lastOk=null; ss.done={};
  return true;
}
function reinfRoundText(sid){
  const ss=sweepSession[sid]; if(!ss||ss.mode!=='reinf') return '';
  const rf=reinfStat(sid);
  return '待巩固 '+rf.pending+' 道 · 其中 '+rf.streak1+' 道已连对 1 次 · 当前第 '+(ss.round||1)+' 轮';
}
/* 主观题（选择+判断）门禁：从做题记录 fx_log 实时重算——
   每道「原题/编写题」练了几遍、答对答错各几次；删除记录后自动回退。 */
function subjGateState(sid){
  const bank=bankOf(sid), pool=[];
  (bank.sections||[]).forEach(sec=>{
    if(SUBJ_TYPES.indexOf(sec.type)<0) return;
    (sec.questions||[]).forEach(q=>{ if(q.origin==='original'||q.origin==='written') pool.push(q); });
  });
  const valid={}; pool.forEach(q=>{ valid[uid(q)]=1; });
  const rec={}; const log=jget(LS.log,{});
  (log[sid]||[]).forEach(r=>{
    ((r&&r.detail)||[]).forEach(q=>{
      if(!q||!q.stem) return; const u=uid(q); if(!valid[u]) return;
      const o=rec[u]||(rec[u]={n:0,right:0,wrong:0}); o.n=(o.n||0)+1;
      if(q.graded){ if(q.wrong) o.wrong=(o.wrong||0)+1; else o.right=(o.right||0)+1; }
    });
  });
  let done=0,right=0,wrong=0,sumN=0;
  pool.forEach(q=>{ const r=rec[uid(q)]||{}; const n=r.n||0; sumN+=Math.min(n,OPEN_NEED); if(n>=OPEN_NEED) done++; right+=(r.right||0); wrong+=(r.wrong||0); });
  const total=right+wrong, acc=total?right/total:0, all=pool.length;
  const roundsDone=all>0&&done>=all;
  const accOK=total>0&&acc>=OPEN_ACC;
  const unlocked=all>0?(roundsDone&&accOK):true;   // 纯开放题科无主观题时天然解锁
  return {all,done,sumN,right,wrong,acc,roundsDone,accOK,unlocked,
          pct:all?Math.round(sumN/(all*OPEN_NEED)*100):100};
}
function gateEnabled(sid){ return GATE_SUBJ.indexOf(sid)>=0; }
function gateList(sid){
  const bank=bankOf(sid), all=[], subj=[], obj=[], objWritten=[];
  (bank.sections||[]).forEach(sec=>{
    const isObj=OBJ_TYPES.indexOf(sec.type)>=0;
    (sec.questions||[]).forEach(q=>{
      const u=uid(q);
      if(isObj){
        // 客观题复考池：资料原题 + 按资料提纲编写的题（都无变式）；排除 adapted/written 变式
        if(q.origin==='original'||q.origin==='written') { obj.push(u); }
        if(q.origin==='original') objWritten.push(u);
      } else {
        // 开放题原题池（遍数仅作进度展示）：只算逐字原题
        if(q.origin==='original'){ all.push(u); subj.push(u); }
      }
    });
  });
  return {all:all,subj:subj,obj:obj,objOrig:objWritten};
}
function gateRec(sid){ return gateRecComputed(sid); }
// 闯关进度改为「从做题记录实时重算」（原先是独立存储 fx_origin_，只增不减，删除记录后首页不回退）。
// 按时间顺序重放 fx_log[sid] 里每套卷的逐题明细：只统计资料原题（主观题池 + 客观题原题池），
// 客观题按 graded/wrong 累计答对答错；删除某套记录后这里自然少算一遍，首页同步更新。
function gateRecComputed(sid){
  const L=gateList(sid);
  const valid={}; L.subj.forEach(u=>{ valid[u]=1; }); (L.objOrig||[]).forEach(u=>{ valid[u]=1; });
  const rec={};
  const log=effLogOf(sid);
  log.slice().sort((a,b)=>String((a&&a.time)||'').localeCompare(String((b&&b.time)||''))).forEach(r=>{
    ((r&&r.detail)||[]).forEach(q=>{
      if(!q||!q.stem) return;
      const u=uid(q);
      if(!valid[u]) return;
      const o=rec[u]||(rec[u]={n:0,ok:null,right:0,wrong:0});
      o.n=(o.n||0)+1;
      if(OBJ_TYPES.indexOf(q.type)>=0){
        const ok=(q.graded&&!q.wrong);
        o.ok=ok;
        if(ok) o.right=(o.right||0)+1; else o.wrong=(o.wrong||0)+1;
      }
    });
  });
  return rec;
}
function gateState(sid){
  const L=gateList(sid), rec=gateRec(sid);
  let done=0,right=0,wrong=0,sumN=0;
  L.subj.forEach(u=>{ const r=rec[u]||{}, n=r.n||0; sumN+=Math.min(n,GATE_NEED); if(n>=GATE_NEED) done++; });
  L.obj.forEach(u=>{ const r=rec[u]||{}; right+=(r.right||0); wrong+=(r.wrong||0); });
  const total=right+wrong;
  const acc=total?right/total:1;
  const hasSubj=L.subj.length>0;   // 是否有主观题（大数据科全是客观题）
  // 变式始终开放：取消「开放题原题做满 3 遍才解锁变式」的要求。
  // 原题遍数仅作为学习进度展示，不再作为变式开关；客观题仍永远只做原题、不出变式。
  const unlocked=true;
  return {all:L.subj.length,subj:L.subj.length,obj:L.obj.length,done:done,
          right:right,wrong:wrong,acc:acc,unlocked:unlocked,sumN:sumN,hasSubj:hasSubj,total:total,
          pct:hasSubj?Math.round(sumN/(L.subj.length*GATE_NEED)*100):100};
}
function gateVariantRatio(sid){
  const g=gateState(sid);
  // 变式始终开放，无「做满三遍」门槛；仅按客观题累计正确率决定比例（掌握越好变式越多）。
  if(!g.total) return 0.15;      // 还没有客观题作答记录：少量变式，先熟悉原题
  if(g.acc>=0.95) return 0.5;   // 正确率很高 -> 一半变式
  if(g.acc>=0.88) return 0.35;
  if(g.acc>=0.75) return 0.20;
  return 0.10;                   // 正确率偏低 -> 少量变式 + 继续巩固原题
}
function gateRecordPaper(sid,st){
  if(!gateEnabled(sid)) return;
  const rec=gateRec(sid);
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    if(q.origin!=='original') return;
    const u=uid(q), key=si+'_'+qi;
    const r=rec[u]||{n:0,ok:null,right:0,wrong:0};
    r.n=(r.n||0)+1;
    if(OBJ_TYPES.indexOf(sec.type)>=0){
      const ok=(st.correct[key]===true);
      r.ok=ok;
      if(ok) r.right=(r.right||0)+1; else r.wrong=(r.wrong||0)+1;
    }
    rec[u]=r;
  }));
  jset(LS_GATE(sid),rec);
}
function gateCardHTML(sid){
  if(!gateEnabled(sid)) return '';
  const g=gateState(sid);
  const nm=(SUBJ[sid]&&SUBJ[sid].short)||sid;
  // 纯客观题科目（如大数据）：按题复考就是「只做原题、选项乱序」
  if(!g.hasSubj){
    const objUids=gateList(sid).obj;
    const rec=gateRec(sid);
    const seen=objUids.filter(u=>rec[u]).length;
    const pct=g.obj?Math.round(seen/g.obj*100):0;
    return '<div class="gate-card"><div class="gc-top"><b>🔁 客观题按题复考 · '+esc(nm)+'</b>'+
      '<span>原题复考</span></div>'+
      '<div class="gc-bar"><i style="width:'+pct+'%"></i></div>'+
      '<div class="gc-line">客观题原题 '+seen+' / '+g.obj+' 道已练过　·　累计答对 '+g.right+' 次 / 答错 '+g.wrong+' 次（正确率 '+Math.round(g.acc*100)+'%）</div>'+
      '<div class="gc-tip">只做资料原题，不出变式；选择/判断题选项顺序每次随机重排，答案字母也跟着变（题干不变）</div></div>';
  }
  // 变式始终开放：原题遍数仅作学习进度展示，不再作为解锁门槛
  const ratio=Math.round(gateVariantRatio(sid)*100);
  const tip='🔀 开放题变式已开放 · 按客观题累计正确率 '+Math.round(g.acc*100)+'% 混入 '+ratio+'% 换汤不换药变式题（无需刷满遍数）';
  return '<div class="gate-card"><div class="gc-top"><b>🔁 开放题变式 · '+esc(nm)+'</b>'+
    '<span>已开放</span></div>'+
    '<div class="gc-bar"><i style="width:'+ratio+'%"></i></div>'+
    '<div class="gc-line">原题练习进度 '+g.sumN+' / '+(g.all*GATE_NEED)+' 遍（已刷满 '+g.done+'/'+g.all+' 道）· 仅供参考，不影响变式</div>'+
    '<div class="gc-tip">'+tip+'</div></div>';
}
/* 学习路线进度卡：先刷各门主观题（选择/判断），全部练满 2 遍且正确率≥80% 才解锁开放题 */
function routeCardHTML(sid){
  const g=subjGateState(sid), sw=sweepStat(sid), rf=reinfStat(sid);
  const nm=(SUBJ[sid]&&SUBJ[sid].short)||sid;
  const status=g.unlocked?'<span style="color:#16a34a">✅ 开放题已解锁</span>'
    :'<span style="color:#b45309">🔒 开放题未解锁</span>';
  const subTxt='主观题（就是选择/判断题）每道做满 '+OPEN_NEED+' 遍：'+g.done+' / '+g.all+' 道';
  const accTxt='累计正确率 '+Math.round(g.acc*100)+'%（需 ≥'+Math.round(OPEN_ACC*100)+'%）';
  const barColor=g.unlocked?'#16a34a':(g.roundsDone&&!g.accOK?'#f59e0b':'#2563eb');
  const rfTxt=rf.all
    ? '🔁 错题巩固 已攻克 '+rf.mastered+' / '+rf.all+' 道'+(rf.pending?'（待巩固 '+rf.pending+'）':' ✅')
    : '🔁 错题巩固 暂无错题';
  return '<div class="route-card"><div class="route-top"><b>🎯 学习路线 · '+esc(nm)+'</b>'+status+'</div>'+
    '<div class="gc-bar"><i style="width:'+g.pct+'%;background:'+barColor+'"></i></div>'+
    '<div class="gc-line">🎯 客观题通刷 '+sw.done+' / '+sw.all+' 道'+(sw.done===sw.all?' ✅ 已完成':'')+'</div>'+
    '<div class="gc-line">'+rfTxt+'</div>'+
    '<div class="gc-line">'+subTxt+'　·　'+accTxt+'</div>'+
    '<div class="gc-tip">建议顺序：先"通刷客观题"过一遍选择/判断，把做错的用"巩固错题"连对 2 次攻克，再刷主观题；全部达标后开放题自动解锁。</div></div>';
}

/* ---------------- 组卷（按等级） ---------------- */
// 卷号 = 已交卷套数 + 1：换一批 / 切范围 / 重做 / 刷新页面都不加号，只有真正交卷后才往上加
function nextRoundOf(sid){
  const log=jget(LS.log,{});
  return stripTombstoned(sid,(log&&log[sid])||[]).length+1;
}
/* 把 AI 实时生成的 sections 规整成卷面结构；题型名/分值优先取该科配置，取不到用默认值 */
function aiGenSections(sid, gen, used){
  const cfg=cfgOf(sid);
  return (gen||[]).map(sec=>{
    const cs=cfg.find(x=>x.type===sec.type)||{};
    const qs=(sec.questions||[]).map(q=>{
      const out=Object.assign({},q,{type:sec.type,origin:'adapted',tier:'variant',aiVariant:true,aiGen:true,subjective:true});
      if(used&&q.stem) used.add(uid(q));
      return out;
    });
    const baseName=cs.name||(sec.name||sec.type).replace(/·?\s*AI变式$/,'');
    return {type:sec.type, name:baseName,
      per:Number(cs.per)||10, questions:qs, aiGen:true};
  }).filter(s=>s.questions.length);
}
function newPaper(sid, opt){
  opt=opt||{};
  const mode=opt.mode||'level'; // level | wrong | drill
  const prev=state[sid];
  const used=new Set(prev?(prev.used||[]):[]);
  const p=getProfile();
  // 以最近成绩实时计算等级，避免 level 字段滞后
  const level=calcLevel(sid);
  p[sid].level=level; saveProfile(p);
  const gateOn=gateEnabled(sid);
  const gateLocked=gateOn&&!gateState(sid).unlocked;
  const ratio=gateOn?gateVariantRatio(sid):TIERS[level].variantRatio;
  const isVar=q=>q.tier==='variant'||q.origin==='adapted';
  const isBase=q=>!isVar(q);
  let focus=null;
  if(mode==='drill' && opt.kps) focus=new Set(opt.kps);
  if(mode==='wrong'){
    const w=jget(LS.wrong,{}); const wd=w[sid];
    focus=new Set();
    if(wd&&wd.kps) wd.kps.forEach(k=>focus.add(k));
  }

  let scope=opt.scope||(mode==='level'?scopeOf(sid):'all');
  // 通刷客观题是独立的逐题模式，不生成套卷；若在通刷状态下触发组卷，按整体卷处理
  if(scope==='sweep') scope='all';
  // 安全兜底：开放题若因删除记录等原因重新锁上，退回整体刷，避免生成不可用卷。
  // 变式练（forceScope）专门针对开放题错题，变式已始终开放，不再受「只刷开放题范围」门槛拦截。
  if(scope==='open'&&!opt.forceScope&&!subjGateState(sid).unlocked) scope='all';
  const cfgAll=cfgOf(sid);
  // 开放题板块：'all'=所有自评板块混合（含整体变式）；否则只练某一个板块（含该板块变式）
  const openPart=scope==='open'?(opt.openPart||openPartOf(sid)):'all';
  // 按刷题范围过滤卷面题型：主观题=选择+判断；开放题=需自评板块；整体=全部
  let cfg=cfgAll.filter(sec=>{
    if(scope==='subj') return SUBJ_TYPES.indexOf(sec.type)>=0;
    if(scope==='open'){
      // 整体练=全部开放题（含填空，向后兼容）；板块练=该板块（板块按钮仅列需自评题型，天然不含填空）
      if(OPEN_TYPES.indexOf(sec.type)<0) return false;
      return openPart==='all'||sec.type===openPart;
    }
    return true;
  });
  if(!cfg.length) cfg=cfgAll;   // 该科没有对应题型时退回整卷，避免空卷
  // 只练单个板块时题量偏少：把该板块抽题数提到至少 5（不超过题库可用数），让练习有意义
  if(scope==='open'&&openPart!=='all'){
    cfg=cfg.map(sec=>{
      const bs=(bankOf(sid).sections||[]).find(x=>x.type===sec.type);
      const avail=bs?bs.questions.length:sec.count;
      return Object.assign({},sec,{count:Math.min(avail,Math.max(sec.count,5))});
    });
  }
  const bank=bankOf(sid), gateRecMap=gateOn?gateRec(sid):{};
  // 原题复考排序：做得少 / 做错过 / 命中薄弱知识点的优先
  const origRank=q=>{
    const r=gateRecMap[uid(q)]||{};
    return (r.n||0)*10+(r.ok===false?-4:0)+(focus&&focus.has(q.kp)?-6:0);
  };
  // AI 实时出题：变式练拿到 AI 现场编的题后，直接用它组卷（不走题库抽题）
  const sections=(opt.gen&&opt.gen.length)?aiGenSections(sid,opt.gen,used):cfg.map(sec=>{
    const s=(bank.sections||[]).find(x=>x.type===sec.type);
    let pool=s?s.questions.slice():[];
    const isObj=OBJ_TYPES.indexOf(sec.type)>=0;
    // 之前 AI 现场编过的本科目题型变式也放进池子：切题型、换范围、刷新后都不会消失
    let aiPool=[];
    if(!isObj){
      aiPool=savedAIVariants(sid,sec.type);
      if(aiPool.length){
        const seen=new Set(pool.map(q=>uid(q)));
        aiPool=aiPool.filter(q=>!seen.has(uid(q)));
        if(aiPool.length) pool=pool.concat(aiPool);
      }
    }
    const pickVarList=(variants,nVar)=>{
      const ai=variants.filter(isAIVarQ), other=variants.filter(q=>!isAIVarQ(q));
      return shuffle(ai.filter(q=>!used.has(uid(q)))).concat(shuffle(ai.filter(q=>used.has(uid(q)))),
        shuffle(other.filter(q=>!used.has(uid(q)))),shuffle(other.filter(q=>used.has(uid(q))))).slice(0,Math.max(0,nVar));
    };
    if(isObj){
      // 【客观题】永远只在原题上反复复考：单选/多选/判断/填空一律不出变式题。
      // 复考池只取逐字原题 + 按提纲编写的题（都是非变式），排除 adapted / tier=variant。
      let base=pool.filter(q=>q.origin==='original'||q.origin==='written'||(!q.tier&&!q.origin)||q.tier==='base');
      base=base.filter(q=>!isVar(q));
      if(!base.length) base=pool.filter(q=>!isVar(q));
      // 按做遍数/对错/薄弱点排序，题量不足时允许跨卷重复抽取（原题复考本就重复）
      pool=shuffle(base).sort((a,b)=>origRank(a)-origRank(b));
      if(pool.length<sec.count){ const extra=shuffle(base); while(pool.length<sec.count) pool=pool.concat(extra); }
    }
    else if(gateOn&&gateLocked){
      // 【兼容旧分支·现已不走】变式始终开放，此「只出原题」分支保留仅为兼容
      const orig=pool.filter(q=>q.origin==='original');
      pool=shuffle(orig).sort((a,b)=>origRank(a)-origRank(b));
      if(pool.length<sec.count){ const extra=shuffle(orig); while(pool.length<sec.count) pool=pool.concat(extra); }
    }
    else if(gateOn&&focus&&focus.size){
      // 【主观题·已解锁·针对薄弱点】只在该知识点内抽，变式为主、原题兜底
      const same=pool.filter(q=>focus.has(q.kp));
      const variants=same.filter(isVar);
      const aiOther=pool.filter(q=>isAIVarQ(q)&&!focus.has(q.kp));
      const others=same.filter(q=>!isVar(q));
      const filler=shuffle(pool.filter(q=>!focus.has(q.kp)&&!isAIVarQ(q)));
      pool=shuffle(variants).concat(shuffle(aiOther),shuffle(others),filler);
    }
    else if(gateOn){
      // 【开放题】变式始终开放，按客观题正确率混入换汤不换药变式题；已生成的 AI 变式优先保留
      const base=pool.filter(isBase);
      const variants=pool.filter(isVar);
      const nVar=Math.min(sec.count,Math.max(Math.round(sec.count*ratio),Math.min(sec.count,aiPool.length)));
      const nBase=sec.count-nVar;
      const pickB=shuffle(base.filter(q=>!used.has(uid(q)))).concat(shuffle(base.filter(q=>used.has(uid(q))))).slice(0,nBase);
      const pickV=pickVarList(variants,nVar);
      pool=shuffle(pickB.concat(pickV));
      if(pool.length<sec.count){ const rest=shuffle(base.concat(variants).filter(q=>!pool.includes(q))); pool=pool.concat(rest); }
      if(pool.length<sec.count){ const extra=shuffle(base.concat(variants)); while(pool.length<sec.count) pool=pool.concat(extra); }
    }
    else if(focus&&focus.size){
      // 非闯关科目（如大数据）：薄弱点抽题（大数据资料本身无原题，按提纲编写）
      const same=pool.filter(q=>focus.has(q.kp));
      const variants=same.filter(isVar);
      const aiOther=pool.filter(q=>isAIVarQ(q)&&!focus.has(q.kp));
      const others=same.filter(q=>!isVar(q));
      const filler=shuffle(pool.filter(q=>!focus.has(q.kp)&&!isAIVarQ(q)));
      pool=shuffle(variants).concat(shuffle(aiOther),shuffle(others),filler);
    } else {
      // 非闯关科目：按等级决定原题 vs 变体比例；已生成的 AI 变式优先保留
      const base=pool.filter(isBase);
      const variants=pool.filter(isVar);
      const nVar=Math.min(sec.count,Math.max(Math.round(sec.count*ratio),Math.min(sec.count,aiPool.length)));
      const pickB=shuffle(base.filter(q=>!used.has(uid(q)))).concat(shuffle(base.filter(q=>used.has(uid(q))))).slice(0,sec.count-nVar);
      const pickV=pickVarList(variants,nVar);
      pool=shuffle(pickB.concat(pickV));
      if(pool.length<sec.count){ const rest=shuffle(base.concat(variants).filter(q=>!pool.includes(q))); pool=pool.concat(rest); }
    }
    const picked=pool.slice(0,sec.count).map(q=>{
      // 单选/多选：题干不变，选项顺序随机重排、答案字母同步跟着变（防止死记字母位置）
      if(sec.type==='single'||sec.type==='multiple') return shuffleChoices(q,sec.type);
      return q;
    });
    picked.forEach(q=>used.add(uid(q)));
    return {type:sec.type,name:sec.name,per:sec.per,questions:picked};
  });
  state[sid]={round:nextRoundOf(sid), mode, scope, openPart:(scope==='open'?openPart:'all'), level, startedAt:nowStr(), startedMs:Date.now(), activeMs:0,
    sections,ans:{},selfScore:{},correct:{},submitted:false,objScore:null,
    photos:{},aiGrade:{},used:Array.from(used),aiGen:!!opt.gen,
    aiType:(opt.aiType||((opt.gen&&sections.length===1&&sections[0].aiGen)?sections[0].type:''))};
  jset(LS.cur(sid),state[sid]);
  return state[sid];
}
function loadCur(sid){ const st=jget(LS.cur(sid),null); if(st&&st.sections&&st.sections.length) return st; return null; }

/* ---------------- 答题控件 ---------------- */
// 旧卷兼容：早期转换漏存 options 的题，按题干从最新题库补齐选项。
// 已核对旧卷答案字母与题库一致，补齐后判分照常正确，且不破坏作答进度。
function optionsForQ(sid,type,q){
  if(type!=='single'&&type!=='multiple') return (q&&q.options)||[];
  if(q&&(q.options||[]).length>=2) return q.options;
  const bank=bankOf(sid), key=String((q&&q.stem)||'').replace(/\s+/g,'');
  for(const sec of (bank.sections||[])) for(const bq of (sec.questions||[])){
    if(String(bq.stem||'').replace(/\s+/g,'')===key && (bq.options||[]).length>=2) return bq.options;
  }
  return [];
}
function answerControl(sid,key,type,q,st){
  const val=st.ans[key], dis=st.submitted?'disabled':'';
  if(type==='single'||type==='multiple'){
    const it=type==='single'?'radio':'checkbox'; let h='<div class="opts">';
    optionsForQ(sid,type,q).forEach(o=>{
      const checked=type==='single'?(val===o.k):((val||[]).indexOf(o.k)>=0);
      h+='<label class="opt '+(checked?'checked':'')+'"><input type="'+it+'" name="q-'+sid+'-'+key+'" value="'+esc(o.k)+'" '+(checked?'checked':'')+' '+dis+'> <b>'+esc(o.k)+'.</b> '+(o.t||'')+'</label>';
    });
    return h+'</div>';
  }
  if(type==='judge'){ let h='<div class="opts">'; ['对','错'].forEach(k=>{
    const checked=val===k; h+='<label class="opt '+(checked?'checked':'')+'"><input type="radio" name="q-'+sid+'-'+key+'" value="'+k+'" '+(checked?'checked':'')+' '+dis+'> '+k+'</label>'; }); return h+'</div>'; }
  if(type==='blank') return '<input type="text" class="blank-input" data-panel="'+sid+'" data-key="'+key+'" value="'+esc(val||'')+'" placeholder="在此填入答案" '+dis+'>';
  // 主观题：文字作答 + 拍照上传判分
  let h='<textarea class="subj-input" data-panel="'+sid+'" data-key="'+key+'" placeholder="在此作答（简答/编程请分点或分步骤书写）" '+dis+'>'+esc(val||'')+'</textarea>';
  h+=photoBlock(sid,key,q,st,perOf(st,key));
  return h;
}
// 拍照判分区（主观题）
function perOf(st,key){
  const m=key.match(/^(\d+)_(\d+)$/);
  if(m&&st.sections[+m[1]]) return st.sections[+m[1]].per;
  return 5;
}
function photoBlock(sid,key,q,st,per){
  const photos=st.photos||(st.photos={}); const grades=st.aiGrade||(st.aiGrade={});
  const photo=photos[key]||''; const g=grades[key];
  let h='<div class="photo-box">';
  h+='<div class="photo-hd">📷 拍照上传代码/手写作答，AI 自动判分</div>';
  h+='<label class="photo-up"><input type="file" accept="image/*" capture="environment" data-photo="'+sid+'" data-key="'+key+'" style="display:none"> ＋ '+(photo?'重新拍照 / 上传':'拍照 / 上传图片')+'</label>';
  if(photo) h+='<img class="photo-prev" src="'+photo+'" alt="作答照片">';
  h+='<div class="photo-actions"><button type="button" class="btn btn-ai" onclick="aiGrade(\''+sid+'\',\''+key+'\')">🤖 AI 判分</button>';
  if(g&&g.score!==undefined&&!g.error) h+='<span class="ai-score">得分 '+g.score+' / '+g.full+'</span>';
  h+='</div>';
  if(g&&g.comment) h+='<div class="ai-comment">'+esc(g.comment)+(g.recognized?'<div class="ai-rec">识别到：'+esc(String(g.recognized).slice(0,140))+'</div>':'')+'</div>';
  if(g&&g.error) h+='<div class="ai-err">⚠ '+esc(g.error)+'</div>';
  h+='</div>';
  return h;
}
function metaTags(q){
  let h='';
  if(isAIVarQ(q)) h+='<span class="chip ai-var">🤖 AI 变式 · 非题库原题</span>';
  else if(q.tier==='variant'||q.origin==='variant') h+='<span class="chip vr">🔁 变式题</span>';
  if(q.src) h+='<span class="chip src">📚 '+esc(q.src)+'</span>';
  if(q.checklist&&q.checklist.length) h+='<span class="chip cl">✅ 自查清单第'+q.checklist.join('、')+'条</span>';
  if(q.shuffled&&(q.type==='single'||q.type==='multiple')) h+='<span class="chip shuf">🔀 选项已重排</span>';
  return h?'<div class="chips">'+h+'</div>':'';
}
function ansBox(sec,q,key,st,sid){
  if(!st.submitted) return '<div class="locked">🔒 交卷后可查看答案与解析</div>';
  const ev=evalQ(sec,q,key,st);
  let mark='';
  if(!ev.graded) mark='<span class="ungraded">⏳ 待自评</span>';
  else if(q.subjective) mark='';
  else mark=ev.wrong?'<span class="wrong">✗ 错误</span>':'<span class="right">✓ 正确</span>';
  if(isAIVarQ(q)){
    const body='<div class="ansmeta">考点：<b>'+esc(q.kp||'综合')+'</b> · <span class="ai-ans-tag">🤖 AI 现场编题（变式，非题库原题）</span></div>'+
      (q.ans?'<div class="ai-ans-box"><div class="ai-ans-lb">📌 参考答案 / 评分要点</div><div class="orig-explain">'+plainRich(q.ans)+'</div></div>':'')+
      '<div class="ai-ans-box"><div class="ai-ans-lb">💡 解析</div><div class="orig-explain">'+plainRich(q.explain||'（见答案要点）')+'</div></div>';
    return '<details class="ans" data-keep="ans-'+(sid||'x')+'-'+key+'"><summary>查看参考答案与解析'+mark+'</summary><div class="body">'+body+'</div></details>';
  }
  const ansText=q.subjective?'':'<b style="color:var(--c1)">正确答案：'+ansDisplay(q)+'</b><br>';
  const body='<div class="ansmeta">考点：<b>'+esc(q.kp||'综合')+'</b>'+(q.src?' · 出处：'+esc(q.src):'')+'</div>'+ansText+(q.explain?explainHTML(q):'（见答案要点）');
  return '<details class="ans" data-keep="ans-'+(sid||'x')+'-'+key+'"><summary>查看答案与解析'+mark+'</summary><div class="body">'+body+'</div></details>';
}
function selfScoreBox(sid,key,per,st,isBlank,correct){
  if(!st.submitted) return '';
  const v=st.selfScore[key]; const graded=(v!==undefined&&v!==null&&v!=='');
  const cur=graded?Number(v):0;
  const machine=isBlank?('<span class="machine-mark '+(correct?'ok':'no')+'">机器判分 '+(correct?'✓ 正确':'✗ 错误')+'</span>'):'';
  // AI 判分标注：已自动采用显示把握度；低置信度留人工时显示建议分，提示人工确认
  const g=(st.aiGrade||{})[key];
  let aiMark='';
  if(g&&!g.error&&g.score!==undefined){
    const pct=Math.round((g.confidence===undefined?1:g.confidence)*100);
    if(g.confidence>=AUTO_GRADE_CONF){
      aiMark='<span class="ai-grade-mark ok" title="'+esc(g.comment||'')+'">🤖 AI 已判 '+g.score+' 分 · 把握 '+pct+'%</span>';
    }else{
      aiMark='<span class="ai-grade-mark low" title="'+esc(g.comment||'')+'">🤖 AI 建议 '+g.score+' 分（把握 '+pct+'%，不太确定，请人工确认）</span>';
    }
  }
  return '<div class="selfscore '+(graded?'':'need')+'">'+machine+aiMark+
    '<span class="ss-label">'+(isBlank?'不认同？手动改判：':'对照答案自评：')+'</span>'+
    '<button type="button" class="ss-step" onclick="stepSelfScore(\''+sid+'\',\''+key+'\','+per+',-0.5)">−</button>'+
    '<input type="number" min="0" max="'+per+'" step="0.5" inputmode="decimal" data-sid="'+sid+'" data-self="'+key+'" value="'+(graded?v:'')+'" placeholder="0~'+per+'">'+
    '<button type="button" class="ss-step" onclick="stepSelfScore(\''+sid+'\',\''+key+'\','+per+',0.5)">＋</button>'+
    '<span class="ss-full">/ '+per+'</span>'+
    '<button type="button" class="ss-quick" onclick="quickScore(\''+sid+'\',\''+key+'\','+per+',1)">满分</button>'+
    '<button type="button" class="ss-quick" onclick="quickScore(\''+sid+'\',\''+key+'\','+per+',0)">零分</button>'+
    (graded?'<button type="button" class="ss-quick ghost" onclick="clearSelfScore(\''+sid+'\',\''+key+'\')">'+(isBlank?'恢复机器判分':'清除')+'</button>':'')+
    (graded?'':'<span class="needtip">⚠ '+(isBlank?'可改判':'未自评不计入错题与熟练度')+'</span>')+'</div>';
}
// 自评上下 0.5 分
function stepSelfScore(sid,key,per,delta){
  const st=state[sid]; if(!st) return;
  const keep=uiKeepState();
  const cur=st.selfScore[key];
  let v=(cur===undefined||cur===null||cur==='')?0:Number(cur);
  v=Math.max(0,Math.min(per,Math.round((v+delta)*2)/2));
  st.selfScore[key]=(v===''?undefined:v);
  jset(LS.cur(sid),st); renderPaper(sid); commitSelfScore(sid,keep);
}
function clearSelfScore(sid,key){
  const st=state[sid]; if(!st) return;
  const keep=uiKeepState();
  delete st.selfScore[key];
  jset(LS.cur(sid),st); renderPaper(sid); commitSelfScore(sid,keep);
}
// 自评/改判后按「当前判定」重算本卷的错题与熟练度（幂等，不会因为多按几次 +/- 而重复累计）
function resyncWrongForPaper(sid,st){
  // 判分/改判后统一按最新规则重算错题本：做对即抵消删除，做错重新收录
  try{ rebuildWrongBook(sid); }catch(e){}
}
/* 自评/改判会触发整页重绘。重绘前记下「滚动位置 + 展开项 + 回看筛选」，
   重绘后原样恢复，避免刚打的分还没确认就被顶回页面顶部、详情也被收起。 */
function uiKeepState(){
  let y=0; try{ y=window.pageYOffset||document.documentElement.scrollTop||document.body.scrollTop||0; }catch(e){}
  const open=[]; document.querySelectorAll('details[data-keep][open]').forEach(d=>open.push(d.getAttribute('data-keep')));
  const filt=[]; document.querySelectorAll('.rev-wrap').forEach(w=>{ const b=w.querySelector('.rev-fb.on'); if(b) filt.push([w.id,b.dataset.f]); });
  return {y:y,open:open,filt:filt};
}
function uiRestoreState(st){
  if(!st) return;
  // 先恢复筛选（会重建题目列表），再恢复展开项，最后恢复滚动
  (st.filt||[]).forEach(p=>{ if(p[1]&&p[0]){ try{ reviewFilter(p[0].replace(/^rev-/,''),p[1]); }catch(e){} } });
  const want=st.open||[];
  document.querySelectorAll('details[data-keep]').forEach(d=>{ if(want.indexOf(d.getAttribute('data-keep'))>=0) d.open=true; });
  try{ window.scrollTo({top:st.y,behavior:'instant'}); }catch(e){ try{ window.scrollTo(0,st.y); }catch(e2){} }
}
function commitSelfScore(sid,keep){
  const st=state[sid]; if(!st||!st.submitted) return;
  if(keep===undefined) keep=uiKeepState();
  logRecord(sid,st,true);
  resyncWrongForPaper(sid,st);
  if(typeof recomputeMastery==='function') recomputeMastery(sid); else updateMasteryFromState(sid,st);
  renderAllPanels(); uiRestoreState(keep); try{ pushSync(true); }catch(e){}
}
function renderQ(sid,sec,q,si,qi,st){
  const key=si+'_'+qi;
  const vtag=isAIVarQ(q)?'<span class="vtag ai">🤖 AI 变式</span>'
    :((q.tier==='variant'||q.origin==='variant')?'<span class="vtag vr">🔁 变式题</span>':'');
  let h='<div class="q'+(vtag?' is-var':'')+'" id="q-'+sid+'-'+key+'"><div class="stem">'+vtag+(qi+1)+'. '+stemHTML(q)+' <span class="score-tag">'+sec.per+'分</span></div>';
  h+=metaTags(q);
  // 主观题自评 + 填空题改判：交卷后放在作答区上方，手机端一眼就能看到
  if(st.submitted&&(q.subjective||sec.type==='blank')) h+=selfScoreBox(sid,key,sec.per,st,sec.type==='blank',st.correct[key]===true);
  h+=answerControl(sid,key,sec.type,q,st);
  h+=ansBox(sec,q,key,st,sid);
  return h+'</div>';
}
function doneCount(st){ let d=0,t=0; st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{ t++; const v=st.ans[si+'_'+qi]; if(v!==undefined&&v!==''&&!(Array.isArray(v)&&v.length===0)) d++; })); return {d,t}; }
function ungradedCount(st){ let n=0; st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{ if(q.subjective&&st.submitted){ const v=st.selfScore[si+'_'+qi]; if(v===undefined||v===null||v==='') n++; } })); return n; }

/* ---------------- 成绩单 + 诊断 ---------------- */
function scoreAndDiagnose(sid,st){
  const p=doneCount(st);
  if(!st.submitted) return '<div class="scoreboard pending"><div>已作答 '+p.d+' / '+p.t+' 题 · 完成后点击「交卷出分」</div><div class="progress-line" style="width:220px"><i style="width:'+(p.t?p.d/p.t*100:0)+'%"></i></div></div>';
  const sub=selfAdjust(st);
  const obj=st.objScore||0, total=obj+sub;
  const ungraded=ungradedCount(st);
  const lv=calcLevel(sid);
  // 诊断：只看已评价且错的题
  const diag={};
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const key=si+'_'+qi; const ev=evalQ(sec,q,key,st);
    if(ev.graded&&ev.wrong){
      const kp=q.kp||'综合'; if(!diag[kp]) diag[kp]={kp,src:q.src||'',n:0,items:[]};
      diag[kp].n++; diag[kp].items.push(qtext(q).slice(0,70));
    }
  }));
  const keys=Object.keys(diag);
  let dh='';
  if(keys.length){
    dh='<div class="diag"><div class="diag-title">🔍 知识诊断：这些知识点还没记牢（'+keys.length+' 处）</div>';
    keys.forEach(kp=>{ const it=diag[kp]; dh+='<div class="diag-item"><div class="diag-kp">'+esc(kp)+' <span class="diag-n">错 '+it.n+' 题</span></div><div class="diag-src">📚 '+esc(it.src||'复习资料')+'</div><div class="diag-qs">'+it.items.map(x=>'<div class="dq">· '+esc(x)+'…</div>').join('')+'</div></div>'; });
    dh+='<div class="diag-act"><button class="btn btn-drill" onclick="drillKps(\''+sid+'\',\''+keys.map(esc).join('|').replace(/'/g,"\\'")+'\')">🎯 针对薄弱点变式再考</button></div></div>';
  } else {
    dh='<div class="diag ok"><div class="diag-title">🎉 本次卷面（已评价部分）全部答对！'+(ungraded?'<br><span class="diag-hint">还有 '+ungraded+' 道主观题未自评，自评后诊断更准确</span>':'')+'</div></div>';
  }
  const gradeTip=(ungraded?'<div class="score-note" style="color:#b45309">⚠ '+ungraded+' 道主观题未自评（不计入错题与熟练度）<button class="btn btn-mini" style="margin-left:8px" onclick="jumpUngraded(\''+sid+'\')">去自评 →</button><button class="btn btn-mini" style="margin-left:6px" onclick="autoSelfByAI(\''+sid+'\')">🤖 全部 AI 判分</button></div>':'')+
    (st.studyMin!==undefined?'<div class="score-note">⏱ 本套用时约 '+st.studyMin+' 分钟，已计入「统计」里的认真学习时长</div>':'');
  const full=fullOf(st);
  const subjN=countTypes(st,SUBJ_TYPES), openN=countTypes(st,OPEN_TYPES);
  return '<div class="scoreboard"><div class="score-main"><div class="score-num" id="total-'+sid+'">'+total+'</div><div class="score-label">总分 / '+full+'</div></div>'+
    '<div class="score-detail"><div>主观题：<b>'+obj+'</b> 分（选择/判断/填空·机器判分）</div><div>自评 / AI / 改判：<b id="sub-'+sid+'">'+sub+'</b> 分</div>'+
    '<div class="score-note">本卷 主观题 '+subjN+' 道 · 开放题 '+openN+' 道 · 当前等级 L'+lv+' '+TIERS[lv].name+'</div>'+gradeTip+'</div>'+
    '<button class="btn btn-primary next-paper-btn" onclick="nextPaper(\''+sid+'\')">▶ 开始下一套</button></div>'+
    '<div class="sec-title">📋 本套逐题回看（全部 / 仅看对 / 仅看错）</div>'+reviewBlockHTML('score-'+sid,detailOf(st))+dh;
}
// 跳到第一道还没自评的开放题，省得在长卷里找
function jumpUngraded(sid){
  const st=state[sid]; if(!st) return;
  for(let si=0;si<st.sections.length;si++){
    const sec=st.sections[si];
    for(let qi=0;qi<sec.questions.length;qi++){
      const q=sec.questions[qi]; const key=si+'_'+qi;
      const v=st.selfScore[key];
      if(q.subjective&&(v===undefined||v===null||v==='')){
        const el=document.getElementById('q-'+sid+'-'+key);
        if(el){ el.scrollIntoView({behavior:'smooth',block:'center'}); el.classList.add('flash'); setTimeout(()=>el.classList.remove('flash'),1400); }
        return;
      }
    }
  }
}
// 未自评的开放题，若有文字作答就批量交给 AI 判分（没作答的跳过）
function autoSelfByAI(sid){
  const st=state[sid]; if(!st) return;
  if(typeof aiReady==='function'&&!aiReady()){ alert('请先在右上角菜单 →「AI 阅卷设置」填写接口地址、API Key 和模型名。'); openAISettings(); return; }
  const todo=[];
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const key=si+'_'+qi; const v=st.selfScore[key];
    if(!q.subjective||!(v===undefined||v===null||v==='')) return;
    if(String((st.ans||{})[key]||'').trim()||(st.photos||{})[key]) todo.push(key);
  }));
  if(!todo.length){ alert('没有可判分的题：先在作答框写下答案，或拍照上传。'); return; }
  if(!confirm('将对 '+todo.length+' 道开放题逐题调用 AI 判分，可能需要一点时间，继续吗？')) return;
  (async()=>{
    for(const key of todo){ try{ await aiGrade(sid,key); }catch(e){} }
    commitSelfScore(sid);
  })();
}
// 统计卷面中某组题型的题目数
function countTypes(st,types){ let n=0; (st.sections||[]).forEach(sec=>{ if(types.indexOf(sec.type)>=0) n+=(sec.questions||[]).length; }); return n; }

function renderPaper(sid){
  const st=state[sid]; if(!st) return;
  const box=document.getElementById('paper-'+sid); if(!box) return;
  refreshLevels();
  // 通刷客观题：独立的逐题模式，不渲染套卷
  if(scopeOf(sid)==='sweep'){ box.innerHTML=sweepHTML(sid); syncFloatSubmit(); return; }
  const lv=calcLevel(sid); const modeName=st.mode==='wrong'?'错题强化卷':(st.mode==='drill'?'薄弱点变式卷':'模拟卷');
  const scope=st.scope||'all';
  const gOn=gateEnabled(sid);
  const badge=scope==='open'
    ? (st.aiGen?'<span class="lv-badge" style="background:#7c3aed">🤖 AI 变式 · 开放题</span>':'<span class="lv-badge" style="background:#0f766e">📖 开放题</span>')
    : (scope==='subj'
        ? '<span class="lv-badge" style="background:#2563eb">✍️ 主观题</span>'
        : '<span class="lv-badge" style="background:'+TIERS[lv].color+'">L'+lv+' '+TIERS[lv].name+'</span>');
  let tip;
  if(scope==='subj'){
    tip='✍️ 只刷主观题（选择/判断）· 原题复考、选项乱序 · 每道做满 '+OPEN_NEED+' 遍且累计正确率≥'+Math.round(OPEN_ACC*100)+'% 解锁开放题';
  }else if(scope==='open'){
    const cp=st.openPart||'all';
    const sec=(cfgOf(sid).find(x=>x.type===cp)||{});
    if(st.aiGen){
      const tn=(sec.name||cp);
      tip='🤖 AI 现场编题 · 只针对「'+tn+'」这一个题型，围绕你的'+(st.mode==='wrong'?'错题':'薄弱')+'知识点全新出题（已标注 AI 变式，不是题库原题）· 换题型/刷新后仍保留 · 答案供参考，可自评或 AI 判分';
    }else if(st.mode==='wrong'||st.mode==='drill'){
      tip='🎯 '+(st.mode==='wrong'?'错题强化':'薄弱点变式')+' · 题库预置变式题 · 只出开放题(简答/编程/综合等)，客观题无变式，不混入';
    }else{
      tip=cp==='all'
        ? '📖 开放题·整体练 · 全部板块混合 + 变式 · 主观题已达标解锁'
        : '📖 开放题·板块练「'+(sec.name||cp)+'」· 只练本板块 + 变式';
    }
  }else{
    const gSt=gOn?gateState(sid):null;
    tip=gOn
      ? (!gSt.hasSubj
          ? '🔁 客观题按题复考 · 累计正确率 '+Math.round(gSt.acc*100)+'% · 只做原题、不出变式'
          : ('🔀 开放题变式已开放 · 客观题正确率 '+Math.round(gSt.acc*100)+'% → 混入 '+Math.round(gateVariantRatio(sid)*100)+'% 变式（无需刷满遍数）'))
      : (lv===1?'初试阶段：题库基础题，不含变式':'当前混入 '+Math.round(TIERS[lv].variantRatio*100)+'% 变式题（换汤不换药）');
  }
  // 整体刷时补一句选项乱序说明（只刷主观题的提示里已经写过，不重复）
  if(scope==='all') tip+=' · 🔀 选择/判断题选项顺序每次随机重排，答案字母跟着变（题干不变）';
  let h='<div class="scope-switch">'+scopeSwitchHTML(sid,scope)+'</div>';
  if(scope==='open') h+=openPartSwitchHTML(sid,st.openPart||'all');
  h+='<div class="paper-toolbar"><div><div class="paper-title">📝 第 '+st.round+' 套'+modeName+' '+badge+'</div>'+
    '<div class="paper-tip">'+tip+'</div></div>'+
    '<div class="paper-btns"><button class="btn btn-primary" onclick="submitPaper(\''+sid+'\')" '+(st.submitted?'disabled':'')+'>✅ 交卷出分</button>'+
    '<button class="btn btn-change" onclick="changePaper(\''+sid+'\')">🔄 换一批</button>'+
    (scope==='open'?'<button class="btn btn-drill" onclick="wrongDrill(\''+sid+'\')">🎯 错题变式练</button>':'')+
    '<button class="btn btn-ghost" onclick="redoPaper(\''+sid+'\')">↺ 重做</button></div></div>';
  if(st.submitted){
    const ung=ungradedCount(st);
    const ag=st.autoGradeSummary;
    if(ag){
      // 交卷自动判分后的结果条：已自动计分 + 低置信度留人工 + 失败数
      h+='<div class="self-banner" style="border-color:#0f766e"><span>🤖 交卷已自动 AI 判分：<b>'+ag.applied+'</b> 道已计分'+
        (ag.defer?' · <b style="color:#b45309">'+ag.defer+' 道把握不足，留给人工确认</b>':'')+
        (ag.failed?' · '+ag.failed+' 道判分失败':'')+'</span>'+
        '<span class="sb-btns"><button type="button" class="btn btn-primary" onclick="jumpUngraded(\''+sid+'\')">去复核 →</button></span></div>';
    }else if(ung>0){
      const keyTip=aiReady()?'':'<span style="color:#64748b;font-size:12px">💡 想交卷后自动判分？在右上角菜单 →「AI 阅卷设置」添加你自己的接口和 Key</span>';
      h+='<div class="self-banner"><span>📝 已交卷，还有 <b>'+ung+'</b> 道开放题待自评（对照答案给分后才计入总分和错题）'+keyTip+'</span>'+
        '<span class="sb-btns"><button type="button" class="btn btn-primary" onclick="jumpUngraded(\''+sid+'\')">去自评 →</button>'+
        '<button type="button" class="btn btn-ghost" onclick="autoSelfByAI(\''+sid+'\')">🤖 全部 AI 判分</button></span></div>';
    }
  }
  h+=routeCardHTML(sid);
  h+=gateCardHTML(sid);
  st.sections.forEach((sec,si)=>{
    const aiSec=(sec.questions||[]).some(q=>isAIVarQ(q));
    h+='<div class="sec-banner'+(aiSec?' ai-var-sec':'')+'">'+CN[si]+'、'+esc(sec.name)+
      (aiSec?' <span class="vtag ai">🤖 AI 变式题型</span>':'')+
      '（'+sec.questions.length+' × '+sec.per+' = '+(sec.questions.length*sec.per)+' 分）</div>';
    sec.questions.forEach((q,qi)=>{ h+=renderQ(sid,sec,q,si,qi,st); });
  });
  h+='<div id="scoreboard-'+sid+'">'+scoreAndDiagnose(sid,st)+'</div>';
  box.innerHTML=h;
  syncFloatSubmit();
}
// 刷题范围切换条：通刷客观题 / 整体刷 / 只刷主观题 / 只刷开放题（未解锁显示锁）
function scopeSwitchHTML(sid,cur){
  const g=subjGateState(sid);
  const mk=(key,label,extra)=>{
    const on=cur===key;
    const locked=(key==='open'&&!g.unlocked);
    return '<button type="button" class="scope-btn'+(on?' on':'')+(locked?' locked':'')+'" onclick="switchScope(\''+sid+'\',\''+key+'\')">'+label+(locked?' 🔒':'')+(extra||'')+'</button>';
  };
  return '<span class="scope-lbl">刷题范围</span>'+mk('sweep','通刷客观题')+mk('all','整体刷')+mk('subj','只刷主观题')+mk('open','只刷开放题');
}

/* 只刷开放题的二级板块条：整体练（全部开放板块混合+变式） / 按板块练（单板块+变式）。 */
function openPartSwitchHTML(sid,cur){
  const secs=cfgOf(sid).filter(sec=>OPEN_PART_TYPES.indexOf(sec.type)>=0);
  if(!secs.length) return '';
  const bank=bankOf(sid);
  const cnt=type=>{ const s=(bank.sections||[]).find(x=>x.type===type); return s?s.questions.length:0; };
  const mk=(key,label,sub)=>'<button type="button" class="op-btn'+(cur===key?' on':'')+'" onclick="switchOpenPart(\''+sid+'\',\''+key+'\')">'+label+(sub?'<span class="op-sub">'+sub+'</span>':'')+'</button>';
  let h='<div class="open-part-switch"><span class="op-lbl">开放题板块</span>'+mk('all','整体练','全部板块 · 含变式');
  secs.forEach(sec=>{ h+=mk(sec.type,sec.name,cnt(sec.type)+' 道 · 含变式'); });
  h+='</div>';
  return h;
}
function switchOpenPart(sid,part){
  const st0=state[sid];
  // 已经在开放题视图里（包括变式练直接打开的）：切板块不再重复卡开放题解锁门槛
  if(!(st0&&st0.scope==='open')&&scopeOpenGuard(sid)) return;
  const st=state[sid];
  const hasProgress=st&&!st.submitted&&doneCount(st).d>0;
  if(hasProgress&&!confirm('切换板块会重新组卷，当前作答清空，继续吗？')) return;
  setOpenPart(sid,part);
  newPaper(sid,{mode:'level',scope:'open'});
  renderPaper(sid); renderAllPanels();
  window.scrollTo({top:0,behavior:'smooth'});
}
/* 通刷客观题界面：一屏一题，选完立即判分 */
function sweepTypeName(t){ return t==='single'?'单选题':(t==='multiple'?'多选题':(t==='judge'?'判断题':t)); }
function sweepOptsHTML(sid,q,ss){
  const val=ss.chosen, dis=ss.checked?' disabled':'';
  let h='<div class="opts">';
  if(q.type==='judge'){
    ['对','错'].forEach(k=>{ const on=val===k;
      h+='<label class="opt '+(on?'checked':'')+'"><input type="radio" name="sw-'+sid+'" value="'+k+'" '+(on?'checked':'')+dis+'> '+k+'</label>'; });
  }else{
    (q.options||[]).forEach(o=>{
      const on=q.type==='single'?val===o.k:((val||[]).indexOf(o.k)>=0);
      h+='<label class="opt '+(on?'checked':'')+'"><input type="'+(q.type==='single'?'radio':'checkbox')+'" name="sw-'+sid+'" value="'+esc(o.k)+'" '+(on?'checked':'')+dis+'> <b>'+esc(o.k)+'.</b> '+esc(o.t||'')+'</label>';
    });
  }
  return h+'</div>';
}
function sweepFeedbackHTML(sid,q){
  const ss=sweepSession[sid], ok=ss.lastOk;
  let h='<div class="sweep-fb '+(ok?'ok':'bad')+'">'+
    '<div class="sf-top">'+(ok?'✅ 答对了':'❌ 答错了')+'　正确答案：<b>'+ansDisplay(q)+'</b></div>'+
    '<div class="sf-ex">'+safeRich(q.explain||'（见答案要点）')+'</div>'+
    '<div class="sf-kp">考点：'+esc(q.kp||'综合')+(q.src?' · 📚 '+esc(q.src):'')+'</div>';
  if(ss.mode==='reinf'){                       // 巩固模式：显示连对进度
    const r=reinfRec(sid)[uid(q)]||{}, streak=r.streak||0;
    h+='<div class="sf-streak">'+(ok
      ? (r.mastered?'🎉 连对 '+streak+' 次，本题已攻克移出！':'👍 连对 '+streak+' / '+REINF_NEED+' 次，再对 '+(REINF_NEED-streak)+' 次就攻克')
      : '连对次数已归零，下次重新累计（连对 '+REINF_NEED+' 次才移出）')+'</div>';
    if(ss.idx>=ss.list.length-1){               // 本轮最后一题：告诉她还剩几道，点下一轮继续
      const pend=reinfStat(sid).pending;
      h+='<div class="sf-round">'+(pend
        ? '📚 本轮刷完了，还剩 '+pend+' 道没攻克（含刚答对 1 次的），点「下一轮」接着刷，直到全部攻克。'
        : '')+'</div>';
    }
  }
  return h+'</div>';
}
// 通刷模式内部子标签：全部通刷 / 错题巩固（通刷没做完时巩固先锁着）
function sweepModeTabs(sid){
  const mode=(sweepSession[sid]&&sweepSession[sid].mode)||'all';
  const st=sweepStat(sid), rf=reinfStat(sid);
  const locked=st.all>0&&st.done<st.all;      // 一道整轮还没过完，先不开放错题巩固
  const mk=(k,label)=>'<button type="button" class="sw-mode-btn'+(mode===k?' on':'')+((k==='reinf'&&locked)?' locked':'')+'" onclick="switchSweepMode(\''+sid+'\',\''+k+'\')">'+label+'</button>';
  const hint=locked?('通刷完 '+st.done+'/'+st.all+' 道后再巩固'):('做错 '+st.wrong+' 道');
  return '<div class="sw-mode-bar" id="sw-mode-tabs-'+sid+'">'+mk('all','📝 全部通刷')+
    mk('reinf','🔁 错题巩固'+(locked?' 🔒':(rf.pending?' '+rf.pending:'')))+
    '<span class="sw-mode-hint">'+hint+'</span></div>';
}
function sweepHTML(sid){
  if(!sweepSession[sid]) enterSweep(sid);
  const ss=sweepSession[sid], reinf=ss.mode==='reinf';
  const st=sweepStat(sid), rf=reinfStat(sid), q=ss.list[ss.idx];
  let h='<div class="scope-switch">'+scopeSwitchHTML(sid,'sweep')+'</div>';
  h+=sweepModeTabs(sid);
  if(reinf){
    h+='<div class="paper-toolbar"><div><div class="paper-title">🔁 错题巩固 · '+esc((SUBJ[sid]&&SUBJ[sid].short)||sid)+'</div>'+
      '<div class="paper-tip">只练通刷时做错的题 · 连对 '+REINF_NEED+' 次才攻克 · 一轮刷完接着下一轮，只留没攻克的 · 答对自动跳，答错停留</div></div>'+
      '<div class="paper-btns"><button class="btn btn-ghost" onclick="switchSweepMode(\''+sid+'\',\'all\')">← 全部通刷</button>'+
      '<button class="btn btn-change" onclick="switchScope(\''+sid+'\',\'all\')">回到套卷考</button></div></div>';
    h+='<div class="route-card"><div class="route-top"><b>📊 本科巩固进度</b><span id="sweep-top-'+sid+'">已攻克 '+rf.mastered+' / '+rf.all+' 道</span></div>'+
      '<div class="gc-bar"><i id="sweep-bar-'+sid+'" style="width:'+rf.pct+'%"></i></div>'+
      '<div class="gc-line" id="sweep-count-'+sid+'">'+reinfRoundText(sid)+'</div>'+
      '<div class="gc-tip">连对 '+REINF_NEED+' 次才移出；中途答错归零。记录刷新保留，不计入套卷成绩、每日任务和卷号。</div></div>';
  }else{
    h+='<div class="paper-toolbar"><div><div class="paper-title">🎯 通刷客观题 · '+esc((SUBJ[sid]&&SUBJ[sid].short)||sid)+'</div>'+
      '<div class="paper-tip">选择/判断题逐题过一遍 · 选完立即判分 · 答对自动跳下一题，答错停留看解析</div></div>'+
      '<div class="paper-btns"><button class="btn btn-change" onclick="switchScope(\''+sid+'\',\'all\')">← 回到套卷考</button></div></div>';
    h+='<div class="route-card"><div class="route-top"><b>📊 本科通刷进度</b><span id="sweep-top-'+sid+'">'+st.done+' / '+st.all+' 道</span></div>'+
      '<div class="gc-bar"><i id="sweep-bar-'+sid+'" style="width:'+st.pct+'%"></i></div>'+
      '<div class="gc-line" id="sweep-count-'+sid+'">答对 '+st.right+' 道 · 答错 '+st.wrong+' 道 · 正确率 '+st.acc+'%</div>'+
      '<div class="gc-tip">每道原题只记一次，刷新保留；不计入套卷成绩、每日任务和卷号。</div></div>';
  }
  const foot='<div class="sweep-foot"><button class="btn btn-ghost" onclick="sweepReset(\''+sid+'\')">'+(reinf?'重置本科巩固进度':'重置本科通刷进度')+'</button></div>';
  // 先判「全部完成」：巩固模式下列表会随攻克而清空，q 为空也要显示通关卡片而不是空状态
  if(reinf&&rf.all>0&&rf.pending===0){ h+='<div class="sweep-done">🎉 本科错题已全部连对 '+REINF_NEED+' 次攻克！<br><button class="btn btn-primary" onclick="switchScope(\''+sid+'\',\'all\')">▶ 开始套卷考</button></div>'+foot; return h; }
  if(!reinf&&st.all>0&&st.done===st.all){
    // 整轮通刷完成：有错题就引导去巩固，没有就直接去考
    h+='<div class="sweep-done">🎉 本科客观题已全部刷完（共 '+st.all+' 道，正确率 '+st.acc+'%）！<br>'+
      (rf.pending?'<button class="btn btn-primary" onclick="switchSweepMode(\''+sid+'\',\'reinf\')">🔁 开始错题巩固（'+rf.pending+' 道）</button> '
                 :'<span>全部答对，没有需要巩固的错题。</span> ')+
      '<button class="btn btn-ghost" onclick="switchScope(\''+sid+'\',\'all\')">▶ 开始套卷考</button></div>'+foot;
    return h;
  }
  if(!q) return h+'<div class="empty">'+(reinf?'这一科通刷时还没做错题，暂时没有需要巩固的题。':'这一科没有选择题 / 判断题。')+'</div>';
  const lastInRound=ss.idx>=ss.list.length-1&&ss.checked;   // 本轮最后一题「已判分」才算刷完
  h+='<div class="sweep-card"><div class="sweep-no">第 '+(ss.idx+1)+' / '+ss.list.length+' 题 · '+sweepTypeName(q.type)+
    (reinf?' · 🔁 巩固 · 第 '+(ss.round||1)+' 轮':'')+'</div>'+
    '<div class="stem">'+stemHTML(q)+'</div>'+metaTags(q)+sweepOptsHTML(sid,q,ss)+
    '<div class="sweep-actions">'+(q.type==='multiple'
      ? '<button type="button" class="btn btn-primary" onclick="sweepSubmit(\''+sid+'\')" '+(ss.checked?'disabled':'')+'>确认作答</button>'
      : '<span class="sa-tip">选好即自动判分</span>')+'</div>'+
    '<div id="sweep-fb-'+sid+'">'+(ss.checked?sweepFeedbackHTML(sid,q):'')+'</div>'+
    '<div class="sweep-nav"><button class="btn btn-ghost" onclick="sweepGo(\''+sid+'\',-1)">← 上一题</button>'+
    '<button class="btn '+(reinf&&lastInRound?'btn-primary':'btn-ghost')+'" id="sw-next-'+sid+'" onclick="sweepGo(\''+sid+'\',1)">'+
      (reinf&&lastInRound?'下一轮 →':'下一题 →')+'</button>'+
    '<button class="btn btn-mini" onclick="sweepNextUndone(\''+sid+'\')">'+(reinf?'跳到未攻克':'跳到未做')+'</button>'+
    '<button class="btn btn-mini" onclick="sweepRedo(\''+sid+'\')">再做一次</button></div></div>';
  h+=foot;
  return h;
}
function switchSweepMode(sid,mode){
  if(mode==='reinf'){
    const st=sweepStat(sid);
    if(st.all>0&&st.done<st.all){ alert('先把本科客观题通刷完（还剩 '+(st.all-st.done)+' 道），整轮过完再来针对错题巩固。'); return; }
    if(!reinfStat(sid).all){ alert('这一科通刷全对，没有需要巩固的错题，直接去考套卷吧。'); return; }
  }
  enterSweep(sid,mode);
  renderPaper(sid); renderAllPanels(); window.scrollTo({top:0,behavior:'smooth'});
}
/* 通刷客观题逐题判分 → 同步错题本：做对即抵消删除，做错重新收录（并记次数）。
   注意：错题巩固（mode==='reinf'）不调用本函数 —— 它有自己的连对/攻克记录（fx_reinf），
   做错不会进错题本，所以做对也不能去删错题本里的题，保持原来的独立逻辑。 */
function markPracticeResult(sid,q,ok,userAns){
  const id=uid(q); if(!id) return;
  const key='fx_qres_'+sid;
  let o=jget(key,{}); if(!o||typeof o!=='object'||Array.isArray(o)) o={};
  const prev=o[id]||{};
  const times=ok?0:(prev.ok===false?((Number(prev.times)||1)+1):1);
  o[id]={ok:!!ok,t:nowStr(),ans:userAns,times:times,stem:q.stem||'',type:q.type||'',
    kp:q.kp||'',src:q.src||'',from:'sweep'};
  jset(key,o);
  try{ rebuildWrongBook(sid); }catch(e){}
  try{ renderChrome(); }catch(e){}
}
function sweepSubmit(sid){
  const ss=sweepSession[sid]; if(!ss||ss.checked) return;
  const q=ss.list[ss.idx]; if(!q) return;
  const v=ss.chosen;
  if(v===null||v===undefined||v===''||(Array.isArray(v)&&!v.length)){ alert('请先选择答案'); return; }
  const ok=judgeObj({type:q.type},q,v);
  const k=uid(q);
  const ans=Array.isArray(v)?v.slice():v;          // 记住这次选了什么，回看时还原
  if(ss.mode==='reinf'){
    const rr=reinfRec(sid), prev=rr[k]||{streak:0};
    const streak=ok?(prev.streak||0)+1:0;                 // 对则 +1，错则归零
    rr[k]={streak:streak,mastered:streak>=REINF_NEED,t:nowStr(),ans:ans};
    jset(LS_REINF(sid),rr);
    ss.done=ss.done||{}; ss.done[k]=1;            // 本轮已答，回看时才还原；下一轮重新作答
  }else{
    const rec=sweepRec(sid); rec[k]={ok:ok,t:nowStr(),ans:ans}; jset(LS_SWEEP(sid),rec);
  }
  ss.checked=true; ss.lastOk=ok;
  // 错题巩固不参与错题本的「做对即抵消 / 做错即收录」，只更新自己的连对攻克记录
  if(ss.mode!=='reinf'){ try{ markPracticeResult(sid,q,ok,ans); }catch(e){} }
  // 判分后当场锁住选项（不重绘整卡，页面保持不动）
  const card=document.querySelector('#paper-'+sid+' .sweep-card');
  if(card) card.querySelectorAll('.opts input').forEach(el=>{ el.disabled=true; });
  const fb=document.getElementById('sweep-fb-'+sid); if(fb) fb.innerHTML=sweepFeedbackHTML(sid,q);
  if(ss.mode==='reinf'&&ss.idx>=ss.list.length-1){     // 本轮最后一题：按钮改成「下一轮」
    const nb=document.getElementById('sw-next-'+sid);
    if(nb){ nb.textContent='下一轮 →'; nb.classList.remove('btn-ghost'); nb.classList.add('btn-primary'); }
  }
  const bar=document.getElementById('sweep-bar-'+sid);
  const cnt=document.getElementById('sweep-count-'+sid);
  const top=document.getElementById('sweep-top-'+sid);
  if(ss.mode==='reinf'){
    const rf=reinfStat(sid);
    if(bar) bar.style.width=rf.pct+'%';
    if(cnt) cnt.textContent=reinfRoundText(sid);
    if(top) top.textContent='已攻克 '+rf.mastered+' / '+rf.all+' 道';
  }else{
    const st=sweepStat(sid);
    if(bar) bar.style.width=st.pct+'%';
    if(cnt) cnt.textContent='答对 '+st.right+' 道 · 答错 '+st.wrong+' 道 · 正确率 '+st.acc+'%';
    if(top) top.textContent=st.done+' / '+st.all+' 道';
  }
  // 只更新提示文字，不重建整条标签栏：避免按钮重排把下面的题卡顶动
  const tabs=document.getElementById('sw-mode-tabs-'+sid);
  if(tabs){
    const hEl=tabs.querySelector('.sw-mode-hint');
    if(hEl){ const st2=sweepStat(sid);
      hEl.textContent=(st2.all>0&&st2.done<st2.all)?('通刷完 '+st2.done+'/'+st2.all+' 道后再巩固'):('做错 '+st2.wrong+' 道'); }
  }
  const allDone=ss.mode==='reinf'?reinfStat(sid).pending===0:sweepStat(sid).done===sweepStat(sid).all;
  if(allDone){ renderPaper(sid); window.scrollTo({top:0,behavior:'smooth'}); }
  // 答对就自动跳下一题；答错停在原地看解析，点「下一题」才走。轮末/通关不自动跳
  if(ok&&!allDone&&ss.idx<ss.list.length-1){
    const at=ss.idx, tk=(ss.tk=(ss.tk||0)+1);
    clearTimeout(ss.autoT);
    ss.autoT=setTimeout(function(){
      const cur=sweepSession[sid];
      if(!cur||cur!==ss||!cur.checked||cur.idx!==at||cur.tk!==tk) return;   // 已手动切题/重做则放弃
      if(cur.idx+1>=cur.list.length) return;
      cur.idx=cur.idx+1; sweepRestore(sid); renderPaper(sid); sweepFocusCard(sid);
    },800);
    if(fb) fb.insertAdjacentHTML('beforeend','<div class="sf-auto">→ 答对了，自动进入下一题 · 想细看解析可点「上一题」回来</div>');
  }
  // 判分后不滚动页面：题目卡片停在原位，反馈直接展开在选项下方（避免“选完就跳”）
  renderAllPanels();
}
// 回到某题时还原上次的作答：选了什么、对错、解析都照原样显示
function sweepRestore(sid){
  const ss=sweepSession[sid]; if(!ss) return;
  const q=ss.list[ss.idx];
  ss.chosen=null; ss.checked=false; ss.lastOk=null;
  if(!q) return;
  const r=ss.mode==='reinf'?(reinfRec(sid)[uid(q)]||null):(sweepRec(sid)[uid(q)]||null);
  if(!r) return;
  // 巩固：只有本轮已经答过才还原作答，进入新一轮后同一道题要重新选
  if(ss.mode==='reinf'&&!(ss.done&&ss.done[uid(q)])) return;
  if(r.ans!==undefined&&r.ans!==null&&r.ans!=='') ss.chosen=Array.isArray(r.ans)?r.ans.slice():r.ans;
  ss.checked=true;
  ss.lastOk=ss.mode==='reinf'?((Number(r.streak)||0)>0):!!r.ok;
  // 兼容升级前的老记录（没存作答）：答对的题用正确答案回填，答错的留空但照常显示对错与解析
  if(ss.chosen===null&&ss.lastOk&&q.ans!==undefined&&q.ans!==null){
    ss.chosen = q.type==='multiple' ? String(q.ans).split('') : String(q.ans);
  }
}
// 切题后把题目卡片固定在顶栏下方的同一位置，不再跳回页顶（顶栏是 sticky，需留出它的高度）
function sweepFocusCard(sid){
  const card=document.querySelector('#paper-'+sid+' .sweep-card'); if(!card) return;
  const bar=document.querySelector('.topbar');
  const off=(bar?bar.getBoundingClientRect().height:0)+10;
  const y=Math.max(0, card.getBoundingClientRect().top+window.pageYOffset-off);
  window.scrollTo({top:y,behavior:'smooth'});
}
function sweepGo(sid,dir){
  const ss=sweepSession[sid]; if(!ss||!ss.list.length) return;
  ss.tk=(ss.tk||0)+1; clearTimeout(ss.autoT);      // 手动切题 → 取消上一次「答对自动跳」
  // 巩固刷到本轮最后一题再点下一题：直接把没攻克的题组成下一轮，接着刷
  if(dir>0&&ss.idx>=ss.list.length-1&&ss.mode==='reinf'&&reinfNextRound(sid)){
    renderPaper(sid); sweepFocusCard(sid); renderAllPanels(); return;
  }
  const i=ss.idx+dir; if(i<0||i>=ss.list.length) return;
  ss.idx=i; sweepRestore(sid);
  renderPaper(sid); sweepFocusCard(sid);
}
function sweepNextUndone(sid){
  const ss=sweepSession[sid]; if(!ss) return;
  ss.tk=(ss.tk||0)+1; clearTimeout(ss.autoT);
  const reinf=ss.mode==='reinf';
  const rec=reinf?reinfRec(sid):sweepRec(sid);
  for(let k=1;k<=ss.list.length;k++){
    const i=(ss.idx+k)%ss.list.length, q=ss.list[i], r=rec[uid(q)];
    const skip=reinf ? (r&&r.mastered) : !!r;            // 巩固：跳过已攻克；通刷：跳过已做
    if(!skip){ ss.idx=i; sweepRestore(sid); renderPaper(sid); sweepFocusCard(sid); return; }
  }
  // 巩固：本轮剩下的都攻克了但全科还有没攻克的 → 直接开下一轮
  if(reinf&&reinfNextRound(sid)){ renderPaper(sid); sweepFocusCard(sid); renderAllPanels(); return; }
  alert(reinf?'本科错题已全部攻克啦！':'本科客观题已经全部刷过一遍啦！');
}
function sweepRedo(sid){
  const ss=sweepSession[sid]; if(!ss) return;
  ss.tk=(ss.tk||0)+1; clearTimeout(ss.autoT);
  const q=ss.list[ss.idx], k=uid(q);
  if(ss.mode==='reinf'){
    const rr=reinfRec(sid); delete rr[k]; jset(LS_REINF(sid),rr);
    if(ss.done) delete ss.done[k];
  }else{
    const rec=sweepRec(sid); delete rec[k]; jset(LS_SWEEP(sid),rec);
  }
  ss.chosen=null; ss.checked=false; ss.lastOk=null;
  renderPaper(sid); renderAllPanels();
}
function sweepReset(sid){
  const ss=sweepSession[sid], reinf=ss&&ss.mode==='reinf';
  if(!confirm(reinf?'重置本科巩固进度？连对记录会清空，需要从第 1 次重新累计；通刷记录和套卷成绩不受影响。'
                   :'重置本科通刷进度？所有题目的通刷记录会清空，套卷成绩不受影响。')) return;
  if(reinf) jset(LS_REINF(sid),{});
  else { jset(LS_SWEEP(sid),{}); jset(LS_REINF(sid),{}); }  // 通刷重置时连带清空巩固，避免残留错题
  enterSweep(sid,reinf?'reinf':'all'); renderPaper(sid); renderAllPanels();
}
function updateScoreboard(sid){ const el=document.getElementById('scoreboard-'+sid); if(el) el.innerHTML=scoreAndDiagnose(sid,state[sid]); syncFloatSubmit(); }

// 右侧浮动交卷按钮：做题页随滚动一直可见，做到一半可直接交卷，无需滑到顶部
function syncFloatSubmit(){
  const btn=document.getElementById('floatSubmit'); if(!btn) return;
  const examTab=activeSubj?document.querySelector('#'+activeSubj+' .tab[data-tab="'+activeSubj+'-exam"]'):null;
  const onExam=(currentView==='subjects'&&activeSubj&&state[activeSubj]&&!state[activeSubj].submitted&&examTab&&examTab.classList.contains('active')&&scopeOf(activeSubj)!=='sweep');
  btn.style.display=onExam?'flex':'none';
  if(onExam){ const p=doneCount(state[activeSubj]);
    btn.innerHTML='<b>交卷</b><span>'+p.d+'/'+p.t+'</span>'; }
}
function floatSubmitClick(){
  if(!activeSubj) return;
  submitPaper(activeSubj);
}
function submitPaper(sid){
  const st=state[sid]; if(st.submitted) return;
  const p=doneCount(st);
  if(arguments.length<2&&p.d<p.t&&!confirm('还有 '+(p.t-p.d)+' 题未作答，确定交卷吗？')) return;
  let score=0; st.correct={};
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const key=si+'_'+qi;
    if(q.subjective){
      // AI 已判分且用户未手动填分 -> 采用 AI 分（计入错题/熟练度/诊断）
      const g=(st.aiGrade||{})[key];
      if(g&&g.score!==undefined&&!g.error&&(st.selfScore[key]===undefined||st.selfScore[key]===null||st.selfScore[key]==='')){
        st.selfScore[key]=g.score;
      }
      return;
    }
    if(sec.type==='blank'){
      // 填空题：交卷前点过 AI 判分的，直接采用 AI 分作为改判（比机器逐字比对准）
      const gb=(st.aiGrade||{})[key];
      if(gb&&gb.score!==undefined&&!gb.error&&(st.selfScore[key]===undefined||st.selfScore[key]===null||st.selfScore[key]==='')){
        st.selfScore[key]=gb.score;
      }
    }
    const ok=judgeObj(sec,q,st.ans[key]); st.correct[key]=ok; if(ok) score+=sec.per;
  }));
  st.objScore=score; st.submitted=true; st.submittedAt=nowStr();
  if(st.mode!=='mock') gateRecordPaper(sid,st);   // 按题型复考：记录每道原题的遍数与对错（模拟考不占闯关遍数）
  recordPaperStudyTime(sid,st);  // 做题计时计入番茄钟（按科目）
  jset(LS.cur(sid),st);
  const isMock=st.mode==='mock';
  logRecord(sid,st);
  if(!isMock){                       // 模拟考不污染练题派生数据：错题本 / 熟练度 / 每日任务
    syncWrong(sid,st); updateMasteryFromState(sid,st);
    markDaily(p.d, sid); markPaperSet(sid);  // 交卷自动计入今日任务（题数 + 套数）
  }
  renderPaper(sid); renderAllPanels(); window.scrollTo({top:0,behavior:'smooth'});
  try{ pushSync(true); }catch(e){}   // 交卷立刻上传，电脑/手机另一台马上能看到
  // 配了 AI Key 的用户：交卷后自动逐题判分（高置信度直接计分，低的留人工）。不阻塞交卷主流程。
  if(aiReady()&&ungradedCount(st)>0) setTimeout(()=>{ autoGradeOnSubmit(sid); },0);
}
/* 历史迁移：旧版模拟考成绩被写进了 fx_log（mode==='mock'），会把首页等级/练题准确率拉偏。
   一次性把这些记录从 fx_log 剔掉（加墓碑以便云同步一致），并补进 fx_mock_result，保证模拟考只在模拟考场里统计。 */
function migrateMockLog(){
  if(jget('fx_mock_mig',0)) return false;
  const log=jget(LS.log,{}); const rs=mockResults(); let changed=false; const tombKeys=[];
  subjIds().forEach(sid=>{
    const arr=log[sid]||[]; const keep=[];
    arr.forEach(r=>{
      if(r&&r.mode==='mock'){
        changed=true; tombKeys.push(delTombKey(sid,r));
        // 补进模拟考成绩（按 time+total+sid 去重）
        if(!rs.some(x=>x.sid===sid&&String(x.time)===String(r.time)&&Number(x.total)===Number(r.total))){
          const full=Number(r.full)||100, total=Number(r.total)||0;
          const byType={}; let di=0;
          (r.detail||[]).forEach(q=>{ const k=q&&q.type||'obj'; if(!byType[k]) byType[k]={right:0,total:0,got:0,full:0};
            const b=byType[k]; b.total++; b.full+=Number(q&&q.per||0);
            if(q&&q.graded){ b.got+=Number(q.selfScore||0); if(!q.wrong) b.right++; } });
          const wrongList=(r.detail||[]).filter(q=>q&&q.graded&&q.wrong).map(q=>({stem:q.stem,kp:q.kp,type:q.type,ans:q.ans,userAns:q.userAns,explain:q.explain}));
          rs.push({sid,time:r.time||nowStr(),duration:Number(r.studyMin)||60,usedMin:Number(r.studyMin)||0,
            total,full,pct:Math.round(total/full*100),byType,wrongList,auto:false,migrated:true});
        }
      } else keep.push(r);
    });
    log[sid]=keep;
  });
  if(changed){ jset(LS.log,log); addTombstones(tombKeys); jset(LS_MOCK_RESULT,rs);
    // 从 fx_log 剔除 mock 后，按剩余练习记录重建档案历史/最高分/等级
    try{ subjIds().forEach(sid=>{ rebuildHistoryFromLog(sid); recomputeMastery(sid); }); }catch(e){}
  }
  jset('fx_mock_mig',1);
  return changed;
}
function changePaper(sid){ if(!confirm('换一批新题？当前作答清空。')) return; newPaper(sid,{mode:'level'}); renderPaper(sid); window.scrollTo({top:0,behavior:'smooth'}); }
function gateGuard(sid){
  // 变式已始终开放，不再因「原题未满三遍」拦截组卷。
  return false;
}
/* 刷题范围门禁：只有「开放题」需要主观题练满 2 遍且正确率达标才允许切过去 */
function scopeOpenGuard(sid){
  const g=subjGateState(sid);
  if(g.unlocked) return false;
  let why=[];
  if(!g.roundsDone) why.push('还有 '+(g.all-g.done)+' 道选择/判断题没做满 '+OPEN_NEED+' 遍');
  if(!g.accOK) why.push('主观题累计正确率 '+Math.round(g.acc*100)+'% 未达 '+Math.round(OPEN_ACC*100)+'%');
  alert('开放题还没解锁，先把主观题（选择/判断，机器判分）吃透：\n· '+why.join('\n· ')+'\n\n当前进度：做满 '+OPEN_NEED+' 遍的 '+g.done+'/'+g.all+' 道 · 累计正确率 '+Math.round(g.acc*100)+'%');
  return true;
}
function switchScope(sid,scope){
  if(scope==='open'&&scopeOpenGuard(sid)) return;
  // 通刷客观题：独立逐题模式，不动当前套卷的作答进度；从套卷切进来默认「全部通刷」
  if(scope==='sweep'){
    if(scopeOf(sid)!=='sweep'){ enterSweep(sid,'all'); setScope(sid,'sweep'); }
    renderPaper(sid); renderAllPanels(); window.scrollTo({top:0,behavior:'smooth'}); return;
  }
  if(scope===scopeOf(sid)&&state[sid]&&(state[sid].scope||'all')===scope&&!state[sid].submitted){ return; }
  const st=state[sid];
  const hasProgress=st&&!st.submitted&&doneCount(st).d>0;
  if(hasProgress&&!confirm('切换到「'+scopeLabel(scope)+'」会重新组卷，当前作答清空，继续吗？')) return;
  setScope(sid,scope);
  newPaper(sid,{mode:'level',scope:scope});
  renderPaper(sid);
  renderAllPanels();
  window.scrollTo({top:0,behavior:'smooth'});
}
// 首页「刷主观题 / 刷开放题 / 整体刷」快捷入口：切范围后直接跳到该科做题页
function jumpScope(sid,scope){
  if(scope==='open'&&scopeOpenGuard(sid)) return;
  if(scope==='sweep'){ enterSweep(sid,'all'); setScope(sid,'sweep'); renderPaper(sid); goExam(sid); window.scrollTo({top:0,behavior:'smooth'}); return; }
  if(scope==='reinf'){
    if(!reinfStat(sid).all){ alert('这一科通刷时还没有做错题，暂无需要巩固的题。先把客观题通刷一遍吧。'); return; }
    enterSweep(sid,'reinf'); setScope(sid,'sweep'); renderPaper(sid); goExam(sid); window.scrollTo({top:0,behavior:'smooth'}); return;
  }
  const st=state[sid];
  const hasProgress=st&&!st.submitted&&doneCount(st).d>0;
  if(hasProgress&&!confirm('切换到「'+scopeLabel(scope)+'」会重新组卷，当前作答清空，继续吗？')) return;
  setScope(sid,scope);
  newPaper(sid,{mode:'level',scope:scope});
  renderPaper(sid);
  goExam(sid);
  window.scrollTo({top:0,behavior:'smooth'});
}
/* AI 实时变式练：围绕知识点现场编新题；只针对当前这一个开放题具体题型出题，
   不再把整个开放题板块混在一起；未配置 AI 或生成失败时，降级回该题型题库预置变式 */
function openSecsOf(sid){ return cfgOf(sid).filter(sec=>OPEN_PART_TYPES.indexOf(sec.type)>=0); }
function typeNameOf(sid,type){ const sec=cfgOf(sid).find(x=>x.type===type); return (sec&&sec.name)||type||'开放题'; }
function pickTargetOpenType(sid,wantType,kps){
  const types=openSecsOf(sid).map(x=>x.type);
  if(!types.length) return '';
  if(wantType&&types.indexOf(wantType)>=0) return wantType;
  const st=state[sid];
  // 当前就在某个具体开放题型板块里：变式就针对这个题型
  if(st&&st.scope==='open'&&st.openPart&&st.openPart!=='all'&&types.indexOf(st.openPart)>=0) return st.openPart;
  // 否则看错题本里该科错得最多的开放题型（可结合薄弱知识点过滤）
  const w=(jget(LS.wrong,{})[sid]||{}).items||[];
  const cnt={};
  w.forEach(it=>{
    const ty=it&&it.type;
    if(!ty||types.indexOf(ty)<0) return;
    if(kps&&kps.length&&!kps.some(k=>String(it.kp||'').indexOf(k)>=0)) return;
    cnt[ty]=(cnt[ty]||0)+1;
  });
  const best=Object.keys(cnt).sort((a,b)=>cnt[b]-cnt[a])[0];
  if(best) return best;
  if(st&&st.sections){
    const inCur=st.sections.map(x=>x.type).filter(t=>types.indexOf(t)>=0);
    if(inCur.length===1) return inCur[0];
  }
  return types[0];
}
function drillFallback(sid,mode,kps,type){
  const target=type||pickTargetOpenType(sid,'',kps);
  if(target) setOpenPart(sid,target);
  setScope(sid,'open');
  newPaper(sid,{mode,scope:'open',forceScope:true,openPart:target||'all',...(kps&&kps.length?{kps}: {})});
  goExam(sid); window.scrollTo({top:0,behavior:'smooth'});
}
async function aiVariantDrill(sid,mode,kps,type){
  if(gateGuard(sid)) return;
  const targetType=pickTargetOpenType(sid,type,kps);
  const sec=openSecsOf(sid).find(x=>x.type===targetType);
  if(!sec){ alert('该科目没有可生成变式题的开放题板块'); return; }
  const targetName=sec.name||targetType;
  if(!aiReady()){
    if(!confirm('实时 AI 出题需要先在「右上角菜单 → AI 阅卷设置」填写接口地址、API Key 和模型名。\n\n未开启也能练：将只针对「'+targetName+'」这个题型改用题库里预置的变式题（题目固定、可能重复）。是否继续？')) return;
    drillFallback(sid,mode,kps,targetType); return;
  }
  const bank=bankOf(sid);
  const bs=(bank.sections||[]).find(x=>x.type===targetType);
  const sample_stems=(bs?bs.questions:[]).filter(q=>!kps||!kps.length||kps.some(k=>(q.kp||'').indexOf(k)>=0)).slice(0,2).map(q=>qtext(q));
  // 只请求当前这一个具体题型：每套 2 道，避免把开放题整体混着变式
  const requests=[{type:targetType,count:2,per:sec.per||10,sample_stems}];
  // 生成中提示
  const oldBtn=(function(){ const ae=document.activeElement; return (ae&&ae.tagName==='BUTTON')?ae:null; })(); const oldText=oldBtn?oldBtn.textContent:'';
  if(oldBtn){ oldBtn.disabled=true; oldBtn.textContent='⏳ AI 正在现场编题…'; }
  const c=getAI();
  const payload={endpoint:c.endpoint,apikey:c.apikey,model:c.model,
    subject:(SUBJ[sid]||{}).name||sid,kps:kps||[],requests};
  try{
    const r=await fetch('/api/gen_variant',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await r.json();
    if(!r.ok||data.error) throw new Error(data.error||('接口错误 '+r.status));
    const secs=(data.sections||[]);
    let gsec=secs.find(x=>x.type===targetType)||secs[0];
    const gqs=gsec&&Array.isArray(gsec.questions)?gsec.questions.filter(q=>q&&q.stem):[];
    if(!gqs.length) throw new Error('模型没有返回可用的题目');
    if(oldBtn){ oldBtn.disabled=false; oldBtn.textContent=oldText; }
    // 保存到本科目+题型：切到其他题型 / 刷新后这些 AI 变式题仍然在
    saveAIVariants(sid,targetType,gqs);
    setOpenPart(sid,targetType); setScope(sid,'open');
    newPaper(sid,{mode,scope:'open',forceScope:true,openPart:targetType,
      gen:[{type:targetType,questions:gqs}],aiGen:true,aiType:targetType,
      ...(kps&&kps.length?{kps}: {})});
    goExam(sid); window.scrollTo({top:0,behavior:'smooth'});
  }catch(e){
    if(oldBtn){ oldBtn.disabled=false; oldBtn.textContent=oldText; }
    const msg=String((e&&e.message)||e||'未知错误').replace(/^AI 出题失败：/,'');
    if(confirm('AI 出题失败：'+msg+'\n\n是否改用「'+targetName+'」题库预置的变式题继续？')) drillFallback(sid,mode,kps,targetType);
  }
}
function wrongDrill(sid,type){
  if(gateGuard(sid)) return;
  if(!wrongItemsOf(sid,wrongLogStats()).length){ alert('错题本为空——先做一套并交卷。'); return; }
  const kps=(jget(LS.wrong,{})[sid]||{}).kps||[];
  const target=pickTargetOpenType(sid,type,kps);
  const nm=typeNameOf(sid,target);
  if(!confirm('围绕你的错题知识点，只针对「'+nm+'」这一个题型让 AI 现场编全新的开放题变式题？（需联网，未配置 AI 则用题库预置变式题）')) return;
  aiVariantDrill(sid,'wrong',kps,target);
}
function drillKps(sid,kpsStr,type){ if(gateGuard(sid)) return; const kps=String(kpsStr||'').split('|').filter(Boolean); const target=pickTargetOpenType(sid,type,kps); if(!confirm('针对这 '+kps.length+' 个薄弱点，只针对「'+typeNameOf(sid,target)+'」题型让 AI 现场编开放题变式题再考？（需联网）')) return; aiVariantDrill(sid,'drill',kps,target); }
function redoPaper(sid){ if(!confirm('重做本卷？题干不变，单选/多选的选项顺序和答案字母会重新打乱，作答清空。')) return; const st=state[sid];
  st.sections.forEach(sec=>{ if(sec.type==='single'||sec.type==='multiple') sec.questions=sec.questions.map(q=>shuffleChoices(q,sec.type)); });
  st.ans={};st.selfScore={};st.correct={};st.submitted=false;st.objScore=null;st.photos={};st.aiGrade={}; jset(LS.cur(sid),st); renderPaper(sid); window.scrollTo({top:0,behavior:'smooth'}); }
function quickScore(sid,key,per,full){ const st=state[sid]; if(!st) return; const keep=uiKeepState(); st.selfScore[key]=full?per:0; const inp=document.querySelector('input[data-self="'+key+'"][data-sid="'+sid+'"]'); if(inp) inp.value=st.selfScore[key]; jset(LS.cur(sid),st); updateScoreboard(sid); renderPaper(sid); commitSelfScore(sid,keep); }

/* ---------------- 拍照判分（AI 视觉） ---------------- */
// 压缩图片，最长边限制 1280，JPEG 0.82，避免 data URI 过大
function compressImage(file,maxSide){
  return new Promise((resolve,reject)=>{
    const fr=new FileReader();
    fr.onerror=()=>reject(new Error('读取图片失败'));
    fr.onload=()=>{
      const img=new Image();
      img.onerror=()=>reject(new Error('图片解码失败'));
      img.onload=()=>{
        const ms=maxSide||1280; let w=img.width,h=img.height;
        if(w>h&&w>ms){ h=Math.round(h*ms/w); w=ms; }
        else if(h>=w&&h>ms){ w=Math.round(w*ms/h); h=ms; }
        const cv=document.createElement('canvas'); cv.width=w; cv.height=h;
        const ctx=cv.getContext('2d'); ctx.fillStyle='#fff'; ctx.fillRect(0,0,w,h);
        ctx.drawImage(img,0,0,w,h);
        resolve(cv.toDataURL('image/jpeg',0.82));
      };
      img.src=fr.result;
    };
    fr.readAsDataURL(file);
  });
}
// 文件选择 -> 压缩 -> 存 state -> 重绘
function handlePhotoPick(sid,key,input){
  const file=input.files&&input.files[0]; if(!file) return;
  const st=state[sid]; if(!st) return;
  compressImage(file).then(dataUrl=>{
    if(!st.photos) st.photos={}; if(!st.aiGrade) st.aiGrade={};
    st.photos[key]=dataUrl;
    delete st.aiGrade[key]; // 换图后清除旧判分
    jset(LS.cur(sid),st);
    renderPaper(sid);
  }).catch(e=>alert('图片处理失败：'+e.message));
}
// 调用后端判分
/* 纯判分请求：不带任何 UI 副作用，返回 {score,full,confidence,comment,recognized} 或抛错。
   手动判分与交卷自动判分共用。opts.auto=true 标记为自动触发（置信度低时交由人工）。 */
async function callGrade(sid,key,opts){
  const st=state[sid]; if(!st) return null;
  const m=key.match(/^(\d+)_(\d+)$/); if(!m) return null;
  const sec=st.sections[+m[1]], q=sec.questions[+m[2]];
  const photo=(st.photos||{})[key]||'';
  const text=String((st.ans||{})[key]||'').trim();
  const cfg=getAI();
  const payload={
    endpoint:cfg.endpoint, apikey:cfg.apikey, model:cfg.model,
    stem:qtext(q), ref:(q.ans||q.explain||''), kp:q.kp||'', per:sec.per,
    image:photo, text
  };
  const r=await fetch('/api/grade',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const data=await r.json();
  if(!r.ok||data.error) throw new Error(data.error||('接口错误 '+r.status));
  let conf=Number(data.confidence); if(!isFinite(conf)) conf=1; conf=Math.max(0,Math.min(1,conf));
  return {score:data.score,full:data.full,confidence:conf,comment:data.comment||'',recognized:data.recognized||'',auto:!!(opts&&opts.auto)};
}
const AUTO_GRADE_CONF=0.75;   // 交卷自动判分：置信度≥此值自动采用，低于则留给人工
async function aiGrade(sid,key){
  const st=state[sid]; if(!st) return;
  if(!aiReady()){ alert('请先在右上角菜单 →「AI 阅卷设置」填写接口地址、API Key 和模型名（支持通义/豆包/OpenAI 等兼容接口）。'); openAISettings(); return; }
  const photo=(st.photos||{})[key];
  const text=String((st.ans||{})[key]||'').trim();
  if(!photo&&!text){ alert('请先在作答框写下答案，或拍照上传后再让 AI 判分'); return; }
  if(!st.aiGrade) st.aiGrade={};
  st.aiGrade[key]={error:''}; jset(LS.cur(sid),st);
  const btn=document.querySelector('#q-'+sid+'-'+key+' .btn-ai');
  if(btn){ btn.disabled=true; btn.textContent='⏳ 判分中…'; }
  try{
    const g=await callGrade(sid,key);
    st.aiGrade[key]={score:g.score,full:g.full,confidence:g.confidence,comment:g.comment,recognized:g.recognized};
    // 手动点判分：无论置信度如何都采用（用户主动要求判这一题）
    if(st.submitted){ st.selfScore[key]=g.score; const im=st.mode==='mock'; logRecord(sid,st,true); if(!im){ syncWrong(sid,st); updateMasteryFromState(sid,st); } renderAllPanels(); try{ pushSync(true); }catch(e){} }
    jset(LS.cur(sid),st);
    renderPaper(sid);
  }catch(e){
    st.aiGrade[key]={error:e.message}; jset(LS.cur(sid),st); renderPaper(sid);
  }
}
/* 交卷自动判分：对已作答、未评分的开放题逐题调用 AI。
   置信度≥阈值自动填入 selfScore；低于阈值只存建议分，留空给人工判。全部完成后统一提交统计。 */
async function autoGradeOnSubmit(sid){
  const st=state[sid]; if(!st||!st.submitted||!aiReady()) return;
  const todo=[];
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const key=si+'_'+qi;
    if(!q.subjective) return;
    const v=st.selfScore[key];
    if(v!==undefined&&v!==null&&v!=='') return;   // 已有分数（人工或之前 AI），不覆盖
    if(String((st.ans||{})[key]||'').trim()||(st.photos||{})[key]) todo.push(key);
  }));
  if(!todo.length) return;
  if(!st.aiGrade) st.aiGrade={};
  const keep=uiKeepState();
  let applied=0, defer=0, failed=0;
  for(const key of todo){
    try{
      const g=await callGrade(sid,key,{auto:true});
      st.aiGrade[key]={score:g.score,full:g.full,confidence:g.confidence,comment:g.comment,recognized:g.recognized,auto:true};
      if(g.confidence>=AUTO_GRADE_CONF){ st.selfScore[key]=g.score; applied++; }
      else defer++;   // 低置信度：不填分，卷面提示人工复核
    }catch(e){ st.aiGrade[key]={error:e.message,auto:true}; failed++; }
    jset(LS.cur(sid),st);
  }
  commitSelfScore(sid,keep);
  st.autoGradeSummary={applied,defer,failed};
  jset(LS.cur(sid),st);
  renderPaper(sid);
  try{ pushSync(true); }catch(e){}
}

/* ---------------- 文档上传 -> 文本 ---------------- */
async function uploadDoc(input){
  const file=input.files&&input.files[0]; if(!file) return;
  const ta=document.getElementById('ns-text'); if(!ta) return;
  const hint=document.getElementById('doc-hint');
  if(hint) hint.textContent='⏳ 正在解析「'+file.name+'」…';
  const fd=new FormData(); fd.append('file',file);
  try{
    const r=await fetch('/api/parse',{method:'POST',body:fd});
    const data=await r.json();
    if(!r.ok||data.error) throw new Error(data.error||('解析失败 '+r.status));
    ta.value=(ta.value?ta.value+'\n':'')+data.text;
    if(hint) hint.textContent='✅ 已解析 '+data.chars+' 字（'+file.name+'），可继续补充或点下方生成科目';
  }catch(e){
    if(hint) hint.textContent='⚠ 解析失败：'+e.message+'（也可直接把文档内容复制粘贴到下方文本框）';
  }
  input.value='';
}

/* ---------------- 记录 / 错题 / 熟练度 ---------------- */
function detailOf(st){
  const arr=[];
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const key=si+'_'+qi; const ev=evalQ(sec,q,key,st);
    arr.push({key,stem:q.stem,options:q.options||[],type:sec.type,per:sec.per,ans:q.ans,explain:q.explain,
      kp:q.kp||'综合',src:q.src||'',checklist:q.checklist||[],tier:q.tier||'base',origin:q.origin||'',
      aiVariant:!!(isAIVarQ(q)||q.aiVariant),shuffled:!!q.shuffled,
      userAns:st.ans[key],selfScore:st.selfScore[key],graded:ev.graded,wrong:ev.wrong});
  }));
  return arr;
}
function totalOf(st){ return (st.objScore||0)+selfAdjust(st); }
// 本卷满分（按实际卷面题型累加；整体刷=100，单刷主观题/开放题会少于 100）
function fullOf(st){ let f=0; (st.sections||[]).forEach(sec=>{ f+=(sec.per||0)*(sec.questions?sec.questions.length:0); }); return f; }
function logRecord(sid,st,replace){
  // 模拟考场记录只留在 fx_mock_result，不进 fx_log / 档案历史，
  // 因此不影响首页等级、练题准确率、错题本和熟练度（用户明确要求）。
  if(st&&st.mode==='mock') return;
  const log=jget(LS.log,{}); if(!log[sid]) log[sid]=[];
  const full=fullOf(st)||100;
  const rec={round:st.round,mode:st.mode,scope:st.scope||'all',time:st.submittedAt||nowStr(),obj:st.objScore||0,total:totalOf(st),full:full,
    studyMin:Number(st.studyMin)||0,detail:detailOf(st)};
  if(replace&&log[sid].length) log[sid][log[sid].length-1]=rec; else log[sid].push(rec);
  jset(LS.log,log);
  // 更新档案历史（用于等级）：单刷主观题/开放题时卷面满分不足100，用「得分率」参与等级/最高分，避免被拉低
  const p=getProfile(); const pct=Math.round(rec.total/full*100);
  const best=Math.max(p[sid].best||0,pct);
  if(pct>0){   // 0 分空卷不写入等级档案，避免一次空考把等级打回 L1
    if(replace&&p[sid].history.length) p[sid].history[p[sid].history.length-1]={score:rec.total,full:full,pct:pct,time:rec.time};
    else p[sid].history.push({score:rec.total,full:full,pct:pct,time:rec.time});
  }
  p[sid].best=best; saveProfile(p); refreshLevels();
}

/* ---------------- 删除做题记录（带云端墓碑同步） ----------------
   服务端会把云端与本地的记录取并集，直接删本地会被同步回来。
   因此删除时写入「墓碑」清单 fx_del_log，上传后服务端按墓碑剔除；
   拉取云端数据时也按墓碑剔除，双端一致后记录才算真正删掉。 */
function delTombKey(sid,r){ return sid+'|'+(r.round||0)+'|'+(r.time||'')+'|'+(r.mode||''); }
function tombstones(){ return jget('fx_del_log',{}); }
function addTombstones(keys){
  if(!keys||!keys.length) return;
  const t=tombstones(); keys.forEach(k=>{ t[k]=1; });
  jset('fx_del_log',t);
}
function stripTombstoned(sid,arr){
  const t=tombstones();
  return (arr||[]).filter(r=>!t[delTombKey(sid,r)]);
}
/* 「有效做题记录」= 剔掉已写墓碑的记录。
   首页累计套数、学习进度、准确率、统计/报告/成就、闯关遍数、熟练度都从这里取数，
   否则删了记录列表里看不到、首页数字却还挂着（历史脏数据里残留的墓碑记录）。 */
function effLogOf(sid){
  const log=jget(LS.log,{});
  return stripTombstoned(sid,(log&&log[sid])||[]);
}
function effLogAll(){
  const o={}; subjIds().forEach(sid=>{ o[sid]=effLogOf(sid); }); return o;
}
/* ---------------- 删记录连带扣回「学习时长」 ----------------
   做题时长在交卷时写进专注日志（min / bySub / paperMin），删除记录时按同一条扣回，
   统计页、专注热力图、专注速览才不会留着已经删掉那套卷花掉的时间。 */
function deductStudyTime(sid,rec){
  const t=String((rec&&rec.time)||'').slice(0,10);
  if(!t) return 0;
  const l=pomoLog(), day=l[t]; if(!day) return 0;
  ensureDaySplits(day);
  let mins=Math.max(0,Number(rec.studyMin)||0);
  if(!mins){
    // 老记录没存单套时长：按「当天该科做题时长 ÷ 该科当天套数」均摊估算（混有番茄时按 paperMin 占比折算）
    const bySub=(day.bySub||{})[sid]||0;
    if(bySub>0){
      const cnt=Math.max(1,effLogOf(sid).filter(r=>String(r.time||'').slice(0,10)===t).length);
      const share=(day.min&&day.paperMin)?Math.round(day.paperMin*(bySub/day.min)):bySub;
      mins=Math.max(0,Math.min(bySub,Math.round(share/cnt)));
    }
  }
  if(!mins) return 0;
  day.min=Math.max(0,(day.min||0)-mins);
  day.paperMin=Math.max(0,(day.paperMin||0)-mins);
  if(day.bySub) day.bySub[sid]=Math.max(0,(day.bySub[sid]||0)-mins);
  if(Array.isArray(day.papers)){
    const i=day.papers.findIndex(x=>x&&x.sid===sid&&String(x.time||'')===String(rec.time||''));
    if(i>=0) day.papers.splice(i,1);
  }
  savePomoLog(l);
  return mins;
}
// 该天该科已经没有做题记录了：把这天这科的残留时长清零（删光也不留影子）
function settleDayTime(sid,recTime){
  const t=String(recTime||'').slice(0,10); if(!t) return 0;
  if(effLogOf(sid).some(r=>String(r.time||'').slice(0,10)===t)) return 0;
  const l=pomoLog(), day=l[t]; if(!day||!day.bySub) return 0;
  ensureDaySplits(day);
  const rest=Math.max(0,day.bySub[sid]||0); if(!rest) return 0;
  day.bySub[sid]=0;
  day.min=Math.max(0,(day.min||0)-rest);
  day.paperMin=Math.max(0,(day.paperMin||0)-rest);
  savePomoLog(l);
  return rest;
}
/* 历史残留：某天该科的做题记录已经删光、当天又没有番茄，那这科的时长必然是已删记录留下的。
   直接清零，免得「记录早删了，学习时长/热力图还挂着那天」。（有番茄的日子分不出来，不动） */
function pruneOrphanTime(){
  const l=pomoLog(); let changed=false;
  Object.keys(l).forEach(t=>{
    const day=l[t]; if(!day||!day.bySub) return;
    if((day.count||0)>0) return;
    ensureDaySplits(day);
    let orphan=0;
    Object.keys(day.bySub).forEach(sid=>{
      const has=effLogOf(sid).some(r=>String(r.time||'').slice(0,10)===t);
      if(!has && (day.bySub[sid]||0)>0){ orphan+=day.bySub[sid]; day.bySub[sid]=0; }
    });
    if(orphan>0){
      day.min=Math.max(0,(day.min||0)-orphan);
      day.paperMin=Math.max(0,(day.paperMin||0)-orphan);
      changed=true;
    }
  });
  if(changed) savePomoLog(l);
  return changed;
}

/* 老记录补上单套时长：按当天该科的做题时长均摊回每条记录，之后删哪套都能精确扣回 */
function backfillStudyMin(){
  const log=jget(LS.log,{}), l=pomoLog(); let changed=false;
  const groups={};
  Object.keys(log).forEach(sid=>{
    if(!Array.isArray(log[sid])) return;
    log[sid].forEach(r=>{
      if(!r||Number(r.studyMin)>0) return;
      const t=String(r.time||'').slice(0,10); if(!t) return;
      const k=t+'|'+sid; (groups[k]=groups[k]||[]).push(r);
    });
  });
  Object.keys(groups).forEach(k=>{
    const parts=k.split('|'), t=parts[0], sid=parts[1];
    const day=l[t]; if(!day) return;
    const bySub=(day.bySub||{})[sid]||0; if(bySub<=0) return;
    const recs=groups[k];
    let share=(day.min&&day.paperMin)?Math.round(day.paperMin*(bySub/day.min)):bySub;
    share=Math.max(0,Math.min(bySub,share)); if(!share) return;
    const per=Math.floor(share/recs.length); let rest=share-per*recs.length;
    recs.forEach(r=>{ r.studyMin=per+(rest>0?1:0); if(rest>0) rest--; });
    changed=true;
  });
  if(changed) jset(LS.log,log);
  return changed;
}

/* 档案历史（等级/最高分）以做题记录为唯一事实来源：
   条数对不上就按剩余记录重建一次——修掉「记录已经删光、最高分/等级还挂着旧成绩」的历史残留。
   做题记录还没落地（没有 fx_log 键）时不动，避免把云端尚未拉下来的数据清空。 */
function syncDerivedOnce(){
  const log=jget(LS.log,{});
  const p0=getProfile();
  const anyHist=subjIds().some(sid=>(((p0[sid]||{}).history)||[]).filter(isValidHist).length>0);
  // 一条记录都没有、档案里却还有成绩：说明记录被删光了（logRecord 一定同时写 log 与档案），按记录清空
  if(!Object.keys(log).length){
    if(!anyHist) return false;
    let c0=false;
    subjIds().forEach(sid=>{ try{ rebuildHistoryFromLog(sid); c0=true; }catch(e){} });
    return c0;
  }
  let changed=false;
  subjIds().forEach(sid=>{
    const expect=effLogOf(sid).filter(r=>Math.round((Number(r.total)||0)/(Number(r.full)||100)*100)>0).length;
    const hist=((getProfile()[sid]||{}).history||[]).filter(isValidHist);
    if(hist.length!==expect){ try{ rebuildHistoryFromLog(sid); changed=true; }catch(e){} }
  });
  return changed;
}
/* 把已写墓碑的记录从本地数组里真正删掉（墓碑本身保留，防止云端再把记录带回来）。
   这样所有读 localStorage 的老代码天然拿到干净数据，也顺带把历史残留脏数据清掉。 */
function compactLog(){
  const log=jget(LS.log,{}); let changed=false;
  Object.keys(log).forEach(sid=>{
    if(!Array.isArray(log[sid])) return;
    const f=stripTombstoned(sid,log[sid]);
    if(f.length!==log[sid].length){ log[sid]=f; changed=true; }
  });
  if(changed) jset(LS.log,log);
  return changed;
}
/* 删除记录后的「连带回退」：做题记录是唯一事实来源，
   档案历史（等级/最高分）、错题本、知识点熟练度、卷号都按剩余记录整体重建，
   删一套就全部跟着退回一套，删光就回到第 1 套。 */
// ① 档案历史 + 最高分：按剩余记录按时间重排，0 分空卷不进等级档案
function rebuildHistoryFromLog(sid){
  const p=getProfile();
  const recs=stripTombstoned(sid,(jget(LS.log,{})[sid]||[])).slice()
    .sort((a,b)=>String((a&&a.time)||'').localeCompare(String((b&&b.time)||'')));
  const hist=[]; let best=0;
  recs.forEach(r=>{
    const full=Number(r.full)||100, total=Number(r.total)||0, pct=Math.round(total/full*100);
    if(pct<=0) return;                              // 空卷 0 分不写档案（与 logRecord 同口径）
    hist.push({score:total,full:full,pct:pct,time:r.time||''});
    if(pct>best) best=pct;
  });
  p[sid]=p[sid]||{level:1,best:0,history:[],kp:{}};
  p[sid].history=hist; p[sid].best=best;
  saveProfile(p); refreshLevels();
}
// ② 错题本：按剩余记录重放「做错收录 / 做对即抵消删除」，之后再错会重新收录。
//    通刷客观题 / 错题巩固的逐题结果存在 fx_qres_<sid>，时间更新时覆盖套卷记录。
function computeWrongMap(sid){
  const recs=stripTombstoned(sid,(jget(LS.log,{})[sid]||[])).slice()
    .sort((a,b)=>String((a&&a.time)||'').localeCompare(String((b&&b.time)||'')));
  const map={}, lastLog={};
  recs.forEach(r=>{
    const t=r.time||'';
    (((r&&r.detail)||[])).forEach(q=>{
      if(!q||!q.graded) return;
      const id=uid({stem:q.stem}); if(!id) return;
      lastLog[id]=t;
      if(q.wrong){
        const old=map[id];
        const rd=String(r.round==null?'':r.round);
        const rounds=old&&Array.isArray(old.rounds)?old.rounds.slice():[];
        if(rd&&rounds.indexOf(rd)<0) rounds.push(rd);
        map[id]=Object.assign({},old||{},{id,stem:q.stem,ans:q.ans,explain:q.explain,kp:q.kp,src:q.src,
          options:q.options||[],checklist:q.checklist,type:q.type,userAns:q.userAns,time:t,round:r.round,
          origin:q.origin||'',aiVariant:!!q.aiVariant,
          rounds:rounds,times:old?(Number(old.times)||1)+1:1,lastWrong:t,lastRight:''});
      }else{
        delete map[id];                    // 做对一次就抵消（删除），不再累计连对
      }
    });
  });
  let ov={};
  try{ ov=jget('fx_qres_'+sid,{}); }catch(e){ ov={}; }
  if(ov&&typeof ov==='object'&&!Array.isArray(ov)){
    // 修正 v92 的历史误写：当时错题巩固也写了 fx_qres，与同一秒写入的 fx_reinf 时间一致。
    // 这类记录不是通刷结果，删掉它，让错题本回到套卷记录决定的原样。
    let rr={};
    try{ rr=jget(LS_REINF(sid),{}); }catch(e){ rr={}; }
    let dirty=false;
    Object.keys(ov).forEach(id=>{
      const o=ov[id]; if(!o) return;
      if(o.from==='reinf'){ delete ov[id]; dirty=true; return; }
      const r=rr[id];
      if(!o.from&&r&&o.t&&r.t&&String(o.t)===String(r.t)&&o.ok){ delete ov[id]; dirty=true; }
    });
    if(dirty){ try{ jset('fx_qres_'+sid,ov); }catch(e){} }
    Object.keys(ov).forEach(id=>{
      const o=ov[id]; if(!o) return;
      const lt=lastLog[id]||'';
      if(lt&&String(o.t||'')<String(lt)) return;    // 比套卷记录旧的练习结果不覆盖
      const old=map[id];
      if(o.ok){ delete map[id]; return; }           // 刷题做对：抵消删除
      map[id]=Object.assign({},old||{},{id,stem:o.stem||(old&&old.stem)||'',ans:(old&&old.ans)||'',
        explain:(old&&old.explain)||'',kp:o.kp||(old&&old.kp)||'',src:o.src||(old&&old.src)||'',
        options:(old&&old.options)||[],type:o.type||(old&&old.type)||'',userAns:o.ans||'',
        origin:(old&&old.origin)||'',aiVariant:!!(old&&old.aiVariant),
        time:o.t||(old&&old.time)||'',round:(old&&old.round),rounds:(old&&old.rounds)||[],
        times:old?((Number(old.times)||1)+(Number(o.times)||1)):(Number(o.times)||1),
        lastWrong:o.t||'',lastRight:''});
    });
  }
  return map;
}
function rebuildWrongBook(sid){
  const map=computeWrongMap(sid);
  const w=jget(LS.wrong,{});
  const items=Object.values(map);
  if(!items.length) delete w[sid];
  else w[sid]={kps:Array.from(new Set(items.map(x=>x.kp).filter(Boolean))),items:items};
  jset(LS.wrong,w);
}
function delRecord(sid,idx){
  const log=jget(LS.log,{});
  const arr=log[sid]||[];
  // 列表页展示的是「有效记录」（已剔墓碑），索引也按它算；
  // 直接拿它去切原始数组会错位删错记录，所以先按有效列表取对象，再按同一 key 清理。
  const list=stripTombstoned(sid,arr);
  if(idx<0||idx>=list.length) return;
  const rec=list[idx];
  if(!confirm('确定删除这套记录吗？\n（'+shortName(sid)+' 第'+rec.round+'套 · '+rec.total+' 分 · '+rec.time+'）\n删除后该套成绩不再计入进度与统计，无法恢复。')) return;
  const cutMin=deductStudyTime(sid,rec);   // 先按这套卷扣回学习时长（此时记录还在，均摊要用当天套数）
  const key=delTombKey(sid,rec);
  addTombstones([key]);
  log[sid]=arr.filter(r=>delTombKey(sid,r)!==key); jset(LS.log,log);
  // 等级/最高分、错题本、熟练度全部按剩余记录重算
  rebuildHistoryFromLog(sid);
  rebuildWrongBook(sid);
  recomputeMastery(sid);
  // 卷号回退：下一套 = 剩余套数 + 1（删一套退回一套，删光回到第 1 套）
  try{
    const nr=nextRoundOf(sid), cur=state[sid];
    if(cur){
      if(cur.submitted){ newPaper(sid,{mode:'level'}); renderPaper(sid); }  // 已交卷：直接换回落后的新卷
      else if(cur.round!==nr){ cur.round=nr; jset(LS.cur(sid),cur); renderPaper(sid); }
    }
  }catch(e){}
  // 闯关进度 gateRec 已改为从做题记录实时重算，随删除自动回退
  // 删除的是今天的卷：回退今日任务进度（题数与套数）
  if(String(rec.time||'').indexOf(todayStr())===0){
    const d=getDaily(),t=todayStr();
    if(d[t]&&d[t][sid]){
      const qn=(rec.detail||[]).length;
      d[t][sid].done=Math.max(0,(d[t][sid].done||0)-qn);
      if(d[t][sid].sets) d[t][sid].sets=Math.max(0,d[t][sid].sets-1);
      saveDaily(d);
    }
  }
  try{ settleDayTime(sid,rec.time); }catch(e){}   // 这天这科已无记录：残留时长清零
  try{ recalcTodaySets(); }catch(e){}
  try{ pushSync(true); }catch(e){}
  renderAllPanels();
}
function delRecEv(ev,sid,idx){ if(ev) ev.stopPropagation(); delRecord(sid,idx); }
function updateMasteryFromState(sid,st){ updateMastery(sid,detailOf(st)); }
// 删除记录后重算知识点熟练度（与 updateMastery 同口径：只统计已判分的题，含客观题）
function recomputeMastery(sid){
  const p=getProfile(); const kp={};
  const log=effLogOf(sid);
  log.forEach(r=>((r&&r.detail)||[]).forEach(q=>{
    if(!q || !q.graded) return;
    const k=q.kp||'综合';
    if(!kp[k]) kp[k]={right:0,total:0,streak:0};
    kp[k].total++; if(!q.wrong) kp[k].right++;
  }));
  p[sid].kp=kp; saveProfile(p);
}
// 一次性重建：旧版本漏统计客观题，导致熟练度空白。按现有做题记录重算一遍。
function rebuildMasteryOnce(force){
  if(!force&&jget('fx_kp_v2',0)) return;
  const log=jget(LS.log,{});
  // 有 fx_log 结构（哪怕记录已删空）就说明本地数据已落地，可以放心重算；
  // 完全没有这个键才是「云端还没拉下来」，此时不动，避免把空态写上去。
  if(!Object.keys(log).length) return;
  subjIds().forEach(sid=>recomputeMastery(sid));
  jset('fx_kp_v2',1);
}
// 一次性清理：旧版本删记录时没连带删错题本，按现有记录重建一次，残留错题一并清掉
function pruneWrongOnce(force){
  if(!force&&jget('fx_wrong_v1',0)) return;
  const log=jget(LS.log,{});
  if(!Object.keys(log).length) return;   // 记录还没落地：不动，避免把云端尚未同步的错题清空
  subjIds().forEach(sid=>{ try{ rebuildWrongBook(sid); }catch(e){} });
  jset('fx_wrong_v1',1);
}
/* 错题本规则：做对一次就抵消（删除）；之后再做错会重新收录。
   套卷记录写 fx_log（按时间重放），通刷/错题巩固逐题结果写 fx_qres_<sid> 覆盖最新状态。 */
function syncWrong(sid,st){
  rebuildWrongBook(sid);
}
/* ---------------- 每日任务（每科独立） ----------------
   结构: fx_daily = { '2026-12-02': { s1:{done,goal,sessions}, s2:{...} } } */
function getDaily(){ return jget(LS.daily,{}); }
function saveDaily(d){ jset(LS.daily,d); }
// 某科今日统计
function dailyOf(sid){
  const d=getDaily(), t=todayStr();
  if(!d[t]) d[t]={};
  if(!d[t][sid]) d[t][sid]={done:0,goal:recommendedGoal(sid),sessions:[]};
  // 旧版兼容：若存在无科目层级的旧数据，迁移到 s1
  if(!d[t].__migrated){ Object.keys(d).forEach(dt=>{ if(d[dt].done!==undefined){ d[dt].s1=d[dt]; delete d[dt].done; delete d[dt].goal; delete d[dt].sessions; } }); d[t].__migrated=true; saveDaily(d); }
  if(!d[t][sid]) d[t][sid]={done:0,goal:recommendedGoal(sid),sessions:[]};
  return d[t][sid];
}
// 每日套数模式：off=按题数计；manual=手动调整（今日页可随时＋/−）；fixed=固定不可调
function setsModeOf(sid){ const c=getExamCfg(sid); return c.setsMode||((c.dailySets||0)>0?'fixed':'off'); }
// 今日该科的套数目标：固定模式=设置值；手动模式=今天的目标（可加减，初值取设置值）
function setsGoalOf(sid){
  const c=getExamCfg(sid), m=setsModeOf(sid);
  if(m==='off') return 0;
  if(m==='fixed') return c.dailySets||0;
  const d=getDaily(), x=(d[todayStr()]||{})[sid];
  return (x&&x.setsGoal)||(c.dailySets||2);
}
// 手动模式下加减今日套数目标（1~20 套），仅当天生效
function adjSetsGoal(sid,delta){ if(setsModeOf(sid)!=='manual') return;
  const d=getDaily(),t=todayStr(); if(!d[t]) d[t]={};
  if(!d[t][sid]) d[t][sid]={done:0,goal:recommendedGoal(sid),sessions:[]};
  d[t][sid].setsGoal=Math.min(20,Math.max(1,(d[t][sid].setsGoal||getExamCfg(sid).dailySets||2)+delta));
  saveDaily(d); renderDashboard(); renderToday(); }
function dailySumToday(){ const d=getDaily(),t=todayStr(),day=d[t]||{}; let done=0,goal=0,doneSets=0,goalSets=0,setsMode=false;
  subjIds().forEach(sid=>{
    const x=day[sid]||{done:0,goal:recommendedGoal(sid),sets:0};
    const sm=setsModeOf(sid), ds=setsGoalOf(sid);
    if(sm!=='off'){ setsMode=true; doneSets+=x.sets||0; goalSets+=ds; }
    else { done+=x.done||0; goal+=x.goal||0; }
  });
  return {done,goal,doneSets,goalSets,setsMode}; }
function markDaily(count,sid){ const d=getDaily(),t=todayStr(); if(!d[t]) d[t]={};
  if(!d[t][sid]) d[t][sid]={done:0,goal:recommendedGoal(sid),sessions:[]};
  d[t][sid].done+=count; d[t][sid].sessions.push({time:nowStr(),count}); saveDaily(d); }
// 交卷一套卷：今日「套数」+1（若该科设了每日套数，进度按套计）
function markPaperSet(sid){ const d=getDaily(),t=todayStr(); if(!d[t]) d[t]={};
  if(!d[t][sid]) d[t][sid]={done:0,goal:recommendedGoal(sid),sessions:[]};
  d[t][sid].sets=(d[t][sid].sets||0)+1; saveDaily(d); }
// 今日「套数」= 今天还剩几套有效做题记录：删记录、另一台设备删记录、服务端合并后都按它校正，
// 避免「记录已经删光了，今日任务还挂着 3 套」（题数不动，番茄钟完成的题也计入题数）
function recalcTodaySets(){
  const d=getDaily(),t=todayStr(); let changed=false;
  const log=effLogAll();
  subjIds().forEach(sid=>{
    const x=(d[t]||{})[sid]; if(!x) return;      // 今天还没建过这一科，不用管
    const n=(log[sid]||[]).filter(r=>String(r.time||'').indexOf(t)===0).length;
    if((x.sets||0)!==n){ x.sets=n; changed=true; }
  });
  if(changed) saveDaily(d);
  return changed;
}
function resetDailyGoal(sid){ const d=getDaily(),t=todayStr(); if(!d[t]) d[t]={};
  subjIds().forEach(s=>{ if(!d[t][s]) d[t][s]={done:0,goal:recommendedGoal(s),sessions:[]}; d[t][s].goal=recommendedGoal(s); }); saveDaily(d); }

/* ---------------- 渲染各面板 ---------------- */
function renderAllPanels(){ renderDashboard(); renderProgress(); renderMastery(); renderHistory(); renderWrongPanel(); renderToday(); renderSprintBoth(); renderMock(); renderReport(); renderTabsBadge(); renderChrome(); try{ renderStats(); }catch(e){} subjIds().forEach(renderSubjectHistoryBox); }
// 顶栏考试倒计时：做题页显示当前选中科目，其余页显示最近一次考试
function examBadgeText(){
  if(currentBoard()==='kaoyan') return '🎓 考研长期备考';
  const inSubjects=(typeof currentView!=='undefined') && currentView==='subjects';
  let sid = inSubjects ? activeSubj : null;
  if(sid && !SUBJ[sid]) sid=null;
  if(sid){
    const c=getExamCfg(sid), d=daysLeft(sid);
    if(c.examDate && d!==null){
      return '⏳ '+esc(SUBJ[sid].short)+' '+(d<0?'已考':d===0?'今天考':'还有 '+d+' 天');
    }
    return '⏳ '+esc(SUBJ[sid].short)+' 未设考试';
  }
  const n=nearestExam();
  return n ? ('🎯 距最近考试 '+esc(n.name)+' '+(n.days<0?'已过':n.days+'天')) : '🎯 点菜单设考试';
}
function renderChrome(){
  const tb=document.getElementById('tb-exam'); if(tb) tb.textContent=examBadgeText();
  const mb=document.getElementById('mb-wrong'); if(mb){
    const n=wrongCount();
    mb.textContent=n>99?'99+':n; mb.style.display=n?'flex':'none'; }
}
function renderTabsBadge(){
  const log=effLogAll();
  subjIds().forEach(sid=>{
    const tab=document.querySelector('.tab[data-tab="'+sid+'-exam"]');
    if(tab){ const n=(log[sid]||[]).length; tab.innerHTML='📝 模拟题'+(n?' <span class="tab-badge">'+n+'</span>':''); }
  });
}
function renderDashboard(){
  const box=document.getElementById('dash-box'); if(!box) return;
  refreshLevels(); const p=getProfile();
  const log=effLogAll(); const totalSessions=subjIds().reduce((a,s)=>a+(log[s]||[]).length,0);
  const tl=todoOfDay(todayStr()); const tdone=tl.filter(x=>x&&x.done).length; const near=nearestExam();
  let right=0,tot=0;
  subjIds().forEach(sid=>(log[sid]||[]).forEach(r=>((r&&r.detail)||[]).forEach(q=>{ if(q.graded){ tot++; if(!q.wrong) right++; } })));
  const acc=tot?Math.round(right/tot*100):0;
  let h='<div class="dash-cards">';
  h+='<div class="dash-card tone-exam"><div class="dc-ic">🎯</div><div class="dc-label">最近考试</div><div class="dc-num">'+(near?(near.days<0?'已过':near.days):'—')+(near&&near.days>=0?'<small> 天</small>':'')+'</div><div class="dc-sub">'+(near?esc(near.name):'点菜单设置考试')+'</div></div>';
  h+='<div class="dash-card tone-task"><div class="dc-ic">✅</div><div class="dc-label">今日任务</div><div class="dc-num">'+tdone+'<small> / '+tl.length+'</small></div><div class="dc-sub">'+(tl.length?'项 · 我自己的每日任务':'还没添加任务')+'</div></div>';
  h+='<div class="dash-card tone-paper"><div class="dc-ic">📝</div><div class="dc-label">累计做题</div><div class="dc-num">'+totalSessions+'<small> 套</small></div><div class="dc-sub">共 '+tot+' 题</div></div>';
  h+='<div class="dash-card tone-acc"><div class="dc-ic">🎯</div><div class="dc-label">总正确率</div><div class="dc-num">'+acc+'<small>%</small></div><div class="dc-sub">基于已评价题目</div></div>';
  h+='</div>';
  // 专注速览：纯数据卡（点击进统计页），不再重复罗列功能入口
  const td=pomoToday();
  h+='<div class="sec-title">专注速览 · 点击看图表</div>';
  h+='<div class="chart-card" data-view="stats" style="cursor:pointer">';
  h+='<div class="chart-title">📊 认真学习时长 <span style="float:right;font-size:11px;color:var(--app);font-weight:700">查看统计 →</span></div>';
  h+='<div class="chart-sub">今日 '+(td.min||0)+' 分钟（做题 '+(td.paperMin||0)+'′ + 🍅'+(td.pomoMin||0)+'′）· '+(td.count||0)+' 个番茄 · 连续打卡 '+pomoStreak()+' 天 · 近 7 天趋势</div>';
  h+=miniBarsHTML(7);
  h+='</div>';
  const gateIds=GATE_SUBJ.filter(s=>subjIds().indexOf(s)>=0);
  if(gateIds.length){
    h+='<div class="sec-title">刷题路线 · 先通刷客观题，再刷主观题，达标后开放开放题</div>';
    gateIds.forEach(sid=>{
      const g=subjGateState(sid), sw=sweepStat(sid), rf=reinfStat(sid);
      h+='<div class="route-wrap" data-gosub="'+sid+'">'+routeCardHTML(sid)+
        '<div class="route-actions"><button class="btn btn-mini" onclick="event.stopPropagation();jumpScope(\''+sid+'\',\'sweep\')">🎯 通刷客观题'+(sw.done===sw.all?' ✅':'')+'</button>'+
        '<button class="btn btn-mini'+(rf.pending?'':' disabled')+'" onclick="event.stopPropagation();jumpScope(\''+sid+'\',\'reinf\')" '+(rf.pending?'':'disabled')+'>🔁 巩固错题'+(rf.pending?' '+rf.pending:(rf.all?' ✅':' —'))+'</button>'+
        '<button class="btn btn-mini" onclick="event.stopPropagation();jumpScope(\''+sid+'\',\'subj\')">✍️ 刷主观题</button>'+
        '<button class="btn btn-mini'+(g.unlocked?'':' disabled')+'" onclick="event.stopPropagation();jumpScope(\''+sid+'\',\'open\')" '+(g.unlocked?'':'disabled')+'>📖 刷开放题'+(g.unlocked?'':' 🔒')+'</button>'+
        '<button class="btn btn-mini" onclick="event.stopPropagation();jumpScope(\''+sid+'\',\'all\')">🎲 整体刷</button></div></div>';
    });
  }
  h+='<div class="sec-title">选择科目 · 立即开练</div><div class="level-row">';
  subjIds().forEach(sid=>{ const lv=p[sid].level, dt=dailyOf(sid); const sm=setsModeOf(sid), sg=setsGoalOf(sid);
    const todayTxt=sm!=='off'?('今日 '+(dt.sets||0)+'/'+sg+' 套'):('今日 '+dt.done+'/'+dt.goal+' 题');
    h+='<div class="level-card t'+(sid.slice(1)||'1')+'" data-gosub="'+sid+'"><div class="lc-top"><div class="lc-name">'+esc(SUBJ[sid].name)+'</div><div class="lc-lv" style="background:'+TIERS[lv].color+'">L'+lv+' '+TIERS[lv].name+'</div></div><div class="lc-best">最高 '+p[sid].best+' 分 · '+todayTxt+'</div><div class="lc-go">开始练习 →</div></div>'; });
  h+='</div>';
  h+='<div class="sync-strip" onclick="openBackup()">☁️ 双设备同步 · 码 <b>'+esc(syncUid())+'</b><span>管理 →</span></div>';
  box.innerHTML=h;
}
/* ---------------- 自定义每日任务（自己添加任务内容，和考试安排分开） ---------------- */
const LS_TODO='fx_daily_todo';
function todoAll(){ const o=jget(LS_TODO,{}); return (o&&typeof o==='object'&&!Array.isArray(o))?o:{}; }
function todoOfDay(d){ const a=todoAll()[d||todayStr()]; return Array.isArray(a)?a:[]; }
function todoSave(d,arr){ const o=todoAll(); if(arr&&arr.length) o[d]=arr; else delete o[d]; jset(LS_TODO,o); }
function todoAdd(text,sid){
  const t=String(text==null?'':text).replace(/\s+/g,' ').trim().slice(0,200);
  if(!t) return false;
  const d=todayStr(), arr=todoOfDay(d);
  arr.push({id:'t'+Date.now()+Math.floor(Math.random()*900+100),text:t,done:false,sid:sid||'',ts:Date.now()});
  todoSave(d,arr); return true;
}
function todoAddFromInput(){
  const inp=document.getElementById('todo-input'), sel=document.getElementById('todo-sid');
  if(!inp) return;
  if(!String(inp.value||'').trim()){ inp.focus(); return; }
  todoAdd(inp.value, sel?sel.value:''); inp.value='';
  renderToday(); renderDashboard();
}
function todoToggle(id){
  const d=todayStr(), arr=todoOfDay(d), it=arr.find(x=>x&&x.id===id);
  if(!it) return;
  it.done=!it.done; it.doneAt=it.done?Date.now():0;
  todoSave(d,arr); renderToday(); renderDashboard();
}
function todoDel(id){ const d=todayStr(); todoSave(d,todoOfDay(d).filter(x=>x&&x.id!==id)); renderToday(); renderDashboard(); }
function todoClearDone(){ const d=todayStr(); todoSave(d,todoOfDay(d).filter(x=>x&&!x.done)); renderToday(); renderDashboard(); }
function prevDateStr(){ const dt=new Date(); dt.setDate(dt.getDate()-1); return ymd(dt); }
function todoCarryPrev(){
  const cur=todayStr(), arr=todoOfDay(cur), prev=todoOfDay(prevDateStr()).filter(x=>x&&!x.done);
  let added=0;
  prev.forEach(x=>{
    if(arr.some(y=>y&&y.text===x.text&&!y.done)) return;
    arr.push({id:'t'+Date.now()+Math.floor(Math.random()*900+100)+added,text:x.text,done:false,sid:x.sid||'',ts:Date.now()}); added++;
  });
  if(added) todoSave(cur,arr);
  renderToday(); renderDashboard();
}
function renderToday(){
  const box=document.getElementById('today-box'); if(!box) return;
  const oldInp=document.getElementById('todo-input'), draft=oldInp?oldInp.value:'';
  const oldSel=document.getElementById('todo-sid'), draftSid=oldSel?oldSel.value:'';
  const d=todayStr(), list=todoOfDay(d), doneN=list.filter(x=>x&&x.done).length, tot=list.length;
  const pct=tot?Math.round(doneN/tot*100):0;
  const near=nearestExam();
  let adv=near?('离最近考试「'+esc(near.name)+'」还有 '+(near.days<0?'已过':near.days+' 天')+'。考试安排只用于考试倒计时，不会改动下面的每日任务。'):'考试安排只用于设置考试时间和倒计时；每日任务内容由你自己添加。';
  let h='<div class="today-goal"><div><div class="tg-num">'+doneN+' <span>/ '+tot+' 项</span></div><div class="tg-label">今日任务 · '+d+'</div></div>'+
    '<div class="tg-bar"><i style="width:'+pct+'%"></i></div><div class="tg-pct">'+(tot?pct+'%':'—')+'</div></div>';
  h+='<div class="today-advice">💡 '+adv+'</div>';
  h+='<div class="sec-title">添加我自己的任务</div>';
  h+='<div class="todo-add"><input id="todo-input" type="text" maxlength="200" placeholder="如：背 50 个单词 / 复习错题本第 3 章 / 看一节网课…" value="'+esc(draft)+'" onkeydown="if(event.key===\'Enter\'){todoAddFromInput();}">'+
    '<div class="todo-add-row"><select id="todo-sid"><option value="">通用任务</option>'+
    subjIds().map(sid=>'<option value="'+esc(sid)+'"'+(draftSid===sid?' selected':'')+'>'+esc(SUBJ[sid].short||SUBJ[sid].name)+'</option>').join('')+
    '</select><button class="btn btn-primary btn-mini" onclick="todoAddFromInput()">＋ 添加任务</button></div></div>';
  const pend=todoOfDay(prevDateStr()).filter(x=>x&&!x.done);
  if(pend.length) h+='<div class="todo-carry"><button class="btn btn-ghost btn-mini" onclick="todoCarryPrev()">↩ 把昨天未完成的 '+pend.length+' 项搬过来</button></div>';
  h+='<div class="sec-title">我今日的任务清单</div>';
  if(!list.length){
    h+='<div class="todo-empty">还没有添加任务。在上面输入框写下你今天要做的事，点「＋ 添加任务」即可，内容完全由你决定。</div>';
  }else{
    h+='<div class="todo-list">'+list.map((it,idx)=>{
      const s=(it.sid&&SUBJ[it.sid])?esc(SUBJ[it.sid].short||SUBJ[it.sid].name):'';
      return '<div class="todo-item'+(it.done?' done':'')+'"><label class="todo-chk"><input type="checkbox" '+(it.done?'checked':'')+' onchange="todoToggle(\''+esc(it.id)+'\')"></label>'+
        '<div class="todo-main"><span class="todo-idx">'+(idx+1)+'.</span><span class="todo-txt">'+esc(it.text)+'</span>'+(s?'<span class="todo-tag">'+s+'</span>':'')+'</div>'+
        '<button class="todo-del" title="删除" onclick="todoDel(\''+esc(it.id)+'\')">✕</button></div>';
    }).join('')+'</div>';
    if(doneN) h+='<div class="todo-clear"><button class="btn btn-ghost btn-mini" onclick="todoClearDone()">🧹 清除已完成</button></div>';
  }
  h+='<div class="sec-title">今日做题记录（仅供参考，不计入上面的任务）</div><div class="day-subj"><div class="todo-practice">';
  let anyP=false;
  subjIds().forEach(sid=>{
    const dt=dailyOf(sid), n=dt.done||0, sets=dt.sets||0;
    if(!n&&!sets) return; anyP=true;
    h+='<div class="tp-row"><b>'+esc(SUBJ[sid].short||SUBJ[sid].name)+'</b><span>做了 '+(sets||0)+' 套 · '+n+' 题</span></div>';
  });
  if(!anyP) h+='<div class="tp-none">今天还没有做题记录，去练习后这里会自动统计。</div>';
  h+='</div></div>';
  // 冲刺清单已融入每日任务：考试倒计时 + 按做题数据自动完成的冲刺清单
  const cds=examCountdowns(), its=sprintItems(), cks=sprintChecks();
  const spDoneN=its.filter(x=>x.done||cks[x.key]).length, spPct=its.length?Math.round(spDoneN/its.length*100):0;
  const ed=sprintEdit(), hiddenN=Object.keys(ed.hidden||{}).length;
  h+='<div class="sec-title">🚀 今日冲刺清单 <button class="btn btn-mini" style="float:right" onclick="spAddTask()">＋ 添加任务</button></div>';
  if(cds.length) h+='<div class="cd-list">'+cds.map(x=>{
    const tone=x.days===null?'ok':(x.days<0?'done':(x.days<=3?'hot':(x.days<=7?'warn':'ok')));
    const num=x.days===null?'—':(x.days<0?'已考':x.days===0?'今天':x.days);
    return '<div class="cd-card '+tone+'" data-gosub="'+x.sid+'" style="cursor:pointer"><div class="cd-ic">⏳</div><div class="cd-body"><b>'+esc(x.name)+'</b><span>'+esc(x.date||'')+'</span></div><div class="cd-days">'+num+(x.days===null||x.days<0?'':'<small>天</small>')+'</div></div>';
  }).join('')+'</div>';
  h+='<div class="sprint-prog"><div class="sp-top"><b>今日完成 '+spDoneN+' / '+its.length+' 项</b><span>'+spPct+'%</span></div><div class="tg-bar"><i style="width:'+spPct+'%"></i></div></div>';
  if(!its.length) h+='<div class="sweep-done">当前没有待攻克任务，保持节奏！</div>';
  else h+='<div class="sprint-list">'+its.map(x=>{
    const on=x.done||!!cks[x.key];
    const title=x.custom?x.text:((SUBJ[x.sid]||{}).short||x.sid)+' · '+x.text;
    return '<div class="sp-item '+(on?'done':'')+(x.custom?' custom':'')+'" onclick="toggleSprintCheck(\''+x.key+'\')"><div class="sp-check '+(on?'on':'')+'">'+(on?'✓':'')+'</div><div class="sp-main"><b>'+esc(title)+'</b><span>'+esc(x.detail)+'</span></div><div class="sp-goal sp-'+x.color+'">'+((x.goal||0)>0?(x.goal+' '+x.unit):(on?'✓':'—'))+'</div><button class="sp-edit" onclick="event.stopPropagation();spEditItem(\''+x.key+'\')" title="编辑这条任务">改</button></div>';
  }).join('')+'</div>';
  if(hiddenN||(ed.custom||[]).length) h+='<div class="sp-foot">'+
    (hiddenN?'<button class="btn btn-mini btn-ghost" onclick="spRestoreHidden()">↺ 恢复今天不做的 '+hiddenN+' 项</button>':'')+
    '<button class="btn btn-mini btn-ghost" onclick="spResetToday()">重置今天</button></div>';
  h+='<div class="today-actions" style="margin-top:14px"><button class="btn btn-ghost" onclick="openExamCfg()">⚙ 设置考试时间</button><button class="btn btn-ghost" onclick="showView(\'mgr\')">＋ 科目管理</button></div>';
  box.innerHTML=h;
  const ni=document.getElementById('todo-input'); if(ni&&draft) ni.value=draft;
  if(draftSid){ const ns=document.getElementById('todo-sid'); if(ns) ns.value=draftSid; }
}
function renderProgress(){
  const box=document.getElementById('progress-box'); if(!box) return;
  const log=effLogAll(); let h='<div class="prog-grid">';
  subjIds().forEach(sid=>{
    const recs=log[sid]||[]; const lv=calcLevel(sid);
    const scores=recs.map(r=>{ const f=Number(r.full)||100; return Math.round((Number(r.total)||0)/f*100); });
    const avg=scores.length?Math.round(scores.reduce((a,b)=>a+b,0)/scores.length):0;
    h+='<div class="prog-card"><div class="pc-head"><b>'+esc(SUBJ[sid].name)+'</b><span class="lv-badge" style="background:'+TIERS[lv].color+'">L'+lv+'</span></div>'+
      '<div class="pc-stats"><div>做题 <b>'+recs.length+'</b> 套</div><div>均分 <b>'+avg+'</b>%</div><div>等级 <b>'+TIERS[lv].name+'</b></div></div>'+
      '<div class="pc-spark">'+(scores.length?scores.slice(-8).map(s=>'<span class="sp" style="height:'+Math.max(8,s)+'%" title="'+s+'%"></span>').join(''):'<span class="pc-empty">暂无成绩</span>')+'</div>'+
      '<div class="pc-next">等级线：近3次均分 L2 ≥70% · L3 ≥85%</div></div>';
  });
  h+='</div>'; box.innerHTML=h;
}
function renderMastery(){
  const box=document.getElementById('mastery-box'); if(!box) return;
  const p=getProfile(); let any=false; let h='<div class="mastery-grid">';
  subjIds().forEach(sid=>{
    const kps=Object.keys(p[sid].kp||{});
    h+='<div class="mastery-col"><div class="mc-title '+sid+'">'+esc(SUBJ[sid].short)+'</div>';
    if(!kps.length){ h+='<div class="mc-empty">做题后显示知识点熟练度</div>'; }
    else kps.sort((a,b)=>{ const ma=masteryOf(sid,a)||0,mb=masteryOf(sid,b)||0; return ma-mb; }).forEach(kp=>{
      any=true; const m=masteryOf(sid,kp); const color=m>=85?'#16a34a':(m>=60?'#f59e0b':'#dc2626');
      h+='<div class="mkp"><div class="mkp-top"><span>'+esc(kp)+'</span><b style="color:'+color+'">'+m+'%</b></div><div class="mkp-bar"><i style="width:'+m+'%;background:'+color+'"></i></div></div>';
    });
    h+='</div>';
  });
  h+='</div>'; box.innerHTML=h;
}
/* ---------------- 通用逐题回看（全部 / 仅看对 / 仅看错） ---------------- */
const REVIEW_DATA={};
/* 做题记录内「开放题自评 / AI 判分」
   做题记录是全流程唯一事实来源（等级/错题/熟练度都从 fx_log 重算），
   所以这里把分数写回那条记录的对应题目，再整体重算派生数据就能全局生效。
   一条记录用 delTombKey(sid,rec) 唯一定位，一道题用它在 detail 里的下标 di 定位。 */
function recFind(sid,recKey){
  const log=jget(LS.log,{}), arr=log[sid]||[];
  const idx=arr.findIndex(r=>delTombKey(sid,r)===recKey);
  return {log,arr,idx,rec:(idx>=0?arr[idx]:null)};
}
function recNeedScore(q){ return q && OPEN_TYPES.indexOf(q.type)>=0; }   // 开放题(含填空)才需要人工分
function recIsOpen(q){ return q && OPEN_TYPES.indexOf(q.type)>=0 && q.type!=='blank'; } // 纯主观开放题可AI判
// 写回分数到做题记录并重算：value='' 表示清除自评
function recSetScore(sid,recKey,di,value){
  const o=recFind(sid,recKey); if(!o.rec) return;
  const q=(o.rec.detail||[])[di]; if(!q) return;
  const per=Number(q.per)||0;
  // 首次改填空：记下机器判分结果，便于「恢复机器判分」
  if(q.type==='blank'&&q.machineWrong===undefined) q.machineWrong=(q.wrong===true);
  if(value===''||value===undefined||value===null){
    delete q.selfScore;
    if(q.type==='blank'){ q.graded=true; q.wrong=!!q.machineWrong; }
    else { q.graded=false; q.wrong=false; }
  }else{
    let v=Number(value); if(isNaN(v)) return;
    v=Math.max(0,Math.min(per,Math.round(v*2)/2));
    q.selfScore=v; q.graded=true; q.wrong=(v<per);
  }
  // 重算这条记录总分：obj(机器分)+ 开放题自评 + 填空改判差额
  let add=0;
  (o.rec.detail||[]).forEach(x=>{
    if(!x||x.selfScore===undefined||x.selfScore===null||x.selfScore==='') return;
    if(isOpenDetail(x)) add+=Number(x.selfScore)||0;
    else if(x.type==='blank'){
      const mw=(x.machineWrong===undefined?x.wrong:x.machineWrong);
      add+=(Number(x.selfScore)||0)-(mw?0:(Number(x.per)||0));
    }
  });
  o.rec.total=Math.max(0,Math.round(((Number(o.rec.obj)||0)+add)*2)/2);
  jset(LS.log,o.log);
  const keep=uiKeepState();
  recRecalc(sid);
  uiRestoreState(keep);
}
function isOpenDetail(q){ return q&&OPEN_TYPES.indexOf(q.type)>=0&&q.type!=='blank'; }
// 做题记录改分后统一重算：档案等级/最高分、错题本、熟练度，再同步
function recRecalc(sid){
  try{ rebuildHistoryFromLog(sid); }catch(e){}
  try{ rebuildWrongBook(sid); }catch(e){}
  try{ recomputeMastery(sid); }catch(e){}
  try{ renderAllPanels(); }catch(e){}
  try{ pushSync(true); }catch(e){}
}
// 做题记录里单题 AI 判分（无照片，只用当时保存的文字作答）
async function recAiGrade(sid,recKey,di){
  if(typeof aiReady==='function'&&!aiReady()){ alert('请先在右上角菜单 →「AI 阅卷设置」填写接口地址、API Key 和模型名。'); openAISettings(); return; }
  const o=recFind(sid,recKey); if(!o.rec) return;
  const q=(o.rec.detail||[])[di]; if(!q) return;
  const text=String(q.userAns||'').trim();
  if(!text){ alert('这道题当时没有文字作答，无法 AI 判分；可先手动输入分数。'); return; }
  const cfg=getAI();
  const btn=document.querySelector('[data-recai="'+recKey+'|'+di+'"]');
  if(btn){ btn.disabled=true; btn.textContent='⏳ 判分中…'; }
  const payload={endpoint:cfg.endpoint,apikey:cfg.apikey,model:cfg.model,
    stem:qtext(q),ref:(q.ans||q.explain||''),kp:q.kp||'',per:Number(q.per)||0,image:'',text:text};
  try{
    const r=await fetch('/api/grade',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await r.json();
    if(!r.ok||data.error) throw new Error(data.error||('接口错误 '+r.status));
    recSetScore(sid,recKey,di,data.score);
  }catch(e){ alert('AI 判分失败：'+(e&&e.message||e)); recRecalc(sid); }
}
// 做题记录里「全部 AI 判分」：本套所有未评分且有文字作答的开放题
async function recAutoAI(sid,recKey){
  if(typeof aiReady==='function'&&!aiReady()){ alert('请先在右上角菜单 →「AI 阅卷设置」填写接口地址、API Key 和模型名。'); openAISettings(); return; }
  const o=recFind(sid,recKey); if(!o.rec) return;
  const todo=[];
  (o.rec.detail||[]).forEach((q,di)=>{
    const has=(q.selfScore!==undefined&&q.selfScore!==null&&q.selfScore!=='');
    if(recIsOpen(q)&&!has&&String(q.userAns||'').trim()) todo.push(di);
  });
  if(!todo.length){ alert('没有可判分的题：本套开放题要么都已评分，要么当时没写文字答案。'); return; }
  if(!confirm('将对 '+todo.length+' 道开放题逐题调用 AI 判分，可能需要一点时间，继续吗？')) return;
  for(const di of todo){ try{ await recAiGrade(sid,recKey,di); }catch(e){} }
}
// 做题记录内单题自评控件
function recSelfBox(sid,recKey,di,q){
  const per=Number(q.per)||0, v=q.selfScore, graded=(v!==undefined&&v!==null&&v!=='');
  const cur=graded?Number(v):0;
  const machine=q.type==='blank'?('<span class="machine-mark '+(!q.machineWrong?'ok':'no')+'">机器判分 '+(!q.machineWrong?'✓ 正确':'✗ 错误')+'</span>'):'';
  const pre='recSetScore(\''+sid+'\',\''+recKey+'\','+di+',';
  return '<div class="selfscore '+(graded?'':'need')+'">'+machine+
    '<span class="ss-label">'+(q.type==='blank'?'不认同？改判：':'对照答案自评：')+'</span>'+
    '<button type="button" class="ss-step" onclick="'+pre+(cur-0.5)+')">−</button>'+
    '<input type="number" min="0" max="'+per+'" step="0.5" inputmode="decimal" data-recself="'+di+'" value="'+(graded?v:'')+'" placeholder="0~'+per+'" onchange="'+pre+'this.value)">'+
    '<button type="button" class="ss-step" onclick="'+pre+(cur+0.5)+')">＋</button>'+
    '<span class="ss-full">/ '+per+'</span>'+
    '<button type="button" class="ss-quick" onclick="'+pre+per+')">满分</button>'+
    '<button type="button" class="ss-quick" onclick="'+pre+'0)">零分</button>'+
    (recIsOpen(q)?'<button type="button" class="ss-quick" data-recai="'+recKey+'|'+di+'" onclick="recAiGrade(\''+sid+'\',\''+recKey+'\','+di+')">🤖 AI判分</button>':'')+
    (graded?'<button type="button" class="ss-quick ghost" onclick="'+pre+'\'\')">'+(q.type==='blank'?'恢复机器':'清除')+'</button>':'')+
    (graded?'':'<span class="needtip">⚠ 未评分，不计入总分</span>')+'</div>';
}
function reviewItemHTML(q){
  const ai=(isAIVarQ(q)||q.origin==='adapted');
  const ua=Array.isArray(q.userAns)?q.userAns.join(''):(q.userAns||'（空）');
  const label=!q.graded?'⏳ 未自评':(q.wrong?'❌ 错':'✅ 对');
  const cls=!q.graded?'un':(q.wrong?'bad':'ok');
  const isChoice=(q.type==='single'||q.type==='multiple');
  const ctx=(q._rec&&recNeedScore(q))?recSelfBox(q._rec.sid,q._rec.recKey,q._di,q):'';
  const opts=(q.options||[]).length?'<div class="ra-opt">选项：'+(q.options||[]).map(o=>esc(o.k)+'. '+esc(o.t)).join('　')+'</div>':'';
  const vtag=ai?'<span class="vtag ai">🤖 AI 变式</span>':((q.tier==='variant'||q.origin==='variant')?'<span class="vtag vr">🔁 变式题</span>':'');
  const stemHtml=ai?plainRich(cleanStem(q.stem)):richTextHTML(cleanStem(q.stem));
  const ansBlock=ai
    ? '<div class="ra-ans">我的作答：<b>'+esc(ua)+'</b></div>'+
      (q.ans?'<div class="ai-ans-box"><div class="ai-ans-lb">🤖 AI 变式 · 参考答案</div><div class="orig-explain">'+plainRich(q.ans)+'</div></div>':'')
    : '<div class="ra-ans">我的作答：<b>'+esc(ua)+'</b>　正确答案：<b>'+ansDisplay(q)+'</b></div>';
  const exHtml=ai?plainRich(q.explain):safeRich(q.explain);
  return '<div class="ra '+cls+(ai?' ra-ai':'')+'" id="ra-'+(q._rec?q._rec.recKey+'-':'')+(q._di||'')+'"><div class="ra-top"><span class="ra-i">'+(q._no||'')+'</span>'+vtag+'<span class="ra-st">'+label+'</span><span class="ra-kp">'+esc(q.kp||'综合')+'</span></div>'+
    '<div class="ra-stem">'+stemHtml+'</div>'+opts+ansBlock+
    (isChoice&&q.shuffled?'<div class="ra-note">🔀 本题选项已随机重排，解析中出现的字母为题库原始顺序，请以「正确答案」栏的字母+内容为准。</div>':'')+
    '<div class="ra-meta">📚 '+esc(q.src||(ai?'AI 现场编题':''))+'</div>'+
    ctx+
    (q.explain?'<details class="ra-ex" data-keep="ex-'+(q._rec?esc(String(q._rec.recKey))+'-':'')+(q._di||'')+'"><summary>看解析</summary><div class="orig-explain">'+exHtml+'</div></details>':'')+'</div>';
}
function reviewListOf(st,filter){
  const d=(st&&st.d)||[];
  if(filter==='score'){
    // 开放题自评：只列需要人工评分的题（主观开放题 + 填空改判），未评分的排最前，方便逐题打分
    return d.filter(q=>recNeedScore(q)).slice().sort((a,b)=>{
      const au=(a.selfScore===undefined||a.selfScore===null||a.selfScore==='')?0:1;
      const bu=(b.selfScore===undefined||b.selfScore===null||b.selfScore==='')?0:1;
      return au-bu;
    });
  }
  return d.filter(q=>filter==='all'||(filter==='right'?(q.graded&&!q.wrong):(filter==='wrong'?(q.graded&&q.wrong):false)));
}
function reviewFilter(prefix,filter){
  const wrap=document.getElementById('rev-'+prefix); if(!wrap) return;
  const st=REVIEW_DATA[prefix]||{d:[]};
  wrap.querySelectorAll('.rev-fb').forEach(b=>b.classList.toggle('on',b.dataset.f===filter));
  const list=reviewListOf(st,filter);
  const box=wrap.querySelector('.ra-list');
  const emptyMsg=filter==='score'?'这套题没有需要自评的开放题':'这个分类下没有题目';
  box.innerHTML=list.length?list.map(q=>reviewItemHTML(q)).join(''):'<div class="empty">'+emptyMsg+'</div>';
}
function reviewBlockHTML(prefix,det,rec){
  const d=(det||[]).map((q,i)=>Object.assign({_no:i+1,_di:i,_rec:rec||null},q));
  REVIEW_DATA[prefix]={d:d};
  const nr=d.filter(q=>q.graded&&!q.wrong).length, nw=d.filter(q=>q.graded&&q.wrong).length;
  const scoreN=d.filter(q=>recNeedScore(q)).length;
  const ungraded=d.filter(q=>recNeedScore(q)&&(q.selfScore===undefined||q.selfScore===null||q.selfScore==='')).length;
  // 有未评分的开放题 -> 点开这套卷先进入「开放题自评」，评完再点「全部」看整卷；改分也从这个入口进
  const defFilter=(rec&&ungraded)?'score':'all';
  const aiBtn=(rec&&ungraded)?'<button type="button" class="btn btn-ghost" style="margin-left:8px" onclick="recAutoAI(\''+rec.sid+'\',\''+rec.recKey+'\')">🤖 本套未评分题 AI 判分</button>':'';
  let tip='';
  if(rec&&ungraded){
    tip='<div class="score-note" style="color:#b45309;margin:6px 0">✍️ 已切到「开放题自评」：本套还有 <b>'+ungraded+'</b> 道开放题未评分（不计入总分）——未评分的排在最前，逐题打分即可'+aiBtn+'</div>';
  }else if(rec&&scoreN){
    tip='<div class="score-note" style="color:#15803d;margin:6px 0">✅ 本套开放题已全部评分 · 想改分可点上方「开放题自评」</div>';
  }
  const scoreBtn=rec&&scoreN?'<button type="button" class="rev-fb'+(defFilter==='score'?' on':'')+'" data-f="score" onclick="reviewFilter(\''+prefix+'\',\'score\')">✍️ 开放题自评'+(ungraded?' '+ungraded:'')+'</button>':'';
  const allBtn='<button type="button" class="rev-fb'+(defFilter==='all'?' on':'')+'" data-f="all" onclick="reviewFilter(\''+prefix+'\',\'all\')">全部 '+d.length+'</button>';
  const initList=reviewListOf(REVIEW_DATA[prefix],defFilter);
  const initHTML=initList.length?initList.map(q=>reviewItemHTML(q)).join(''):'<div class="empty">这个分类下没有题目</div>';
  return '<div class="rev-wrap" id="rev-'+prefix+'"><div class="rev-filters">'+
    allBtn+scoreBtn+
    '<button type="button" class="rev-fb" data-f="right" onclick="reviewFilter(\''+prefix+'\',\'right\')">仅看对 '+nr+'</button>'+
    '<button type="button" class="rev-fb" data-f="wrong" onclick="reviewFilter(\''+prefix+'\',\'wrong\')">仅看错 '+nw+'</button>'+
    '</div>'+tip+'<div class="ra-list">'+initHTML+'</div></div>';
}
function shortName(sid){ return esc((SUBJ[sid]||{short:sid}).short); }
function historyListHTML(list,prefixBase){
  let h='<div class="hist-list">';
  list.forEach((r,i)=>{
    const det=r.detail||[], wrongs=det.filter(q=>q.graded&&q.wrong);
    const full=Number(r.full)||100;
    const scopeTag=r.scope&&r.scope!=='all'?' <span class="rec-scope">'+(r.scope==='subj'?'主观题':'开放题')+'</span>':'';
    const scoreTxt=full===100?('<b class="sc">'+r.total+'</b> 分'):('<b class="sc">'+r.total+'</b>/'+full+' 分');
    const recKey=delTombKey(r.sid,r);
    h+='<details class="rec" data-keep="rec-'+esc(recKey)+'"><summary><span class="badge '+r.sid+'">'+shortName(r.sid)+'</span> 第'+r.round+'套 · '+scoreTxt+scopeTag+' <span class="time">'+esc(r.time)+'</span><span class="rec-w">错 '+wrongs.length+' 题</span>'+
      '<button type="button" class="rec-del" title="删除这条记录" onclick="delRecEv(event,\''+r.sid+'\','+r._i+')">🗑</button></summary>'+
      '<div class="rec-body"><div class="rec-meta">主观/自动判分 '+r.obj+' 分 · '+det.length+' 题 · 错 '+wrongs.length+' 题'+(det.some(q=>!q.graded)?' · 有未自评题':'')+'</div>'+
      reviewBlockHTML(prefixBase+'-'+i,det,{sid:r.sid,recKey:recKey})+'</div></details>';
  });
  return h+'</div>';
}
function renderSubjectHistoryBox(sid){
  const box=document.getElementById('subjectHist-'+sid); if(!box) return;
  const log=jget(LS.log,{});
  const list=stripTombstoned(sid,log[sid]||[]).map((r,i)=>Object.assign({_i:i},r,{sid})).sort((a,b)=>String(b.time).localeCompare(String(a.time)));
  if(!list.length){ box.innerHTML='<div class="empty">这一科还没有做题记录。做完一套并交卷后，会自动出现在这里。</div>'; return; }
  const avg=Math.round(list.reduce((s,r)=>s+Math.round((Number(r.total)||0)/(Number(r.full)||100)*100),0)/list.length);
  box.innerHTML='<div class="summary">共完成 <b>'+list.length+'</b> 套 · 平均得分率 <b>'+avg+'</b>%</div>'+historyListHTML(list,'shist-'+sid);
}
/* 做题记录：按科目分组，科目内分「刷题」「模拟卷」两类，准确率分开统计。
   刷题来自 fx_log（已排除模拟考），模拟卷来自 fx_mock_result。 */
const HIST_UI={sid:null,kind:'practice'};
function mockAccOf(rs){
  let right=0,total=0;
  rs.forEach(r=>{ const bt=r.byType||{}; Object.keys(bt).forEach(k=>{ total+=Number(bt[k].total)||0; right+=Number(bt[k].right)||0; }); });
  return {right,total,acc:total?Math.round(right/total*100):0};
}
function practiceAccOf(list){
  let right=0,total=0;
  list.forEach(r=>((r&&r.detail)||[]).forEach(q=>{ if(q&&q.graded){ total++; if(!q.wrong) right++; } }));
  return {right,total,acc:total?Math.round(right/total*100):0};
}
function histSubjects(){
  const log=jget(LS.log,{}), rs=mockResults(), set={};
  subjIds().forEach(sid=>{
    if((stripTombstoned(sid,log[sid]||[])||[]).some(r=>r&&r.mode!=='mock')) set[sid]=1;
    if(rs.some(r=>r.sid===sid)) set[sid]=1;
  });
  return subjIds().filter(sid=>set[sid]);
}
function renderHistory(){
  const box=document.getElementById('history-box'); if(!box) return;
  const log=jget(LS.log,{}), rs=mockResults();
  const sids=histSubjects();
  if(!sids.length){ box.innerHTML='<div class="empty">还没有做题记录。做完一套并交卷后，这里会自动保存成绩与作答详情；模拟考场的成绩会单独记在「模拟卷」里。</div>'; return; }
  if(!HIST_UI.sid||sids.indexOf(HIST_UI.sid)<0) HIST_UI.sid=sids[0];
  const sid=HIST_UI.sid;
  const practice=stripTombstoned(sid,log[sid]||[]).map((r,i)=>Object.assign({_i:i},r,{sid})).filter(r=>r.mode!=='mock')
    .sort((a,b)=>String(b.time).localeCompare(String(a.time)));
  const mocks=rs.map((r,idx)=>Object.assign({_idx:idx},r)).filter(r=>r.sid===sid).sort((a,b)=>String(b.time).localeCompare(String(a.time)));
  const pa=practiceAccOf(practice), ma=mockAccOf(mocks);
  let h='<div class="hist-tabs">'+sids.map(x=>'<button class="hist-tab'+(x===sid?' on':'')+'" onclick="histSetSid(\''+x+'\')">'+esc((SUBJ[x]||{}).short||x)+'</button>').join('')+'</div>';
  h+='<div class="hist-kind-tabs">'+
    '<button class="hk-tab'+(HIST_UI.kind==='practice'?' on':'')+'" onclick="histSetKind(\'practice\')">📝 刷题 <b>'+practice.length+'</b> 套 · 正确率 '+(pa.total?pa.acc+'%':'—')+'</button>'+
    '<button class="hk-tab'+(HIST_UI.kind==='mock'?' on':'')+'" onclick="histSetKind(\'mock\')">⏱️ 模拟卷 <b>'+mocks.length+'</b> 场 · 正确率 '+(ma.total?ma.acc+'%':'—')+'</button></div>';
  if(HIST_UI.kind==='practice'){
    if(!practice.length) h+='<div class="empty">这一科还没有刷题记录。做完一套普通卷交卷后会出现在这里。</div>';
    else{
      h+='<div class="hist-summary">刷题 <b>'+practice.length+'</b> 套 · 已判分 '+pa.total+' 题 · 答对 '+pa.right+' 题 · 正确率 <b>'+pa.acc+'%</b></div>';
      h+=historyListHTML(practice,'hist');
    }
  }else{
    if(!mocks.length) h+='<div class="empty">这一科还没有模拟卷成绩。去「模拟考场」完成一场计时考试后会出现在这里。</div>';
    else{
      h+='<div class="hist-summary">模拟卷 <b>'+mocks.length+'</b> 场 · 已判分 '+ma.total+' 题 · 答对 '+ma.right+' 题 · 正确率 <b>'+ma.acc+'%</b>（不计入等级与刷题正确率）</div>';
      h+='<div class="hist-list">'+mocks.map(r=>{
        const wrongs=(r.wrongList||[]).length;
        return '<details class="rec"><summary><span class="badge '+r.sid+'">'+shortName(r.sid)+'</span> 模拟卷 · <b class="sc">'+r.pct+'%</b>（'+r.total+'/'+r.full+' 分）· '+esc(r.time)+' <span class="rec-w">错 '+wrongs+' 题</span></summary>'+
          '<div class="rec-body"><div class="rec-meta">用时 '+Number(r.usedMin||0)+' 分钟 · '+(r.auto?'到点自动交卷':'手动交卷')+' · 得分率 '+r.pct+'%'+
          ' <button class="btn btn-mini" style="margin-left:8px" onclick="mockShowResult('+r._idx+')">📋 成绩单</button>'+
          ' <button class="btn btn-mini btn-ghost" onclick="histDelMock('+r._idx+')">🗑 删除</button></div></div></details>';
      }).join('')+'</div>';
    }
  }
  box.innerHTML=h;
}
function histSetSid(sid){ HIST_UI.sid=sid; renderHistory(); }
function histSetKind(k){ HIST_UI.kind=k; renderHistory(); }
function histDelMock(idx){
  if(!confirm('删除这条模拟考成绩记录？')) return;
  const rs=mockResults(); if(idx<0||idx>=rs.length) return;
  rs.splice(idx,1); jset(LS_MOCK_RESULT,rs); renderHistory(); renderMock();
  try{ pushSync(true); }catch(e){}
}
function histToggleAll(btn){
  const box=btn.nextElementSibling; if(!box) return;
  const open=box.style.display!=='none';
  box.style.display=open?'none':'block';
  btn.textContent=open?'📄 回看本套全部题目与我当时的作答':'📂 收起全部答题';
}
/* ================= 错题本：按科目分类 + 按知识点记忆 =================
   错次不写在错题本里当唯一依据：做题记录 fx_log 在云端是「按轮次合并」的，
   两台设备各做的卷子都留着，所以从它回算「同一题一共错过几次 / 第几套错过 /
   连续做对几次」最准，也天然兼容旧版错题本（同一题只留最后一次）和多设备同步。 */
function wrongLogStats(){
  // 兼容导出：按最新规则（做对即抵消）统计还在错题本里的题
  const m={};
  subjIds().forEach(sid=>{
    const mp=computeWrongMap(sid);
    Object.keys(mp).forEach(id=>{
      const o=mp[id];
      m[sid+'|'+id]={times:o.times||1,streak:0,lastWrong:o.lastWrong||o.time||'',
        lastRight:'',rounds:o.round?[String(o.round)]:[]};
    });
  });
  return m;
}
function bankIndexOf(sid){
  const idx={}, b=bankOf(sid)||{sections:[]};
  (b.sections||[]).forEach(s=>(s.questions||[]).forEach(q=>{ const id=uid(q); if(id) idx[id]=q; }));
  return idx;
}
/* 错题条目：当前还错的题（做对即从错题本抵消删除，再错重新收录），
   并用题库补齐选项 / 正确答案 / 解析 / 出处，选择题也能直接看到题目和正确选项原文。 */
function wrongItemsOf(sid,stats){
  const map=computeWrongMap(sid), idx=bankIndexOf(sid);
  return Object.values(map).map(it=>{
    const bq=idx[it.id]||{};
    return Object.assign({},it,{
      kp:it.kp||bq.kp||'综合',src:it.src||bq.src||'复习资料',
      ans:(it.ans||bq.ans||''),explain:(it.explain||bq.explain||''),
      options:(it.options&&it.options.length?it.options:(bq.options||[])),
      type:it.type||bq.type||'',
      cleared:false,streak:0
    });
  });
}
// 错题本真实条数（只算还能在剩余做题记录里找到作答的题），角标与空态判断都用它
function wrongCount(){
  const stats=wrongLogStats(); let n=0;
  subjIds().forEach(sid=>{ n+=wrongItemsOf(sid,stats).length; });
  return n;
}
function choiceOptText(options,keys){
  const mp={}; (options||[]).forEach(o=>{ mp[String(o.k).toUpperCase()]=o.t; });
  const ks=String(keys==null?'':keys).toUpperCase().replace(/[^A-Z]/g,'').split('');
  return ks.map(k=>k+(mp[k]!==undefined?'．'+mp[k]:'')).join('　');
}
function wrongMemo(it){
  const clean=s=>String(s==null?'':s).replace(/<[^>]+>/g,'').replace(/&nbsp;/g,' ').replace(/&amp;/g,'&').trim();
  const opts=it.options||[];
  const isChoice=(it.type==='single'||it.type==='multiple')&&opts.length;
  const a=clean(it.ans);
  const ansTxt=isChoice?(choiceOptText(opts,it.ans)||a):a;
  const e=clean(it.explain).replace(/^正确答案\s*[:：]\s*/,'').replace(/^答案\s*[:：]\s*/,'');
  const eUseful=e&&e.length>2&&!/^[A-D][。.、]?$/i.test(e);
  if(ansTxt) return '✅ 正确答案：'+ansTxt+(eUseful?'　'+e:'');
  if(eUseful) return e;
  if(a&&a.length>1&&!/^[A-D]{1,4}$/i.test(a)) return '正确答案：'+a;
  return '';
}
function safeRich(s){
  // 保留 pre：题库解析里的代码块是 <pre><code>，过滤掉 pre 会让代码挤成内联紫字
  return String(s==null?'':s).replace(/<(?!\/?(?:b|strong|i|em|br|p|ul|ol|li|code|span|pre)\b)[^>]*>/gi,'');
}
const WRONG_UI={sid:null,scope:'todo',hidden:{},groups:[]};
function wrongSetSid(sid){ WRONG_UI.sid=sid; WRONG_UI.hidden={}; renderWrongPanel(); }
function wrongSetScope(s){ WRONG_UI.scope=s; WRONG_UI.hidden={}; renderWrongPanel(); }
function wrongHideMemo(i){ WRONG_UI.hidden[i]=!WRONG_UI.hidden[i]; renderWrongPanel(); }
function wrongDrillGroup(i){ const g=WRONG_UI.groups[i]; if(g) drillOne(g.sid,g.kp,g.type); }

function renderWrongPanel(){
  const box=document.getElementById('wrong-box'); if(!box) return;
  const stats=wrongLogStats(), all={};
  subjIds().forEach(sid=>{ const its=wrongItemsOf(sid,stats); if(its.length) all[sid]=its; });
  const sids=Object.keys(all);
  if(!sids.length){ box.innerHTML='<div class="empty">错题本为空。交卷后答错的题会自动收录；之后在套卷、通刷客观题、错题巩固里做对一次，就会自动从错题本抵消删除，再做错又会重新收录。</div>'; return; }
  if(!WRONG_UI.sid||!all[WRONG_UI.sid]) WRONG_UI.sid=sids[0];
  if(WRONG_UI.scope==='done') WRONG_UI.scope='todo';
  const sid=WRONG_UI.sid;
  const whole=sids.reduce((a,s)=>a.concat(all[s]),[]);
  const hotAll=whole.filter(it=>it.times>=2).length;
  const kpAll=new Set(whole.map(it=>it.sid+'|'+it.kp)).size;

  // 顶部：总览 + 说明 + 筛选
  let h='<div class="w-stat">当前错题 <b>'+whole.length+'</b> 条 · <span class="red">🔴 反复错 <b>'+hotAll+'</b> 条</span> · 知识点 <b>'+kpAll+'</b> 个</div>'+
    '<div class="w-note">📌 错题本只留<b>现在还没掌握</b>的题：在套卷、通刷客观题或错题巩固里<b>做对一次就自动抵消（删除）</b>；之后<b>再做错会重新收录</b>。选择题展开即可看到完整题目、全部选项和正确选项原文，不用再猜字母。<br>✋ 上方科目标签切换查看其它科目；想回看<b>答过的所有题（含答对的）</b>，去「做题记录」点开对应套卷。</div>';
  const cur=all[sid], cntTodo=cur.length, cntHot=cur.filter(it=>it.times>=2).length;
  const scopes=[['todo','待攻克 '+cntTodo,''],['hot','🔴 反复错 '+cntHot,'hot'],['all','全部 '+cur.length,'']];
  h+='<div class="w-scope">'+scopes.map(s=>'<button class="'+(WRONG_UI.scope===s[0]?'on ':'')+s[2]+'" onclick="wrongSetScope(\''+s[0]+'\')">'+s[1]+'</button>').join('')+'</div>';
  // 科目 tab（只列有错题的科目）
  h+='<div class="w-tabs">'+sids.map(s=>{
    const n=all[s].length, hn=all[s].filter(it=>it.times>=2).length;
    const short=((SUBJ[s]||{}).short)||s;
    return '<button class="w-tab'+(s===sid?' on':'')+'" onclick="wrongSetSid(\''+s+'\')">'+esc(short)+' <em>'+n+(hn?' · 🔴'+hn:'')+'</em></button>';
  }).join('')+'</div>';

  let list=cur;
  if(WRONG_UI.scope==='hot') list=cur.filter(it=>it.times>=2);
  if(!list.length){ box.innerHTML=h+'<div class="empty">这一栏暂时没有题目 🙌<br><span style="font-size:11px">做错的题会留在这里；做对一次自动抵消删除，再错会重新收录。</span></div>'; return; }

  // 按知识点聚合成记忆卡：累计错次多的排最前
  const groups={};
  list.forEach(it=>{ const k=it.kp||'综合'; if(!groups[k]) groups[k]={kp:k,items:[],times:0,src:''};
    groups[k].items.push(it); groups[k].times+=it.times; if(!groups[k].src&&it.src) groups[k].src=it.src; });
  const gs=Object.values(groups).sort((a,b)=>b.times-a.times||b.items.length-a.items.length);
  WRONG_UI.groups=gs.map(g=>{
    const tc={}; g.items.forEach(it=>{ if(it&&it.type) tc[it.type]=(tc[it.type]||0)+1; });
    const ty=Object.keys(tc).sort((a,b)=>tc[b]-tc[a])[0]||'';
    return {sid,kp:g.kp,type:ty};
  });
  h+='<div class="w-list">';
  gs.forEach((g,gi)=>{
    const hot=g.items.some(it=>it.times>=2), stubborn=g.items.some(it=>it.times>=3);
    const cls=stubborn?' stubborn':(hot?' hot':'');
    const sum=g.items.reduce((a,it)=>a+it.times,0);
    const cntCls=stubborn?'deep':(hot?'red':'');
    // 记忆要点：直接给正确选项原文/答案（选择题不再只有字母），最多 2 条
    let memos=Array.from(new Set(g.items.slice().sort((a,b)=>b.times-a.times).map(wrongMemo).filter(Boolean))).slice(0,2);
    const memoHtml=memos.length?memos.map((x,i)=>'<div class="mm"><b>'+(i+1)+'.</b> '+esc(x.length>200?x.slice(0,200)+'…':x)+'</div>').join(''):
      '<div class="mm">展开下方题目查看完整题干、选项与正确答案。</div>';
    const hid=!!WRONG_UI.hidden[gi];
    h+='<div class="w-card'+cls+'">'+
      '<div class="w-kp-head"><div class="w-kp-name">🎯 '+esc(g.kp)+'</div><span class="w-cnt '+cntCls+'">累计错 '+sum+' 次</span></div>'+
      '<div class="w-src">📚 '+esc(g.src||'复习资料')+' · '+g.items.length+' 道题</div>'+
      '<div class="w-memo"><div class="w-memo-lb">💡 这样记（先看这里，再看下面的题）</div>'+
        '<div class="w-memo-tx'+(hid?' hide':'')+'"'+(hid?' onclick="wrongHideMemo('+gi+')"':'')+'>'+memoHtml+'</div>'+
        '<button class="w-hide" onclick="wrongHideMemo('+gi+')">'+(hid?'👁 我回忆好了，显示答案':'🙈 遮住自测（先自己回忆）')+'</button></div>'+
      '<div class="w-qs">';
    g.items.slice().sort((a,b)=>b.times-a.times||String(b.lastWrong).localeCompare(String(a.lastWrong))).forEach(it=>{
      const t=it.times, qcls=t>=3?' stubborn':(t>=2?' hot':'');
      const tag=(t>=3?('🔥 顽固 · 错 '+t+' 次'):(t>=2?('🔴 反复错 '+t+' 次'):'错 1 次'));
      const uaRaw=Array.isArray(it.userAns)?it.userAns.join(''):(it.userAns||'');
      const opts=it.options||[];
      const isChoice=(it.type==='single'||it.type==='multiple')&&opts.length;
      const ua=isChoice&&/[A-Za-z]/.test(uaRaw)?choiceOptText(opts,uaRaw):(uaRaw||'（空）');
      const ansShow=isChoice?(choiceOptText(opts,it.ans)||it.ans||'见解析'):(it.ans||'见解析');
      let optHtml='';
      if(isChoice){
        const ansSet=String(it.ans||'').toUpperCase().replace(/[^A-Z]/g,'').split('');
        const mySet=String(uaRaw).toUpperCase().replace(/[^A-Z]/g,'').split('');
        optHtml='<div class="w-opts">'+opts.map(o=>{
          const k=String(o.k).toUpperCase();
          const isAns=ansSet.indexOf(k)>=0, isMine=mySet.indexOf(k)>=0;
          return '<div class="w-opt'+(isAns?' correct':'')+(isMine&&!isAns?' mine':'')+'"><b>'+esc(o.k)+'.</b> <span>'+esc(o.t||'')+'</span>'+
            (isAns?'<span class="w-opt-tag ok">✅ 正确答案</span>':'')+(isMine?'<span class="w-opt-tag my">你的作答</span>':'')+'</div>';
        }).join('')+'</div>';
      }
      const cl=it.checklist||[];
      const eTxt=String(it.explain||'').replace(/<[^>]+>/g,'').trim();
      const eUseful=eTxt&&eTxt.length>2&&!/^[A-D][。.、]?$/i.test(eTxt);
      h+='<details class="w-q'+qcls+'"><summary><span class="w-tag">'+tag+'</span><span>'+esc(qtext(it).slice(0,110))+'</span></summary>'+
        '<div class="w-q-body">'+
        (it.rounds&&it.rounds.length>1?'<div class="wr">📅 第 <b>'+esc(it.rounds.join('、'))+'</b> 套卷都错过这道题</div>':'')+
        '<div class="wr w-q-full"><div class="w-q-stem">'+stemHTML(it)+'</div></div>'+
        optHtml+
        '<div class="wr">你的作答：<b>'+esc(ua)+'</b>　正确答案：<span class="ok">'+esc(ansShow)+'</span></div>'+
        '<div class="wr">考点：'+esc(it.kp)+' · 📚 '+esc(it.src||'复习资料')+(cl.length?' · 自查清单第 '+cl.join('、')+' 条':'')+'</div>'+
        (eUseful?'<div class="wr">解析：'+richTextHTML(safeRich(it.explain))+'</div>':'')+
        '</div></details>';
    });
    h+='</div><button class="w-drill" onclick="wrongDrillGroup('+gi+')">🎯 针对「'+esc(g.kp)+'」抽变式题再考</button></div>';
  });
  box.innerHTML=h+'</div>';
}
function drillOne(sid,kp,type){ const target=pickTargetOpenType(sid,type,[kp]); if(!confirm('针对「'+kp+'」，只围绕「'+typeNameOf(sid,target)+'」这一个题型让 AI 现场编开放题变式题再练？（需联网，未配置 AI 则用题库预置变式题）')) return; aiVariantDrill(sid,'drill',[kp],target); }

/* ---------------- 考试安排弹窗（每科独立） ---------------- */
function openExamCfg(){
  const box=document.getElementById('cfg-modal');
  let rows='';
  subjIds().forEach(sid=>{ const c=getExamCfg(sid);
    rows+='<div class="exam-row"><div class="er-name">'+esc(SUBJ[sid].short||SUBJ[sid].name)+'</div>'+
      '<div class="er-fields"><input type="text" id="ex-name-'+sid+'" placeholder="考试名称" value="'+esc(c.name||'')+'">'+
      '<input type="date" id="ex-date-'+sid+'" value="'+esc(c.examDate||'')+'"></div></div>';
  });
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal"><h3>🎯 各科考试安排</h3>'+
    '<div class="modal-hint">这里<b>仅用于设置每科的考试时间</b>（显示考试倒计时、最近考试提醒），不会决定或覆盖每日任务。每日任务请到「每日任务」页自己添加内容和勾选完成。</div>'+
    rows+'<div class="modal-btns"><button class="btn btn-ghost" onclick="closeCfg()">取消</button><button class="btn btn-primary" onclick="saveExamCfgAll()">保存考试时间</button></div></div></div>';
  box.style.display='block';
}
function closeCfg(){ document.getElementById('cfg-modal').style.display='none'; }
function saveExamCfgAll(){
  subjIds().forEach(sid=>{
    const name=(document.getElementById('ex-name-'+sid)||{}).value||'';
    const date=(document.getElementById('ex-date-'+sid)||{}).value||'';
    const old=getExamCfg(sid);
    // 只更新考试名称与时间；旧的每日目标/套数字段原样保留，不再参与每日任务
    saveExamCfg(sid,Object.assign({},old,{name:String(name||'').trim()||(SUBJ[sid].short+'期末考'),examDate:date||''}));
  });
  closeCfg(); renderAllPanels();
}
// 保留旧 openCfg 兼容
function openCfg(){ openExamCfg(); }
function saveCfg(){ saveExamCfgAll(); }

/* ---------------- 科目管理 + 自动生成题库 ---------------- */
function genId(){ let i=1; while(('s'+i) in SUBJ) i++; return 's'+i; }
function openSubjectMgr(){
  const box=document.getElementById('mgr-modal'); if(!box) return;
  let rows='';
  subjIds().forEach(sid=>{
    const cnt=(bankOf(sid).sections||[]).reduce((a,s)=>a+(s.questions||[]).length,0);
    const ex=getExamCfg(sid);
    rows+='<div class="mgr-row"><div class="mgr-info"><b>'+esc(SUBJ[sid].name)+'</b><div class="mgr-sub">'+cnt+' 题 · '+(ex.examDate?'考期 '+esc(ex.examDate):'未设考试')+'</div></div>'+
      '<button class="btn btn-mini" onclick="openExamCfg()">考试</button>'+
      (sid in BANK_SEED?'<span class="mgr-seed">内置</span>':'')+
      '<button class="btn btn-mini danger" onclick="removeSubject(\''+sid+'\')">移除</button></div>';
  });
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeMgr()"><div class="modal wide"><h3>⚙️ 科目管理</h3>'+
    '<div class="modal-hint">当前 '+subjIds().length+' 科。「我的科目」可以自己添加或从下面的公共科目里选；不需要的科目可随时移除。</div>'+
    '<div class="mgr-list">'+rows+'</div>'+
    '<div class="mgr-add"><div class="mgr-add-title">＋ 添加我自己的科目</div>'+
      '<label>科目名称<input id="ns-name" type="text" placeholder="如：数据结构"></label>'+
      '<label>简短名称<input id="ns-short" type="text" placeholder="如：数据结构"></label>'+
      '<label>复习资料（上传文档 或 粘贴文本）'+
        '<span class="doc-upload"><input id="doc-file" type="file" accept=".docx,.pdf,.txt,.md" style="display:none">'+
        '<button type="button" class="btn btn-ghost" style="width:100%;margin-top:5px" onclick="document.getElementById(\'doc-file\').click()">📄 上传文档（docx / pdf / txt / md）</button></span>'+
        '<span id="doc-hint" class="modal-hint" style="display:block;margin-top:5px">上传后自动解析文字，或直接在下方粘贴。</span>'+
        '<textarea id="ns-text" rows="6" placeholder="粘贴该科目的复习资料，如：概念定义、知识点、简答题要点、公式等。系统会自动解析并生成练习题。"></textarea></label>'+
      '<div class="modal-hint">自己添加的科目只有你自己能看到。按段落/换行拆分知识点 → 自动生成单选、填空、判断、简答四类题（含答案解析与出处，均来自你的资料）。</div>'+
      '<button class="btn btn-primary" style="width:100%;margin-top:12px" onclick="addSubject()">✨ 添加科目并生成练习题</button></div>'+
    '<div style="margin-top:16px;padding:14px;background:var(--c1l);border-radius:12px">'+
      '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px">'+
        '<div style="font-size:13px;font-weight:800">📚 公共科目 · 管理员共享</div>'+
        '<button class="btn btn-mini" onclick="loadGlobalMaterialsForImport()">刷新</button></div>'+
      '<div class="modal-hint" style="margin:6px 0 8px">管理员添加的科目都在这里。需要的点「需要」才会生成练习题；不需要的保持「＋ 需要」或点「不需要」移除，不占空间、不生成题目。</div>'+
      '<div id="global-mat-list" class="modal-hint" style="max-height:220px;overflow:auto">加载中…</div></div>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="closeMgr()">关闭</button></div></div></div>';
  box.style.display='block';
  loadGlobalMaterialsForImport();
}
/* 用户在科目管理里勾选「需要 / 不需要」管理员共享的课程资料。
   需要的课程才生成题库与练题数据；不需要的完全不生成。 */
function matMap(){ return jget('fx_mat_map',{})||{}; }
function matSaveMap(m){ jset('fx_mat_map',m); }
function matJoinedSid(id){
  const map=matMap(), sid=map[id];
  return (sid&&(sid in SUBJ))?sid:'';
}
var _userMats=[];
/* 管理员共享的科目里，找出当前用户「已需要」的 sid：
   1) 之前绑定过的映射；2) 同名科目已在「我的科目」里（含默认 4 科）也视为已需要 */
function matSidOf(m){
  const map=matMap();
  if(map[m.id]&&(map[m.id] in SUBJ)) return map[m.id];
  const hit=Object.keys(SUBJ).find(k=>SUBJ[k].name===m.name);
  if(hit){ map[m.id]=hit; matSaveMap(map); return hit; }
  return '';
}
function loadGlobalMaterialsForImport(){
  const el=document.getElementById('global-mat-list'); if(!el) return;
  if(!AUTH_USER){ el.textContent='登录后可选择科目。'; return; }
  adFetch('./api/materials').then(j=>{
    if(!j||!j.ok||!j.materials){ el.textContent='公共科目加载失败，请稍后重试'; return; }
    _userMats=j.materials;
    if(!j.materials.length){ el.textContent='管理员还没有添加公共科目。'; return; }
    el.innerHTML=j.materials.map(m=>{
      const sid=matSidOf(m);
      const cnt=sid?(bankOf(sid).sections||[]).reduce((a,s)=>a+(s.questions||[]).length,0):0;
      return '<div style="display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--line)">'+
        '<div style="flex:1;min-width:0">'+
          '<div style="font-size:13px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">📘 '+esc(m.name)+'</div>'+
          '<div style="font-size:11px;color:#98a2b3;margin-top:2px">'+(m.chars||0)+' 字'+
            (sid?' · 已添加 · 共 '+cnt+' 道题':' · 未添加')+'</div></div>'+
        (sid
          ? '<button class="btn btn-mini" style="white-space:nowrap;background:#dcfce7;color:#15803d;border-color:#bbf7d0" onclick="matLeave(\''+esc(m.id)+'\')">✓ 需要 · 移除</button>'
          : '<button class="btn btn-mini" style="white-space:nowrap" onclick="matJoin(\''+esc(m.id)+'\')">＋ 需要</button>')+
        '</div>';
    }).join('');
  }).catch(()=>{ el.textContent='公共科目加载失败，请稍后重试'; });
}
/* 用户点「需要」：已有同名科目直接绑定；之前移除过的内置科目直接恢复；否则按资料生成新科目 */
function matJoin(id){
  adFetch('./api/materials').then(j=>{
    const m=(j&&j.materials||[]).find(x=>x.id===id);
    if(!m){ adToast&&adToast('科目不存在，请刷新后重试'); return; }
    const map=matMap();
    const exist=Object.keys(SUBJ).find(k=>SUBJ[k].name===m.name);
    if(exist){ map[id]=exist; matSaveMap(map); loadGlobalMaterialsForImport(); adToast&&adToast('「'+m.name+'」已在你的科目里'); return; }
    // 之前选过「不需要」的内置科目：恢复原科目（题库是内置的，不必重新生成）
    const seedSid=Object.keys(DEFAULT_SUBJ).find(k=>DEFAULT_SUBJ[k].name===m.name);
    if(seedSid){
      unmarkSubjRemoved(seedSid);
      const subj=getSubjects();
      subj[seedSid]=Object.assign({},DEFAULT_SUBJ[seedSid]);
      saveSubjects(subj); refreshSUBJ();
      map[id]=seedSid; matSaveMap(map);
      buildSubjectDOM(); initState(); renderAllPanels();
      loadGlobalMaterialsForImport();
      const n=(bankOf(seedSid).sections||[]).reduce((a,s)=>a+(s.questions||[]).length,0);
      adToast&&adToast('已添加「'+m.name+'」，共 '+n+' 道练习题');
      return;
    }
    if((m.text||'').length<20){ adToast&&adToast('这份资料内容太少，无法生成题目'); return; }
    const bank=autoGenBank(m.text,m.name);
    if(!bank||!bank.sections||!bank.sections.length){ adToast&&adToast('没能从资料里解析出知识点，请换一份资料'); return; }
    const sid=genId();
    const subj=getSubjects(), colors=['c1','c2','c3','c4'];
    subj[sid]={name:m.name,short:((m.short||m.name||'').slice(0,6)),c:colors[subjIds().length%4]};
    saveSubjects(subj); refreshSUBJ();
    jset('fx_bank_'+sid,bank);
    jset('fx_cfg_'+sid,bank.sections.map(s=>({type:s.type,name:s.name,count:s.questions.length,per:s.per})));
    jset('fx_review_'+sid,m.text);
    map[id]=sid; matSaveMap(map);
    const n=bank.sections.reduce((a,s)=>a+s.questions.length,0);
    buildSubjectDOM(); initState(); renderAllPanels();
    loadGlobalMaterialsForImport();
    adToast&&adToast('已添加「'+m.name+'」，生成 '+n+' 道练习题');
  }).catch(()=>{ adToast&&adToast('网络异常，请稍后重试'); });
}
/* 把某个科目从当前账号彻底移除（题库缓存、记录、错题一并清理，云端记录加墓碑） */
function purgeSubject(sid){
  const subj=getSubjects(); delete subj[sid]; saveSubjects(subj); refreshSUBJ();
  ['fx_bank_','fx_cfg_','fx_review_','fx_cur_','fx_scope_','fx_sweep_','fx_origin_','fx_reinf_','fx_heat_scope_']
    .forEach(k=>localStorage.removeItem(k+sid));
  const log=jget(LS.log,{}); addTombstones((log[sid]||[]).map(r=>delTombKey(sid,r))); delete log[sid]; jset(LS.log,log);
  const w=jget(LS.wrong,{}); delete w[sid]; jset(LS.wrong,w);
  buildSubjectDOM(); initState(); renderAllPanels();
}
function matLeave(id){
  const m=(_userMats||[]).find(x=>x.id===id)||{id:id,name:''};
  const map=matMap();
  const sid=matSidOf(m)||matMap()[id]||'';
  if(!sid||!(sid in SUBJ)){
    delete map[id]; matSaveMap(map); loadGlobalMaterialsForImport();
    adToast&&adToast('已设为不需要，不会生成练习'); return;
  }
  const name=SUBJ[sid].name;
  if(!confirm('不再练「'+name+'」？该科目的题库、做题记录会从你的账号移除，之后可在「公共科目」里重新添加。')) return;
  delete map[id]; matSaveMap(map);
  if(sid in BANK_SEED) markSubjRemoved(sid);   // 内置科目：记住「不需要」，不再自动补回
  purgeSubject(sid);
  loadGlobalMaterialsForImport();
  adToast&&adToast('已移除「'+name+'」，不会再生成该科目的练习');
}
/* 兼容旧入口 */
function importGlobalMaterial(id){ matJoin(id); }
function closeMgr(){ const b=document.getElementById('mgr-modal'); if(b) b.style.display='none'; }

/* ---------------- AI 阅卷设置 ---------------- */
function openAISettings(){
  const box=document.getElementById('cfg-modal'); if(!box) return;
  const c=getAI();
  const presets=AI_PRESETS.map((p,i)=>'<option value="'+i+'">'+esc(p.name)+'</option>').join('');
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal wide"><h3>🤖 AI 阅卷设置</h3>'+
    '<div class="modal-hint">用于代码/手写照片自动判分。填一个支持图片输入的 OpenAI 兼容模型接口。<b>配置只保存在当前账号的本机浏览器里，退出登录或重新登录都会保留，无需重复填写</b>；不会上传云端，换设备 / 换账号需各自填写。</div>'+
    '<label>快速选择服务商<select id="ai-preset" onchange="applyAIPreset()" style="width:100%;border:1px solid var(--line);border-radius:9px;padding:10px;font-size:14px;margin-top:5px"><option value="">— 自定义 / 请选择 —</option>'+presets+'</select></label>'+
    '<label>接口地址（API Base URL）<input id="ai-endpoint" value="'+esc(c.endpoint)+'" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1"></label>'+
    '<label>模型名<input id="ai-model" value="'+esc(c.model)+'" placeholder="qwen-vl-max-latest"></label>'+
    '<label>API Key<input id="ai-apikey" type="password" value="'+esc(c.apikey)+'" placeholder="sk-..."></label>'+
    '<div class="modal-hint">支持视觉的模型推荐：通义 qwen-vl-max-latest、豆包 doubao-1.5-vision-pro、智谱 glm-4v-plus、OpenAI gpt-4o 等。接口地址填到 /v1 即可，系统自动补 /chat/completions。</div>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="clearAISettings()">清空本账号配置</button><button class="btn btn-ghost" onclick="closeCfg()">取消</button><button class="btn btn-primary" onclick="saveAISettings()">保存设置</button></div></div></div>';
  box.style.display='block';
}
function applyAIPreset(){
  const sel=document.getElementById('ai-preset'); if(!sel||sel.value==='') return;
  const p=AI_PRESETS[+sel.value]; if(!p) return;
  document.getElementById('ai-endpoint').value=p.endpoint;
  document.getElementById('ai-model').value=p.model;
}
function saveAISettings(){
  const endpoint=(document.getElementById('ai-endpoint')||{}).value.trim();
  const model=(document.getElementById('ai-model')||{}).value.trim();
  const apikey=(document.getElementById('ai-apikey')||{}).value.trim();
  if(!endpoint||!model||!apikey){ alert('接口地址、模型名、API Key 都要填写'); return; }
  saveAI({endpoint,model,apikey});
  closeCfg();
  alert('AI 阅卷设置已保存，之后退出再登录也会自动记住，无需重新填写。现在可在主观题处拍照上传并点「AI 判分」。');
}
function openHelp(){
  const box=document.getElementById('cfg-modal'); if(!box) return;
  const ky=(jget('fx_board','final')==='kaoyan');
  let body;
  if(ky){
    body='<b>① 背单词</b><br>底部「背单词」进入，选择四级 / 六级 / 考研词库并设置每日目标；翻卡后按「认识 / 模糊 / 不认识」自评，系统按艾宾浩斯遗忘曲线安排复习。<br><br>'+
      '<b>② 板块扩展</b><br>后续会加入专业课学习、考研计划与倒计时，加入后自动出现在考研首页与底部导航，不影响期末复习板块。<br><br>'+
      '<b>③ 板块切换</b><br>顶部「期末复习 / 考研」切换条，或展开右上角三条杠菜单都能切；两个板块页面与数据相互独立。<br><br>'+
      '<b>④ 放到手机桌面</b><br>用手机浏览器打开本页 → 菜单「添加到主屏幕」/「安装应用」，即可从桌面「考试复习工作台」打开。<br><br>'+
      '<b>数据说明</b><br>背单词进度、做题记录等保存在本机浏览器，不跨设备同步。';
  }else{
    body='<b>① 每日练习</b><br>每科独立考试时间和每日目标题数（可在「设置考试 / 每日题数」里手改，留空则按剩余天数自动推荐 12/20/30/40 题），首页可查看进度、熟练度、倒计时。<br><br>'+
      '<b>② 三级难度</b><br>初次练习 L1 只用题库基础题（不含变式）；分数提高后自动混入「换汤不换药」变体题。<br><br>'+
      '<b>📌 题目来源</b><br>Spark / 神经网络约八成题目逐字取自你资料库的试卷与习题；大数据采集学科的题是按《期末复习提纲》知识点和考前自查清单编写的（原资料本身是提纲，没有现成选择题）。全部考点均来自你的资料，未引入资料外内容。<br><br>'+
      '<b>🚀 通刷客观题 + 错题巩固（建议先做）</b><br>做题页顶部「通刷客观题」：把这一科的<b>所有选择题 + 判断题</b>按原题逐道过一遍，一屏一题，选完立刻判分、显示正确答案和解析。「全部通刷 / 错题巩固」两个子标签可切换：<b>错题巩固</b>自动把通刷里做错的题单独拿出来再练，<b>连续答对 2 次才攻克移出，中途答错次数归零</b>，直到全部连对 2 次。进度按科单独保存、刷新不丢，可「跳到未攻克 / 再做一次 / 重置」。这是<b>引导模式，不强制</b>：不影响套卷成绩、每日任务和卷号，随时能切回套卷考。首页每科也有「🔁 巩固错题」快捷入口。<br><br>'+
      '<b>🎯 刷题范围（每科单独选，三科通用）</b><br>做题页顶部四档：<b>通刷客观题</b>／<b>整体刷</b>（整卷）／<b>只刷主观题</b>（选择+判断，机器判分）／<b>只刷开放题</b>（填空/简答/思考/综合/编程）。首页每科还有「🎯 通刷客观题 / ✍️ 刷主观题 / 📖 刷开放题 / 🎲 整体刷」快捷入口，点了直接进。<br><b>学习路线</b>：先刷各科主观题（这里指选择/判断题，机器判分），<b>同一道题至少做 2 遍（累计作答 2 次）且累计正确率 ≥80%</b>，才解锁「只刷开放题」；没达标时按钮带 🔒，点它会告诉你还差几道、正确率差多少。删掉做题记录后进度自动回退、重新锁定。<b>单刷某一范围时卷面满分按该部分累加（可能不足 100），等级和最高分改按「得分率」算</b>，不会被低分卷拉低等级。<br><br>'+
      '<b>🔀 选项乱序 + 开放题变式</b><br>选择/判断题永远只做资料库原题，但<b>选项顺序每次随机重排，正确答案字母也跟着变</b>（题干和知识点不变），防止死记字母位置。<b>开放题</b>的「换汤不换药」变式题始终开放、无需刷满遍数，按客观题累计正确率决定变式比例（正确率越高，变式越多）；原题练习遍数仅作参考。<br><br>'+
      '<b>⑥ 六大拓展功能</b><br>'+
      '<b>🚀 每日冲刺计划</b>：菜单进入，按各科考试剩余天数自动分摊出今日任务清单（通刷 / 巩固 / 主观题 / 套卷），点一下勾选完成，进度实时；顶部列出所有考试倒计时。<br>'+
      '<b>⏱️ 模拟考场</b>：选科目 + 时长（30/60/90 分钟）进入全真计时，交卷前答案解析保持锁定，到点自动交卷；考后出成绩单（各题型得分、用时、正确率、错题清单）。<br>'+
      '<b>📋 学习报告</b>：按周汇总做题数、正确率、专注时长、攻克错题、薄弱知识点和下周建议，可复制文字版分享。<br>'+
      '<b>🏆 成就徽章</b>：首次通关、连对 10 题、连续学习 7 天、单科正确率 90% 等 12 枚徽章，达成自动解锁；首页看连续打卡天数。<br>'+
      '<b>🔔 复习提醒</b>：在冲刺计划页设定每天提醒时间并允许通知，到点弹本地提醒（需保持 App 打开或已添加到桌面）。<br>'+
      '<b>📊 看板升级</b>：统计页新增正确率趋势折线、各题型掌握雷达图、番茄钟热力图（近 12 周绿点）。<br><br>'+
      '<b>③ 拍照判分</b><br>主观/编程题下方拍照或上传手写代码照片 → 点「AI 判分」（需先在「AI 阅卷设置」填模型接口）。也可对照答案手动自评。<br><br>'+
      '<b>④ 添加科目</b><br>右上角三条杠 →「科目管理」→ 上传 docx/pdf/txt 文档或粘贴资料，自动生成新科目练习题。<br><br>'+
      '<b>⑤ 放到手机桌面</b><br>用手机浏览器打开本页 → 菜单「添加到主屏幕」/「安装应用」，即可像 App 一样从桌面「考试复习工作台」打开。<br><br>'+
      '<b>数据说明</b><br>做题记录、错题、熟练度、冲刺清单、模考成绩、成就等保存在本机浏览器，通过同一分享链接跨设备同步。';
  }
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal wide"><h3>📖 使用说明 · '+(ky?'考研板块':'期末复习板块')+'</h3>'+
    '<div style="font-size:13px;line-height:1.9">'+body+'</div>'+
    '<div class="modal-btns"><button class="btn btn-primary" onclick="closeCfg()">知道了</button></div></div></div>';
  box.style.display='block';
}
// PWA 安装引导
let deferredPrompt=null;
window.addEventListener('beforeinstallprompt',e=>{ e.preventDefault(); deferredPrompt=e; const b=document.getElementById('install-btn'); if(b) b.style.display='inline-flex'; });
function browserName(){
  const u=String(navigator.userAgent||'').toLowerCase();
  if(/micromessenger/.test(u)) return '微信内置浏览器';
  if(/baiduboxapp|baidubrowser|bdapps/.test(u)) return '百度 App 内置浏览器';
  if(/quark/.test(u)) return '夸克浏览器';
  if(/ucbrowser|ucweb/.test(u)) return 'UC 浏览器';
  if(/qqbrowser|mqqbrowser/.test(u)) return 'QQ 浏览器';
  if(/miuibrowser/.test(u)) return '小米自带浏览器';
  if(/heytapbrowser|oppobrowser/.test(u)) return 'OPPO 自带浏览器';
  if(/vivobrowser/.test(u)) return 'vivo 自带浏览器';
  if(/huaweibrowser/.test(u)) return '华为自带浏览器';
  if(/samsungbrowser/.test(u)) return '三星浏览器';
  if(/edgios|edga|edg/.test(u)) return 'Edge 浏览器';
  if(/firefox|fxios/.test(u)) return 'Firefox';
  if(/crios|chrome/.test(u)) return 'Chrome';
  if(/safari/.test(u)) return 'Safari';
  return '当前浏览器';
}
function copyInstallUrl(){
  const url=location.href.split('#')[0];
  const done=function(){ alert('网址已复制 ✅\n\n现在去桌面/应用列表找「浏览器」App（通常是蓝色地球 🌐 图标），点开 → 长按地址栏粘贴 → 回车 → 点它菜单里的「添加到主屏幕 / 安装应用」。'); };
  const fail=function(){ window.prompt('长按输入框复制网址，再粘贴到系统浏览器：',url); };
  const legacy=function(){
    try{ const t=document.createElement('textarea'); t.value=url; t.style.position='fixed'; t.style.opacity='0';
      document.body.appendChild(t); t.select(); const ok=document.execCommand('copy'); document.body.removeChild(t);
      ok?done():fail(); }catch(e){ fail(); }
  };
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(url).then(done).catch(legacy);
  } else legacy();
}
function installApp(){
  if(deferredPrompt){ deferredPrompt.prompt(); deferredPrompt.userChoice.then(()=>{ deferredPrompt=null; }); return; }
  const box=document.getElementById('cfg-modal'); if(!box) return;
  const bn=browserName();
  if(/微信内置浏览器/.test(bn)){
    box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal wide"><h3>💬 在微信里使用</h3>'+
      '<div style="font-size:13px;line-height:1.9;max-height:62vh;overflow:auto">'+
      '<b>✅ 能直接用，功能一样</b><br>做题、交卷出分、错题本、每日任务、做题进度、背单词（考研板块）、番茄钟、时长统计、拍照判分、上传文档、添加科目，全都能用。<br><br>'+
      '<b>📌 下次怎么快速找到</b><br>点微信右上角「···」→「<b>收藏</b>」；或把这条链接发到「<b>文件传输助手</b>」并置顶，以后从那里点开就行。<br><br>'+
      '<b>🔗 链接别删</b><br>必须带 <b>?sharecode=5MCIOOJZOB</b>，删了会提示「链接不完整」。<br><br>'+
      '<b>📂 数据存本机</b><br>做题记录、背单词进度存在微信内置浏览器里，不跨设备同步。<b>请固定从微信里进</b>，别一会微信一会系统浏览器（两边是两份独立数据）；清理微信缓存会清掉记录。<br><br>'+
      '<b>⚠️ 微信里没有的</b><br>桌面图标、全屏无地址栏、离线打开 —— 这三样微信不支持，不影响正常复习使用。'+
      '</div><div class="modal-btns"><button class="btn btn-ghost" onclick="copyInstallUrl()">📋 复制网址</button><button class="btn btn-primary" onclick="closeCfg()">开始复习</button></div></div></div>';
    box.style.display='block'; return;
  }
  const isSys=/Chrome|Safari|Edge|Firefox|三星浏览器|小米自带浏览器|OPPO 自带浏览器|vivo 自带浏览器|华为自带浏览器/.test(bn);
  const top=isSys
    ? '<b>✅ 你用的是系统浏览器，可以直接装</b><br>按下面对应机型的步骤操作即可；菜单里也可能叫「添加到主屏幕 / 添加到桌面」。<br><br>'
    : '<b>⚠️ 你用的是「'+bn+'」——不用找菜单了</b><br>这类浏览器把装桌面的入口藏得很深。最省事的做法：点下面 <b>「📋 复制网址」</b> → 打开手机上那个叫「<b>浏览器</b>」的 App（一般是蓝色地球 🌐 图标）→ 长按地址栏粘贴、回车 → 点它菜单里的「添加到主屏幕 / 安装应用」。<br>不想换浏览器也行：点屏幕最底部「≡」→ 找「<b>添加到桌面</b> / 发送快捷方式」，同样会在桌面生成图标。<br><br>';
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal wide"><h3>📲 装到手机桌面</h3>'+
    '<div style="font-size:13px;line-height:1.9;max-height:62vh;overflow:auto">'+
    top+
    '<b>🍎 iPhone（Safari）</b><br>点屏幕<b>底部的分享按钮</b> ⬆️ → 下滑找到「<b>添加到主屏幕</b>」→ 名称填「考试复习工作台」→ 右上角「添加」。<br><br>'+
    '<b>🤖 安卓（Chrome / 手机自带浏览器）</b><br>点右上角「⋮」→「<b>安装应用</b>」或「添加到主屏幕 / 添加到桌面」→ 确认。<br><br>'+
    '<b>💡 装好之后</b><br>桌面图标点开就能直达；全屏 App 没有地址栏，断网也能打开已缓存的页面。「添加到桌面」的快捷方式同样算成功。<br><br>'+
    '<b>🔗 链接别改</b><br>必须带 <b>?sharecode=5MCIOOJZOB</b>，删掉会提示「链接不完整」。<br><br>'+
    '<b>📂 数据提醒</b><br>做题记录、背单词进度存在本机浏览器，不跨设备同步。<b>iPhone 桌面图标与 Safari 是两份独立数据</b>，装好后请固定从桌面进入；安卓 Chrome 安装后与浏览器共用同一份，原有记录会保留。'+
    '</div><div class="modal-btns"><button class="btn btn-ghost" onclick="closeCfg()">先不用</button><button class="btn btn-primary" onclick="copyInstallUrl()">📋 复制网址</button></div></div></div>';
  box.style.display='block';
}
/* 已安装为桌面 App 时不再显示安装入口 */
(function(){ try{
  var installed=(window.matchMedia&&window.matchMedia('(display-mode: standalone)').matches)||navigator.standalone;
  if(installed){ var b=document.getElementById('install-btn'); if(b) b.style.display='none'; }
}catch(e){} })();
/* 非系统浏览器：首次打开自动弹一次安装引导，不用自己找菜单 */
(function(){
  try{
    var installed=(window.matchMedia&&window.matchMedia('(display-mode: standalone)').matches)||navigator.standalone;
    if(installed) return;
    var bn=browserName();
    if(/微信内置浏览器/.test(bn)){
      var ib=document.getElementById('install-btn'); if(ib) ib.textContent='📌 微信用法';
      return; // 微信里装不了桌面，不再弹安装引导打扰
    }
    if(/Chrome|Safari|Edge|Firefox|三星浏览器|小米自带浏览器|OPPO 自带浏览器|vivo 自带浏览器|华为自带浏览器/.test(bn)) return;
    if(localStorage.getItem('fx_install_tip_v2')) return;
    setTimeout(function(){
      try{
        var m=document.getElementById('cfg-modal');
        localStorage.setItem('fx_install_tip_v2','1');
        if(m && getComputedStyle(m).display==='none') installApp();
      }catch(e){}
    },1500);
  }catch(e){}
})();

// 由资料文本解析知识点
function parsePoints(text){
  const lines=String(text||'').split(/\n+/).map(x=>x.trim()).filter(x=>x.length>=4);
  const pts=[];
  lines.forEach(line=>{
    // 去掉项目符号/编号
    const clean=line.replace(/^[（(]?\d+[）).、．]+/,' ').replace(/^[•·\-*—]+/,' ').replace(/^[一二三四五六七八九十]+[、．.]/,' ').trim();
    if(clean.length<4) return;
    pts.push(clean);
  });
  return pts;
}
// 从一条知识点提取"术语"与"定义"，用于造填空/选择
function splitPoint(pt){
  let m=pt.match(/^(.{2,20}?)[:：是为]\s*(.+)$/);
  if(m) return {term:m[1].trim(),def:m[2].trim()};
  // 逗号/破折号切分
  m=pt.match(/^(.{2,20}?)[，,]\s*(.+)$/);
  if(m&&m[2].length>=4) return {term:m[1].trim(),def:m[2].trim()};
  return {term:pt.slice(0,Math.min(14,pt.length)),def:pt};
}
// 自动生成题库（四类题，全部源自资料）
function autoGenBank(text,sid){
  const pts=parsePoints(text);
  if(!pts.length) return null;
  const name=(SUBJ[sid]&&SUBJ[sid].short)||sid||'新科目';
  const src=name+'复习资料（自动生成）';
  const pick=(arr,n)=>shuffle(arr).slice(0,n);
  const single=[],blank=[],judge=[],short=[];
  // 单选题：术语 -> 从资料里找定义；干扰项用其他知识点的术语
  const terms=pts.map(p=>splitPoint(p).term);
  pts.forEach((pt,i)=>{
    const sp=splitPoint(pt);
    const correct=sp.def.slice(0,60);
    const others=pick(terms.filter((_,j)=>j!==i),3);
    if(others.length>=2){
      const opts=[{k:'A',t:correct},{k:'B',t:others[0]},{k:'C',t:others[1]},{k:'D',t:others[2]||('其他')}];
      const sh=shuffle(opts);
      single.push({stem:'关于「'+sp.term+'」，根据资料正确的是？',options:sh,
        ans:sh.find(o=>o.t===correct).k,explain:'资料原文：'+pt,kp:sp.term,src,tier:'base'});
    }
    // 填空题：挖掉术语
    if(sp.term&&pt.includes(sp.term)){
      blank.push({stem:pt.replace(sp.term,'______'),ans:sp.term,explain:'资料原文：'+pt,kp:sp.term,src,tier:'base'});
    }
    // 判断题：原句（对） + 篡改句（错，术语被替换）
    judge.push({stem:pt+'（判断对错）',ans:'对',explain:'资料原文：'+pt,kp:sp.term,src,tier:'base'});
    const wrongTerm=terms[(i+1)%terms.length];
    if(wrongTerm&&wrongTerm!==sp.term&&pt.includes(sp.term))
      judge.push({stem:pt.replace(sp.term,wrongTerm)+'（判断对错）',ans:'错',explain:'资料中该描述对应的是「'+sp.term+'」。',kp:sp.term,src,tier:'variant'});
    // 简答题
    short.push({stem:'简述：'+sp.term+'（根据复习资料作答）',ans:sp.def,explain:'资料原文：'+pt,kp:sp.term,src,tier:'base',subjective:true});
  });
  // 兜底数量
  if(!single.length&&pts.length>=1){ const sp=splitPoint(pts[0]); single.push({stem:'资料中提到的核心概念是？',options:[{k:'A',t:sp.term},{k:'B',t:'无关项'},{k:'C',t:'其他'},{k:'D',t:'都不是'}],ans:'A',explain:pts[0],kp:sp.term,src,tier:'base'}); }
  const secs=[];
  const mk=(type,nm,per,arr)=>{ if(arr.length) secs.push({type,name:nm,per,questions:arr}); };
  mk('single','单项选择题',2,single); mk('blank','填空题',2,blank);
  mk('judge','判断题',1,judge); mk('short','简答题',5,short);
  return {sections:secs};
}
function addSubject(){
  const name=(document.getElementById('ns-name')||{}).value.trim();
  const short=(document.getElementById('ns-short')||{}).value.trim()||name;
  const text=(document.getElementById('ns-text')||{}).value.trim();
  if(!name){ alert('请填写科目名称'); return; }
  if(name in SUBJ){ alert('该科目已存在'); return; }
  if(text.length<20){ alert('请粘贴足够的复习资料文本（至少20字）'); return; }
  const bank=autoGenBank(text,name);
  if(!bank){ alert('未能从资料中解析出知识点，请检查文本格式'); return; }
  const sid=genId();
  const subj=getSubjects();
  subj[sid]={name,short:'',c:'c1'};
  // 颜色轮转
  const colors=['c1','c2','c3','c4']; subj[sid].c=colors[subjIds().length%4];
  subj[sid].short=short;
  saveSubjects(subj); refreshSUBJ();
  jset('fx_bank_'+sid,bank);
  const cfg=bank.sections.map(s=>({type:s.type,name:s.name,count:s.questions.length,per:s.per}));
  jset('fx_cfg_'+sid,cfg);
  jset('fx_review_'+sid,text);
  const n=bank.sections.reduce((a,s)=>a+s.questions.length,0);
  closeMgr();
  buildSubjectDOM(); initState();
  renderAllPanels();
  alert('已添加「'+name+'」并自动生成 '+n+' 道练习题（全部来自你粘贴的资料）。请在"科目管理"里为它设置考试时间。');
  showView('subjects'); switchSubject(sid);
}
function removeSubject(sid){
  const name=(SUBJ[sid]||{}).name||'该科目';
  if(!confirm('不再练「'+name+'」？该科目的题库与做题记录会从你的账号移除，之后可在「公共科目」里重新添加。')) return;
  if(sid in BANK_SEED) markSubjRemoved(sid);   // 内置科目：记住「不需要」，刷新后不再自动补回
  const map=matMap(); Object.keys(map).forEach(k=>{ if(map[k]===sid) delete map[k]; }); matSaveMap(map);
  purgeSubject(sid);
  closeMgr(); showView('dash');
}

function goExam(sid){ showView('subjects'); switchSubject(sid); switchTab(sid,sid+'-exam'); renderPaper(sid); window.scrollTo({top:0,behavior:'smooth'}); }
function goReview(sid){ showView('subjects'); switchSubject(sid); switchTab(sid,sid+'-review'); window.scrollTo({top:0,behavior:'smooth'}); }
function quickPractice(){ goExam('s1'); newPaper('s1',{mode:'level'}); renderPaper('s1'); }
function startPaper(sid){ goExam(sid); }

/* ---------------- 事件 ---------------- */
document.addEventListener('change',e=>{
  const t=e.target;
  if(t.dataset&&t.dataset.photo){ handlePhotoPick(t.dataset.photo,t.dataset.key,t); return; }
  if(t.id==='doc-file'){ uploadDoc(t); return; }
  if(t.name&&t.name.indexOf('sw-')===0){
    const sid=t.name.slice(3), ss=sweepSession[sid]; if(!ss||ss.checked) return;
    const q=ss.list[ss.idx]; if(!q) return;
    if(t.type==='radio') ss.chosen=t.value;
    else { const arr=ss.chosen||[]; const i=arr.indexOf(t.value); if(t.checked){ if(i<0) arr.push(t.value); } else { if(i>=0) arr.splice(i,1); } ss.chosen=arr; }
    const opts=t.closest('.opts');
    if(opts){ opts.querySelectorAll('.opt').forEach(l=>l.classList.remove('checked'));
      if(t.type==='radio') t.closest('.opt').classList.add('checked');
      else (ss.chosen||[]).forEach(v=>{ const el=opts.querySelector('input[value="'+v+'"]'); if(el) el.closest('.opt').classList.add('checked'); }); }
    if(q.type!=='multiple') sweepSubmit(sid);
    return;
  }
  if(t.dataset&&t.dataset.self){ commitSelfScore(t.dataset.sid); return; }
  if(t.name&&t.name.indexOf('q-')===0){
    const m=t.name.match(/^q-([\w]+)-(\d+_\d+)$/); if(!m) return;
    const sid=m[1],key=m[2],st=state[sid]; if(!st||st.submitted) return;
    if(t.type==='radio') st.ans[key]=t.value;
    else { const arr=st.ans[key]||[]; const i=arr.indexOf(t.value); if(t.checked){ if(i<0) arr.push(t.value); } else { if(i>=0) arr.splice(i,1); } st.ans[key]=arr; }
    const opts=t.closest('.opts'); if(opts){ opts.querySelectorAll('.opt').forEach(l=>l.classList.remove('checked')); if(t.type==='radio') t.closest('.opt').classList.add('checked'); else (st.ans[key]||[]).forEach(v=>{ const el=opts.querySelector('input[value="'+v+'"]'); if(el) el.closest('.opt').classList.add('checked'); }); }
    jset(LS.cur(sid),st); updateScoreboard(sid);
  }
});
document.addEventListener('input',e=>{
  const t=e.target;
  if(t.classList&&t.classList.contains('blank-input')){ const sid=t.dataset.panel,key=t.dataset.key,st=state[sid]; if(!st||st.submitted) return; st.ans[key]=t.value; jset(LS.cur(sid),st); updateScoreboard(sid); }
  else if(t.classList&&t.classList.contains('subj-input')){ const sid=t.dataset.panel,key=t.dataset.key,st=state[sid]; if(!st||st.submitted) return; st.ans[key]=t.value; jset(LS.cur(sid),st); updateScoreboard(sid); }
  else if(t.dataset&&t.dataset.self){ const sid=t.dataset.sid,key=t.dataset.self,st=state[sid]; if(!st) return;
    st.selfScore[key]=(t.value===''?undefined:Number(t.value)); jset(LS.cur(sid),st); updateScoreboard(sid); }
});

/* ---------------- 导航（小程序式：汉堡菜单 + 直接跳转） ---------------- */
// 交卷后进入下一套：已交卷的卷自动换成新卷；未交卷（做到一半）保留原卷不丢进度。
function autoNextPaper(sid){
  if(scopeOf(sid)==='sweep') return false;
  const st=state[sid];
  if(st&&st.submitted){ newPaper(sid,{mode:'level'}); renderPaper(sid); return true; }
  return false;
}
// 成绩页主动「开始下一套」
function nextPaper(sid){ newPaper(sid,{mode:'level'}); renderPaper(sid); window.scrollTo({top:0,behavior:'smooth'}); }
function switchSubject(sid){
  activeSubj=sid;
  document.querySelectorAll('.subj-btn').forEach(b=>b.classList.toggle('active',b.dataset.sub===sid));
  document.querySelectorAll('.subject').forEach(s=>s.classList.toggle('active',s.id===sid));
  autoNextPaper(sid);
  renderChrome(); syncFloatSubmit();
}
function switchTab(sid,tabId){ const sub=document.getElementById(sid); if(!sub) return; sub.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.tab===tabId)); sub.querySelectorAll('.panel').forEach(p=>p.classList.toggle('show',p.id===tabId)); if(tabId===sid+'-history') renderSubjectHistoryBox(sid); if(typeof syncFloatSubmit==='function') syncFloatSubmit(); }
const VIEWS=['dash','today','subjects','progress','mastery','history','wrong','mgr','ai','help'];
const MODAL_VIEWS={'mgr':1,'ai':1,'help':1};
const VIEW_TITLE={dash:'学习总览',today:'每日任务',subjects:'分科练习',progress:'学习进度',mastery:'熟练度',history:'做题记录',wrong:'我的错题本',mgr:'科目管理',ai:'AI 阅卷',help:'使用说明'};
function showView(view){
  // 弹窗类功能（科目管理 / AI阅卷 / 使用说明）：只弹窗，不切换、也不隐藏底层页面。
  // 否则关掉弹窗后所有视图都处于隐藏状态，会留下「标题在、内容空白」的坏页面。
  if(MODAL_VIEWS[view]){
    closeMenu();
    if(view==='mgr') openSubjectMgr();
    else if(view==='ai') openAISettings();
    else if(view==='help') openHelp();
    return;
  }
  currentView=view;
  // 进入做题页：当前卷若已交卷，自动换新卷；做到一半（未交卷）保留原卷
  if(view==='subjects'&&activeSubj) autoNextPaper(activeSubj);
  syncFloatSubmit();   // 离开做题页时隐藏浮动交卷按钮
  document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===view));
  VIEWS.forEach(v=>{ const el=document.getElementById('view-'+v); if(el) el.classList.toggle('on',v===view); });
  const t=document.getElementById('page-title'); if(t) t.textContent=VIEW_TITLE[view]||'期末冲刺';
  if(view==='sprint') renderSprint();
  if(view==='mock') renderMock();
  if(view==='report') renderReport();
  renderChrome();
  closeMenu();
  window.scrollTo({top:0,behavior:'instant'});
}
function openMenu(){ const m=document.getElementById('menu-wrap'); if(m) m.classList.add('open'); }
function closeMenu(){ const m=document.getElementById('menu-wrap'); if(m) m.classList.remove('open'); }
function toggleMenu(){ const m=document.getElementById('menu-wrap'); if(m) m.classList.toggle('open'); }
// 全局事件委托：任何带 data-view / data-gosub 的元素点击后直接跳转（含动态生成的工具卡、科目卡）
document.addEventListener('click',e=>{
  const ka=e.target.closest('[data-ky-add]');
  if(ka){ addKaoyanBoard(); return; }
  const kr=e.target.closest('[data-ky-remove]');
  if(kr){ removeKaoyanBoard(); return; }
  const b=e.target.closest('[data-board]');
  if(b){ switchBoard(b.dataset.board); return; }
  const v=e.target.closest('[data-view]');
  if(v){ showView(v.dataset.view); return; }
  const g=e.target.closest('[data-gosub]');
  if(g){ goExam(g.dataset.gosub); return; }
});
document.querySelectorAll('.subj-btn').forEach(b=>b.addEventListener('click',()=>switchSubject(b.dataset.sub)));
document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>switchTab(t.closest('.subject').id,t.dataset.tab)));
document.getElementById('menu-btn').addEventListener('click',toggleMenu);
document.getElementById('menu-mask').addEventListener('click',closeMenu);
function quickStart(sid){ goExam(sid); }


/* ---------------- 原题查看：只列资料题库原题（排除变式题），带答案与解析，纯查看不判分 ---------------- */
function renderOriginalBank(sid){
  const box=document.getElementById('originalBox-'+sid); if(!box) return;
  const bank=bankOf(sid); const secs=(bank&&bank.sections)||[];
  let total=0; const blocks=[];
  secs.forEach((sec,si)=>{
    const qs=(sec.questions||[]).filter(q=>q.tier!=='variant'); // 只看原题/资料题，排除变式题
    if(!qs.length) return;
    total+=qs.length;
    let h='<details class="orig-sec" '+(si===0?'open':'')+'><summary>'+esc(CN[si]||'')+'、'+esc(sec.name||sec.type||'题目')+'（'+qs.length+' 道）<span class="orig-toggle">展开/收起</span></summary>';
    qs.forEach((q,qi)=>{
      h+='<div class="orig-q">';
      h+='<div class="stem">'+(qi+1)+'. '+richTextHTML(cleanStem(q.stem))+'</div>';
      if((sec.type==='single'||sec.type==='multiple') && (q.options||[]).length){
        let oh='<div class="orig-opts">';
        (q.options||[]).forEach(o=>{ oh+='<div class="orig-opt"><b>'+esc(o.k)+'.</b> '+esc(o.t||'')+'</div>'; });
        h+=oh+'</div>';
      }
      let chips='<div class="chips">';
      if(q.kp) chips+='<span class="chip kp">🎯 '+esc(q.kp)+'</span>';
      if(q.src) chips+='<span class="chip src">📚 '+esc(q.src)+'</span>';
      h+=chips+'</div>';
      const ansText=q.subjective?'':'<div class="orig-ans">正确答案：<b>'+esc(q.ans)+'</b></div>';
      const body='<div class="ansmeta">考点：<b>'+esc(q.kp||'综合')+'</b>'+(q.src?' · 出处：'+esc(q.src):'')+'</div>'+ansText+'<div class="orig-explain">'+(q.explain?richTextHTML(safeRich(q.explain)):'（见答案要点）')+'</div>';
      h+='<details class="ans"><summary>查看答案与解析</summary><div class="body">'+body+'</div></details>';
      h+='</div>';
    });
    blocks.push(h+'</details>');
  });
  box.innerHTML='<div class="orig-head">📄 资料原题一览 · 共 '+total+' 道（仅原题，不含变式题）· 点题目下方「查看答案与解析」可展开<br><span>这里只是查看复习：不作答、不计分、不影响闯关进度。要练习请切到「📝 模拟题」。</span></div>'+(blocks.length?blocks.join(''):'<div class="empty">该科目暂无原题（自定义科目需先用资料生成题目）。</div>');
}

/* ---------------- 动态科目 DOM ---------------- */
function subjectBlock(sid){
  const c=(SUBJ[sid].c||'c1');
  const review=jget('fx_review_'+sid, reviewSeed[sid]||'<p>暂无复习资料</p>');
  return '<div class="subject" id="'+sid+'">'+
    '<div class="tabs"><div class="tab '+c+' active" data-tab="'+sid+'-review">📖 复习大纲</div>'+
    '<div class="tab '+c+'" data-tab="'+sid+'-original">📄 原题查看</div>'+
    '<div class="tab '+c+'" data-tab="'+sid+'-exam">📝 模拟题</div>'+
    '<div class="tab '+c+'" data-tab="'+sid+'-history">🗂 做题记录</div></div>'+
    '<div class="panel '+c+' show" id="'+sid+'-review">'+review+'</div>'+
    '<div class="panel '+c+'" id="'+sid+'-original"><div id="originalBox-'+sid+'"></div></div>'+
    '<div class="panel '+c+'" id="'+sid+'-exam"><div id="paper-'+sid+'"></div></div>'+
    '<div class="panel '+c+'" id="'+sid+'-history"><div id="subjectHist-'+sid+'"></div></div></div>';
}
function buildSubjectDOM(){
  const sw=document.getElementById('subj-switch');
  if(sw) sw.innerHTML=subjIds().map((sid,i)=>'<button class="subj-btn'+(i===0?' active':'')+'" data-sub="'+sid+'">'+esc(SUBJ[sid].short)+'</button>').join('');
  const wrap=document.getElementById('subjects-wrap');
  if(wrap) wrap.innerHTML=subjIds().map(subjectBlock).join('');
  subjIds().forEach(renderOriginalBank);   // 填充「原题查看」面板
  subjIds().forEach(renderSubjectHistoryBox); // 填充「做题记录」面板
  // 重新绑定 tab / subj 点击
  document.querySelectorAll('.subj-btn').forEach(b=>b.onclick=()=>switchSubject(b.dataset.sub));
  document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>switchTab(t.closest('.subject').id,t.dataset.tab));
}
/* ---------------- 历史记录修复：乱序选项导致的答案错位 ----------------
   旧版「答案勘误同步」会把乱序卷的答案字母强行改回题库原始字母，而选项顺序没复原，
   造成「我的作答是对的却被判错」。这里按选项文本重新对齐每条历史记录里的答案，
   并重算该套客观分/总分、个人档案最高分、错题本与熟练度。
   幂等：仅当答案文本确实与题库不符时才改；重复执行不会产生额外改动。 */
function rebuildWrongFromRecords(sid){
  const log=effLogOf(sid);
  const recs=log.slice().sort((a,b)=>String((a&&a.time)||'').localeCompare(String((b&&b.time)||'')));
  const map={}, kpSet=new Set();
  recs.forEach(rec=>{
    ((rec&&rec.detail)||[]).forEach(q=>{
      if(!q||!q.stem) return;
      const id=uid({stem:q.stem}); if(!id) return;
      const old=map[id];
      if(q.graded&&q.wrong){
        map[id]=Object.assign({},old||{},{id,stem:q.stem,ans:q.ans,explain:q.explain,kp:q.kp,src:q.src,
          checklist:q.checklist,type:q.type,userAns:q.userAns,time:rec.time,round:rec.round,
          times:(Number(old&&old.times)||0)+1,streak:0,cleared:false,lastWrong:rec.time});
        if(q.kp) kpSet.add(q.kp);
      }else if(q.graded&&!q.wrong&&old){
        old.streak=(Number(old.streak)||0)+1; old.lastRight=rec.time; old.cleared=(old.streak>=2);
      }
    });
  });
  const w=jget(LS.wrong,{}); w[sid]={kps:Array.from(kpSet),items:Object.values(map)}; jset(LS.wrong,w);
}
function migrateAnsFix(){
  const log=jget(LS.log,{}); let any=false; const touched={};
  subjIds().forEach(sid=>{
    const bank=bankOf(sid); const bmap={};
    (bank.sections||[]).forEach(sec=>(sec.questions||[]).forEach(bq=>{ bmap[String(bq.stem||'').replace(/\s+/g,'')]=bq; }));
    (log[sid]||[]).forEach(rec=>{
      let recChanged=false;
      ((rec&&rec.detail)||[]).forEach(q=>{
        if(!q||(q.type!=='single'&&q.type!=='multiple')) return;
        const bq=bmap[String(q.stem||'').replace(/\s+/g,'')]; if(!bq||!bq.ans) return;
        const qo=q.options||[], bo=bq.options||[];
        if(qo.length<2||bo.length<2) return;
        if(optsSameOrder(qo,bo)) return;             // 选项未被乱序：这条记录本就一致，跳过
        const bt=ansTextsOf(bo,bq.ans); if(!bt.length) return;
        const ct=ansTextsOf(qo,q.ans);
        if(ct.length&&ct.join('|')===bt.join('|')){  // 答案内容已正确，只补 shuffled 标记
          if(!q.shuffled){ q.shuffled=true; recChanged=true; }
          return;
        }
        const nl=ansLettersFor(qo,bt); if(!nl) return;  // 无法可靠定位（如选项文本重复）→ 保持原样
        q.ans=nl; q.shuffled=true;
        const ok=judgeObj({type:q.type},{ans:nl},q.userAns);
        q.wrong=!ok; q.graded=true;
        recChanged=true;
      });
      if(recChanged){
        let obj=0, sub=0, full=0;
        ((rec&&rec.detail)||[]).forEach(q=>{
          if(!q) return;
          full+=Number(q.per)||0;
          if(OBJ_TYPES.indexOf(q.type)>=0){ if(q.graded&&!q.wrong) obj+=Number(q.per)||0; }
          else if(q.selfScore!==undefined&&q.selfScore!==null&&q.selfScore!=='') sub+=Number(q.selfScore)||0;
        });
        rec.obj=Math.round(obj*100)/100; rec.total=Math.round((obj+sub)*100)/100;
        rec.full=full||rec.full||100;
        touched[sid]=1; any=true;
      }
    });
  });
  if(!any) return false;
  jset(LS.log,log);
  const p=getProfile();
  Object.keys(touched).forEach(sid=>{
    const recs=log[sid]||[];
    (p[sid].history||[]).forEach(h=>{
      const r=recs.find(x=>String(x.time)===String(h.time));
      if(r){ h.score=Number(r.total)||0; h.full=Number(r.full)||100; h.pct=Math.round(h.score/h.full*100); }
    });
    p[sid].best=(p[sid].history||[]).reduce((m,x)=>Math.max(m,histPct(x)),0);
    try{ recomputeMastery(sid); }catch(e){}
    try{ rebuildWrongFromRecords(sid); }catch(e){}
  });
  saveProfile(p); try{ refreshLevels(); }catch(e){}
  try{ pushSync(true); }catch(e){}
  return true;
}
function initState(){
  try{ migrateAnsFix(); }catch(e){ try{ console.warn('[ansfix]',e); }catch(e2){} }
  subjIds().forEach(sid=>{
    let st=loadCur(sid);
    // 旧卷题目没有来源标记（可能含变式题），换成符合「按题型复考」的纯原题卷
    if(gateEnabled(sid)&&st&&st.sections&&st.sections.some(sec=>(sec.questions||[]).some(q=>!q.origin))) st=null;
    // 题库已被新版资料替换（如大数据科换成新的60题文档）：旧卷题目不在新题库里，自动重出卷
    // AI 现场编的变式题本来就不在题库里：带 AI 标记的要保留，刷新后不能丢
    if(st&&st.sections&&st.sections.some(sec=>(sec.questions||[]).some(q=>!isAIVarQ(q)&&!bankHasStem(sid,q.stem)))) st=null;
    // 旧卷客观题缺选项（早期转换漏存 options）：按题干从最新题库就地补齐，保留作答进度
    // 同时同步答案勘误：题干匹配且答案有更新（如文档勘误 37 题改为 BC），未交卷的卷子按最新答案判分
    if(st&&st.sections){
      const bank=bankOf(sid); const map={};
      (bank.sections||[]).forEach(sec=>(sec.questions||[]).forEach(bq=>{ map[String(bq.stem||'').replace(/\s+/g,'')]=bq; }));
      let patched=false;
      st.sections.forEach(sec=>(sec.questions||[]).forEach(q=>{
        if((sec.type==='single'||sec.type==='multiple')&&(q.options||[]).length<2){
          const fixed=optionsForQ(sid,sec.type,q);
          if(fixed.length>=2){ q.options=fixed; patched=true; }
        }
        const bq=map[String(q.stem||'').replace(/\s+/g,'')];
        if(bq&&bq.ans){
          if(sec.type==='single'||sec.type==='multiple'){
            // 选择题：选项可能已被乱序，答案字母本就该与题库不同。
            // 只有「答案内容」真的变了（题库勘误，如 37→BC）才重新定位字母；
            // 仅字母不同（乱序造成）时保持原样，绝不把字母改回题库原值（否则答案与选项错位）。
            const bt=ansTextsOf(bq.options,bq.ans), qt=ansTextsOf(q.options,q.ans);
            const sameContent=bt.length&&qt.length&&bt.join('|')===qt.join('|');
            if(!sameContent){
              const nl=ansLettersFor(q.options,bt);
              if(nl&&String(q.ans||'').toUpperCase()!==nl){ q.ans=nl; patched=true; }
            }
          }else if(String(q.ans||'')!==String(bq.ans)){ q.ans=bq.ans; patched=true; }
        }
      }));
      if(patched) jset(LS.cur(sid),st);
    }
    // 卷号口径修正：旧版本换一批/切范围会虚增卷号，未交卷的卷在打开时按「已交卷套数+1」归位
    if(st&&!st.submitted){ const nr=nextRoundOf(sid); if(st.round!==nr){ st.round=nr; jset(LS.cur(sid),st); } }
    // 交卷后再次打开：自动换成新卷；做到一半（未交卷）保留原卷，不丢进度
    if(st&&st.submitted) st=null;
    if(!st) st=newPaper(sid,{mode:'level'});
    state[sid]=st; renderPaper(sid);
  });
}
// 当前卷某题的题干是否仍属于该科题库（用于资料更新后自动废弃旧卷）
function bankHasStem(sid,stem){
  const bank=bankOf(sid); const key=String(stem||'').replace(/\s+/g,'');
  return (bank.sections||[]).some(sec=>(sec.questions||[]).some(q=>String(q.stem||'').replace(/\s+/g,'')===key));
}


/* ============================================================
   模块：背单词 + 番茄钟打卡（内置，数据存本机）
   ============================================================ */
const WORD_LEVELS=[{key:'四级',name:'四级词汇'},{key:'六级',name:'六级词汇'},{key:'考研',name:'考研词汇'}];
const EB_INTERVALS=[0,1,2,4,7,15,30,60,120]; // 艾宾浩斯间隔（天）
const LS_WORDS={cfg:'fx_words_cfg',prog:'fx_words_prog',daily:'fx_words_daily'};
const LS_POMO={cfg:'fx_pomo_cfg',log:'fx_pomo_log'};

/* ---------- 背单词：数据 ---------- */
function wordsCfg(){ return jget(LS_WORDS.cfg,{level:'四级',goal:20}); }
function saveWordsCfg(c){ jset(LS_WORDS.cfg,c); }
function wordsProg(){ return jget(LS_WORDS.prog,{}); }
function saveWordsProg(p){ jset(LS_WORDS.prog,p); }
function wordsDaily(){ return jget(LS_WORDS.daily,{}); }
function saveWordsDaily(d){ jset(LS_WORDS.daily,d); }
function dayAdd(ds,n){ const d=new Date(ds+'T00:00:00'); d.setDate(d.getDate()+n);
  return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); }
let WORD_BANK_CACHE=null;
async function loadWordBank(){
  if(WORD_BANK_CACHE) return WORD_BANK_CACHE;
  try{ const r=await fetch('./static/words.json'); if(!r.ok) throw new Error('http '+r.status); WORD_BANK_CACHE=await r.json(); }
  catch(e){ WORD_BANK_CACHE={}; }
  return WORD_BANK_CACHE;
}
// 取今日待学列表：到期复习优先 + 新词补齐
function wordsTodayList(bank,level,prog){
  const list=bank[level]||[]; const t=todayStr();
  const due=[],fresh=[];
  list.forEach((x,i)=>{ const p=prog[x.w];
    if(p&&p.due&&p.due<=t) due.push({...x,i});
    else if(!p) fresh.push({...x,i});
  });
  due.sort((a,b)=>(prog[a.w].due||'').localeCompare(prog[b.w].due||''));
  return due.concat(fresh);
}
function wordsTodayDone(){ const d=wordsDaily()[todayStr()]||{}; return d.n||0; }
// 记忆一个词：know=true 认识，false 不认识
function wordRate(word,know){
  const prog=wordsProg(), t=todayStr();
  const p=prog[word]||{box:0,due:t,right:0,wrong:0};
  if(know){ p.box=Math.min((p.box||0)+1,EB_INTERVALS.length-1); p.right=(p.right||0)+1; }
  else { p.box=0; p.wrong=(p.wrong||0)+1; }
  p.due=dayAdd(t,EB_INTERVALS[p.box]||1); p.last=t;
  prog[word]=p; saveWordsProg(prog);
  const d=wordsDaily(); if(!d[t]) d[t]={n:0,know:0,wrong:0};
  d[t].n++; d[t][know?'know':'wrong']++; saveWordsDaily(d);
}
// 连续背诵天数
function wordsStreak(){ const d=wordsDaily(); let n=0,cur=todayStr();
  if(!(d[cur]&&d[cur].n)) cur=dayAdd(cur,-1);
  while(d[cur]&&d[cur].n){ n++; cur=dayAdd(cur,-1); }
  return n; }
// 掌握统计
function wordsStats(bank,level){
  const prog=wordsProg(); const list=bank[level]||[];
  let learned=0,mastered=0,learning=0;
  list.forEach(x=>{ const p=prog[x.w]; if(!p) return; learned++;
    if((p.box||0)>=4) mastered++; else learning++; });
  return {total:list.length,learned,mastered,learning};
}

/* ---------- 背单词：视图 ---------- */
let WORD_SESSION={card:null,show:false,queue:[],idx:0,reviewMode:false};
async function renderWords(){
  const box=document.getElementById('words-box'); if(!box) return;
  const bank=await loadWordBank(); const cfg=wordsCfg(); const st=wordsStats(bank,cfg.level);
  const done=wordsTodayDone(); const goal=cfg.goal||20;
  let h='<div class="pg-head"><h2>背单词</h2><span class="pg-sub">艾宾浩斯记忆 · 内置词库</span></div>';
  // 进度概览
  h+='<div class="today-hero"><div class="th-label">今日背诵进度</div><div class="th-num">'+done+' <span>/ '+goal+' 词</span></div>'+
    '<div class="th-bar"><i style="width:'+Math.min(100,goal?done/goal*100:0)+'%"></i></div>'+
    '<div class="th-pct">连续打卡 '+wordsStreak()+' 天 🔥</div></div>';
  // 词库选择
  h+='<div class="sec-title">选择词库</div><div class="subj-switch">'+WORD_LEVELS.map(l=>
    '<button class="subj-btn'+(cfg.level===l.key?' active':'')+'" onclick="switchWordLevel(\''+l.key+'\')">'+l.name+'</button>').join('')+'</div>';
  h+='<div class="card"><div class="word-stats"><div><b>'+st.learned+'</b><span>已学</span></div>'+
    '<div><b>'+st.mastered+'</b><span>已掌握</span></div><div><b>'+st.learning+'</b><span>学习中</span></div>'+
    '<div><b>'+st.total+'</b><span>词库总量</span></div></div></div>';
  // 设置每日目标
  h+='<div class="card"><div class="wl-row"><span>每日目标：<b>'+goal+'</b> 词</span>'+
    '<span><button class="btn btn-mini" onclick="setWordGoal(-5)">−5</button> <button class="btn btn-mini" onclick="setWordGoal(5)">＋5</button></span></div></div>';
  // 卡片区
  h+='<div class="sec-title">开始背诵</div>';
  const sess=WORD_SESSION;
  if(!sess.card){
    const list=wordsTodayList(bank,cfg.level,wordsProg());
    const dueN=list.filter(x=>wordsProg()[x.w]&&wordsProg()[x.w].due<=todayStr()).length;
    h+='<div class="card" style="text-align:center"><div style="font-size:38px;margin:8px 0">📚</div>'+
      '<div style="font-size:14px;font-weight:700;margin-bottom:6px">准备好开始今天的背诵了吗？</div>'+
      '<div class="word-hint">待复习 '+dueN+' 词 · 新词 '+(list.length-dueN)+' 词</div>'+
      '<button class="btn btn-primary" style="width:100%;margin-top:12px" onclick="startWords()">🚀 开始背诵</button></div>';
  } else {
    const c=sess.card;
    h+='<div class="word-card" onclick="flipWord()">'+
      '<div class="wc-progress">'+(sess.idx+1)+' / '+sess.queue.length+(sess.reviewMode?' · 复习':'')+'</div>'+
      '<div class="wc-word">'+esc(c.w)+'</div>'+
      (c.p?'<div class="wc-phonetic">'+esc(c.p)+'</div>':'')+
      (sess.show?'<div class="wc-mean">'+esc(c.m)+'</div>':'<div class="wc-tap">👆 点击卡片查看释义</div>')+
      '</div>';
    if(sess.show) h+='<div class="wc-btns"><button class="btn btn-ghost" onclick="rateWord(false)">😵 不认识</button>'+
      '<button class="btn btn-primary" onclick="rateWord(true)">😎 认识</button></div>';
    else h+='<button class="btn btn-primary" style="width:100%" onclick="flipWord()">显示释义</button>';
    h+='<div style="text-align:center;margin-top:10px"><button class="btn btn-mini" onclick="endWords()">结束本次</button></div>';
  }
  box.innerHTML=h;
}
function switchWordLevel(level){ const c=wordsCfg(); c.level=level; saveWordsCfg(c); WORD_SESSION={card:null,show:false,queue:[],idx:0,reviewMode:false}; renderWords(); }
function setWordGoal(d){ const c=wordsCfg(); c.goal=Math.max(5,Math.min(200,(c.goal||20)+d)); saveWordsCfg(c); renderWords(); }
async function startWords(){
  const bank=await loadWordBank(); const cfg=wordsCfg();
  const list=wordsTodayList(bank,cfg.level,wordsProg());
  if(!list.length){ alert('词库已全部学习完，明天再来复习吧！'); return; }
  WORD_SESSION={card:list[0],show:false,queue:list.slice(0,cfg.goal||20),idx:0,reviewMode:false};
  renderWords();
}
function flipWord(){ WORD_SESSION.show=!WORD_SESSION.show; renderWords(); }
function rateWord(know){
  const s=WORD_SESSION; if(!s.card) return;
  wordRate(s.card.w,know);
  s.idx++; s.show=false;
  if(s.idx>=s.queue.length){ s.card=null; alert('本次背诵完成！明天记得复习哦。'); }
  else s.card=s.queue[s.idx];
  renderWords(); renderChrome();
}
function endWords(){ WORD_SESSION={card:null,show:false,queue:[],idx:0,reviewMode:false}; renderWords(); }

/* ---------- 番茄钟：数据 ---------- */
const LS_POMO_RUN='fx_pomo_run';
function pomoCfg(){ return jget(LS_POMO.cfg,{focus:25,rest:5,longRest:15}); }
function savePomoCfg(c){ jset(LS_POMO.cfg,c); }
function pomoLog(){ return jget(LS_POMO.log,{}); }
function savePomoLog(l){ jset(LS_POMO.log,l); }
/* 每日时长拆分：min=总时长（做题+番茄），paperMin=做题计时，pomoMin=番茄专注。
   兼容旧数据：没存拆分时按 paperMin / count 估算，保证老记录也能单独显示番茄时长。 */
function dayMinutes(rec){
  rec=rec||{};
  const total=Math.max(0,Number(rec.min)||0);
  const count=Number(rec.count)||0;
  let paper=(rec.paperMin!=null&&rec.paperMin!=='')?Math.max(0,Number(rec.paperMin)||0):null;
  let pomo=(rec.pomoMin!=null&&rec.pomoMin!=='')?Math.max(0,Number(rec.pomoMin)||0):null;
  if(pomo==null){
    if(paper!=null) pomo=Math.max(0,total-paper);
    else if(count>0) pomo=total;
    else pomo=0;
  }
  if(paper==null) paper=Math.max(0,total-pomo);
  if(pomo>total) pomo=total;
  if(paper+pomo>total) paper=Math.max(0,total-pomo);
  return {total:total,paper:paper,pomo:pomo,count:count};
}
function ensureDaySplits(day){
  if(!day) return day;
  if(day.paperMin==null||day.pomoMin==null){
    const s=dayMinutes(day);
    day.paperMin=s.paper; day.pomoMin=s.pomo;
  }
  return day;
}
function pomoToday(){
  const rec=pomoLog()[todayStr()]||{}; const s=dayMinutes(rec);
  return {min:s.total,count:s.count,paperMin:s.paper,pomoMin:s.pomo,bySub:rec.bySub||{}};
}
function pomoStreak(){ const l=pomoLog(); let n=0,cur=todayStr();
  if(!(l[cur]&&l[cur].count)) cur=dayAdd(cur,-1);
  while(l[cur]&&l[cur].count){ n++; cur=dayAdd(cur,-1); }
  return n; }
function pomoRun(){ return jget(LS_POMO_RUN,null); }
function savePomoRun(r){ if(r) jset(LS_POMO_RUN,r); else { try{ localStorage.removeItem(LS_POMO_RUN); }catch(e){} } }
// 做题计时：只累计真正在做题页、当前科、未交卷、页面可见时的时间（activeMs）。
// 离开做题页/切后台/刷新都不累计，避免「生成卷子后隔很久再交」被算成几小时。
// st.studyRecorded 防重复计入；单套封顶 180 分钟。不增加番茄「个数」，只累计时长。
let studyTicker=null;
function startStudyTicker(){
  if(studyTicker) return;
  studyTicker=setInterval(function(){
    try{
      if(document.visibilityState!=='visible') return;
      if(currentView!=='subjects'||!activeSubj) return;
      const st=state[activeSubj];
      if(!st||st.submitted) return;
      st.activeMs=(st.activeMs||0)+15000;
      // 每分钟写一次本地，刷新不丢累计
      if(Math.round(st.activeMs/15000)%4===0) jset(LS.cur(activeSubj),st);
    }catch(e){}
  },15000);
}
// 交卷结算：优先用活跃做题时长；老卷无 activeMs 时用生成时间兜底但保守封顶15分钟
function recordPaperStudyTime(sid,st){
  if(!st||st.studyRecorded) return 0;
  st.studyRecorded=true;
  let mins=0;
  if(typeof st.activeMs==='number' && st.activeMs>=0){
    mins=Math.round(st.activeMs/60000);
  } else {
    const start=st.startedMs||Date.parse(String(st.startedAt||'').replace(' ','T'));
    if(start) mins=Math.round(Math.min(Math.max(Date.now()-start,0),15*60000)/60000);
  }
  if(!isFinite(mins)||mins<0) mins=0;
  if(mins>180) mins=180;
  st.studyMin=mins;
  try{ jset(LS.cur(sid),st); }catch(e){}
  if(mins<=0) return 0;
  const l=pomoLog(), t=todayStr();
  if(!l[t]) l[t]={min:0,count:0,bySub:{}};
  ensureDaySplits(l[t]);
  if(!l[t].bySub) l[t].bySub={};
  l[t].min=(l[t].min||0)+mins;
  l[t].bySub[sid]=(l[t].bySub[sid]||0)+mins;
  l[t].paperMin=(Number(l[t].paperMin)||0)+mins;   // 其中来自做题的分钟数
  l[t].pomoMin=Number(l[t].pomoMin)||0;             // 番茄钟专注分钟数（单独显示用）
  if(!Array.isArray(l[t].papers)) l[t].papers=[];
  l[t].papers.push({sid:sid,time:String(st.submittedAt||nowStr()),min:mins});  // 与做题记录一一对应，删记录时按它扣回
  savePomoLog(l);
  return mins;
}
// 完成一个番茄：按科目累计专注分钟（兼容旧的无 bySub 记录）
function recordFocusComplete(mins,sid){
  const l=pomoLog(), t=todayStr();
  if(!l[t]) l[t]={min:0,count:0,bySub:{}};
  ensureDaySplits(l[t]);
  l[t].min=(l[t].min||0)+mins;
  l[t].count=(l[t].count||0)+1;
  l[t].pomoMin=(Number(l[t].pomoMin)||0)+mins;
  l[t].paperMin=Number(l[t].paperMin)||0;
  if(!l[t].bySub) l[t].bySub={};
  l[t].bySub[sid]=(l[t].bySub[sid]||0)+mins;
  savePomoLog(l);
  markDaily(1,sid);
}

/* ---------- 番茄钟：全局计时（时间戳持久化） ----------
   切页面 / 刷新 / 切后台回来都不打断；用绝对结束时间算剩余，不受定时器节流影响 */
let POMO={running:false,mode:'focus',left:0,total:0,endAt:0,subject:'s1',timer:null};
let POMO_NOTE='';
function clearPomoNote(){ POMO_NOTE=''; renderPomo(); }
function pomoPersist(){
  savePomoRun({running:POMO.running,mode:POMO.mode,left:POMO.left,total:POMO.total,
    endAt:POMO.endAt,subject:POMO.subject});
}
function pomoRenderGlobal(){
  const mm=String(Math.floor(POMO.left/60)).padStart(2,'0')+':'+String(POMO.left%60).padStart(2,'0');
  const pill=document.getElementById('tb-focus'), tm=document.getElementById('tb-focus-time');
  if(pill){
    const show=POMO.running || POMO.left<POMO.total;
    pill.style.display=show?'flex':'none';
    pill.classList.toggle('pulse',POMO.running);
    pill.title=POMO.running?((POMO.mode==='focus'?'专注中':'休息中')+' · 点击进入'):'已暂停 · 点击进入';
  }
  if(tm) tm.textContent=mm;
  const el=document.getElementById('pomo-time');
  if(el){
    el.textContent=mm;
    const pct=POMO.total?(POMO.total-POMO.left)/POMO.total:0;
    const ring=document.getElementById('pomo-ring');
    if(ring) ring.style.setProperty('--p',(pct*100)+'%');
  }
}
function pomoTick(){
  if(!POMO.running) return;
  const ms=POMO.endAt-Date.now();
  POMO.left=ms>0?Math.ceil(ms/1000):0;
  if(POMO.left<=0){ pomoComplete(); return; }
  pomoRenderGlobal();
}
function pomoInit(){
  const c=pomoCfg(), sids=subjIds(), r=pomoRun();
  if(r&&typeof r==='object'){
    POMO.mode=r.mode||'focus'; POMO.total=r.total||c.focus*60;
    POMO.left=(r.left!=null)?r.left:POMO.total;
    POMO.endAt=r.endAt||0; POMO.running=!!r.running;
    POMO.subject=(r.subject&&sids.indexOf(r.subject)>=0)?r.subject:(sids[0]||'s1');
    if(POMO.running){
      const ms=POMO.endAt-Date.now();
      if(ms>0) POMO.left=Math.ceil(ms/1000);
      else { POMO.left=0; pomoComplete(true); }   // 离开期间已到点：补记一次，不弹窗
    }
  } else {
    POMO.mode='focus'; POMO.total=c.focus*60; POMO.left=POMO.total;
    POMO.running=false; POMO.endAt=0; POMO.subject=sids[0]||'s1';
  }
  clearInterval(POMO.timer);
  POMO.timer=setInterval(pomoTick,250);   // 常驻全局，不随视图切换清除
  pomoRenderGlobal();
}
function pomoStart(){
  if(POMO.running) return;
  if(POMO.left<=0){ const c=pomoCfg(); POMO.total=(POMO.mode==='focus'?c.focus:c.rest)*60; POMO.left=POMO.total; }
  POMO.running=true; POMO.endAt=Date.now()+POMO.left*1000; POMO_NOTE='';
  pomoPersist(); pomoRenderGlobal(); renderPomo();
}
function pomoPause(){
  if(!POMO.running) return;
  POMO.left=Math.max(0,Math.ceil((POMO.endAt-Date.now())/1000));
  POMO.running=false; POMO.endAt=0;
  pomoPersist(); pomoRenderGlobal(); renderPomo();
}
function pomoReset(){
  POMO.running=false; const c=pomoCfg();
  POMO.mode='focus'; POMO.total=c.focus*60; POMO.left=POMO.total; POMO.endAt=0; POMO_NOTE='';
  savePomoRun(null); pomoRenderGlobal(); renderPomo();
}
function pomoSwitchMode(mode){
  POMO.running=false; POMO.mode=mode;
  const c=pomoCfg(); POMO.total=(mode==='focus'?c.focus:c.rest)*60; POMO.left=POMO.total; POMO.endAt=0;
  pomoPersist(); pomoRenderGlobal(); renderPomo();
}
function pomoComplete(silent){
  const wasFocus=POMO.mode==='focus', mins=Math.round(POMO.total/60);
  POMO.running=false;
  if(wasFocus){
    recordFocusComplete(mins,POMO.subject);
    if(silent) POMO_NOTE='刚才的番茄已完成：专注 '+mins+' 分钟已计入「'+((SUBJ[POMO.subject]||{}).short||'该科')+'」。';
    else {
      try{ const ac=new (window.AudioContext||window.webkitAudioContext)(); const o=ac.createOscillator(),g=ac.createGain();
        o.connect(g); g.connect(ac.destination); o.frequency.value=880; o.start(); g.gain.setValueAtTime(.3,ac.currentTime);
        g.gain.exponentialRampToValueAtTime(.001,ac.currentTime+.6); o.stop(ac.currentTime+.6); }catch(e){}
    }
    const c=pomoCfg(); POMO.mode='rest'; POMO.total=c.rest*60; POMO.left=POMO.total;
  } else {
    const c=pomoCfg(); POMO.mode='focus'; POMO.total=c.focus*60; POMO.left=POMO.total;
  }
  POMO.endAt=0; pomoPersist();
  if(!silent){
    if(wasFocus) alert('🍅 完成一个番茄钟！专注 '+mins+' 分钟已计入今日任务。');
    else alert('休息结束，继续加油！');
    renderPomo(); renderAllPanels(); renderStats();
  }
  pomoRenderGlobal();
}
function pomoSetSubject(sid){ POMO.subject=sid; pomoPersist(); renderPomo(); }
function pomoSetLen(type,d){
  const c=pomoCfg(); c[type]=Math.max(1,Math.min(90,(c[type]||20)+d)); savePomoCfg(c);
  if(!POMO.running){ const m=type==='focus'?'focus':'rest'; POMO.mode=m; POMO.total=c[type]*60; POMO.left=POMO.total; POMO.endAt=0; pomoPersist(); }
  renderPomo();
}
function renderPomoTimer(){ pomoRenderGlobal(); }
function renderPomo(){
  const box=document.getElementById('pomo-box'); if(!box) return;
  const c=pomoCfg(), td=pomoToday(), isFocus=POMO.mode==='focus';
  const mm=String(Math.floor(POMO.left/60)).padStart(2,'0')+':'+String(POMO.left%60).padStart(2,'0');
  let h='<div class="pg-head"><h2>番茄钟打卡</h2><span class="pg-sub">专注计时 · 切页不中断</span></div>';
  if(POMO_NOTE) h+='<div class="chart-card" style="background:#fffbeb;border-color:#fde68a;color:#92400e;font-size:12px;line-height:1.7" onclick="clearPomoNote()">✅ '+esc(POMO_NOTE)+'<div style="font-size:10px;opacity:.7;margin-top:4px">点击关闭</div></div>';
  h+='<div class="pomo-wrap">';
  h+='<div class="pomo-ring" id="pomo-ring" style="--p:0%"><div class="pomo-inner">'+
    '<div class="pomo-mode">'+(POMO.running?(isFocus?'🍅 专注中':'☕ 休息中'):(isFocus?'🍅 准备专注':'☕ 准备休息'))+'</div>'+
    '<div class="pomo-time" id="pomo-time">'+mm+'</div>'+
    '<div class="pomo-sub">'+(isFocus?((SUBJ[POMO.subject]||{}).short||''):'放松一下')+'</div></div></div>';
  h+='<div class="pomo-modes"><button class="btn btn-mini'+(isFocus?' on':'')+'" onclick="pomoSwitchMode(\'focus\')">专注 '+c.focus+' 分</button>'+
    '<button class="btn btn-mini'+(!isFocus?' on':'')+'" onclick="pomoSwitchMode(\'rest\')">休息 '+c.rest+' 分</button></div>';
  h+='<div class="pomo-ctrl">'+(POMO.running?
    '<button class="btn btn-ghost" onclick="pomoPause()">⏸ 暂停</button>':'<button class="btn btn-primary" onclick="pomoStart()">'+(POMO.left<POMO.total?'▶ 继续':'▶ 开始')+'</button>')+
    '<button class="btn btn-ghost" onclick="pomoReset()">↺ 重置</button></div>';
  h+='<div class="word-hint" style="margin-top:10px">⏱ 计时在后台持续运行：切页面、刷新、切到微信再回来都不会断</div>';
  h+='</div>';
  h+='<div class="sec-title">专注科目</div><div class="subj-switch">'+subjIds().map(sid=>
    '<button class="subj-btn'+(POMO.subject===sid?' active':'')+'" onclick="pomoSetSubject(\''+sid+'\')">'+esc(SUBJ[sid].short)+'</button>').join('')+'</div>';
  h+='<div class="card"><div class="wl-row"><span>专注时长：<b>'+c.focus+'</b> 分</span>'+
    '<span><button class="btn btn-mini" onclick="pomoSetLen(\'focus\',-5)">−5</button> <button class="btn btn-mini" onclick="pomoSetLen(\'focus\',5)">＋5</button></span></div>'+
    '<div class="wl-row"><span>休息时长：<b>'+c.rest+'</b> 分</span>'+
    '<span><button class="btn btn-mini" onclick="pomoSetLen(\'rest\',-1)">−1</button> <button class="btn btn-mini" onclick="pomoSetLen(\'rest\',1)">＋1</button></span></div></div>';
  h+='<div class="card"><div class="word-stats"><div><b>'+(td.min||0)+'</b><span>今日总时长(分)</span></div>'+
    '<div><b>'+(td.paperMin||0)+'</b><span>做题(分)</span></div>'+
    '<div><b>'+(td.pomoMin||0)+'</b><span>🍅番茄(分)</span></div>'+
    '<div><b>'+pomoStreak()+'</b><span>连续打卡</span></div></div>'+
    '<div class="word-hint" style="margin-top:8px">今日 '+td.count+' 个番茄 · 总时长 '+td.min+'′ = 做题 '+td.paperMin+'′ + 番茄 '+td.pomoMin+'′</div></div>';
  h+='<div class="card" style="text-align:center"><button class="btn btn-ghost" data-view="stats">📊 查看学习时长图表 →</button></div>';
  h+='<div class="sec-title">打卡日历（近 3 周）</div><div class="card"><div class="pomo-cal">';
  const l=pomoLog();
  let calDays=0,calTotal=0,calPaper=0,calPomo=0,calCount=0;
  for(let i=20;i>=0;i--){ const d=dayAdd(todayStr(),-i); const rec=l[d]||{}; const sm=dayMinutes(rec);
    if(sm.total>0){ calDays++; calTotal+=sm.total; calPaper+=sm.paper; calPomo+=sm.pomo; calCount+=sm.count; }
    const cls=(sm.total>0?' on':'')+(sm.total>=60?' hot':'')+(sm.pomo>0?' has-pomo':'');
    const tip=d+(sm.total>0?(' · 共 '+sm.total+' 分钟（做题 '+sm.paper+'′ · 番茄 '+sm.pomo+'′'+(sm.count?' · '+sm.count+' 个番茄':'')+'）'):' · 无记录');
    const sub=sm.total>0?(sm.pomo>0?'<i>🍅'+sm.pomo+'′</i>':'<i>✍'+sm.paper+'′</i>'):'<i>—</i>';
    h+='<div class="pomo-day'+cls+'" title="'+tip+'"><span>'+d.slice(8)+'</span><b>'+(sm.total?sm.total+'′':'')+'</b>'+sub+'</div>'; }
  h+='</div><div class="pomo-cal-sum">近 3 周打卡 <b>'+calDays+'</b> 天 · 总时长 <b>'+calTotal+'</b> 分钟（✍️做题 '+calPaper+'′ + 🍅番茄 '+calPomo+'′）· '+calCount+' 个番茄</div>'+
    '<div class="word-hint" style="margin-top:7px">每天做题和番茄钟的时长都会记进打卡日历；总时长包含番茄钟，🍅 单独标出番茄钟用了多少分钟</div></div>';
  box.innerHTML=h;
  pomoRenderGlobal();
}

/* ---------- 学习时长统计：饼图 + 柱状图（纯 SVG/CSS，离线可用） ---------- */
const CHART_COLORS=['#4f46e5','#0ea5e9','#f59e0b','#ec4899','#10b981','#8b5cf6','#ef4444','#14b8a6'];
let STATS_RANGE=14;
function statsRangeData(n){
  const l=pomoLog(), arr=[];
  for(let i=n-1;i>=0;i--){ const d=dayAdd(todayStr(),-i), r=l[d]||{}, sm=dayMinutes(r);
    arr.push({date:d,min:sm.total,count:sm.count,paperMin:sm.paper,pomoMin:sm.pomo,bySub:r.bySub||{}}); }
  return arr;
}
// 按科目统计正确率（来自交卷记录里已判分的题，未自评的主观题不计入）
function subjectAccuracy(){
  const log=effLogAll();
  return subjIds().map(sid=>{
    let right=0,total=0;
    (log[sid]||[]).forEach(r=>(r.detail||[]).forEach(q=>{
      if(!q.graded) return;
      total++; if(!q.wrong) right++;
    }));
    return {sid,name:(SUBJ[sid]&&SUBJ[sid].short)||sid,right:right,total:total,
      acc:total?Math.round(right/total*100):0};
  }).filter(x=>x.total>0).sort((a,b)=>b.acc-a.acc);
}
function subjectTotals(arr){
  const m={}; let uncat=0;
  arr.forEach(x=>{ const by=x.bySub||{}; let sum=0;
    Object.keys(by).forEach(sid=>{ m[sid]=(m[sid]||0)+by[sid]; sum+=by[sid]; });
    const extra=(x.min||0)-sum; if(extra>0) uncat+=extra; });
  const out=Object.keys(m).filter(k=>m[k]>0).map(sid=>({key:sid,
    name:(SUBJ[sid]&&SUBJ[sid].short)||sid, value:m[sid]}));
  if(uncat>0) out.push({key:'__other',name:'未分科',value:uncat});
  out.sort((a,b)=>b.value-a.value);
  out.forEach((x,i)=>x.color=CHART_COLORS[i%CHART_COLORS.length]);
  return out;
}
function donutSVG(items,total){
  const R=54,C=2*Math.PI*R; let acc=0,segs='';
  items.forEach(x=>{ const len=total?C*x.value/total:0;
    segs+='<circle cx="70" cy="70" r="'+R+'" fill="none" stroke="'+x.color+'" stroke-width="20" '+
      'stroke-dasharray="'+len.toFixed(2)+' '+(C-len).toFixed(2)+'" stroke-dashoffset="'+(-acc).toFixed(2)+'" '+
      'transform="rotate(-90 70 70)"></circle>';
    acc+=len; });
  return '<svg class="donut-svg" viewBox="0 0 140 140">'+
    '<circle cx="70" cy="70" r="'+R+'" fill="none" stroke="#eef1f6" stroke-width="20"></circle>'+segs+
    '<text x="70" y="66" text-anchor="middle" font-size="18" font-weight="800" fill="#1f2733">'+total+'</text>'+
    '<text x="70" y="84" text-anchor="middle" font-size="10" fill="#98a2b3">分钟</text></svg>';
}
function barsHTML(arr){
  const max=Math.max(1,...arr.map(x=>x.min)); let bars='',labels='';
  arr.forEach((x,i)=>{
    const min=Number(x.min)||0, pomo=Math.min(min,Number(x.pomoMin)||0), paper=Math.max(0,min-pomo);
    const hgt=min?Math.max(4,Math.round(min/max*120)):2;
    const pomoH=min?Math.round(hgt*pomo/min):0, paperH=min?Math.max(0,hgt-pomoH):0;
    const isToday=(i===arr.length-1);
    bars+='<div class="bar-col" title="'+x.date+' · 总 '+min+' 分钟（做题 '+paper+'′ · 番茄 '+pomo+'′）"><span class="bar-val">'+(min||'')+'</span>'+
      '<div class="bar-fill'+(isToday?' today':'')+'" style="height:'+hgt+'px">'+
      (pomoH>0?'<i class="bar-pomo" style="height:'+pomoH+'px"></i>':'')+
      (paperH>0?'<i class="bar-paper" style="height:'+paperH+'px"></i>':'')+'</div></div>';
    labels+='<span>'+x.date.slice(5).replace('-','/')+'</span>';
  });
  return '<div class="bars">'+bars+'</div><div class="bar-labels">'+labels+'</div>';
}
function miniBarsHTML(n){
  const arr=statsRangeData(n), max=Math.max(1,...arr.map(x=>x.min)); let b='',lb='';
  arr.forEach((x,i)=>{ const h=x.min?Math.max(4,Math.round(x.min/max*52)):3;
    b+='<div class="mini-bar'+(i===arr.length-1?' today':'')+'" title="'+x.date+' · 总 '+x.min+' 分钟（做题 '+x.paperMin+'′ · 番茄 '+x.pomoMin+'′）" style="height:'+h+'px"></div>';
    lb+='<span>'+x.date.slice(8)+'</span>'; });
  return '<div class="mini-bars">'+b+'</div><div class="mini-labels">'+lb+'</div>';
}
function setStatsRange(n){ STATS_RANGE=n; renderStats(); }
/* ---------- 数据看板升级：正确率趋势折线 / 题型雷达 / 番茄热力图 ---------- */
// 近 N 次得分率序列（来自交卷记录，按时间排序）
function accuracyTrend(){
  const log=effLogAll(); const arr=[];
  subjIds().forEach(sid=>(log[sid]||[]).forEach(r=>arr.push({
    time:r.time||'', pct:Math.round((Number(r.total)||0)/(Number(r.full)||100)*100), sid:sid })));
  arr.sort((a,b)=>String(a.time).localeCompare(String(b.time)));
  return arr.slice(-12);
}
// 折线图（SVG）：x=最近 N 次，y=得分率
function lineChartSVG(arr){
  const W=320,H=150,PL=30,PR=10,PT=14,PB=26;
  if(!arr.length) return '';
  const n=arr.length, iw=W-PL-PR, ih=H-PT-PB;
  const pts=arr.map((x,i)=>({x:PL+(n===1?iw/2:iw*i/(n-1)), y:PT+ih-(x.pct/100)*ih, v:x.pct, t:x.time}));
  let grid='';
  [0,25,50,75,100].forEach(g=>{ const y=PT+ih-(g/100)*ih;
    grid+='<line x1="'+PL+'" y1="'+y+'" x2="'+(W-PR)+'" y2="'+y+'" stroke="#eef1f6" stroke-width="1"/>'+
      '<text x="'+(PL-6)+'" y="'+(y+3)+'" text-anchor="end" font-size="9" fill="#98a2b3">'+g+'</text>'; });
  const path=pts.map((p,i)=>(i?'L':'M')+p.x.toFixed(1)+' '+p.y.toFixed(1)).join(' ');
  const area=path+' L '+pts[pts.length-1].x.toFixed(1)+' '+(PT+ih)+' L '+pts[0].x.toFixed(1)+' '+(PT+ih)+' Z';
  let dots='';
  pts.forEach((p,i)=>{ const col=p.v>=85?'#16a34a':(p.v>=70?'#2563eb':'#f59e0b');
    dots+='<circle cx="'+p.x.toFixed(1)+'" cy="'+p.y.toFixed(1)+'" r="3.5" fill="'+col+'"><title>'+esc(p.t.slice(5,16))+' · '+p.v+'%</title></circle>'; });
  const fill='<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6366f1" stop-opacity=".28"/><stop offset="1" stop-color="#6366f1" stop-opacity="0"/></linearGradient></defs>';
  return fill+'<svg viewBox="0 0 '+W+' '+H+'" class="trend-svg">'+grid+
    '<path d="'+area+'" fill="url(#ag)"></path>'+
    '<path d="'+path+'" fill="none" stroke="#6366f1" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"></path>'+dots+'</svg>';
}
// 题型掌握雷达：按题型统计正确率
function typeRadarData(){
  const log=effLogAll(); const m={};
  const types=['single','multiple','judge','blank','short','think','comprehensive','coding'];
  types.forEach(t=>m[t]={t,right:0,total:0});
  subjIds().forEach(sid=>(log[sid]||[]).forEach(r=>(r.detail||[]).forEach(q=>{
    if(!m[q.type]||!q.graded) return; m[q.type].total++; if(!q.wrong) m[q.type].right++;
  })));
  return types.map(t=>({t,label:({single:'单选',multiple:'多选',judge:'判断',blank:'填空',short:'简答',think:'思考',comprehensive:'综合',coding:'编程'})[t],
    acc:m[t].total?Math.round(m[t].right/m[t].total*100):0,total:m[t].total}));
}
// 雷达图（SVG）
function radarSVG(data){
  const has=data.some(x=>x.total>0);
  const C=120,R=88,N=data.length;
  const pt=(i,r)=>{ const a=-Math.PI/2+2*Math.PI*i/N; return {x:C+r*Math.cos(a),y:C+r*Math.sin(a)}; };
  let rings='';
  [0.25,0.5,0.75,1].forEach(f=>{ const p=data.map((_,i)=>pt(i,R*f));
    rings+='<polygon points="'+p.map(v=>v.x.toFixed(1)+','+v.y.toFixed(1)).join(' ')+'" fill="none" stroke="#eef1f6" stroke-width="1"/>'; });
  let axes='',labels='';
  data.forEach((d,i)=>{ const e=pt(i,R); const o=pt(i,R+16);
    axes+='<line x1="'+C+'" y1="'+C+'" x2="'+e.x.toFixed(1)+'" y2="'+e.y.toFixed(1)+'" stroke="#eef1f6" stroke-width="1"/>';
    const anchor=o.x<C-6?'end':(o.x>C+6?'start':'middle');
    labels+='<text x="'+o.x.toFixed(1)+'" y="'+(o.y+3).toFixed(1)+'" text-anchor="'+anchor+'" font-size="10" fill="#667085">'+d.label+'</text>'; });
  const poly=has?data.map((d,i)=>{ const p=pt(i,R*(d.acc/100)); return p.x.toFixed(1)+','+p.y.toFixed(1); }).join(' '):'';
  const shape=has?'<polygon points="'+poly+'" fill="rgba(99,102,241,.22)" stroke="#6366f1" stroke-width="2"/>'+
    data.map((d,i)=>{ const p=pt(i,R*(d.acc/100)); return '<circle cx="'+p.x.toFixed(1)+'" cy="'+p.y.toFixed(1)+'" r="2.6" fill="#6366f1"><title>'+d.label+' '+d.acc+'% ('+d.total+'题)</title></circle>'; }).join(''):'';
  return '<svg viewBox="0 0 240 240" class="radar-svg">'+rings+axes+shape+labels+'</svg>';
}
/* 专注热力图：按「天」显示，四档切换 今天 / 近三天 / 近七天 / 其他时间
   「其他时间」= 7~30 天前的历史（更早的日子），避免一上来铺满一大片格子 */
const HEAT_TABS=[['today','今天'],['d3','近三天'],['d7','近七天'],['other','其他时间']];
let HEAT_SCOPE=jget('fx_heat_scope','d7');
if(['today','d3','d7','other'].indexOf(HEAT_SCOPE)<0) HEAT_SCOPE='d7';
function setHeatScope(s){ HEAT_SCOPE=s; jset('fx_heat_scope',s); renderStats(); }
function heatDays(scope){
  const t=todayStr(), out=[];
  if(scope==='today') out.push(t);
  else if(scope==='d3') for(let i=2;i>=0;i--) out.push(dayAdd(t,-i));
  else if(scope==='other') for(let i=30;i>=7;i--) out.push(dayAdd(t,-i));
  else for(let i=6;i>=0;i--) out.push(dayAdd(t,-i));
  return out;
}
function pomoHeatmapHTML(scope){
  scope=(scope&&['today','d3','d7','other'].indexOf(scope)>=0)?scope:HEAT_SCOPE;
  const l=pomoLog(), days=heatDays(scope), t=todayStr();
  let mins=0, act=0, paperSum=0, pomoSum=0;
  const cells=days.map(key=>{
    const rec=l[key]||{}, sm=dayMinutes(rec), min=sm.total;
    if(min>0){ act++; mins+=min; paperSum+=sm.paper; pomoSum+=sm.pomo; }
    let lv=0; if(min>0) lv=1; if(min>=15) lv=2; if(min>=30) lv=3; if(min>=60) lv=4;
    const d=new Date(key+'T00:00:00');
    const lb=key===t?'今天':((d.getMonth()+1)+'/'+d.getDate());
    return '<div class="hm-day'+(key===t?' is-today':'')+'" title="'+key+' · 总 '+min+' 分钟（做题 '+sm.paper+'′ · 番茄 '+sm.pomo+'′）">'+
      '<span class="hm-lb">'+lb+'</span><span class="hm-cell lv'+lv+'"></span>'+
      '<span class="hm-min">'+(min?min+'′':'—')+'</span>'+
      (min&&sm.pomo>0?'<span class="hm-pomo">🍅'+sm.pomo+'′</span>':'')+'</div>';
  }).join('');
  const avg=act?Math.round(mins/act):0;
  const rangeName=({today:'今天',d3:'近三天',d7:'近七天',other:'其他时间（7~30 天前）'})[scope]||'';
  const sum='<div class="hm-sum">'+rangeName+' · 有记录 <b>'+act+'</b> 天 · 累计 <b>'+mins+'</b> 分钟'+(act?' · 日均 <b>'+avg+'</b> 分钟 · ✍️ 做题 <b>'+paperSum+'</b> 分 · 🍅 番茄 <b>'+pomoSum+'</b> 分':'')+'</div>';
  const legend='<div class="hm-legend">少 <span class="hm-cell lv0"></span><span class="hm-cell lv1"></span><span class="hm-cell lv2"></span><span class="hm-cell lv3"></span><span class="hm-cell lv4"></span> 多</div>';
  return '<div class="hm-days'+(scope==='today'?' one':'')+'">'+cells+'</div>'+sum+legend;
}

function renderStats(){
  const box=document.getElementById('stats-box'); if(!box) return;
  const arr=statsRangeData(STATS_RANGE);
  const total=arr.reduce((a,x)=>a+x.min,0), cnt=arr.reduce((a,x)=>a+x.count,0);
  const totalPaper=arr.reduce((a,x)=>a+(Number(x.paperMin)||0),0), totalPomo=arr.reduce((a,x)=>a+(Number(x.pomoMin)||0),0);
  const activeDays=arr.filter(x=>x.min>0).length, avg=activeDays?Math.round(total/activeDays):0;
  const best=arr.reduce((a,x)=>x.min>a.min?x:a,arr[0]||{min:0});
  let h='<div class="pg-head"><h2>学习时长统计</h2><span class="pg-sub">番茄钟 + 做题计时 · 自动同步</span></div>';
  h+='<div class="stat-hero"><div class="sh-label">近 '+STATS_RANGE+' 天认真学习总时长</div>'+
    '<div class="sh-num">'+total+' <span>分钟 · 约 '+(total/60).toFixed(1)+' 小时</span></div>'+
    '<div class="sh-label">共 '+cnt+' 个番茄 · 有效学习 '+activeDays+' 天</div>'+
    '<div class="sh-split"><span>✍️ 做题计时 <b>'+totalPaper+'</b> 分钟</span><span>🍅 番茄钟专注 <b>'+totalPomo+'</b> 分钟</span></div></div>';
  h+='<div class="stat-cards"><div><b>'+cnt+'</b><span>番茄总数</span></div>'+
    '<div><b>'+avg+'</b><span>日均(分)</span></div>'+
    '<div><b>'+(best.min||0)+'</b><span>单日最高</span></div>'+
    '<div><b>'+pomoStreak()+'</b><span>连续打卡</span></div></div>';
  h+='<div class="range-switch">'+[7,14,21].map(n=>
    '<button class="btn btn-mini'+(STATS_RANGE===n?' on':'')+'" onclick="setStatsRange('+n+')">近 '+n+' 天</button>').join('')+'</div>';
  // 各科正确率（按科目分开看）
  const accs=subjectAccuracy();
  h+='<div class="chart-card"><div class="chart-title">🎯 各科正确率</div>'+
    '<div class="chart-sub">每科分开统计 · 只算已判分的题（未自评主观题不计入）</div>';
  if(!accs.length) h+='<div class="chart-empty">还没有判分记录<br>做完一套交卷后，这里会按科目显示正确率 📊</div>';
  else h+='<div class="acc-list">'+accs.map(x=>{
    const color=x.acc>=85?'#16a34a':(x.acc>=70?'#f59e0b':'#ef4444');
    return '<div class="acc-row"><div class="acc-head"><span class="acc-name">'+esc(x.name)+'</span>'+
      '<span class="acc-pct" style="color:'+color+'">'+x.acc+'%</span></div>'+
      '<div class="acc-bar"><i style="width:'+x.acc+'%;background:'+color+'"></i></div>'+
      '<div class="acc-foot">答对 '+x.right+' / '+x.total+' 题</div></div>';
  }).join('')+'</div>';
  h+='</div>';

  const items=subjectTotals(arr), pieTotal=items.reduce((a,x)=>a+x.value,0);
  h+='<div class="chart-card"><div class="chart-title">🥧 时间都花在哪科</div>'+
    '<div class="chart-sub">按专注科目统计 · 一个番茄只算一科</div>';
  if(!pieTotal) h+='<div class="chart-empty">还没有专注记录<br>去底部「专注」开始一个番茄钟吧 🍅</div>';
  else h+='<div class="donut-row">'+donutSVG(items,pieTotal)+'<div class="legend">'+
    items.map(x=>'<div class="legend-item"><span class="legend-dot" style="background:'+x.color+'"></span>'+
      '<span class="legend-name">'+esc(x.name)+'</span><span class="legend-val">'+x.value+' 分 · '+Math.round(x.value/pieTotal*100)+'%</span></div>').join('')+'</div></div>';
  h+='</div>';
  h+='<div class="chart-card"><div class="chart-title">📊 每日学习时长</div>'+
    '<div class="chart-sub">单位：分钟 · <span class="bar-key bar-key-pomo"></span>番茄钟 <span class="bar-key bar-key-paper"></span>做题计时 · 两段加起来是当天总时长</div>'+barsHTML(arr)+'</div>';
  // --- 看板升级：正确率趋势 + 题型雷达 + 番茄热力图 ---
  const trend=accuracyTrend();
  h+='<div class="chart-card"><div class="chart-title">📈 正确率趋势（最近 '+trend.length+' 次）</div>'+
    '<div class="chart-sub">每次交卷的得分率 · 鼠标/长按圆点看日期</div>';
  if(!trend.length) h+='<div class="chart-empty">交卷后这里会画出正确率走势 📈</div>';
  else { const avg=Math.round(trend.reduce((a,x)=>a+x.pct,0)/trend.length);
    h+='<div class="trend-wrap">'+lineChartSVG(trend)+'</div>'+
      '<div class="trend-foot">近 '+trend.length+' 次平均 <b>'+avg+'%</b> · 最高 '+Math.max.apply(null,trend.map(x=>x.pct))+'% · 最低 '+Math.min.apply(null,trend.map(x=>x.pct))+'%</div>'; }
  h+='</div>';
  const rd=typeRadarData();
  h+='<div class="chart-card"><div class="chart-title">🕸️ 各题型掌握度</div>'+
    '<div class="chart-sub">按题型统计已判分题目的正确率 · 越靠外越强</div>'+
    '<div class="radar-wrap">'+radarSVG(rd)+'</div>'+
    '<div class="radar-legend">'+rd.map(x=>'<span class="rl"><i style="background:'+(x.total?(x.acc>=80?'#16a34a':(x.acc>=60?'#f59e0b':'#ef4444')):'#cbd5e1')+'"></i>'+x.label+' '+(x.total?x.acc+'%':'—')+'</span>').join('')+'</div></div>';
  h+='<div class="chart-card"><div class="chart-title">🟩 专注热力图</div>'+
    '<div class="chart-sub">按天记录专注时长 · 颜色越深当天学得越久</div>'+
    '<div class="hm-tabs">'+HEAT_TABS.map(x=>'<button class="btn btn-mini'+(HEAT_SCOPE===x[0]?' on':'')+'" onclick="setHeatScope(\''+x[0]+'\')">'+x[1]+'</button>').join('')+'</div>'+
    pomoHeatmapHTML()+'</div>';
  h+='<div class="chart-card"><div class="chart-title">💡 数据说明</div>'+
    '<div class="chart-sub" style="line-height:1.9;margin:0">认真学习时长 = 每套模拟卷的自动做题计时（交卷时按实际用时计入所选科目）+ 手动番茄钟完成记录。做题切页面、刷新都不会打断计时，单套最多计 180 分钟。每日总时长同步到番茄钟打卡日历，查看时会把「做题时长」和「番茄钟时长」分开显示。数据随同一条链接跨设备同步。</div></div>';
  box.innerHTML=h;
}


/* ============================================================
   拓展模块：① 冲刺计划 ② 模拟考场 ③ 学习报告 ④ 成就
   全部数据以 fx_ 前缀存本地并随同一链接云同步
   ============================================================ */

/* ---------- ① 考试倒计时 + 每日冲刺计划（可编辑） ---------- */
const LS_SPRINT='fx_sprint_check', LS_SPRINT_EDIT='fx_sprint_edit';
// 勾选按天存：昨天的手动勾选不会带到今天
function sprintChecks(){
  const v=jget(LS_SPRINT,null), t=todayStr();
  if(v&&v.date===t&&v.map&&typeof v.map==='object') return v.map;
  return {};
}
function setSprintChecks(map){ jset(LS_SPRINT,{date:todayStr(),map:map||{}}); }
/* 清单编辑：{date, goal:{key:n}, hidden:{key:1}, custom:[{id,text,goal,unit,done}]}
   目标量与「今天不做」按天重置；自定义任务跨天保留（勾选每天清零）。 */
function sprintEdit(){
  const t=todayStr(), e=jget(LS_SPRINT_EDIT,null);
  if(e&&e.date===t&&e.goal&&e.hidden&&Array.isArray(e.custom)) return e;
  const fresh={date:t,goal:{},hidden:{},custom:((e&&e.custom)||[]).map(c=>({id:c.id,text:c.text,unit:c.unit,goal:c.goal,done:false}))};
  try{ jset(LS_SPRINT_EDIT,fresh); }catch(err){}
  return fresh;
}
function renderSprintBoth(){ try{ renderSprint(); }catch(e){} try{ renderToday(); }catch(e){} }
function saveSprintEdit(e){ e.date=todayStr(); jset(LS_SPRINT_EDIT,e); renderSprintBoth(); }
function spClose(){ document.querySelectorAll('.modal-mask').forEach(m=>m.remove()); }
function toggleSprintCheck(key){
  if(key.indexOf('custom|')===0){
    const ed=sprintEdit(); const c=(ed.custom||[]).find(x=>x.id===key.slice(7));
    if(c){ c.done=!c.done; saveSprintEdit(ed); } return;
  }
  const c=sprintChecks(); c[key]=!c[key]; setSprintChecks(c); renderSprintBoth();
}
function examCountdowns(){
  const out=[];
  subjIds().forEach(sid=>{ const c=getExamCfg(sid); if(!c.examDate) return;
    out.push({sid,name:c.name||((SUBJ[sid]||{}).short||sid),date:c.examDate,days:daysLeft(sid)}); });
  return out.sort((a,b)=>(a.days===null?999:a.days)-(b.days===null?999:b.days));
}
function sprintItems(){
  // 每项按真实做题数据判定完成（done），完成即自动划掉，无需手动勾选；
  // 已完成的项仍保留在清单里，给用户「今天做了多少」的正反馈。
  const items=[];
  subjIds().forEach(sid=>{
    const div=Math.max(1, daysLeft(sid)===null?7:Math.max(1,daysLeft(sid)));
    const sw=sweepStat(sid);
    if(sw.all){ const rem=Math.max(0,sw.all-sw.done);
      items.push({key:sid+'|sweep',sid,color:'c1',text:'通刷客观题',
        detail:rem?('还剩 '+rem+' 道'):('已完成 '+sw.done+'/'+sw.all+' 道'),
        goal:rem?Math.min(rem,Math.ceil(rem/div)):0,unit:'道',done:rem===0}); }
    const rf=reinfStat(sid);
    if(rf.all){ items.push({key:sid+'|reinf',sid,color:'c2',text:'巩固错题',
        detail:rf.pending?('待攻克 '+rf.pending+' 道'):('全部攻克 '+rf.all+' 道'),
        goal:rf.pending?Math.min(rf.pending,Math.ceil(rf.pending/div)):0,unit:'道',done:rf.pending===0}); }
    const g=subjGateState(sid);
    if(g.all){ const rem=Math.max(0,g.all-g.done);
      items.push({key:sid+'|subj',sid,color:'c3',text:'主观题练满',
        detail:rem?('练满 '+g.done+'/'+g.all+' 道'):('已练满 '+g.all+' 道'),
        goal:rem?Math.min(rem,Math.ceil(rem/div)):0,unit:'道',done:rem===0}); }
    if(setsModeOf(sid)!=='off'){ const dt=dailyOf(sid), sg=setsGoalOf(sid), left=Math.max(0,sg-(dt.sets||0));
      items.push({key:sid+'|sets',sid,color:'c1',text:'完成套卷',
        detail:left?('今日 '+sg+' 套，还差 '+left+' 套'):('今日 '+sg+' 套已完成'),
        goal:left,unit:'套',done:left===0}); }
  });
  // 套用用户编辑：隐藏的剔除、目标量以编辑值为准、自定义任务追加到末尾
  const ed=sprintEdit();
  const list=items.filter(x=>!ed.hidden[x.key]);
  list.forEach(x=>{ const g=ed.goal[x.key];
    if(g!=null&&g!==''&&isFinite(Number(g))){ x.goal=Math.max(0,Math.round(Number(g))); x.edited=true; } });
  (ed.custom||[]).forEach(c=>list.push({key:'custom|'+c.id,cid:c.id,custom:true,sid:null,color:'c4',
    text:c.text,detail:'自定义任务 · 每天保留',
    goal:Number(c.goal)||0,unit:c.unit||'项',done:!!c.done}));
  return list;
}
function renderSprint(){
  const box=document.getElementById('sprint-box'); if(!box) return;
  const cds=examCountdowns(), items=sprintItems(), checks=sprintChecks(), t=todayStr();
  let h='<div class="pg-head"><h2>每日冲刺计划</h2><span class="pg-sub">按剩余天数自动安排 · '+t+'</span></div>';
  h+='<div class="sec-title">🎯 考试倒计时</div>';
  if(!cds.length) h+='<div class="chart-empty">还没设考试日期<br>去「每日任务 → 设置考试」添加吧</div>';
  else h+='<div class="cd-list">'+cds.map(x=>{
    const tone=x.days===null?'ok':(x.days<0?'done':(x.days<=3?'hot':(x.days<=7?'warn':'ok')));
    const num=x.days===null?'—':(x.days<0?'已考':x.days===0?'今天':x.days);
    return '<div class="cd-card '+tone+'" data-gosub="'+x.sid+'" style="cursor:pointer"><div class="cd-ic">⏳</div><div class="cd-body"><b>'+esc(x.name)+'</b><span>'+esc(x.date||'')+'</span></div><div class="cd-days">'+num+(x.days===null||x.days<0?'':'<small>天</small>')+'</div></div>';
  }).join('')+'</div>';
  const doneN=items.filter(x=>x.done||checks[x.key]).length;
  const pct=items.length?Math.round(doneN/items.length*100):0;
  const ed=sprintEdit(), hiddenN=Object.keys(ed.hidden||{}).length;
  h+='<div class="sec-title sp-sec"><span>📋 今日冲刺清单</span><button class="btn btn-mini" onclick="spAddTask()">＋ 添加任务</button></div>';
  h+='<div class="sprint-prog"><div class="sp-top"><b>今日完成 '+doneN+' / '+items.length+' 项</b><span>'+pct+'%</span></div><div class="tg-bar"><i style="width:'+pct+'%"></i></div><div class="sp-hint">点右侧「改」可改目标量、今天不做、删掉这条；也能添加自己的任务 · 做完自动划掉</div></div>';
  if(!items.length) h+='<div class="sweep-done">🎉 当前没有待攻克任务，保持节奏！<br><button class="btn btn-primary" onclick="goExam(\''+subjIds()[0]+'\')">▶ 去做一套卷</button></div>';
  else h+='<div class="sprint-list">'+items.map(x=>{
    const on=x.done||!!checks[x.key];
    const title=x.custom?x.text:((SUBJ[x.sid]||{}).short||x.sid)+' · '+x.text;
    return '<div class="sp-item '+(on?'done':'')+(x.custom?' custom':'')+'" onclick="toggleSprintCheck(\''+x.key+'\')"><div class="sp-check '+(on?'on':'')+'">'+(on?'✓':'')+'</div><div class="sp-main"><b>'+esc(title)+'</b><span>'+esc(x.detail)+'</span></div><div class="sp-goal sp-'+x.color+'">'+((x.goal||0)>0?(x.goal+' '+x.unit):(on?'✓':'—'))+'</div><button class="sp-edit" onclick="event.stopPropagation();spEditItem(\''+x.key+'\')" title="编辑这条任务">改</button></div>';
  }).join('')+'</div>';
  if(hiddenN||(ed.custom||[]).length) h+='<div class="sp-foot">'+
    (hiddenN?'<button class="btn btn-mini btn-ghost" onclick="spRestoreHidden()">↺ 恢复今天不做的 '+hiddenN+' 项</button>':'')+
    '<button class="btn btn-mini btn-ghost" onclick="spResetToday()">重置今天</button></div>';
  h+='<div class="today-actions" style="margin-top:14px"><button class="btn btn-ghost" onclick="openExamCfg()">⚙ 设置考试日期</button><button class="btn btn-ghost" onclick="showView(\'mock\')">📜 模拟考成绩单</button></div>';
  box.innerHTML=h;
}

/* ---- 冲刺清单编辑：改目标量 / 今天不做 / 自定义任务 / 重置今天 ---- */
function spFindItem(key){ return sprintItems().find(x=>x.key===key); }
function spEditItem(key){
  const it=spFindItem(key); if(!it) return;
  const name=it.custom?it.text:((SUBJ[it.sid]||{}).short||it.sid)+' · '+it.text;
  let h='<div class="modal-mask" onclick="if(event.target===this)this.remove()"><div class="modal sp-modal"><h3>编辑任务</h3>';
  h+='<div class="sp-ed-name">'+esc(name)+'</div>';
  h+='<label class="sp-ed-row"><span>今日目标</span><input id="sp-ed-goal" type="number" min="0" max="999" value="'+(it.goal||0)+'"><b>'+esc(it.unit)+'</b></label>';
  if(it.custom) h+='<label class="sp-ed-row"><span>任务内容</span><input id="sp-ed-text" type="text" maxlength="40" value="'+esc(it.text)+'"></label>';
  h+='<div class="sp-ed-tip">目标量只安排今天的计划；设成 0 等于今天不安排这条</div>';
  h+='<div class="modal-btns">'+(it.custom
    ?'<button class="btn btn-ghost" onclick="spDelCustom(\''+it.cid+'\')">删除任务</button>'
    :'<button class="btn btn-ghost" onclick="spHideItem(\''+key+'\')">今天不做</button>')+
    '<button class="btn btn-primary" onclick="spSaveItem(\''+key+'\')">保存</button></div></div></div>';
  const wrap=document.createElement('div'); wrap.innerHTML=h; document.body.appendChild(wrap.firstElementChild);
}
function spSaveItem(key){
  const gEl=document.getElementById('sp-ed-goal'), tEl=document.getElementById('sp-ed-text');
  const g=Math.max(0,Math.min(999,Math.round(Number(gEl?gEl.value:0)||0)));
  const ed=sprintEdit();
  if(key.indexOf('custom|')===0){
    const c=(ed.custom||[]).find(x=>x.id===key.slice(7));
    if(c){ c.goal=g; if(tEl&&tEl.value.trim()) c.text=tEl.value.trim().slice(0,40); if(g===0) c.done=false; }
  } else ed.goal[key]=g;
  spClose(); saveSprintEdit(ed);
}
function spHideItem(key){ const ed=sprintEdit(); ed.hidden[key]=1; spClose(); saveSprintEdit(ed); }
function spRestoreHidden(){ const ed=sprintEdit(); ed.hidden={}; saveSprintEdit(ed); }
function spDelCustom(id){
  if(!confirm('删除这个自定义任务？')) return;
  const ed=sprintEdit(); ed.custom=(ed.custom||[]).filter(x=>x.id!==id);
  spClose(); saveSprintEdit(ed);
}
function spAddTask(){
  let h='<div class="modal-mask" onclick="if(event.target===this)this.remove()"><div class="modal sp-modal"><h3>＋ 添加任务</h3>';
  h+='<label class="sp-ed-row"><span>任务内容</span><input id="sp-new-text" type="text" maxlength="40" placeholder="例如：背单词 30 个"></label>';
  h+='<label class="sp-ed-row"><span>今日目标</span><input id="sp-new-goal" type="number" min="1" max="999" value="1"><b><input id="sp-new-unit" class="sp-unit-in" type="text" maxlength="4" value="项"></b></label>';
  h+='<div class="sp-ed-tip">自定义任务会跨天保留，勾选状态每天清零</div>';
  h+='<div class="modal-btns"><button class="btn btn-ghost" onclick="spClose()">取消</button><button class="btn btn-primary" onclick="spSaveNew()">添加</button></div></div></div>';
  const wrap=document.createElement('div'); wrap.innerHTML=h; document.body.appendChild(wrap.firstElementChild);
}
function spSaveNew(){
  const tEl=document.getElementById('sp-new-text'), gEl=document.getElementById('sp-new-goal'), uEl=document.getElementById('sp-new-unit');
  const t=(tEl?tEl.value:'').trim();
  if(!t){ alert('先写一下任务内容'); return; }
  const g=Math.max(1,Math.min(999,Math.round(Number(gEl?gEl.value:1)||1)));
  const u=((uEl?uEl.value:'项')||'项').trim().slice(0,4)||'项';
  const ed=sprintEdit(); ed.custom=ed.custom||[];
  ed.custom.push({id:'c'+Date.now().toString(36)+Math.random().toString(36).slice(2,5),
    text:t.slice(0,40),goal:g,unit:u,done:false});
  spClose(); saveSprintEdit(ed);
}
function spResetToday(){
  if(!confirm('重置今天的冲刺清单？\n勾选状态、目标量、今天不做的设置都会恢复（自定义任务保留）')) return;
  const ed=sprintEdit(); ed.goal={}; ed.hidden={}; (ed.custom||[]).forEach(c=>c.done=false);
  setSprintChecks({}); saveSprintEdit(ed);
}

/* ---------- ② 模拟考场（全真计时） ---------- */
const LS_MOCK_RUN='fx_mock_run', LS_MOCK_RESULT='fx_mock_result';
/* 计时只在「进入考场」后走动：paused=true 表示有一场未完成但已暂停（刷新/离开页面即暂停），
   remainMs 存剩余毫秒，所以关掉页面、切到别的 App 都不会偷偷扣时间，也不会自动交白卷。 */
const MOCK={active:false,paused:false,sid:null,duration:0,startMs:0,deadline:0,remainMs:0,round:null,timer:null};
let MOCK_PICK={sid:null,duration:60};
// 注意：结束模考时写「空标记」而不是删键——云端同步会把缺失的键用旧值补齐，直接删会让旧模考复活
function mockClearRun(){ try{ jset(LS_MOCK_RUN,{none:1}); }catch(e){} }
function mockRun(){ const r=jget(LS_MOCK_RUN,null); return (r&&!r.none)?r:null; }
function mockResults(){ return jget(LS_MOCK_RESULT,[]); }
function mockPersist(){
  if(!MOCK.active){ mockClearRun(); return; }
  const left=MOCK.paused?MOCK.remainMs:Math.max(0,MOCK.deadline-Date.now());
  jset(LS_MOCK_RUN,{sid:MOCK.sid,duration:MOCK.duration,startMs:MOCK.startMs,remainMs:left,round:MOCK.round,paused:!!MOCK.paused});
}
// 删除模拟考成绩时，一并删掉它写进「做题记录/档案」的那一条，保证正确率、等级、趋势同步回退
function mockDropLogOf(r){
  if(!r||!r.sid) return;
  const log=jget(LS.log,{}); const arr=log[r.sid]||[];
  const idx=arr.findIndex(x=>String(x.time)===String(r.time)&&Number(x.total)===Number(r.total)&&x.mode==='mock');
  if(idx>=0){ addTombstones([delTombKey(r.sid,arr[idx])]); arr.splice(idx,1); log[r.sid]=arr; jset(LS.log,log); }
  const p=getProfile();
  if(p[r.sid]){
    const hi=(p[r.sid].history||[]).findIndex(x=>String(x.time)===String(r.time)&&Number(x.score)===Number(r.total));
    if(hi>=0) p[r.sid].history.splice(hi,1);
    p[r.sid].best=(p[r.sid].history||[]).reduce((m,x)=>Math.max(m,histPct(x)),0);
    saveProfile(p); refreshLevels();
    try{ recomputeMastery(r.sid); }catch(e){}
  }
}
function mockDelResult(idx){ const rs=mockResults(); if(idx<0||idx>=rs.length) return;
  if(!confirm('删除这条模拟考成绩记录？\n（模拟考成绩单独统计，不影响刷题正确率与等级）')) return;
  const r=rs[idx]; rs.splice(idx,1); jset(LS_MOCK_RESULT,rs);
  try{ mockDropLogOf(r); }catch(e){}
  try{ pushSync(true); }catch(e){}
  renderMock(); renderAllPanels(); }
function mockClearResults(){ const rs=mockResults(); if(!rs.length) return;
  if(!confirm('确定清空全部模拟考成绩记录？\n（模拟考成绩单独统计，不影响刷题正确率与等级）')) return;
  rs.forEach(r=>{ try{ mockDropLogOf(r); }catch(e){} });
  jset(LS_MOCK_RESULT,[]); renderMock(); renderAllPanels();
  try{ pushSync(true); }catch(e){} }
function mockTypeName(t){ return ({single:'单选题',multiple:'多选题',judge:'判断题',blank:'填空题',short:'简答题',think:'思考题',comprehensive:'综合题',coding:'编程题'})[t]||t; }
function mockSetupHTML(){
  const rs=mockResults(); let h='<div class="pg-head"><h2>模拟考场</h2><span class="pg-sub">全真计时 · 交卷前不看解析</span></div>';
  const curSid=MOCK_PICK.sid&&SUBJ[MOCK_PICK.sid]?MOCK_PICK.sid:(activeSubj||subjIds()[0]);
  const curDur=MOCK_PICK.duration||60;
  // 有一场没做完（已暂停计时）：先给继续/放弃，避免一进页面就偷偷跑表
  if(MOCK.active){
    const left=Math.ceil(MOCK.remainMs/1000);
    const mm=Math.floor(left/60), ss=left%60;
    h+='<div class="mock-pending"><div class="mp-main"><b>⏸ 上次有一场模拟考没做完</b><span>'+esc((SUBJ[MOCK.sid]||{}).short||MOCK.sid)+' · 剩余 '+mm+':'+String(ss).padStart(2,'0')+' · 离开页面时已暂停计时</span></div><div class="mp-acts"><button class="btn btn-primary" onclick="mockContinue()">▶ 继续考试</button><button class="btn btn-ghost" onclick="mockDrop()">放弃</button></div></div>';
  }
  h+='<div class="chart-card"><div class="chart-title">⏱️ 开始一场模拟考</div><div class="chart-sub">选科目和时长，<b>点「进入考场」才开始倒计时</b>；中途离开页面会自动暂停，回来点继续接着计时</div>';
  h+='<div class="mock-pick">'+subjIds().map(sid=>'<button class="mock-sub '+(sid===curSid?'on':'')+'" data-mocksub="'+sid+'" onclick="mockPickSub(\''+sid+'\')">'+esc((SUBJ[sid]||{}).short||sid)+'</button>').join('')+'</div>';
  h+='<div class="mock-durs">'+[30,60,90].map(m=>'<button class="btn btn-mini '+(m===curDur?'on':'')+'" data-mockdur="'+m+'" onclick="mockPickDur('+m+')">'+m+' 分钟</button>').join('')+'</div>';
  h+='<div class="mock-custom"><span>自定义时长</span><input type="number" min="5" max="180" value="'+curDur+'" onchange="mockPickDur(this.value)"> <span>分钟</span></div>';
  h+='<button class="btn btn-primary" style="width:100%;margin-top:14px" onclick="startMock()">▶ 进入考场</button></div>';
  h+='<div class="sec-title">📜 历史成绩单</div>';
  if(!rs.length) h+='<div class="chart-empty">还没有模拟考记录<br>完成一场后这里会显示成绩单</div>';
  else h+=rs.slice().reverse().map((r,i)=>{ const idx=rs.length-1-i;
    return '<div class="mock-rec"><div class="mock-rec-main" onclick="mockShowResult('+idx+')"><div><b>'+esc((SUBJ[r.sid]||{}).short||r.sid)+'</b> · '+esc(r.time)+'</div><div class="mock-rec-score">'+r.pct+'% <small>/ '+r.duration+'分钟</small></div></div><button class="mock-del" onclick="mockDelResult('+idx+')" title="删除这条记录">🗑</button></div>';
  }).join('')+'<button class="btn btn-mini btn-ghost" style="margin-top:8px" onclick="mockClearResults()">清空全部记录</button>';
  h+='<div class="chart-card" style="margin-top:14px"><div class="chart-title">📏 考场规则</div><div class="chart-sub" style="line-height:1.9;margin:0">① 选好科目和时长进入考场，顶部显示倒计时，到点自动交卷；② 交卷前答案解析保持锁定，切回复习大纲可能看到原题答案，请自觉遵守；③ 中途退出视为放弃，可重新开始；④ 成绩单含各题型得分、用时、正确率和错题清单，可单独删除或清空。</div></div>';
  return h;
}
function mockPickSub(sid){ MOCK_PICK.sid=sid; document.querySelectorAll('[data-mocksub]').forEach(b=>b.classList.toggle('on',b.dataset.mocksub===sid)); }
function mockPickDur(m){ m=Math.max(5,Math.min(180,parseInt(m)||60)); MOCK_PICK.duration=m;
  document.querySelectorAll('[data-mockdur]').forEach(b=>b.classList.toggle('on',+b.dataset.mockdur===m)); }
function startMockFor(sid){ MOCK_PICK.sid=sid; MOCK_PICK.duration=MOCK_PICK.duration||60; startMock(); }
function startMockDefault(){ const sid=activeSubj||subjIds()[0]; if(!sid){ alert('请先添加科目'); return; } startMockFor(sid); }
function renderMock(){ const box=document.getElementById('mock-box'); if(box) box.innerHTML=mockSetupHTML(); }
function startMock(){
  const sid=MOCK_PICK.sid||subjIds()[0], dur=MOCK_PICK.duration||60;
  if(!sid){ alert('请先添加科目'); return; }
  if(MOCK.active&&!confirm('还有一场模拟考没做完（已暂停），开始新的一场会覆盖它，确定吗？')) return;
  newPaper(sid,{mode:'mock',scope:'all'});
  const now=Date.now();
  MOCK.active=true; MOCK.paused=false; MOCK.sid=sid; MOCK.duration=dur;
  MOCK.startMs=now; MOCK.deadline=now+dur*60000; MOCK.remainMs=dur*60000; MOCK.round=state[sid].round;
  mockPersist();                    // 只有点「进入考场」才会写 run 并开始跑表
  goExam(sid); mockStartTimer(); window.scrollTo({top:0,behavior:'instant'});
}
function mockFmt(left){
  const sec=Math.max(0,Math.ceil(left/1000));
  return String(Math.floor(sec/60)).padStart(2,'0')+':'+String(sec%60).padStart(2,'0');
}
function mockRenderTime(left){
  const el=document.getElementById('mock-time'); if(el) el.textContent=mockFmt(left);
  const bar=document.getElementById('mock-bar'); if(bar) bar.classList.toggle('urgent',left<=5*60000&&left>0);
}
function mockTick(){
  if(!MOCK.active||MOCK.paused) return;
  const left=Math.max(0,MOCK.deadline-Date.now());
  MOCK.remainMs=left;
  mockRenderTime(left);
  mockPersist();                       // 每秒把剩余时间落盘，刷新也不会多扣
  if(left<=0) mockFinish(true);
}
function mockStartTimer(){
  if(MOCK.timer) clearInterval(MOCK.timer);
  MOCK.paused=false;
  document.body.classList.add('mock-active');
  mockShowBar();
  mockRenderTime(MOCK.remainMs);       // 进入立即显示剩余时间，不等第一次 tick
  MOCK.timer=setInterval(mockTick,1000);
}
function mockPause(){
  if(!MOCK.active||MOCK.paused) return;
  MOCK.remainMs=Math.max(0,MOCK.deadline-Date.now());
  MOCK.paused=true;
  if(MOCK.timer){ clearInterval(MOCK.timer); MOCK.timer=null; }
  mockPersist();
  mockShowBar();                       // 浮条切成「已暂停 + 继续」
}
function mockResumeTimer(){
  if(!MOCK.active) return;
  if(MOCK.remainMs<=0){ mockFinish(true); return; }
  MOCK.paused=false;
  MOCK.deadline=Date.now()+MOCK.remainMs;
  mockStartTimer(); mockPersist();
}
function mockShowBar(){
  let bar=document.getElementById('mock-bar');
  if(!bar){ bar=document.createElement('div'); bar.id='mock-bar'; bar.className='mock-bar'; document.body.appendChild(bar); }
  const paused=!!MOCK.paused;
  bar.innerHTML='<div class="mb-inner"><span class="mb-label">'+(paused?'⏸ 已暂停':'⏱️ 模拟考')+'</span><span class="mb-time" id="mock-time">--:--</span>'+
    (paused?'<button class="btn btn-primary" onclick="mockResumeTimer()">▶ 继续</button>'
           :'<button class="btn btn-ghost" onclick="mockPause()">⏸ 暂停</button>')+
    '<button class="btn btn-primary" onclick="mockFinish(false)">交卷</button></div>';
  bar.style.display='flex';
  bar.classList.toggle('paused',paused);
  mockRenderTime(paused?MOCK.remainMs:Math.max(0,MOCK.deadline-Date.now()));
}
function mockHideBar(){ const bar=document.getElementById('mock-bar'); if(bar) bar.style.display='none';
  if(MOCK.timer){ clearInterval(MOCK.timer); MOCK.timer=null; }
  document.body.classList.remove('mock-active'); }
function mockAbandon(){ if(!confirm('放弃本次模拟考？当前作答将被清空，且不计成绩。')) return;
  MOCK.active=false; MOCK.paused=false; MOCK.remainMs=0;
  mockClearRun();
  mockHideBar(); showView('mock'); renderMock(); }
function mockFinish(auto){
  if(!MOCK.active) return;
  if(!MOCK.paused) MOCK.remainMs=Math.max(0,MOCK.deadline-Date.now());
  MOCK.active=false; MOCK.paused=false; mockHideBar();
  const sid=MOCK.sid; if(!sid||!state[sid]){ showView('mock'); return; }
  // 未作答直接交卷（白卷）不写入记录，避免 0 分把等级/正确率拉垮
  const blank=!Object.keys(state[sid].ans||{}).length&&!Object.keys(state[sid].selfScore||{}).length;
  if(blank||(state[sid].submitted&&!totalOf(state[sid]))){
    mockClearRun();
    alert('这一场没有作答，已作废，不计入成绩和正确率。');
    showView('mock'); renderMock(); return;
  }
  if(!state[sid].submitted) submitPaper(sid,true);
  const st=state[sid];
  const usedMin=Math.max(1,Math.round((MOCK.duration*60000-MOCK.remainMs)/60000));
  const full=fullOf(st)||100, total=totalOf(st), pct=Math.round(total/full*100);
  const det=detailOf(st), byType={}; let di=0;
  st.sections.forEach(sec=>sec.questions.forEach(()=>{
    const d=det[di++]; if(!d) return; const k=sec.type; if(!byType[k]) byType[k]={right:0,total:0,got:0,full:0};
    const b=byType[k]; b.total++; b.full+=Number(d.per||0);
    if(d.graded){ b.got+=Number(d.selfScore||0); if(!d.wrong) b.right++; }
  }));
  const wrongList=det.filter(d=>d.graded&&d.wrong).map(d=>({stem:d.stem,kp:d.kp,type:d.type,ans:d.ans,userAns:d.userAns,explain:d.explain}));
  const result={sid,time:nowStr(),duration:MOCK.duration,usedMin,total,full,pct,byType,wrongList,auto:!!auto};
  const rs=mockResults(); rs.push(result); jset(LS_MOCK_RESULT,rs);
  mockClearRun();
  MOCK.remainMs=0;
  mockShowResult(rs.length-1);
  try{ renderAllPanels(); }catch(e){}
}
function mockShowResult(idx){
  const r=mockResults()[idx]; if(!r) return;
  const types=Object.keys(r.byType||{});
  let h='<div class="modal-mask" onclick="if(event.target===this)this.remove()"><div class="modal wide" style="max-width:520px"><h3>📋 模拟考成绩单</h3>';
  h+='<div class="mock-result-hero"><div><b>'+esc((SUBJ[r.sid]||{}).short||r.sid)+'</b><span>'+esc(r.time)+' · '+(r.auto?'到点自动交卷':'手动交卷')+'</span></div><div class="mr-pct">'+r.pct+'%<small>得分率</small></div></div>';
  h+='<div class="stat-cards" style="grid-template-columns:repeat(3,1fr)"><div><b>'+r.total+'/'+r.full+'</b><span>得分/满分</span></div><div><b>'+r.usedMin+'</b><span>用时(分)</span></div><div><b>'+r.duration+'</b><span>限时(分)</span></div></div>';
  h+='<div class="sec-title">各题型得分</div><div class="mock-types">';
  types.forEach(t=>{ const b=r.byType[t]; const rate=b.total?Math.round(b.right/b.total*100):0;
    h+='<div class="mock-type"><div><b>'+mockTypeName(t)+'</b><span>'+b.right+'/'+b.total+' 题 · '+b.got+'/'+b.full+' 分</span></div><div class="acc-bar" style="width:74px"><i style="width:'+rate+'%;background:'+(rate>=80?'#16a34a':(rate>=60?'#f59e0b':'#ef4444'))+'"></i></div><b>'+rate+'%</b></div>'; });
  h+='</div>';
  h+='<div class="sec-title">错题清单（'+(r.wrongList||[]).length+'）</div>';
  if(!(r.wrongList||[]).length) h+='<div class="chart-empty">全部答对，太棒了！🎉</div>';
  else h+=r.wrongList.slice(0,20).map((w,i)=>'<div class="mock-wrong"><b>'+(i+1)+'. '+esc(qtext(w).slice(0,80))+'</b><div>考点：'+esc(w.kp)+' · 正确答案：'+esc(ansDisplay(w))+' · 你的作答：'+esc(Array.isArray(w.userAns)?w.userAns.join(''):(w.userAns||'空'))+'</div></div>').join('');
  h+='<div class="modal-btns"><button class="btn btn-primary" onclick="this.closest(\'.modal-mask\').remove()">完成</button></div></div></div>';
  const wrap=document.createElement('div'); wrap.innerHTML=h; document.body.appendChild(wrap.firstElementChild);
}
/* 页面打开时只「恢复成暂停态」，绝不自动开考、不自动交卷：
   用户点「继续考试」才重新计算 deadline 并开始跑表。 */
function mockRestore(){
  const run=mockRun(); if(!run) return;
  if(!SUBJ[run.sid]){ mockClearRun(); return; }
  // 旧版只存了绝对 deadline，刷新后必然显示成「乱计时」，这类残留直接丢弃
  if(run.remainMs==null){ mockClearRun(); return; }
  let left=Number(run.remainMs);
  if(!isFinite(left)||left<0) left=0;
  MOCK.active=true; MOCK.paused=true; MOCK.sid=run.sid; MOCK.duration=Number(run.duration)||60;
  MOCK.startMs=Number(run.startMs)||Date.now(); MOCK.round=run.round; MOCK.remainMs=left;
  mockPersist();
}
function mockContinue(){
  if(!MOCK.active) return;
  const sid=MOCK.sid;
  if(!state[sid]||state[sid].submitted) newPaper(sid,{mode:'mock',scope:'all'});
  goExam(sid);
  window.scrollTo({top:0,behavior:'instant'});
  if(MOCK.remainMs<=0){ mockFinish(true); return; }
  mockResumeTimer();
}
function mockDrop(){
  if(!confirm('放弃上次没做完的模拟考？当前作答将被清空，且不计成绩。')) return;
  MOCK.active=false; MOCK.paused=false; MOCK.remainMs=0;
  mockClearRun();
  mockHideBar(); renderMock();
}
// 切到别的 App / 锁屏 / 关页面：立刻暂停并落盘，回来不会白扣时间
document.addEventListener('visibilitychange',()=>{ if(document.hidden&&MOCK.active&&!MOCK.paused){ try{ mockPause(); }catch(e){} } });
window.addEventListener('pagehide',()=>{ if(MOCK.active){ try{ if(!MOCK.paused) MOCK.remainMs=Math.max(0,MOCK.deadline-Date.now()); mockPersist(); }catch(e){} } });

/* ---------- ③ 学习报告 / 周报 ---------- */
const REPORT_RANGE={offset:0};
function ymd(d){ return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); }
function reportRange(){
  const d=new Date(todayStr()+'T00:00:00'); const day=d.getDay()||7;
  d.setDate(d.getDate()-day+1-REPORT_RANGE.offset*7);
  const start=ymd(d), e=new Date(d.getTime()); e.setDate(e.getDate()+6);
  return {start,end:ymd(e)};
}
function reportLabel(){ return REPORT_RANGE.offset===0?'本周':(REPORT_RANGE.offset===1?'上周':REPORT_RANGE.offset+' 周前'); }
function reportData(){
  const {start,end}=reportRange();
  const log=effLogAll(); let papers=0,right=0,total=0; const pcts=[];
  subjIds().forEach(sid=>(log[sid]||[]).forEach(r=>{
    const dt=String(r.time||'').slice(0,10); if(dt<start||dt>end) return;
    papers++; pcts.push(Math.round((Number(r.total)||0)/(Number(r.full)||100)*100));
    (r.detail||[]).forEach(q=>{ if(q.graded){ total++; if(!q.wrong) right++; } });
  }));
  const l=pomoLog(); let pomoMin=0,pomoCnt=0,activeDays=0;
  Object.keys(l).forEach(dt=>{ if(dt>=start&&dt<=end){ pomoMin+=l[dt].min||0; pomoCnt+=l[dt].count||0; if((l[dt].min||0)>0) activeDays++; } });
  let mastered=0; subjIds().forEach(sid=>{ const rr=jget('fx_reinf_'+sid,{}); Object.keys(rr).forEach(k=>{ if(rr[k].mastered) mastered++; }); });
  const p=getProfile(); const weak=[];
  subjIds().forEach(sid=>Object.keys(p[sid].kp||{}).forEach(kp=>weak.push({sid,kp,v:masteryOf(sid,kp)})));
  weak.sort((a,b)=>a.v-b.v);
  return {start,end,papers,right,total,acc:total?Math.round(right/total*100):0,
    avg:pcts.length?Math.round(pcts.reduce((a,b)=>a+b,0)/pcts.length):0,
    pomoMin,pomoCnt,activeDays,mastered,weak:weak.slice(0,5)};
}
function reportAdvice(d){
  const a=[];
  if(!d.total) a.push('本周还没有判分记录，先去完成一套模拟题吧');
  else if(d.acc<70) a.push('正确率偏低，建议先通刷客观题并巩固错题，把基础打牢');
  else if(d.acc<85) a.push('基础不错，主攻薄弱知识点和主观题练满 2 遍');
  else a.push('正确率优秀，可进入模拟考场做限时演练');
  if(d.activeDays<4) a.push('有效学习天数偏少，保持每天至少 1 个番茄');
  if(d.papers<3) a.push('套卷练习不足，建议每天完成 1 套');
  return a.join('；')+'。';
}
// 学习报告里的学习进度卡片（与 renderProgress 同口径，抽出来复用）
function reportProgressCards(){
  const log=effLogAll(); let h='';
  subjIds().forEach(sid=>{
    const recs=log[sid]||[]; const lv=calcLevel(sid);
    const scores=recs.map(r=>{ const f=Number(r.full)||100; return Math.round((Number(r.total)||0)/f*100); });
    const avg=scores.length?Math.round(scores.reduce((a,b)=>a+b,0)/scores.length):0;
    h+='<div class="prog-card"><div class="pc-head"><b>'+esc(SUBJ[sid].name)+'</b><span class="lv-badge" style="background:'+TIERS[lv].color+'">L'+lv+'</span></div>'+
      '<div class="pc-stats"><div>做题 <b>'+recs.length+'</b> 套</div><div>均分 <b>'+avg+'</b>%</div><div>等级 <b>'+TIERS[lv].name+'</b></div></div>'+
      '<div class="pc-spark">'+(scores.length?scores.slice(-8).map(s=>'<span class="sp" style="height:'+Math.max(8,s)+'%" title="'+s+'%"></span>').join(''):'<span class="pc-empty">暂无成绩</span>')+'</div></div>';
  });
  return h;
}
function renderReport(){
  const box=document.getElementById('report-box'); if(!box) return;
  const d=reportData();
  let h='<div class="pg-head"><h2>学习报告</h2><span class="pg-sub">'+d.start+' ~ '+d.end+' · 可截图分享</span></div>';
  h+='<div class="range-switch">'+[0,1,2].map(o=>'<button class="btn btn-mini '+(REPORT_RANGE.offset===o?'on':'')+'" onclick="reportWeek('+o+')">'+(o===0?'本周':o===1?'上周':'前周')+'</button>').join('')+'</div>';
  // 学习进度并入学习报告：每科等级 / 做题套数 / 均分 / 近8次趋势
  h+='<div class="sec-title">📈 学习进度</div><div class="prog-grid report-prog">'+reportProgressCards()+'</div>';
  h+='<div class="report-sheet"><div class="rs-head"><b>📚 考试复习 · '+reportLabel()+'学习报告</b><span>'+d.start+' 至 '+d.end+'</span></div>';
  h+='<div class="report-grid">'+[
    ['📝','做题套数',d.papers+' 套'],['🎯','正确率',d.acc+'%'],['📈','平均得分率',d.avg+'%'],['🍅','专注时长',d.pomoMin+' 分'],
    ['🔥','有效学习',d.activeDays+' 天'],['🛡️','攻克错题',d.mastered+' 道'],['⏱️','番茄个数',d.pomoCnt+' 个'],['🏆','连续打卡',pomoStreak()+' 天']
  ].map(x=>'<div class="rg-cell"><span class="rg-ic">'+x[0]+'</span><b>'+x[2]+'</b><span>'+x[1]+'</span></div>').join('')+'</div>';
  h+='<div class="rs-sec"><b>🎯 学习表现</b><p>'+(d.total?('做题 '+d.papers+' 套，答对 '+d.right+'/'+d.total+' 题，正确率 '+d.acc+'%，平均得分率 '+d.avg+'%。'):'本周还没有判分记录，完成一套模拟题后这里会自动统计。')+'</p></div>';
  h+='<div class="rs-sec"><b>🍅 专注投入</b><p>累计专注 '+d.pomoMin+' 分钟（'+d.pomoCnt+' 个番茄），有效学习 '+d.activeDays+' 天。</p></div>';
  h+='<div class="rs-sec"><b>📕 薄弱知识点</b><p>'+(d.weak.length?d.weak.map(w=>esc((SUBJ[w.sid]||{}).short||w.sid)+'·'+esc(w.kp)+'('+w.v+'%)').join('、'):'数据不足，继续做题后自动分析')+'</p></div>';
  h+='<div class="rs-sec"><b>💡 下周建议</b><p>'+esc(reportAdvice(d))+'</p></div>';
  h+='<div class="rs-foot">数据来自本机做题 / 番茄记录 · 同一链接跨设备同步</div></div>';
  h+='<div class="today-actions"><button class="btn btn-ghost" onclick="copyReport()">📄 复制文字版</button></div>';
  box.innerHTML=h;
}
function reportWeek(o){ REPORT_RANGE.offset=o; renderReport(); }
function reportText(){
  const d=reportData();
  return '【考试复习 · '+reportLabel()+'学习报告】\n'+d.start+' ~ '+d.end+
    '\n做题 '+d.papers+' 套 · 正确率 '+d.acc+'% · 平均得分率 '+d.avg+'%'+
    '\n专注 '+d.pomoMin+' 分钟（'+d.pomoCnt+' 个番茄）· 有效学习 '+d.activeDays+' 天'+
    '\n攻克错题 '+d.mastered+' 道 · 连续打卡 '+pomoStreak()+' 天'+
    '\n薄弱点：'+(d.weak.length?d.weak.map(w=>((SUBJ[w.sid]||{}).short||w.sid)+'·'+w.kp+'('+w.v+'%)').join('、'):'暂无')+
    '\n建议：'+reportAdvice(d);
}
function copyReport(){ const t=reportText();
  if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(()=>alert('报告文字已复制')).catch(()=>fallbackCopy(t));
  else fallbackCopy(t); }
function fallbackCopy(t){ try{ const ta=document.createElement('textarea'); ta.value=t; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); alert('报告文字已复制'); }catch(e){ alert(t); } }

/* ---------- ④ 成就系统 + 连续打卡 ---------- */
const LS_ACHV='fx_achv';
function achvRec(){ return jget(LS_ACHV,{}); }
function achievements(){
  const log=effLogAll(); let papers=0,right=0,total=0,bestPct=0;
  subjIds().forEach(sid=>(log[sid]||[]).forEach(r=>{
    papers++; const pct=Math.round((Number(r.total)||0)/(Number(r.full)||100)*100); if(pct>bestPct) bestPct=pct;
    (r.detail||[]).forEach(q=>{ if(q.graded){ total++; if(!q.wrong) right++; } });
  }));
  const pomoAll=Object.values(pomoLog()).reduce((a,x)=>a+(x.count||0),0);
  const pomoDays=Object.values(pomoLog()).filter(x=>(x.min||0)>0).length;
  const accs=subjectAccuracy(), bestAcc=accs.length?accs[0].acc:0;
  let sweepAll=false,reinfAll=false,unlockedAny=false;
  subjIds().forEach(sid=>{ const sw=sweepStat(sid); if(sw.all&&sw.done===sw.all) sweepAll=true;
    const rf=reinfStat(sid); if(rf.all&&rf.pending===0) reinfAll=true;
    if(subjGateState(sid).unlocked) unlockedAny=true; });
  const rec=achvRec();
  const defs=[
    {key:'first',icon:'🏅',name:'初出茅庐',desc:'完成第一套模拟题',got:papers>=1},
    {key:'right10',icon:'🎯',name:'小试牛刀',desc:'累计答对 10 道题',got:right>=10},
    {key:'right100',icon:'💪',name:'答题能手',desc:'累计答对 100 道题',got:right>=100},
    {key:'streak7',icon:'🔥',name:'七日之约',desc:'连续学习 7 天',got:pomoStreak()>=7},
    {key:'acc90',icon:'💯',name:'精准打击',desc:'单科正确率 ≥90%（≥20 题）',got:accs.some(a=>a.total>=20&&a.acc>=90)},
    {key:'perfect',icon:'🌟',name:'满分时刻',desc:'单次模拟考得分率 100%',got:bestPct>=100&&papers>0},
    {key:'sweep',icon:'🚀',name:'通刷达人',desc:'某科客观题全部通刷一遍',got:sweepAll},
    {key:'reinf',icon:'🛡️',name:'错题克星',desc:'某科错题全部连对攻克',got:reinfAll},
    {key:'unlock',icon:'🔓',name:'开放题解锁',desc:'某科主观题达标解锁开放题',got:unlockedAny},
    {key:'pomo50',icon:'🍅',name:'番茄达人',desc:'累计完成 50 个番茄',got:pomoAll>=50},
    {key:'days7',icon:'📅',name:'积少成多',desc:'累计学习满 7 天',got:pomoDays>=7},
    {key:'papers20',icon:'📚',name:'题海悍将',desc:'累计完成 20 套模拟题',got:papers>=20}
  ];
  return defs.map(x=>Object.assign({},x,{got:!!x.got,date:rec[x.key]||null}));
}
function checkAchievements(silent){
  const rec=achvRec(), fresh=[];
  achievements().forEach(a=>{ if(a.got&&!rec[a.key]){ rec[a.key]=todayStr(); fresh.push(a); } });
  if(fresh.length){ jset(LS_ACHV,rec);
    if(!silent) try{ alert('🏆 解锁新成就：'+fresh.map(a=>a.icon+a.name).join('、')); }catch(e){} }
  return fresh;
}
function renderAchieve(){
  const box=document.getElementById('achieve-box'); if(!box) return;
  const list=achievements(), got=list.filter(a=>a.got).length;
  let h='<div class="pg-head"><h2>成就徽章</h2><span class="pg-sub">已解锁 '+got+' / '+list.length+'</span></div>';
  h+='<div class="achv-hero"><div class="ah-flame">🔥</div><div><b>连续打卡 '+pomoStreak()+' 天</b><span>坚持就是胜利，继续保持！</span></div></div>';
  h+='<div class="achv-grid">'+list.map(a=>'<div class="achv-item '+(a.got?'got':'lock')+'"><div class="ai-ic">'+a.icon+'</div><b>'+esc(a.name)+'</b><span>'+esc(a.desc)+'</span>'+(a.got?'<div class="ai-date">'+esc(a.date)+' 解锁</div>':'<div class="ai-prog">未解锁</div>')+'</div>').join('')+'</div>';
  box.innerHTML=h;
}

/* ---------- 视图注册 ---------- */
VIEWS.push('words','pomo','stats','kyhome','sprint','mock','report');
VIEW_TITLE.words='背单词'; VIEW_TITLE.pomo='番茄钟'; VIEW_TITLE.stats='统计'; VIEW_TITLE.kyhome='考研板块';
VIEW_TITLE.sprint='每日冲刺'; VIEW_TITLE.mock='模拟考场'; VIEW_TITLE.report='学习报告';

/* ============================================================
   顶层板块：期末复习 / 考研
   数据驱动配置：后期往考研板块加「专业课学习」等模块，
   只需在 BOARDS.kaoyan 的 tabs / menu / views 里补一项即可。
   ============================================================ */
const BOARDS={
  final:{
    id:'final', name:'期末复习', home:'dash',
    sub:'📚 期末冲刺 · 26-27学年第一学期',
    hint:'全部功能 · 快捷导航以外的页面',
    foot:'首页 / 做题 / 专注 / 统计 → 用快捷导航直达',
    tabs:[['dash','🏠','首页'],['subjects','✏️','做题'],['pomo','🍅','专注'],['stats','📊','统计'],
          ['today','📅','每日任务',1],['history','🗂','做题记录',1],['mock','⏱️','模拟考场',1],['report','📋','学习报告',1]],
    menu:[['today','📅','每日任务'],['progress','📈','做题进度'],['mastery','🎯','熟练度'],
          ['history','🗂','做题记录'],['wrong','📕','错题本'],['mgr','⚙️','科目管理'],
          ['ai','🤖','AI阅卷'],['help','❓','使用说明']],
    views:['dash','today','subjects','progress','mastery','history','wrong','mgr','ai','help','pomo','stats','sprint','mock','report']
  },
  kaoyan:{
    id:'kaoyan', name:'考研', home:'kyhome',
    sub:'🎓 考研板块 · 持续加入新模块',
    hint:'考研板块 · 后期持续加入专业课等内容',
    foot:'背单词已就位 · 专业课学习等内容后期加入',
    tabs:[['kyhome','🎓','考研'],['words','🔤','背单词']],
    menu:[['kyhome','🏠','板块首页'],['help','❓','使用说明']],
    views:['kyhome','words','help']
  }
};
/* 考研板块默认不开启：只有明确添加后才出现在顶栏与菜单里，
   默认就是一屏纯粹的期末复习，避免用不上的模块干扰。 */
function kyOn(){ return jget('fx_ky_on',0)===1; }
function setKyOn(v){
  jset('fx_ky_on',v?1:0);
  renderBoardSwitch();
  try{ pushSync(true); }catch(e){}   // 让「加/减板块」立即跟随账号同步，换设备一致
}
function currentBoard(){
  const b=jget('fx_board','final');
  if(b==='kaoyan'&&!kyOn()) return 'final';
  return BOARDS[b]?b:'final';
}
function saveBoard(b){ jset('fx_board',b); }
function boardOfView(v){
  const cur=currentBoard();
  if(BOARDS[cur]&&BOARDS[cur].views.indexOf(v)>=0) return cur;  // 优先留在当前板块
  for(const k in BOARDS){
    if(k==='kaoyan'&&!kyOn()) continue;   // 未添加的板块不参与归属判断
    if(BOARDS[k].views.indexOf(v)>=0) return k;
  }
  return null;
}
/* 顶栏 / 菜单里的板块切换按钮由状态驱动渲染 */
function renderBoardSwitch(){
  const cur=currentBoard(), on=kyOn();
  const top=document.getElementById('board-switch');
  if(top){
    top.innerHTML='<button class="board-btn'+(cur==='final'?' active':'')+'" data-board="final"><span class="bb-ico">📚</span>期末复习<span class="bb-sub">期末冲刺</span></button>'+
      (on
        ? '<button class="board-btn'+(cur==='kaoyan'?' active':'')+'" data-board="kaoyan"><span class="bb-ico">🎓</span>考研<span class="bb-sub">持续扩展</span></button>'
        : '<button class="board-btn add" data-ky-add="1" title="需要考研时再添加"><span class="bb-ico">＋</span>添加考研板块<span class="bb-sub">按需开启</span></button>');
  }
  const menu=document.getElementById('menu-board-switch');
  if(menu){
    menu.innerHTML='<button class="mbs-btn'+(cur==='final'?' active':'')+'" data-board="final">📚 期末复习</button>'+
      (on
        ? '<button class="mbs-btn'+(cur==='kaoyan'?' active':'')+'" data-board="kaoyan">🎓 考研</button>'
        : '<button class="mbs-btn add" data-ky-add="1">＋ 添加考研板块</button>');
  }
}
function addKaoyanBoard(){
  if(kyOn()){ switchBoard('kaoyan'); return; }
  if(!confirm('添加「考研板块」？\n会新增背单词、考研计划等模块，和期末复习互不影响，之后也可以随时移除。')) return;
  setKyOn(1);
  switchBoard('kaoyan');
  adToast&&adToast('已添加考研板块，可在板块首页随时移除');
}
function removeKaoyanBoard(){
  if(!confirm('移除「考研板块」？\n板块入口会收起，背单词进度等数据仍会保留，重新添加后继续用。')) return;
  setKyOn(0);
  switchBoard('final');
  adToast&&adToast('已移除考研板块，只保留期末复习');
}
function tabItemHTML(x){ return '<button class="tabbar-item'+(x[3]?' wide-only':'')+'" data-view="'+x[0]+'"><span class="ti-ico">'+x[1]+'</span><span>'+x[2]+'</span></button>'; }
function menuItemHTML(x){
  return '<button class="menu-item" data-view="'+x[0]+'"><span class="mi-ico">'+x[1]+'</span>'+
    '<span class="mi-txt">'+x[2]+'</span>'+
    (x[0]==='wrong'?'<span class="mi-badge" id="mb-wrong" style="display:none">0</span>':'')+'</button>';
}
function applyBoard(b){
  if(!BOARDS[b]) return;
  saveBoard(b);
  const c=BOARDS[b];
  const tab=document.getElementById('tabbar'); if(tab) tab.innerHTML='<div class="side-head"><b>📚 复习工作台</b><span>快捷导航</span></div>'+c.tabs.map(tabItemHTML).join('')+'<div class="side-foot">错题本、科目管理、AI阅卷等更多功能，点右上角 ☰ 打开。</div>';
  const mg=document.getElementById('menu-grid');
  if(mg){ mg.innerHTML=c.menu.map(menuItemHTML).join('');
    mg.style.gridTemplateColumns='repeat('+Math.min(4,Math.max(1,c.menu.length))+',1fr)'; }
  const mh=document.getElementById('menu-hint'); if(mh) mh.textContent=c.hint;
  const mf=document.getElementById('menu-foot'); if(mf) mf.textContent=c.foot;
  const ts=document.getElementById('tb-sub'); if(ts) ts.textContent=c.sub;
  renderBoardSwitch();
  renderChrome();
}
function switchBoard(b){ if(!BOARDS[b]) return; closeMenu(); applyBoard(b); showView(BOARDS[b].home); }

/* ---------- 考研板块首页（后期模块的落点） ---------- */
function renderKyHome(){
  const box=document.getElementById('kyhome-box'); if(!box) return;
  const prog=wordsProg(), cfg=wordsCfg(), done=wordsTodayDone();
  const learned=Object.keys(prog).length;
  const mastered=Object.keys(prog).filter(w=>(prog[w].box||0)>=4).length;
  let h='<div class="pg-head"><h2>考研板块</h2><span class="pg-sub">背单词 · 持续扩展</span></div>';
  h+='<div class="ky-hero"><div class="kh-label">🎓 考研备考 · 长期积累</div>'+
    '<div class="kh-num">'+done+' <span>/ '+(cfg.goal||20)+' 词 今日背诵</span></div>'+
    '<div class="kh-label">已学 '+learned+' 词 · 已掌握 '+mastered+' 词 · 连续打卡 '+wordsStreak()+' 天</div></div>';
  h+='<div class="sec-title">板块模块</div>';
  const mods=[
    {v:'words',ico:'🔤',name:'背单词',desc:'四/六级/考研词库 · 艾宾浩斯遗忘曲线复习',soon:false},
    {ico:'📖',name:'专业课学习',desc:'专业课资料、知识点梳理与真题练习',soon:true},
    {ico:'📅',name:'考研计划 / 倒计时',desc:'按考试日期安排长期复习节奏',soon:true}
  ];
  mods.forEach(m=>{
    h+='<div class="ky-mod'+(m.soon?' soon':'')+'"'+(m.soon?'':' data-view="'+m.v+'"')+'>'+
      '<div class="km-ico">'+m.ico+'</div><div class="km-body">'+
      '<div class="km-name">'+m.name+(m.soon?'<span class="km-tag">后期加入</span>':'<span class="km-tag live">已就位</span>')+'</div>'+
      '<div class="km-desc">'+m.desc+'</div></div>'+
      (m.soon?'':'<span class="km-go">→</span>')+'</div>';
  });
  h+='<div class="ky-note">💡 这个板块专门放考研相关内容。背单词是第一个模块，后面会按你的需要加入专业课学习、考研计划等内容；加入时会自动出现在底部导航和这里，不影响期末复习板块。</div>';
  h+='<div style="margin:16px 0 6px;text-align:center"><button class="btn btn-ghost" style="font-size:12px;opacity:.75" data-ky-remove="1">移除考研板块（回到纯期末复习）</button></div>';
  box.innerHTML=h;
}


/* ---------------- 初始化 ---------------- */
// 进入视图时：自动跟随所属板块 + 按需渲染
const _origShowView=showView;
showView=function(v){
  if(MODAL_VIEWS[v]){ _origShowView(v); return; }   // 弹窗不触发板块切换，留在当前板块
  // 离开做题页 -> 模考自动暂停（只暂停不交卷），并对非做题页收起浮条
  if(v!=='subjects'&&MOCK.active&&!MOCK.paused) mockPause();
  const b=boardOfView(v);
  if(b && b!==currentBoard()) applyBoard(b);
  _origShowView(v);
  if(v==='subjects'){ if(MOCK.active) mockShowBar(); }
  else { const bar=document.getElementById('mock-bar'); if(bar&&MOCK.active) bar.style.display='none'; }
  if(v==='dash') renderDashboard();
  if(v==='words') renderWords();
  if(v==='pomo') renderPomo();
  if(v==='stats') renderStats();
  if(v==='kyhome') renderKyHome();
  // 其余面板每次进入都按最新数据重绘（避免停留在初始化时的旧/空内容）
  if(v==='progress') renderProgress();
  if(v==='mastery') renderMastery();
  if(v==='history') renderHistory();
  if(v==='wrong') renderWrongPanel();
  if(v==='today') renderToday();
  if(v==='sprint') renderSprint();
  if(v==='mock') renderMock();
  if(v==='report') renderReport();
  // 兜底自愈：任何情况下都不允许出现「没有任何视图显示」的空白页
  if(!document.querySelector('.view.on')){
    const home=BOARDS[currentBoard()].home;
    _origShowView(home);
    if(home==='dash') renderDashboard();
    if(home==='kyhome') renderKyHome();
  }
};
/* ---------------- 进度云备份（自动同步 + 恢复码） ---------------- */
const SYNC_SC='5MCIOOJZOB';
const LS_UID='fx_sync_uid', LS_TS='fx_sync_ts', LS_SIG='fx_sync_sig';
/* 账号系统：登录后用账号绑定的 uid，优先于链接 u 参数与本地缓存，保证一人一份进度 */
const LS_AUTH_TOKEN='fx_auth_token', LS_AUTH_USER='fx_auth_user';
/* 本地进度的归属标记：登录后写入当前账号 uid。
   推送前校验，防止「同一浏览器切换账号」时把上一个账号的本地进度推到新账号云端。 */
const LS_OWNER='fx_auth_owner';
var AUTH_UID='', AUTH_USER=null;
/* 默认码与链接绑定：电脑 / 手机 / 平板只要打开同一条链接，就自动读写同一份云端进度，
   不用在每台设备上复制「同进度链接」或手输恢复码。服务端把默认码映射到真实进度文件。
   链接里显式带 &u=恢复码 时仍优先用该码（兼容旧链接与「取回进度」）。 */
const DEFAULT_UID='SC'+SYNC_SC;
function bindUid(v){
  let u=''; try{ u=localStorage.getItem(LS_UID)||''; }catch(e){}
  if(u!==v){
    try{
      localStorage.setItem(LS_UID,v);
      localStorage.removeItem(LS_TS); localStorage.removeItem(LS_SIG);
      sessionStorage.removeItem('fx_pull_once');
    }catch(e){}
  }
  return v;
}
function syncUid(){
  if(AUTH_UID) return AUTH_UID;   // 已登录账号优先，链接参数不能切到别人的进度
  try{
    const qu=new URLSearchParams(location.search).get('u');
    if(qu&&/^[A-Za-z0-9_-]{4,32}$/.test(qu)) return bindUid(qu);
  }catch(e){}
  return bindUid(DEFAULT_UID);
}
function syncShareUrl(){
  return location.href.split('?')[0]+'?sharecode='+SYNC_SC+'&u='+encodeURIComponent(syncUid());
}
/* 资料类键含代码 / HTML 明文会被网关 WAF 拦截，用 base64 编码后可正常传输；
   未交卷的试卷、AI Key 不上云（前者换设备本就该重新组卷，后者属隐私）。 */
function b64enc(s){
  const bytes=new TextEncoder().encode(s); let bin='';
  for(let i=0;i<bytes.length;i++) bin+=String.fromCharCode(bytes[i]);
  return btoa(bin);
}
function b64dec(s){
  const bin=atob(s), bytes=new Uint8Array(bin.length);
  for(let i=0;i<bin.length;i++) bytes[i]=bin.charCodeAt(i);
  return new TextDecoder().decode(bytes);
}
const SYNC_SKIP=/^fx_(sync_|auth_)/;   // 同步元数据与登录态都不上云；未交卷的卷子也上云，做到一半另一台能接着看
const SYNC_CORE=/^fx_(log|wrong|profile|config|daily|exams|board|mastery|origin_|pomo_|words_|level|sprint|mock|achv|prof_clean|subjects|removed_subj|mat_map)/;
function curSlim(v){
  // 卷子精简：去掉拍照原图（体积大）；已交卷的只留完成标记，避免另一台又冒出旧卷子
  try{
    const o=JSON.parse(v);
    if(!o||typeof o!=='object') return '';
    if(o.submitted) return JSON.stringify({submitted:true,round:o.round,_done:1});
    delete o.photos;
    return JSON.stringify(o);
  }catch(e){ return ''; }
}
function syncCollect(fileMode, minimal){
  const d={};
  try{
    for(let i=0;i<localStorage.length;i++){
      const k=localStorage.key(i);
      if(!k||k.indexOf('fx_')!==0) continue;
      if(k===LS_UID||k===LS_TS||k===LS_SIG||isAIStoreKey(k)||k===LS_AUTH_TOKEN||k===LS_AUTH_USER) continue;
      let v=localStorage.getItem(k);
      if(!v) continue;
      if(!fileMode){
        if(SYNC_SKIP.test(k)) continue;                  // 同步元数据不上传
        if(minimal&&!SYNC_CORE.test(k)) continue;       // 降级时只传核心记录
        if(k.indexOf('fx_cur_')===0){ v=curSlim(v); if(!v) continue; }
        // 统一 base64：做题记录含 <b> 标签、代码片段等明文，会偶发触发网关 WAF 403，
        // 编码后无明文特征，云端按原样存取、前端拉取时解码（兼容旧格式明文）。
        d[k]='b64:'+b64enc(v); continue;
      }
      d[k]=v;
    }
  }catch(e){}
  return d;
}
function syncSig(d){
  const s=JSON.stringify(d); let h=0;
  for(let i=0;i<s.length;i++){ h=((h<<5)-h+s.charCodeAt(i))|0; }
  return s.length+'_'+h;
}
function syncApi(){ return './api/sync?sharecode='+SYNC_SC+'&uid='+encodeURIComponent(syncUid()); }
/* 同步 / 账号接口统一带上登录令牌（服务端据此判定进度归属） */
function syncHeaders(extra){
  const h=Object.assign({},extra||{});
  const t=authToken(); if(t) h.Authorization='Bearer '+t;
  return h;
}
function syncLocalTs(){ try{ return Number(localStorage.getItem(LS_TS)||0)||0; }catch(e){ return 0; } }
function syncHasRecords(v){
  try{
    if(typeof v==='string'&&v.indexOf('b64:')===0) v=b64dec(v.slice(4));
    const o=JSON.parse(v||'{}');
    return !!(o&&typeof o==='object'&&Object.keys(o).some(k=>Array.isArray(o[k])&&o[k].length>0));
  }catch(e){ return false; }
}
function syncRecordCount(v){
  try{
    if(typeof v==='string'&&v.indexOf('b64:')===0) v=b64dec(v.slice(4));
    const o=JSON.parse(v||'{}')||{}; let n=0;
    Object.keys(o).forEach(k=>{ if(Array.isArray(o[k])) n+=o[k].length; });
    return n;
  }catch(e){ return 0; }
}
/* 拉取完成前不允许推送，否则「刚打开就切走」会把本机旧数据盖掉云端的新进度。
   用 var 避免页面刷新瞬间脚本未执行完时的暂时性死区报错。 */
var syncPullDone=false;
/* 切换恢复码 / 取回进度时：刷新前的 pagehide 会触发一次上传，
   此时本机可能是清缓存后的空数据，会把云端备份冲掉 —— 刷新前先拦住。 */
var syncBlockPush=false;
/* 本地进度是否属于当前登录账号。未登录（旧恢复码模式）不限制。 */
function syncOwnerOk(){
  if(!AUTH_UID) return true;
  try{
    const o=localStorage.getItem(LS_OWNER)||'';
    if(o) return o===AUTH_UID;
    // 老版本升级上来的页面没有归属标记：仅当本地恢复码就是本账号时才放行
    const u=localStorage.getItem(LS_UID)||'';
    return !u||u===AUTH_UID;
  }catch(e){ return true; }
}
function pushSync(force, minimal){
  if(syncBlockPush) return;
  // 归属不符（本地还留着别的账号的进度）→ 一律不推，等登录流程清空后再同步
  if(!syncOwnerOk()) return;
  if(!syncPullDone){
    if(force) setTimeout(function(){ pushSync(true,minimal); },600);
    return;
  }
  // 定时检查时若本机没有任何新改动，直接跳过：不再每 8 秒把整包进度重新编码一遍拖慢页面
  if(!force && !window.__fxDirty) return;
  const rev=window.__fxRev||0;
  const d=syncCollect(false,!!minimal), sig=syncSig(d)+(minimal?'_min':'');
  if(!force){ try{ if(localStorage.getItem(LS_SIG)===sig) return; }catch(e){} }
  try{
    const body=JSON.stringify({uid:syncUid(),data:d});
    // 小包开启 keepalive：切到微信后台 / 关闭页面时浏览器也会把这次上传发完，
    // 换设备才能立刻拿到刚做的题。大包（自定义资料）超过浏览器 64KB 限制会自动降级。
    fetch(syncApi(),{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),
      body:body,keepalive:body.length<60000})
      .then(r=>{ if(!r.ok) throw new Error('HTTP '+r.status); return r.json(); })
      .then(j=>{
        if(j&&j.ok){ try{
          if(!minimal) localStorage.setItem(LS_SIG,sig);
          localStorage.setItem(LS_TS,String(j.ts||Date.now()));
          localStorage.setItem('fx_sync_cloud_ts',String(j.ts||Date.now()));
          if((window.__fxRev||0)===rev) window.__fxDirty=false;
          syncPullDone=true;
        }catch(e){} }
      })
      .catch(()=>{ if(!minimal) pushSync(true,true); });
  }catch(e){}
}
function pullSync(quiet){
  syncPullDone=false;
  const since=quiet?(Number(localStorage.getItem('fx_sync_cloud_ts')||0)||0):0;
  fetch(syncApi()+(since?'&since='+since:''),{headers:syncHeaders()}).then(r=>r.json()).then(j=>{
    // 云端无变化：只返回小包，不下载也无需重绘
    if(j&&j.ok&&j.notModified){ syncPullDone=true; return; }
    // 云端确实没有这个码的数据 → 上传不会冲掉任何备份。
    // 即使 quiet（刚登录）也立刻推一次：这样新登录的账号马上把默认科目/资料选择同步上去，管理后台立刻能看到。
    if(!j||!j.ok||!j.found||!j.data){ syncPullDone=true; syncBlockPush=false; pushSync(true); return; }
    try{ localStorage.setItem('fx_sync_cloud_ts',String(j.ts||0)); }catch(e){}
    const cloudHas=syncHasRecords(j.data['fx_log']);
    const localHas=syncHasRecords(localStorage.getItem('fx_log'));
    const cloudN=syncRecordCount(j.data['fx_log']), localN=syncRecordCount(localStorage.getItem('fx_log'));
    // 云端记录比本机多（另一台设备刚交卷 / 服务端合并了两边记录）时，即便时间戳不新也要拉回
    if(Number(j.ts)>syncLocalTs()||(cloudHas&&!localHas)||cloudN>localN){
      let changed=false;
      let logDirty=false;      // 云端记录变化（含被墓碑剔除）→ 落地后按剩余记录重建错题本/等级档案
      try{
        const keepAI=localStorage.getItem(LS.ai);
        // 删除同步：先合并云端墓碑，再把云端的做题记录按墓碑剔除，避免已删记录被另一台设备同步回来
        let cloudDel={};
        try{
          const cdv=j.data['fx_del_log'];
          if(typeof cdv==='string'&&cdv.indexOf('b64:')===0) cloudDel=JSON.parse(b64dec(cdv.slice(4)))||{};
          else if(typeof cdv==='string') cloudDel=JSON.parse(cdv)||{};
        }catch(e){ cloudDel={}; }
        const localDel=(function(){ try{ return JSON.parse(localStorage.getItem('fx_del_log')||'{}')||{}; }catch(e){ return {}; } })();
        const mergedDel=Object.assign({},localDel,cloudDel);
        Object.keys(j.data).forEach(k=>{
          if(k.indexOf('fx_')===0&&!isAIStoreKey(k)&&k!==LS_UID&&k!==LS_TS&&k!==LS_SIG&&k!==LS_AUTH_TOKEN&&k!==LS_AUTH_USER){
            let v=j.data[k];
            if(typeof v==='string'&&v.indexOf('b64:')===0){ try{ v=b64dec(v.slice(4)); }catch(e){ return; } }
            if(k==='fx_del_log'){
              const nv=JSON.stringify(mergedDel);
              if(localStorage.getItem(k)!==nv){ localStorage.setItem(k,nv); changed=true; }
              return;
            }
            if(k==='fx_log'){
              try{
                const o=JSON.parse(v||'{}')||{}; let touched=false;
                Object.keys(o).forEach(sid=>{
                  if(Array.isArray(o[sid])){
                    const f=o[sid].filter(r=>{
                      const key=sid+'|'+(r&&r.round||0)+'|'+(r&&r.time||'')+'|'+(r&&r.mode||'');
                      if(mergedDel[key]){ touched=true; return false; }
                      return true;
                    });
                    o[sid]=f;
                  }
                });
                v=JSON.stringify(o);
                if(touched&&typeof window!=='undefined'){ /* 已按墓碑剔除 */ }
                if(localStorage.getItem('fx_log')!==v) logDirty=true;
              }catch(e){}
            }
            // 本机已开始作答的卷子不被另一台覆盖（不打断答题）；还没答的空白卷子可以直接换成另一台那套
            if(k.indexOf('fx_cur_')===0){
              const cur=localStorage.getItem(k);
              if(cur){
                try{
                  const co=JSON.parse(cur);
                  if(co&&co.submitted===false){
                    const a=co.ans||{};
                    const n=Object.keys(a).filter(x=>a[x]!==''&&a[x]!==undefined&&!(Array.isArray(a[x])&&!a[x].length)).length;
                    if(n>0) return;
                  }
                }catch(e){ return; }
              }
            }
            if(localStorage.getItem(k)!==v){ localStorage.setItem(k,v); changed=true; }
          }
        });
        if(keepAI) localStorage.setItem(LS.ai,keepAI);
        localStorage.setItem(LS_TS,String(j.ts));
        localStorage.setItem(LS_SIG,syncSig(syncCollect()));
      }catch(e){}
      syncPullDone=true;
      // 云端数据里可能含旧版本造成的「选项乱序但答案字母错位」记录：落地后立即按文本对齐修复
      try{ if(migrateAnsFix()) changed=true; }catch(e){}
      // 按墓碑把本地残留的记录真正删掉（另一台设备删的记录，这边拉回来后不再留影子）
      try{ if(compactLog()){ changed=true; logDirty=true; } }catch(e){}
      try{ if(recalcTodaySets()) changed=true; }catch(e){}
      try{ if(syncDerivedOnce()) changed=true; }catch(e){}
      // 清理档案历史里的 0 分空卷（云端数据落地后强制清一次，不受本地标记影响）
      try{ cleanZeroHistory(true); }catch(e){}
      // 云端记录落地后重建知识点熟练度（旧版漏统计客观题，重算一次补齐）
      try{ rebuildMasteryOnce(true); }catch(e){}
      // 记录有增删（含被墓碑剔除）→ 错题本、等级档案/最高分按剩余记录整体重建
      if(logDirty){ try{ subjIds().forEach(sid=>{ rebuildWrongBook(sid); rebuildHistoryFromLog(sid); }); changed=true; }catch(e){} }
      // 云端科目表落地后刷新：老数据的 fx_subjects 可能只有 3 科，补齐内置的 s4（Python）后再渲染
      try{ refreshSUBJ(); }catch(e){}
      if(changed){
        if(quiet){
          // 前台常驻的设备：不整页刷新（不打断作答），只重绘面板 + 轻提示
          try{ buildSubjectDOM(); }catch(e){}
          try{ renderAllPanels(); }catch(e){}
          try{ subjIds().forEach(sid=>{ if(document.getElementById('paper-'+sid)) renderPaper(sid); }); }catch(e){}
          try{ syncFlash(); }catch(e){}
        }else{
          syncBlockPush=true; location.reload(); return;
        }
      }
    }
    syncPullDone=true;
    if(quiet) pushSync(false); else pushSync(true);
  }).catch(()=>{ syncPullDone=true; syncBlockPush=false; if(!quiet) pushSync(true); });
}
function syncFlash(){
  let t=document.getElementById('sync-flash');
  if(!t){
    t=document.createElement('div'); t.id='sync-flash';
    t.style.cssText='position:fixed;top:10px;left:50%;transform:translateX(-50%);z-index:999;background:#4f46e5;color:#fff;font-size:12px;padding:8px 14px;border-radius:20px;box-shadow:0 4px 18px rgba(0,0,0,.22);pointer-events:none';
    document.body.appendChild(t);
  }
  t.textContent='☁️ 已同步另一台设备的最新进度';
  t.style.display='block';
  clearTimeout(window._syncFlashT);
  window._syncFlashT=setTimeout(function(){ t.style.display='none'; },2600);
}
function initSync(quietFirst){
  pullSync(!!quietFirst);
  setInterval(function(){ pushSync(false); }, 30000);
  // 前台常开时低频检查另一台设备的新进度（带 since 增量，没变化只回几十字节）
  setInterval(function(){ if(!document.hidden) pullSync(true); }, 30000);
  document.addEventListener('visibilitychange',function(){
    if(document.hidden) pushSync(true);
    else pullSync();              // 切回前台自动拉另一台设备刚做的最新进度
  });
  window.addEventListener('pagehide',function(){ pushSync(true); });
  window.addEventListener('pageshow',function(e){ if(e.persisted) pullSync(); });
}
function syncStatusText(){
  const t=syncLocalTs();
  return t?new Date(t).toLocaleString('zh-CN'):'尚未备份（联网后自动）';
}
function syncStatusHtml(){
  const f=t=>t?new Date(t).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',second:'2-digit'}):'—';
  let c=0; try{ c=Number(localStorage.getItem('fx_sync_cloud_ts')||0)||0; }catch(e){}
  return '本机最近上传 <b>'+f(syncLocalTs())+'</b> · 云端最新 <b>'+f(c)+'</b><br>每 30 秒自动检查一次，答题 / 交卷也会立刻上传';
}
function copyRestoreCode(){
  const url=syncShareUrl();
  const done=function(){ alert('同进度链接已复制 ✅\n\n发到微信「文件传输助手」，在平板 / 另一台设备上打开这个链接，就会自动共用同一份进度。'); };
  const fallback=function(){ window.prompt('手动复制同进度链接：',url); };
  if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done).catch(fallback);
  else fallback();
}
function copyPlainCode(){
  const u=syncUid();
  const done=function(){ alert('恢复码已复制：'+u+'\n\n存到「文件传输助手」，以后清缓存 / 换设备时可手输取回。'); };
  const fallback=function(){ window.prompt('手动复制恢复码：',u); };
  if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(u).then(done).catch(fallback);
  else fallback();
}
function useRestoreCode(){
  if(AUTH_UID){ alert('当前已登录账号「'+((AUTH_USER&&AUTH_USER.username)||'')+'」，进度与账号绑定。\n如需切换账号，请点右上角头像 → 退出登录，再登录其他账号。'); return; }
  const v=String((document.getElementById('bk-code-input')||{}).value||'').trim();
  if(!/^[A-Za-z0-9_-]{4,32}$/.test(v)){ alert('恢复码格式不对，请检查（4-32 位字母数字）'); return; }
  // 先禁止一切上传：切码瞬间本机可能是清缓存后的空数据，绝不能写到目标恢复码上。
  syncBlockPush=true;
  try{
    const url=new URL(location.href); url.searchParams.set('u',v);
    history.replaceState(null,'',url.toString());   // 避免链接里的旧 u 参数把码改回去
  }catch(e){}
  const apply=function(j){
    try{
      localStorage.setItem(LS_UID,v);
      localStorage.removeItem(LS_TS); localStorage.removeItem(LS_SIG);
      if(j&&j.ok&&j.found&&j.data){
        const keepAI=localStorage.getItem(LS.ai);
        Object.keys(j.data).forEach(k=>{
          if(k.indexOf('fx_')!==0||isAIStoreKey(k)||k===LS_UID||k===LS_TS||k===LS_SIG||k===LS_AUTH_TOKEN||k===LS_AUTH_USER) return;
          let val=j.data[k];
          if(typeof val==='string'&&val.indexOf('b64:')===0){ try{ val=b64dec(val.slice(4)); }catch(e){ return; } }
          localStorage.setItem(k,val);
        });
        if(keepAI) localStorage.setItem(LS.ai,keepAI);
        // 记录云端时间戳，刷新后不会再用本地空数据覆盖，也不会重复刷新
        localStorage.setItem(LS_TS,String(j.ts||Date.now()));
      }
    }catch(e){}
    location.reload();
  };
  // 直接在当前页面取回并写入本机，再刷新；不依赖刷新后的异步拉取，消除竞态窗口
  fetch('./api/sync?sharecode='+SYNC_SC+'&uid='+encodeURIComponent(v),{headers:syncHeaders()})
    .then(r=>r.json()).then(apply).catch(()=>apply(null));
}
function exportBackup(){
  try{
    const obj={uid:syncUid(),ts:Date.now(),data:syncCollect(true)};
    const blob=new Blob([JSON.stringify(obj)],{type:'application/json'});
    const a=document.createElement('a'), url=URL.createObjectURL(blob);
    a.href=url; a.download='期末复习进度备份_'+todayStr()+'.json';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function(){ URL.revokeObjectURL(url); },3000);
  }catch(e){ alert('导出失败：'+e.message); }
}
function importBackupFile(inp){
  const f=inp.files&&inp.files[0]; if(!f) return;
  const r=new FileReader();
  r.onload=function(){
    try{
      const o=JSON.parse(r.result), d=o.data||o; let n=0;
      Object.keys(d).forEach(k=>{ if(k.indexOf('fx_')===0&&!isAIStoreKey(k)&&k!==LS_UID&&k!==LS_TS&&k!==LS_SIG&&k!==LS_AUTH_TOKEN&&k!==LS_AUTH_USER){ localStorage.setItem(k,d[k]); n++; } });
      if(!n) throw new Error('文件里没有进度数据');
      alert('已导入 '+n+' 项进度，正在刷新…'); location.reload();
    }catch(e){ alert('导入失败：'+e.message); }
  };
  r.readAsText(f);
}
function openBackup(){
  const box=document.getElementById('cfg-modal'); if(!box) return;
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal wide"><h3>☁️ 双设备同步 · 进度云备份</h3>'+
    '<div style="font-size:13px;line-height:1.8;max-height:68vh;overflow:auto">'+
    '<b>✅ 电脑 / 手机 / 平板自动同步</b><br>登录<b>同一个账号</b>，就自动共用同一份云端进度（跨设备只需登录，不必复制恢复码）。做题记录、错题本、熟练度、每日任务、背单词、番茄钟、主观题原题练习进度、自定义科目资料，以及<b>做到一半还没交卷的作答</b>都会同步：答题后 8 秒内上传、交卷立刻传、切到后台也传；另一台设备<b>每 12 秒自动检查一次</b>，不用切页面就能看到。<br>'+
    '<div style="background:#f5f3ff;border-radius:8px;padding:8px 10px;margin:8px 0;font-size:12px;line-height:1.7">'+syncStatusHtml()+'</div>'+
    '<button class="btn btn-primary" style="font-size:12px;padding:6px 12px" onclick="pullSync(true);var b=this;b.textContent=\'🔄 正在检查…\';setTimeout(function(){b.textContent=\'🔄 立即同步\';},1200)">🔄 立即同步</button><br><br>'+
    '<b>🔗 备用：同进度链接</b><br>若某台设备之前用的是别的恢复码，把下面链接发到「文件传输助手」并打开，即可切回同一份进度。'+
    '<div style="font-size:11px;color:#4f46e5;background:#f5f3ff;border-radius:8px;padding:8px 10px;margin:6px 0;word-break:break-all;line-height:1.5">'+esc(syncShareUrl())+'</div>'+
    '<button class="btn btn-primary" style="font-size:12px;padding:6px 12px" onclick="copyRestoreCode()">📋 复制同进度链接</button><br><br>'+
    '<b>🔑 恢复码</b>'+
    '<div style="font-size:24px;font-weight:800;letter-spacing:3px;color:#4f46e5;background:#f5f3ff;border-radius:10px;padding:10px 12px;margin:6px 0">'+esc(syncUid())+'</div>'+
    '<div style="font-size:12px;color:#6b7280">清缓存 / 换设备后可手输取回。<button class="btn btn-ghost" style="font-size:11px;padding:3px 8px;margin-left:6px" onclick="copyPlainCode()">复制码</button></div><br>'+
    '<b>最近备份：</b>'+esc(syncStatusText())+'<br><br>'+
    (AUTH_UID
      ? '<div class="note" style="font-size:12px">🔒 你已登录账号「'+esc((AUTH_USER&&AUTH_USER.username)||'')+'」，进度自动跟随账号，换设备只需登录同一账号即可。切换账号请点右上角头像 → 退出登录。</div><br>'
      : '<b>🔄 已有旧恢复码？在这里切换</b>'+
        '<div style="display:flex;gap:6px;margin-top:6px"><input id="bk-code-input" placeholder="输入旧恢复码" style="flex:1;min-width:0;padding:8px 10px;border:1px solid #d1d5db;border-radius:8px;font-size:13px">'+
        '<button class="btn btn-primary" onclick="useRestoreCode()" style="white-space:nowrap">取回进度</button></div>'+
        '<div style="font-size:11px;color:#9ca3af;margin-top:4px">切换会用云端记录覆盖本机当前进度。</div><br>')+
    '<b>⚠️ 云端不传</b><br>AI 阅卷的 API Key、<b>当前还没交卷的试卷</b>只在本机（换设备后这套卷子要重新做，已交卷的记录不受影响）。<br><br>'+
    '<label class="btn btn-ghost" style="display:inline-block;cursor:pointer;font-size:12px">📂 从文件导入备份<input type="file" accept=".json,application/json" style="display:none" onchange="importBackupFile(this)"></label>'+
    ' <button class="btn btn-ghost" style="font-size:12px;padding:6px 10px;vertical-align:middle" onclick="pushSync(true);alert(\'已手动备份 ✅\')">📥 立即备份</button>'+
    '</div>'+
    '<div class="modal-btns" style="flex-wrap:wrap;gap:6px;justify-content:flex-end">'+
    '<button class="btn btn-ghost" style="flex:none;white-space:nowrap" onclick="exportBackup()">📄 导出文件</button>'+
    '<button class="btn btn-primary" style="flex:none;white-space:nowrap" onclick="closeCfg()">完成</button></div></div></div>';
  box.style.display='block';
}
/* ---------------- 账号系统：登录 / 注册 / 管理员 / 进度隔离 ---------------- */
function authCachedUser(){ try{ return JSON.parse(localStorage.getItem(LS_AUTH_USER)||'null'); }catch(e){ return null; } }
/* 令牌同时留一份在内存：部分手机浏览器无痕模式/禁用本地存储时 localStorage 写入会抛异常，
   只靠 localStorage 会导致「登录成功 → 后台请求没带上令牌 → 401 → 闪退回登录页」。 */
var AUTH_TOKEN_MEM='';
function authToken(){ try{ const t=localStorage.getItem(LS_AUTH_TOKEN)||''; if(t) return t; }catch(e){} return AUTH_TOKEN_MEM; }
function authSetToken(t){ AUTH_TOKEN_MEM=t||''; try{ if(t) localStorage.setItem(LS_AUTH_TOKEN,t); else localStorage.removeItem(LS_AUTH_TOKEN); }catch(e){} }
/* 公网预览网关会把请求头里的 Authorization 改写成平台自己的令牌（Bearer sit_...），
   导致服务端读不到我们的登录令牌。所以所有 /api/ 请求统一在 query 里也带上 token
   （网关不会改写 query）；页面带分享码时一并带上，避免网关报「链接不完整」。 */
function apiAuthQuery(sep){
  const parts=[];
  try{ const t=authToken(); if(t) parts.push('token='+encodeURIComponent(t)); }catch(e){}
  try{
    const sc=new URLSearchParams(location.search).get('sharecode');
    if(sc) parts.push('sharecode='+encodeURIComponent(sc));
  }catch(e){}
  return parts.length?(sep||'?')+parts.join('&'):'';
}
(function(){
  if(window.__fxApiFetch||typeof window.fetch!=='function') return;
  window.__fxApiFetch=true;
  const raw=window.fetch.bind(window);
  window.fetch=function(input,init){
    try{
      if(typeof input==='string'&&(input.indexOf('./api/')===0||input.indexOf('/api/')===0)){
        let extra=apiAuthQuery(input.indexOf('?')>=0?'&':'?');
        if(extra){
          // 已经手动带了 token 的不重复添加（但仍补 sharecode）
          if(/[?&]token=/.test(input)) extra=extra.replace(/^([?&])token=[^&]*&?/,'$1');
          if(extra&&extra!=='?'&&extra!=='&') input=input+extra;
        }
      }
    }catch(e){}
    return raw(input,init);
  };
})();
function authGate(){ return document.getElementById('auth-gate'); }
function authShowGate(msg){ const g=authGate(); if(g) g.style.display='flex'; if(msg) authErr(msg); }
function authHideGate(){ const g=authGate(); if(g) g.style.display='none'; }
function authErr(msg){ const e=document.getElementById('auth-err'); if(e) e.textContent=msg||''; }
function authFillPublic(){
  authTab('login');
  const u=document.getElementById('auth-l-user'), p=document.getElementById('auth-l-pass');
  if(u) u.value='gk';
  if(p) p.value='gk123';
  authErr('已填入公开体验账号，点「登录」即可进入');
}
function authTab(which){
  const l=document.getElementById('auth-form-login'), r=document.getElementById('auth-form-reg');
  const tl=document.getElementById('auth-tab-login'), tr=document.getElementById('auth-tab-reg');
  if(which==='reg'){ if(l)l.style.display='none'; if(r)r.style.display='block'; if(tl)tl.classList.remove('active'); if(tr)tr.classList.add('active'); }
  else{ if(l)l.style.display='block'; if(r)r.style.display='none'; if(tr)tr.classList.remove('active'); if(tl)tl.classList.add('active'); }
  authErr('');
}
function authApplyUser(u){
  AUTH_USER=u||null; AUTH_UID=u?u.uid:'';
  if(!u) AUTH_TOKEN_MEM='';
  if(u&&u.uid) migrateAIStore();
  try{
    if(u){
      localStorage.setItem(LS_AUTH_USER,JSON.stringify(u));
      // 归属标记：登录/切账号时由 authAfterLogin 先清空进度再写入；
      // 老版本升级进来的页面没有该标记，只有本地恢复码与本账号一致时才补写。
      if(!localStorage.getItem(LS_OWNER)){
        const lu=localStorage.getItem(LS_UID)||'';
        if(!lu||lu===u.uid) localStorage.setItem(LS_OWNER,u.uid);
      }
    }else{
      localStorage.removeItem(LS_AUTH_USER); localStorage.removeItem(LS_AUTH_TOKEN);
      localStorage.removeItem(LS_OWNER);
    }
  }catch(e){}
  const name=document.getElementById('auth-chip-name'); if(name) name.textContent=u?(u.nickname||u.username):'';
  const chip=document.getElementById('auth-chip'); if(chip) chip.style.display=u?'inline-block':'none';
  const adm=document.getElementById('auth-chip-admin'); if(adm) adm.style.display=(u&&u.role==='admin')?'inline-block':'none';
}
/* 登录态失效统一收口：令牌过期 / 账号被删 / 角色被降级时，清掉本地账号并回到登录页说明原因，
   不让用户停在一个「看着已登录、点什么都提示需要管理员权限」的后台里。 */
function authSessionExpired(msg, forToken){
  // 过期请求的迟到响应：这条响应对应的令牌已经失效，但用户已经重新登录（当前令牌换了），
  // 不能拿旧响应把新登录态清掉，否则手机上会「刚登录就闪退回登录页」。
  if(forToken&&authToken()&&authToken()!==forToken) return;
  const cached=authCachedUser();
  AUTH_USER=null; AUTH_UID='';
  AUTH_TOKEN_MEM='';
  try{
    localStorage.removeItem(LS_AUTH_TOKEN); localStorage.removeItem(LS_AUTH_USER);
    localStorage.removeItem(LS_OWNER);
  }catch(e){}
  const adm=document.getElementById('admin-app'); if(adm) adm.style.display='none';
  const app=document.querySelector('.app'); if(app) app.style.display='';
  const chip=document.getElementById('auth-chip'); if(chip) chip.style.display='none';
  const chipAdm=document.getElementById('auth-chip-admin'); if(chipAdm) chipAdm.style.display='none';
  authTab('login');
  if(cached&&cached.username){
    const u=document.getElementById('auth-l-user'); if(u&&!u.value) u.value=cached.username;
    const p=document.getElementById('auth-l-pass'); if(p) p.value='';
  }
  authShowGate(msg||'登录状态已过期，请重新登录');
}
/* 切账号时清空本机全部进度缓存，避免把上一个账号的做题记录带进新账号 */
function authClearLocalProgress(){
  try{
    const del=[];
    for(let i=0;i<localStorage.length;i++){
      const k=localStorage.key(i);
      if(k&&k.indexOf('fx_')===0&&k!==LS_AUTH_TOKEN&&k!==LS_AUTH_USER&&!isAIStoreKey(k)) del.push(k);
    }
    del.forEach(k=>localStorage.removeItem(k));
  }catch(e){}
}
/* 进入应用前校验本地进度归属：本地若还是别的账号/别的恢复码的进度，
   先清空再从云端拉本账号数据，避免「看起来登录了 gk，进度却还是 liaoqing 的」。 */
function authEnforceOwner(u){
  if(!u||!u.uid) return;
  try{
    const o=localStorage.getItem(LS_OWNER)||'';
    const lu=localStorage.getItem(LS_UID)||'';
    if((o&&o!==u.uid)||(!o&&lu&&lu!==u.uid)) authClearLocalProgress();
    localStorage.setItem(LS_OWNER,u.uid);
  }catch(e){}
}
function authAfterLogin(j){
  authSetToken(j.token);
  authClearLocalProgress();       // 先清旧进度，再绑定新账号，云端拉取会灌入本账号数据
  authApplyUser(j.user);
  // 归属标记必须在清空之后写入：本地进度从此只认这个账号，推送前会再校验一次
  try{ localStorage.setItem(LS_OWNER,j.user.uid); }catch(e){}
  authErr('');
  authHideGate();
  // 管理员进入独立后台，完全不加载用户界面（刷题/进度等）；普通用户走工作台。
  if(j.user&&j.user.role==='admin'){ adEnter(); return; }
  // 登录成功后首次同步走 quiet：只重绘面板、不整页 reload。
  // 旧逻辑会 reload → 再次校验 me → 一旦 me 抖动失败就把 token 清掉弹回登录页。
  bootApp(true);
}
function authLogin(ev){
  if(ev) ev.preventDefault();
  const u=(document.getElementById('auth-l-user')||{}).value||'';
  const p=(document.getElementById('auth-l-pass')||{}).value||'';
  authErr('登录中…');
  fetch('./api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u,password:p})})
    .then(r=>r.json()).then(j=>{ if(j&&j.ok&&j.token) authAfterLogin(j); else authErr((j&&j.error)||'登录失败'); })
    .catch(()=>authErr('网络异常，请稍后重试'));
  return false;
}
function authRegister(ev){
  if(ev) ev.preventDefault();
  const u=(document.getElementById('auth-r-user')||{}).value||'';
  const nick=(document.getElementById('auth-r-nick')||{}).value||'';
  const p=(document.getElementById('auth-r-pass')||{}).value||'';
  const p2=(document.getElementById('auth-r-pass2')||{}).value||'';
  if(p!==p2){ authErr('两次密码不一致'); return false; }
  authErr('注册中…');
  fetch('./api/auth/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u,nickname:nick,password:p})})
    .then(r=>r.json()).then(j=>{ if(j&&j.ok&&j.token) authAfterLogin(j); else authErr((j&&j.error)||'注册失败'); })
    .catch(()=>authErr('网络异常，请稍后重试'));
  return false;
}
function authLogout(){
  // 关键：阻止 reload 前 pagehide 把「已清空」的空进度推到刚退出账号的云端，
  // 也避免退出瞬间把上一个账号的 uid 写回本地。重载后该标志自动复位。
  syncBlockPush=true;
  authApplyUser(null); authClearLocalProgress(); location.reload();
}
/* ---------------- 管理员独立后台：用户管理 / 全局复习资料 ---------------- */
function adToast(msg){
  const t=document.getElementById('ad-toast'); if(!t) return;
  t.textContent=msg; t.style.display='block';
  clearTimeout(window._adToastT);
  window._adToastT=setTimeout(()=>{ t.style.display='none'; },2000);
}
function adEnter(){
  const app=document.querySelector('.app'); if(app) app.style.display='none';
  const gate=authGate(); if(gate) gate.style.display='none';
  const adm=document.getElementById('admin-app'); if(adm) adm.style.display='block';
  const who=document.getElementById('ad-who-name');
  if(who){
    // 明确显示「当前是哪个账号在后台」，避免误以为普通账号也拿到了管理员权限
    const nick=AUTH_USER?(AUTH_USER.nickname||AUTH_USER.username):'管理员';
    const un=AUTH_USER&&AUTH_USER.username&&AUTH_USER.username!==nick?'（'+AUTH_USER.username+'）':'';
    who.textContent=nick+un;
  }
  adSwitch('users');
}
function adSwitch(page){
  document.querySelectorAll('.ad-tab').forEach(b=>b.classList.toggle('active',b.dataset.ad===page));
  document.querySelectorAll('.ad-page').forEach(p=>p.classList.toggle('on',p.id==='ad-'+page));
  if(page==='users') adLoadUsers();
  else if(page==='materials') adLoadMaterials();
}
function adFetch(path,opts){
  const usedTok=authToken();
  return fetch(path,Object.assign({},opts||{},opts&&opts.headers?{}:{headers:syncHeaders()}))
    .then(r=>r.json().catch(()=>({ok:false,error:'服务返回异常（'+r.status+'）'}))
      .then(j=>{
        if(r.status===401||r.status===403||(j&&j.code==='need_login')){
          // 旧请求的迟到响应：期间用户已经重新登录（令牌换了），忽略，不动新登录态
          if(usedTok&&authToken()&&authToken()!==usedTok) return j;
          // 普通账号进入后台（no_permission）：直接回登录页
          if(r.status===403&&j&&j.code==='no_permission'){
            authSessionExpired((j&&j.error)||'需要管理员权限',usedTok);
            return j;
          }
          // 401：先用当前令牌向 /api/auth/me 确认一次，确实失效才回登录页；
          // 单次网络抖动/网关偶发失败不应把刚登录的管理员踢出去。
          return fetch('./api/auth/me',{headers:syncHeaders()})
            .then(rr=>rr.json().catch(()=>({})).then(mj=>({s:rr.status,m:mj})))
            .then(res=>{
              if(res.m&&res.m.ok&&res.m.user){
                return {ok:false,error:(j&&j.error)||'请求失败，请稍后重试'};
              }
              authSessionExpired((j&&j.error)||'登录状态已过期，请重新登录',usedTok);
              return j;
            })
            .catch(()=>{ authSessionExpired((j&&j.error)||'登录状态已过期，请重新登录',usedTok); return j; });
        }
        return j;
      }));
}
var _adUsers=[];
function adLoadUsers(){
  const box=document.getElementById('ad-user-list'); if(!box) return;
  box.innerHTML='<div class="ad-empty">加载中…</div>';
  adFetch('./api/admin/users').then(j=>{
    if(!j||!j.ok){ box.innerHTML='<div class="ad-empty">'+(j&&j.error||'加载失败')+'</div>'; return; }
    _adUsers=j.users||[]; adRenderUsers();
  }).catch(()=>{ box.innerHTML='<div class="ad-empty">网络异常，请稍后重试</div>'; });
}
function adRenderUsers(){
  const box=document.getElementById('ad-user-list'); if(!box) return;
  const q=((document.getElementById('ad-user-search')||{}).value||'').trim().toLowerCase();
  const list=_adUsers.filter(u=>!q||(u.username||'').toLowerCase().indexOf(q)>=0||(u.nickname||'').toLowerCase().indexOf(q)>=0);
  if(!list.length){
    box.innerHTML='<div class="ad-empty">'+(q?'没有匹配的用户':'还没有用户，点右上角「添加用户」')+'</div>';
    return;
  }
  let h='<table class="ad-table"><thead><tr><th>账号</th><th>角色</th><th>已有科目</th><th>记录 / 最近同步</th><th>操作</th></tr></thead><tbody>';
  list.forEach(u=>{
    const subs=u.subjects||[];
    const subCell=subs.length
      ? '<button class="ad-sub-btn" onclick="adUserSubjects(\''+esc(u.username)+'\')">📚 '+subs.length+' 门<b>'+
        subs.map(s=>esc(s.short||s.name)).join(' · ')+'</b></button>'
      : '<button class="ad-sub-btn ad-sub-empty" title="查看该账号科目" onclick="adUserSubjects(\''+esc(u.username)+'\')">暂无科目</button>';
    h+='<tr><td><span class="u-name ad-link" onclick="adUserDetail(\''+esc(u.username)+'\')">'+esc(u.username)+'</span>'+
      (u.nickname&&u.nickname!==u.username?'<div style="font-size:11px;color:#98a2b3">'+esc(u.nickname)+'</div>':'')+
      '<div style="font-size:11px;color:#98a2b3">密码 '+esc(u.password||'—')+'</div></td>'+
      '<td><span class="ad-role '+(u.role==='admin'?'admin':'user')+'">'+(u.role==='admin'?'管理员':'用户')+'</span>'+
      '<div style="font-size:11px;color:#98a2b3;margin-top:2px">'+esc(u.uid)+'</div></td>'+
      '<td>'+subCell+'</td><td>'+(u.records||0)+' 套'+
      '<div style="font-size:11px;color:#98a2b3;margin-top:2px">'+adFmtTime(u.lastSync,'从未同步')+'</div></td>'+
      '<td><div class="ad-acts">'+
      '<button class="btn btn-mini" onclick="adUserDetail(\''+esc(u.username)+'\')">查看</button>'+
      '<button class="btn btn-mini" onclick="adEditUser(\''+esc(u.username)+'\')"><span class="sm-hide">编辑 / </span>改密</button>'+
      '<button class="btn btn-mini" onclick="adResetUserProgress(\''+esc(u.username)+'\')"><span class="sm-hide">重置进度</span><span class="sm-only">重置</span></button>'+
      '<button class="btn btn-mini danger" onclick="adDeleteUser(\''+esc(u.username)+'\')">删除</button>'+
      '</div></td></tr>';
  });
  h+='</tbody></table><div style="font-size:11px;color:#9ca3af;margin-top:8px">共 '+list.length+' 个用户 · 每个账号进度独立 · 点账号名或「查看」可看详情，科目可收进公共科目</div>';
  box.innerHTML=h;
}
function adCloseModal(){ const b=document.getElementById('ad-modal'); if(b) b.style.display='none'; }
/* 时间显示：刚刚 / n 分钟前 / 今天 HH:MM / MM-DD HH:MM / YYYY-MM-DD */
function adFmtTime(ms,empty){
  const n=Number(ms)||0; if(!n) return empty||'—';
  const d=new Date(n), now=Date.now(), diff=now-n, p=x=>String(x).padStart(2,'0');
  if(diff<60000) return '刚刚';
  if(diff<3600000) return Math.floor(diff/60000)+' 分钟前';
  const hm=p(d.getHours())+':'+p(d.getMinutes());
  if(new Date(now).toDateString()===d.toDateString()) return '今天 '+hm;
  if(new Date(now).getFullYear()===d.getFullYear()) return (d.getMonth()+1)+'-'+p(d.getDate())+' '+hm;
  return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate());
}
/* 账号详情：基本信息 + 已有科目（可逐门收进公共科目）+ 重置/删除入口 */
function adUserDetail(username){
  const box=document.getElementById('ad-modal'); if(!box) return;
  const u=(_adUsers||[]).find(x=>x.username===username);
  if(!u){ adToast('账号不存在'); return; }
  const kv=[['账号',u.username],['昵称',u.nickname||'—'],
    ['角色',u.role==='admin'?'管理员':'普通用户'],['密码',u.password||'—'],
    ['进度码',u.uid],['创建时间',adFmtTime(u.created,'—')],
    ['做题记录',(u.records||0)+' 套'],['最近同步',adFmtTime(u.lastSync,'从未同步')]];
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)adCloseModal()"><div class="modal wide"><h3>👤 '+esc(u.username)+' 的账号详情</h3>'+
    '<div class="ad-kv">'+kv.map(r=>'<div><span>'+esc(r[0])+'</span><b>'+esc(String(r[1]))+'</b></div>').join('')+'</div>'+
    '<div class="ad-sub-title">📚 已有科目</div>'+
    '<div id="ad-detail-sub" class="modal-hint">加载中…</div>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="adEditUser(\''+esc(u.username)+'\')">✏️ 编辑</button>'+
    '<button class="btn btn-ghost" onclick="adResetUserProgress(\''+esc(u.username)+'\')">↺ 重置进度</button>'+
    '<button class="btn btn-ghost" style="color:#dc2626" onclick="adDeleteUser(\''+esc(u.username)+'\')">🗑 删除</button>'+
    '<button class="btn btn-primary" onclick="adCloseModal()">关闭</button></div></div></div>';
  box.style.display='block';
  adFetch('./api/admin/user/subjects?username='+encodeURIComponent(username)).then(j=>{
    const el=document.getElementById('ad-detail-sub'); if(!el) return;
    if(!j||!j.ok){ el.textContent=(j&&j.error)||'加载失败'; return; }
    const subs=j.subjects||[];
    if(!subs.length){ el.innerHTML='这个账号还没有添加科目。'; return; }
    el.innerHTML='<table class="ad-table"><thead><tr><th>科目</th><th>题库</th><th>已做</th><th>正确率</th><th>可导出</th><th>公共科目</th></tr></thead><tbody>'+
      subs.map(s=>'<tr><td><span class="u-name">'+esc(s.name)+'</span></td>'+
        '<td>'+(s.bank||0)+' 题</td><td>'+(s.done||0)+' 题</td><td>'+(s.acc||0)+'%</td>'+
        '<td>'+(s.qcount||0)+' 题</td>'+
        '<td>'+(s.inLibrary?'<span class="ad-role admin">已收录</span>'
          :'<button class="btn btn-mini" onclick="adImportSubject(\''+esc(username)+'\',\''+esc(s.sid)+'\',true)">收进公共科目</button>')+'</td></tr>').join('')+
      '</tbody></table>'+
      '<div style="margin-top:8px"><button class="btn btn-mini" onclick="adImportUserSubjects(\''+esc(username)+'\',true)">全部收进公共科目</button></div>';
  }).catch(()=>{ const el=document.getElementById('ad-detail-sub'); if(el) el.textContent='网络异常，请稍后重试'; });
}
/* 管理员查看某个账号「已经有的科目」，并可把课程内容收进公共科目 */
function adUserSubjects(username){
  const box=document.getElementById('ad-modal'); if(!box) return;
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)adCloseModal()"><div class="modal wide"><h3>📚 '+esc(username)+' 已有的科目</h3>'+
    '<div id="ad-sub-body" class="modal-hint">加载中…</div>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="adCloseModal()">关闭</button>'+
    '<button class="btn btn-primary" onclick="adImportUserSubjects(\''+esc(username)+'\',true)">全部收进公共科目</button></div></div></div>';
  box.style.display='block';
  adFetch('./api/admin/user/subjects?username='+encodeURIComponent(username)).then(j=>{
    const el=document.getElementById('ad-sub-body'); if(!el) return;
    if(!j||!j.ok){ el.textContent=(j&&j.error)||'加载失败'; return; }
    const subs=j.subjects||[];
    if(!subs.length){ el.textContent='这个账号还没有添加科目。'; return; }
    el.innerHTML='<table class="ad-table"><thead><tr><th>科目</th><th>题库</th><th>已做</th><th>正确率</th><th>可导出题目</th><th>公共科目</th></tr></thead><tbody>'+
      subs.map(s=>'<tr><td><span class="u-name">'+esc(s.name)+'</span></td>'+
        '<td>'+(s.bank||0)+' 题</td><td>'+(s.done||0)+' 题</td><td>'+(s.acc||0)+'%</td>'+
        '<td>'+(s.qcount||0)+' 题</td>'+
        '<td>'+(s.inLibrary?'<span class="ad-role admin">已收录</span>'
          :'<button class="btn btn-mini" onclick="adImportSubject(\''+esc(username)+'\',\''+esc(s.sid)+'\')">收进公共科目</button>')+'</td></tr>').join('')+
      '</tbody></table><div style="font-size:11px;color:#9ca3af;margin-top:8px">收进公共科目后，其他用户可在「科目管理 → 复习资料」里选择「需要」这门课再练题。</div>';
  }).catch(()=>{ const el=document.getElementById('ad-sub-body'); if(el) el.textContent='网络异常，请稍后重试'; });
}
function adImportSubject(username,sid,detail){
  adToast('正在整理题目…');
  adFetch('./api/admin/import-subject',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:username,sid:sid})})
    .then(j=>{
      if(!j||!j.ok){ adToast((j&&j.error)||'导入失败'); return; }
      adToast('已收进公共科目：'+j.material.name+'（'+j.material.questions+' 题）');
      adLoadMaterials(); adLoadUsers();
      if(detail) adUserDetail(username); else adUserSubjects(username);
    }).catch(()=>adToast('网络异常，导入失败'));
}
function adImportUserSubjects(username,refresh){
  adToast('正在整理全部科目…');
  adFetch('./api/admin/import-user-subjects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:username})})
    .then(j=>{
      if(!j||!j.ok){ adToast((j&&j.error)||'导入失败'); return; }
      const n=(j.imported||[]).length;
      adToast(n?('已收进公共科目 '+n+' 门课程'):'没有可导入的科目');
      adLoadMaterials(); adLoadUsers();
      if(refresh) adUserSubjects(username);
    }).catch(()=>adToast('网络异常，导入失败'));
}
/* 资料页：从任意账号导入已有课程 */
function adImportFromUsers(){
  const box=document.getElementById('ad-modal'); if(!box) return;
  const rows=[];
  (_adUsers||[]).forEach(u=>{
    const subs=u.subjects||[];
    if(!subs.length) return;
    subs.forEach(s=>{
      rows.push('<tr><td><span class="u-name">'+esc(u.username)+'</span></td><td>'+esc(s.name)+'</td>'+
        '<td>'+(s.bank||0)+' 题</td><td>'+(s.done||0)+' 题</td><td>'+(s.acc||0)+'%</td>'+
        '<td><button class="btn btn-mini" onclick="adImportSubject(\''+esc(u.username)+'\',\''+esc(s.sid)+'\')">收进公共科目</button></td></tr>');
    });
  });
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)adCloseModal()"><div class="modal wide"><h3>⤓ 从用户账号导入已有科目</h3>'+
    (rows.length
      ? '<div class="modal-hint" style="margin-bottom:8px">这些是各账号里已经在练的科目，收进公共科目后所有用户都能选择是否需要。</div>'+
        '<table class="ad-table"><thead><tr><th>账号</th><th>科目</th><th>题库</th><th>已做</th><th>正确率</th><th>操作</th></tr></thead><tbody>'+rows.join('')+'</tbody></table>'
      : '<div class="modal-hint">还没有任何账号添加过科目。</div>')+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="adCloseModal()">关闭</button></div></div></div>';
  box.style.display='block';
}
function adEditUser(username){
  const box=document.getElementById('ad-modal'); if(!box) return;
  const u=username?_adUsers.find(x=>x.username===username):null;
  const isSelf=!!(u&&AUTH_USER&&u.username===AUTH_USER.username);
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)adCloseModal()"><div class="modal"><h3>'+(u?'✏️ 编辑用户 · '+esc(u.username):'＋ 添加用户')+'</h3>'+
    '<label class="ad-field">账号'+(u?'<input value="'+esc(u.username)+'" disabled>':'<input id="ad-u-name" placeholder="2-20 位字母数字或中文">')+'</label>'+
    '<label class="ad-field">'+(u?'新密码（留空则不修改）':'密码')+'<input id="ad-u-pass" type="text" placeholder="'+(u?'留空保持不变':'至少 4 位')+'"></label>'+
    '<label class="ad-field">昵称<input id="ad-u-nick" value="'+esc(u?u.nickname:'')+'" placeholder="显示名称"></label>'+
    '<label class="ad-field">角色<select id="ad-u-role"'+(isSelf?' disabled':'')+'><option value="user"'+(u&&u.role!=='admin'?' selected':'')+'>普通用户</option><option value="admin"'+(u&&u.role==='admin'?' selected':'')+'>管理员</option></select>'+
    (isSelf?'<div class="ad-field-tip">不能修改自己的角色；改自己的密码后需要重新登录</div>':'')+'</label>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="adCloseModal()">取消</button>'+
    '<button class="btn btn-primary" onclick="adSaveUser('+(u?'true':'false')+',\''+(u?esc(u.username):'')+'\')">保存</button></div></div></div>';
  box.style.display='block';
}
function adSaveUser(isEdit,oldName){
  const pass=(document.getElementById('ad-u-pass')||{}).value||'';
  const nick=(document.getElementById('ad-u-nick')||{}).value||'';
  const role=(document.getElementById('ad-u-role')||{}).value||'user';
  let path,payload;
  if(isEdit){
    path='./api/admin/user/update';
    payload={username:oldName,nickname:nick,role:role};
    if(pass) payload.password=pass;
  }else{
    path='./api/admin/user/add';
    payload={username:(document.getElementById('ad-u-name')||{}).value||'',password:pass,nickname:nick,role:role};
  }
  const selfEdit=!!(isEdit&&AUTH_USER&&oldName===AUTH_USER.username);
  const selfPass=!!(selfEdit&&pass);
  adFetch(path,{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),body:JSON.stringify(payload)})
    .then(j=>{
      if(!j||!j.ok){ adToast((j&&j.error)||'保存失败'); return; }
      adCloseModal();
      adToast(isEdit?'已保存':'已添加用户');
      const s=document.getElementById('ad-user-search'); if(s) s.value='';
      if(selfEdit){
        if(j.token) authSetToken(j.token);
        if(j.user) authApplyUser(Object.assign({},AUTH_USER||{},j.user));
        const who=document.getElementById('ad-who-name');
        if(who&&AUTH_USER){ const nick=AUTH_USER.nickname||AUTH_USER.username; who.textContent=nick+(AUTH_USER.username&&AUTH_USER.username!==nick?'（'+AUTH_USER.username+'）':''); }
      }else if(selfPass){
        authSessionExpired('密码已修改，请用新密码重新登录'); return;
      }
      adLoadUsers();
    })
    .catch(()=>adToast('网络异常'));
}
function adResetUserProgress(username){
  if(!confirm('确定把「'+username+'」的进度清空为 0 吗？\n账号和密码会保留，做题记录、错题本等云端进度全部删除，不可恢复。')) return;
  adFetch('./api/admin/user/reset',{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),body:JSON.stringify({username:username})})
    .then(j=>{ if(j&&j.ok){ adToast(j.removed?'已重置为 0 进度':'该账号本来就没有进度'); adLoadUsers(); } else adToast((j&&j.error)||'重置失败'); })
    .catch(()=>adToast('网络异常'));
}
function adDeleteUser(username){
  if(!confirm('确定删除用户「'+username+'」及其云端进度吗？此操作不可恢复。')) return;
  adFetch('./api/admin/user/delete',{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),body:JSON.stringify({username:username})})
    .then(j=>{ if(j&&j.ok){ adToast('已删除'); adLoadUsers(); } else adToast((j&&j.error)||'删除失败'); })
    .catch(()=>adToast('网络异常'));
}
/* 全局资料管理 */
var _adMats=[];
function adLoadMaterials(){
  const box=document.getElementById('ad-mat-list'); if(!box) return;
  box.innerHTML='<div class="ad-empty">加载中…</div>';
  adFetch('./api/materials').then(j=>{
    if(!j||!j.ok){ box.innerHTML='<div class="ad-empty">'+(j&&j.error||'加载失败')+'</div>'; return; }
    _adMats=j.materials||[]; adRenderMaterials();
  }).catch(()=>{ box.innerHTML='<div class="ad-empty">网络异常，请稍后重试</div>'; });
}
function adRenderMaterials(){
  const box=document.getElementById('ad-mat-list'); if(!box) return;
  const q=((document.getElementById('ad-mat-search')||{}).value||'').trim().toLowerCase();
  const list=_adMats.filter(m=>!q||(m.name||'').toLowerCase().indexOf(q)>=0);
  if(!list.length){
    box.innerHTML='<div class="ad-empty">'+(q?'没有匹配的科目':'还没有公共科目，点右上角「添加科目」或「从账号导入」')+'</div>';
    return;
  }
  let h='<table class="ad-table"><thead><tr><th>科目名称</th><th>内容量</th><th>更新时间</th><th>操作</th></tr></thead><tbody>';
  list.forEach(m=>{
    const preview=String(m.text||'').replace(/\s+/g,' ').slice(0,60);
    const qn=(m.source&&m.source.questions)||0;
    const src=(m.source&&m.source.username)
      ? '<div class="ad-src">👤 来自 '+esc(m.source.username)+' 的课程</div>'
      : '';
    h+='<tr><td><span class="u-name">'+esc(m.name)+'</span>'+(m.short?'<span class="ad-src" style="margin-left:6px">简称 '+esc(m.short)+'</span>':'')+src+'<div class="ad-mat-text">'+esc(preview)+'…</div></td>'+
      '<td>'+(m.chars||0)+' 字'+(qn?'<div style="font-size:11px;color:#98a2b3">'+qn+' 题</div>':'')+'</td>'+
      '<td style="font-size:12px;color:#6b7280;white-space:nowrap">'+adFmtTime(m.updated||m.created,'—')+'</td>'+
      '<td><div class="ad-acts">'+
      '<button class="btn btn-mini" onclick="adViewMaterial(\''+esc(m.id)+'\')">查看</button>'+
      '<button class="btn btn-mini" onclick="adEditMaterial(\''+esc(m.id)+'\')">编辑</button>'+
      '<button class="btn btn-mini" onclick="adDuplicateMaterial(\''+esc(m.id)+'\')">复制</button>'+
      '<button class="btn btn-mini danger" onclick="adDeleteMaterial(\''+esc(m.id)+'\')">删除</button>'+
      '</div></td></tr>';
  });
  h+='</tbody></table><div style="font-size:11px;color:#9ca3af;margin-top:8px">共 '+list.length+' 个公共科目 · 所有用户可在「科目管理」里按需添加或移除 · 「复制」可基于旧科目快速建新科目</div>';
  box.innerHTML=h;
}
function adViewMaterial(id){
  const m=_adMats.find(x=>x.id===id); if(!m) return;
  const box=document.getElementById('ad-modal'); if(!box) return;
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)adCloseModal()"><div class="modal wide"><h3>📄 '+esc(m.name)+'</h3>'+
    '<div style="font-size:13px;line-height:1.9;max-height:60vh;overflow:auto;white-space:pre-wrap">'+esc(m.text)+'</div>'+
    '<div class="modal-btns"><button class="btn btn-primary" onclick="adCloseModal()">关闭</button></div></div></div>';
  box.style.display='block';
}
function adEditMaterial(id,draftName,draftText,draftShort){
  const m=id?_adMats.find(x=>x.id===id):null;
  const nm=m?m.name:(draftName||'');
  const tx=m?m.text:(draftText||'');
  const sh=m?(m.short||''):(draftShort||'');
  const isDraft=!m&&!!(draftName||draftText);
  const box=document.getElementById('ad-modal'); if(!box) return;
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)adCloseModal()"><div class="modal wide"><h3>'+(m?'✏️ 编辑科目':(isDraft?'📋 复制为新科目':'＋ 添加科目'))+'</h3>'+
    '<label class="ad-field">科目名称<input id="ad-m-name" value="'+esc(nm)+'" placeholder="如：数据结构"></label>'+
    '<label class="ad-field">简称（可选，显示在用户科目标签上，最多 6 字）<input id="ad-m-short" value="'+esc(sh)+'" placeholder="如：数据结构"></label>'+
    '<label class="ad-field">资料正文（用户选择「需要」后据此自动生成练习题）<textarea id="ad-m-text" placeholder="粘贴该科目的复习资料文本，至少 10 个字">'+esc(tx)+'</textarea></label>'+
    '<div class="ad-hint">也可上传文档解析：'+
      '<input type="file" id="ad-m-file" accept=".docx,.pdf,.txt,.md" style="display:inline-block;margin:6px 0" onchange="adParseDoc(event)">'+
      '<span id="ad-m-doc-hint"></span></div>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="adCloseModal()">取消</button>'+
    '<button class="btn btn-primary" onclick="adSaveMaterial('+(m?'\''+esc(m.id)+'\'':'null')+')">保存</button></div></div></div>';
  box.style.display='block';
}
function adDuplicateMaterial(id){
  const m=_adMats.find(x=>x.id===id); if(!m){ adToast('资料不存在'); return; }
  adEditMaterial(null,m.name+'（副本）',m.text,m.short||'');
}
function adParseDoc(ev){
  const file=ev.target.files&&ev.target.files[0]; if(!file) return;
  const hint=document.getElementById('ad-m-doc-hint'); if(hint) hint.textContent=' ⏳ 解析中…';
  const fd=new FormData(); fd.append('file',file);
  fetch('./api/parse',{method:'POST',body:fd}).then(r=>r.json()).then(j=>{
    if(j&&j.ok){
      const ta=document.getElementById('ad-m-text');
      if(ta) ta.value=(ta.value?ta.value+'\n':'')+j.text;
      if(hint) hint.textContent=' ✅ 已解析 '+j.chars+' 字';
      if(!document.getElementById('ad-m-name').value) document.getElementById('ad-m-name').value=file.name.replace(/\.[^.]+$/,'');
    }else if(hint) hint.textContent=' ⚠ '+(j&&j.error||'解析失败');
  }).catch(()=>{ if(hint) hint.textContent=' ⚠ 解析失败，请手动粘贴'; });
}
function adSaveMaterial(id){
  const name=(document.getElementById('ad-m-name')||{}).value||'';
  const short=(document.getElementById('ad-m-short')||{}).value||'';
  const text=(document.getElementById('ad-m-text')||{}).value||'';
  const payload={name:name,short:short,text:text}; if(id) payload.id=id;
  adFetch('./api/admin/materials',{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),body:JSON.stringify(payload)})
    .then(j=>{
      if(!j||!j.ok){ adToast((j&&j.error)||'保存失败'); return; }
      adCloseModal();
      adToast(id?'已保存':'已添加科目');
      const s=document.getElementById('ad-mat-search'); if(s) s.value='';
      adLoadMaterials();
    })
    .catch(()=>adToast('网络异常'));
}
function adDeleteMaterial(id){
  if(!confirm('确定删除这个公共科目吗？所有用户将无法再添加它。')) return;
  adFetch('./api/admin/materials/delete',{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),body:JSON.stringify({id:id})})
    .then(j=>{
      if(!j||!j.ok){ adToast((j&&j.error)||'删除失败'); return; }
      adToast('已删除');
      const s=document.getElementById('ad-mat-search'); if(s) s.value='';
      adLoadMaterials();
    })
    .catch(()=>adToast('网络异常'));
}

function authUserMenu(){
  if(!AUTH_USER) return;
  const box=document.getElementById('cfg-modal'); if(!box) return;
  const admBtn=(AUTH_USER.role==='admin')?'<button class="btn btn-primary" style="width:100%;margin-bottom:8px" onclick="authOpenAdmin()">🛡️ 管理后台（查看账号密码）</button>':'';
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal"><h3>👤 我的账号</h3>'+
    '<div style="font-size:13px;line-height:1.9">昵称：<b>'+esc(AUTH_USER.nickname||AUTH_USER.username)+'</b><br>账号：<b>'+esc(AUTH_USER.username)+'</b><br>角色：<b>'+(AUTH_USER.role==='admin'?'管理员':'普通用户')+'</b><br>进度码：<code>'+esc(AUTH_UID)+'</code></div><br>'+
    '<button class="btn btn-primary" style="width:100%;margin-bottom:8px" onclick="authEditProfile()">✏️ 修改资料 / 密码</button>'+admBtn+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="closeCfg()">关闭</button><button class="btn btn-primary" onclick="authLogout()">退出登录</button></div></div></div>';
  box.style.display='block';
}
/* 个人资料 / 密码：与管理员后台读写同一份账号数据，保存后顶栏、后台列表同步更新 */
function authEditProfile(){
  const box=document.getElementById('cfg-modal'); if(!box||!AUTH_USER) return;
  const u=AUTH_USER;
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal"><h3>✏️ 个人资料与密码</h3>'+
    '<label class="ad-field">账号<input value="'+esc(u.username)+'" disabled></label>'+
    '<label class="ad-field">昵称<input id="pf-nick" maxlength="20" value="'+esc(u.nickname||u.username)+'" placeholder="显示名称（最多 20 字）"></label>'+
    '<div class="ad-field-tip" style="margin:-6px 0 12px">昵称会同步显示在顶栏、头像和管理员后台</div>'+
    '<div class="pf-title">🔑 修改密码（不修改可留空）</div>'+
    '<label class="ad-field">当前密码<input id="pf-old" type="password" placeholder="修改密码时必填" autocomplete="current-password"></label>'+
    '<label class="ad-field">新密码<input id="pf-new" type="password" placeholder="至少 4 位" autocomplete="new-password"></label>'+
    '<label class="ad-field">确认新密码<input id="pf-new2" type="password" placeholder="再输入一次新密码" autocomplete="new-password"></label>'+
    '<div id="pf-msg" class="ad-field-tip" style="color:#dc2626;min-height:16px"></div>'+
    '<div class="modal-btns"><button class="btn btn-ghost" onclick="authUserMenu()">返回</button>'+
    '<button class="btn btn-primary" onclick="authSaveProfile()">保存修改</button></div></div></div>';
  box.style.display='block';
}
function authSaveProfile(){
  if(!AUTH_USER) return;
  const val=id=>((document.getElementById(id)||{}).value||'');
  const nick=val('pf-nick').trim();
  const oldPw=val('pf-old'), newPw=val('pf-new'), newPw2=val('pf-new2');
  const msg=document.getElementById('pf-msg');
  const fail=t=>{ if(msg){ msg.style.color='#dc2626'; msg.textContent=t; } };
  if(!nick){ fail('昵称不能为空'); return; }
  if(newPw||newPw2||oldPw){
    if(!oldPw){ fail('修改密码需要先输入当前密码'); return; }
    if(!newPw){ fail('请输入新密码'); return; }
    if(newPw.length<4){ fail('新密码至少 4 位'); return; }
    if(newPw!==newPw2){ fail('两次输入的新密码不一致'); return; }
  }
  const payload={nickname:nick};
  if(newPw){ payload.oldPassword=oldPw; payload.password=newPw; }
  const usedTok=authToken();
  if(msg){ msg.style.color='#6b7280'; msg.textContent='保存中…'; }
  fetch('./api/auth/profile',{method:'POST',headers:syncHeaders({'Content-Type':'application/json'}),body:JSON.stringify(payload)})
    .then(r=>r.json().catch(()=>({})).then(j=>({s:r.status,j})))
    .then(res=>{
      const j=res.j;
      if(!j||!j.ok){
        if(res.s===401){ authSessionExpired((j&&j.error)||'登录状态已过期，请重新登录',usedTok); return; }
        fail((j&&j.error)||'保存失败'); return;
      }
      if(j.token) authSetToken(j.token);
      if(j.user) authApplyUser(Object.assign({},AUTH_USER||{},j.user));
      try{ pushSync(true); }catch(e){}
      closeCfg();
      alert(payload.password?'资料和密码已保存，新密码下次登录生效（当前设备已保持登录）':'个人资料已保存并同步');
    })
    .catch(()=>fail('网络异常，请稍后重试'));
}
/* 管理员在后台改了昵称/密码后，用户端打开着的页面自动同步最新资料；
   密码被改 / 账号被删时旧登录态失效，回到登录页用新密码登录。 */
var __authMeBusy=false,__authMeLast=0;
function authRefreshMe(force){
  const tok=authToken(); if(!tok||__authMeBusy) return;
  if(!force&&Date.now()-__authMeLast<12000) return;
  __authMeBusy=true; __authMeLast=Date.now();
  fetch('./api/auth/me',{headers:syncHeaders()})
    .then(r=>r.json().catch(()=>({})).then(j=>({s:r.status,j})))
    .then(res=>{
      __authMeBusy=false;
      if(authToken()!==tok) return;
      const j=res.j;
      if(j&&j.ok&&j.user){
        const cur=AUTH_USER||{};
        const diff=cur.username!==j.user.username||cur.nickname!==j.user.nickname||cur.uid!==j.user.uid||cur.role!==j.user.role;
        if(diff){
          const wasAdmin=cur.role==='admin', isAdmin=j.user.role==='admin';
          authApplyUser(j.user);
          if(wasAdmin!==isAdmin){ location.reload(); return; }
          if(isAdmin){ const who=document.getElementById('ad-who-name'); if(who){ const nick=j.user.nickname||j.user.username; who.textContent=nick+(j.user.username&&j.user.username!==nick?'（'+j.user.username+'）':''); } }
          try{ if(typeof currentView!=='undefined'&&currentView) renderAllPanels(); }catch(e){}
        }
      } else if(res.s===401||res.s===403){
        authSessionExpired((j&&j.error)||'登录状态已过期，请重新登录',tok);
      }
    })
    .catch(()=>{ __authMeBusy=false; });
}
function authOpenAdmin(){
  const box=document.getElementById('cfg-modal'); if(!box) return;
  box.innerHTML='<div class="modal-mask" onclick="if(event.target===this)closeCfg()"><div class="modal wide"><h3>🛡️ 账号管理（管理员）</h3>'+
    '<div id="admin-list" style="font-size:13px">加载中…</div>'+
    '<div class="modal-btns" style="flex-wrap:wrap;gap:6px"><button class="btn btn-ghost" onclick="authOpenAdmin()">🔄 刷新</button><button class="btn btn-primary" onclick="closeCfg()">关闭</button></div></div></div>';
  box.style.display='block';
  adFetch('./api/admin/users').then(j=>{
    const el=document.getElementById('admin-list'); if(!el) return;
    if(!j||!j.ok){ el.textContent=(j&&j.error)||'加载失败'; return; }
    let h='<div style="max-height:56vh;max-width:100%;overflow:auto"><table style="min-width:440px"><thead><tr><th>账号</th><th>密码</th><th>角色</th><th>进度码</th><th>记录数</th></tr></thead><tbody>';
    (j.users||[]).forEach(u=>{ h+='<tr><td><b>'+esc(u.username)+'</b></td><td><code>'+esc(u.password)+'</code></td><td>'+(u.role==='admin'?'🛡️ 管理员':'用户')+'</td><td style="font-size:11px;white-space:nowrap">'+esc(u.uid)+'</td><td>'+(u.records||0)+'</td></tr>'; });
    h+='</tbody></table></div><div style="font-size:11px;color:#9ca3af;margin-top:6px">共 '+((j.users||[]).length)+' 个账号 · 每个账号学习进度互相独立（表格可左右滑动）</div>';
    el.innerHTML=h;
  }).catch(()=>{ const el=document.getElementById('admin-list'); if(el) el.textContent='网络异常，请稍后重试'; });
}
/* 各面板分别兜底：从云端同步来的数据若有个别字段缺失，
   只影响那一个面板，不会让整个页面初始化中断。 */
function safeInit(name,fn){ try{ fn(); }catch(e){ try{ console.warn('[init] '+name,e); }catch(e2){} } }
var authBooted=false;
function bootApp(quietFirstSync){
  if(authBooted) return; authBooted=true;
  initSync(!!quietFirstSync);
  safeInit('refreshSUBJ',refreshSUBJ);
  safeInit('compactLog',compactLog);                // 已删除的记录（墓碑）从本地记录数组里清掉
  safeInit('migrateMockLog',migrateMockLog);        // 旧版模拟考记录从练习记录迁到模拟考场，不影响等级/准确率
  safeInit('backfillStudyMin',backfillStudyMin);    // 老记录补单套时长
  safeInit('pruneOrphanTime',pruneOrphanTime);      // 记录删光后残留的学习时长清掉
  safeInit('recalcTodaySets',recalcTodaySets);      // 今日套数按今天的有效记录重算
  safeInit('syncDerived',syncDerivedOnce);          // 档案条数跟记录对不上就按记录重建
  safeInit('cleanZeroHistory',cleanZeroHistory);   // 清理历史 0 分空卷
  safeInit('rebuildMastery',rebuildMasteryOnce);    // 按记录重建知识点熟练度
  safeInit('pruneWrong',pruneWrongOnce);            // 按剩余记录重建错题本
  safeInit('buildSubjectDOM',buildSubjectDOM);
  safeInit('initState',initState);
  safeInit('pomoInit',pomoInit);
  safeInit('studyTicker',startStudyTicker);
  safeInit('mockRestore',mockRestore);
  safeInit('applyBoard',function(){ applyBoard(currentBoard()); });
  safeInit('renderAllPanels',renderAllPanels);
  safeInit('switchSubject',function(){ switchSubject(subjIds()[0]); });
  safeInit('showView',function(){ showView(BOARDS[currentBoard()].home); });
}
function authBootstrap(){
  // 测试 / 兼容性恢复码与分享码（TEST*、TST* 或 ?noauth=1）跳过登录门，不碰真实账号
  try{
    const q=new URLSearchParams(location.search), u=q.get('u')||'', sc=q.get('sharecode')||'';
    if(q.get('noauth')==='1'||/^(TEST|TST)/i.test(u)||/^(TEST|TST)/i.test(sc)){
      authApplyUser(null); authHideGate(); bootApp(); return;
    }
  }catch(e){}
  const tok=authToken();
  if(!tok){ authShowGate(); return; }
  function bootByRole(u){
    authEnforceOwner(u);
    authApplyUser(u); authHideGate();
    if(u&&u.role==='admin'){ adEnter(); }
    else bootApp();
  }
  fetch('./api/auth/me',{headers:syncHeaders()})
    .then(r=>r.json().catch(()=>({ok:false,error:'服务返回异常'})).then(j=>({status:r.status,j})))
    .then(res=>{
    // 关键：这次 me 用的是页面刚打开时的旧令牌。如果它回来得慢，用户已经手动登录成功
    // （当前令牌已经换成新的），这条旧响应必须丢弃，否则会把刚登录的账号又踢回登录页。
    if(authToken()!==tok) return;
    const status=res.status, j=res.j;
    if(j&&j.ok&&j.user){ bootByRole(j.user); return; }
    // 服务端明确说令牌无效/账号不存在：直接回登录页，缓存兜底只会让人进到一个「处处需要权限」的界面
    if(status===401||status===403){ authSessionExpired((j&&j.error)||'登录状态已过期，请重新登录',tok); return; }
    // me 因网络抖动失败时，普通用户可按缓存继续，避免「登录后又被踢回登录界面」
    const c=authCachedUser();
    if(c&&c.role==='admin'){ authSessionExpired('登录状态已过期，请重新登录',tok); return; }
    if(c&&c.uid&&tok){ bootByRole(c); }
    else{ authApplyUser(null); authShowGate(); }
  }).catch(()=>{
    if(authToken()!==tok) return;
    // 离线兜底：普通用户用上次登录的缓存继续（PWA 离线可用）
    const c=authCachedUser();
    // 管理员后台的数据全在服务端，离线进去只有空表和报错，直接回登录页更清楚
    if(c&&c.role==='admin'){ authSessionExpired('网络异常，管理员后台需要联网，请重新登录',tok); return; }
    if(c&&c.uid&&tok){ bootByRole(c); }
    else authShowGate();
  });
}
authBootstrap();
setInterval(function(){ try{ authRefreshMe(); }catch(e){} }, 15000);
document.addEventListener('visibilitychange',function(){ if(!document.hidden){ try{ authRefreshMe(true); }catch(e){} } });


// 暴露到 window 便于脚本调用/调试
Object.assign(window, {state, getProfile, saveProfile, calcLevel, histPct, isValidHist, cleanZeroHistory, newPaper, renderPaper, submitPaper,
  logRecord, syncWrong, updateMasteryFromState, ungradedCount, evalQ, getDaily, saveDaily,
  daysLeft, recommendedGoal, saveConfig, getConfig, showView, switchSubject, switchTab,
  renderAllPanels, saveDaily, uid, goExam, goReview, startPaper, openMenu, closeMenu, toggleMenu,
  getSubjects, saveSubjects, refreshSUBJ, subjIds, bankOf, cfgOf, getExamCfg, saveExamCfg, nearestExam,
  dailyOf, dailySumToday, autoGenBank, addSubject, removeSubject, buildSubjectDOM, initState, openSubjectMgr, saveExamCfgAll,
  aiGrade, handlePhotoPick, compressImage, uploadDoc, openAISettings, saveAISettings, clearAISettings, applyAIPreset, openHelp, installApp, browserName, copyInstallUrl, getAI, saveAI, aiCfgStorageKey, isAIStoreKey, migrateAIStore,
  stepSelfScore, clearSelfScore, commitSelfScore, resyncWrongForPaper, jumpUngraded, autoSelfByAI, selfAdjust,
  renderWords, startWords, flipWord, rateWord, endWords, switchWordLevel, setWordGoal, wordRate,
  renderPomo, pomoStart, pomoPause, pomoReset, pomoSwitchMode, pomoSetSubject, pomoSetLen, pomoInit,
  renderStats, setStatsRange, miniBarsHTML, barsHTML, donutSVG, statsRangeData, subjectTotals,
  pomoRenderGlobal, pomoPersist, pomoRun, recordFocusComplete, clearPomoNote, recordPaperStudyTime, startStudyTicker,
  syncFloatSubmit, floatSubmitClick, autoNextPaper, nextPaper, subjectAccuracy,
  delRecEv, delRecord, markPaperSet,
  reviewFilter, reviewBlockHTML, reviewItemHTML, historyListHTML, renderSubjectHistoryBox, detailOf,
  BOARDS, currentBoard, saveBoard, boardOfView, applyBoard, switchBoard, renderKyHome,
  gateState, gateEnabled, gateVariantRatio, gateRecordPaper, gateCardHTML, gateList, gateRec, gateGuard,
  OBJ_TYPES, GATE_SUBJ, GATE_NEED,
  syncUid, syncCollect, pushSync, pullSync, syncStatusText, openBackup, copyRestoreCode,
  copyPlainCode, syncShareUrl, b64enc, b64dec,
  useRestoreCode, exportBackup, importBackupFile,
  authLogin, authRegister, authLogout, authTab, authFillPublic, authUserMenu, authEditProfile, authSaveProfile, authRefreshMe, authOpenAdmin, authBootstrap, bootApp, syncHeaders,
  adEnter, adSwitch, adLoadUsers, adRenderUsers, adEditUser, adSaveUser, adDeleteUser, adLoadMaterials, adRenderMaterials,
  adEditMaterial, adSaveMaterial, adDeleteMaterial, adViewMaterial, adToast, loadGlobalMaterialsForImport, importGlobalMaterial,
  adUserSubjects, adImportSubject, adImportUserSubjects, adImportFromUsers,
  renderSprint, renderMock, renderReport, renderAchieve, sprintItems, examCountdowns, sprintChecks, setSprintChecks, toggleSprintCheck,
  sprintEdit, saveSprintEdit, spEditItem, spSaveItem, spHideItem, spRestoreHidden, spDelCustom, spAddTask, spSaveNew, spResetToday,
  mockRun, mockResults, startMock, startMockFor, startMockDefault, mockFinish, mockAbandon, mockRestore, mockContinue, mockDrop, mockPause, mockResumeTimer, mockShowResult, mockPickSub, mockPickDur, mockTypeName, mockDelResult, mockClearResults,
  reportRange, reportData, reportText, reportWeek, achievements, checkAchievements, achvRec,
  ymd,
  accuracyTrend, lineChartSVG, typeRadarData, radarSVG, pomoHeatmapHTML, setHeatScope, heatDays, HEAT_TABS, rebuildMasteryOnce, recomputeMastery,
  dayMinutes, ensureDaySplits,
  pruneWrongOnce, wrongCount, wrongItemsOf, wrongLogStats, rebuildWrongBook, rebuildHistoryFromLog,
  effLogOf, effLogAll, compactLog, recalcTodaySets, syncDerivedOnce, delTombKey, addTombstones, stripTombstoned,
  deductStudyTime, settleDayTime, backfillStudyMin, pruneOrphanTime, pomoLog, savePomoLog,
  wrongDrill, drillKps, drillOne, aiVariantDrill, drillFallback, aiGenSections,
  aiGrade, callGrade, autoGradeOnSubmit, AUTO_GRADE_CONF, submitPaper});
