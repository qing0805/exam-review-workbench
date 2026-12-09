# -*- coding: utf-8 -*-
"""回归：选项乱序后正确答案字母必须跟着变（抽查 refresh 后仍一致）+ 污染历史记录自动修复"""
import os
from playwright.sync_api import sync_playwright
BASE=os.environ.get("BASE_URL","http://localhost:3000")
PASS=FAIL=0
def ck(n,c,e=""):
    global PASS,FAIL
    if c: PASS+=1; print(f"  [OK] {n}")
    else: FAIL+=1; print(f"  [FAIL] {n} {e}")

with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True,args=['--no-sandbox'])
    ctx=b.new_context(viewport={'width':390,'height':844})
    p=ctx.new_page(); p.on('dialog',lambda d:d.accept())
    errs=[]; p.on('pageerror',lambda e:errs.append(str(e)))
    def iso(route):
        if route.request.method=='GET': route.fulfill(status=200,content_type='application/json',body='{"ok":true,"found":false}')
        else: route.fulfill(status=200,content_type='application/json',body='{"ok":true}')
    p.route("**/api/sync**",iso)
    p.goto(BASE+"/?sharecode=5MCIOOJZOB&u=TESTANSFIX",wait_until="domcontentloaded",timeout=45000)
    p.wait_for_timeout(2000)

    # ---------- 1. 新卷乱序后刷新：答案字母所指内容必须不变 ----------
    r=p.evaluate("""()=>{
      newPaper('s1',{mode:'level'});
      const st=state.s1; const out=[];
      st.sections.forEach(sec=>{ if(sec.type!=='single'&&sec.type!=='multiple') return;
        sec.questions.forEach(q=>{ if(!q.shuffled) return;
          const m={}; (q.options||[]).forEach(o=>m[String(o.k).toUpperCase()]=o.t);
          const bt=String(q.ans||'').toUpperCase().split('').map(L=>m[L]).filter(Boolean).sort();
          out.push({stem:q.stem, ans:q.ans, texts:bt});
        });
      });
      return out;
    }""")
    ck("生成卷含乱序题", len(r)>0, f"乱序题 {len(r)} 道")
    p.reload(wait_until="domcontentloaded"); p.wait_for_timeout(1800)
    bad=p.evaluate("""(before)=>{
      const st=state.s1; let wrong=0, checked=0, sample=null;
      const map={}; st.sections.forEach(sec=>sec.questions.forEach(q=>{ map[q.stem]=q; }));
      before.forEach(o=>{
        const q=map[o.stem]; if(!q) return; checked++;
        const m={}; (q.options||[]).forEach(x=>m[String(x.k).toUpperCase()]=x.t);
        const now=String(q.ans||'').toUpperCase().split('').map(L=>m[L]).filter(Boolean).sort();
        if(now.join('|')!==o.texts.join('|')){ wrong++; if(!sample) sample={stem:q.stem, old:o.texts, now:now, ans:q.ans}; }
      });
      return {checked, wrong, sample};
    }""", r)
    ck("刷新后核对乱序题数量一致", bad['checked']==len(r), f"{bad['checked']} vs {len(r)}")
    ck("刷新后答案所指内容全部不变（无错位）", bad['wrong']==0, str(bad['sample']))

    # ---------- 2. 构造一条"污染"历史记录：选项乱序但 ans 存成题库原始字母 ----------
    setup=p.evaluate("""()=>{
      // 找一道 s1 单选题，构造乱序后的选项与题库原始答案字母
      const bank=bankOf('s1'); let bq=null, bsec=null;
      (bank.sections||[]).forEach(sec=>{ if(sec.type!=='single') return; (sec.questions||[]).forEach(q=>{ if(!bq&&(q.options||[]).length===4) { bq=q; bsec=sec; } }); });
      if(!bq) return {none:true};
      // 人为打乱选项：把原始顺序反转（答案字母保持不变 = 污染）
      const opts=(bq.options||[]).map((o,i)=>({k:String.fromCharCode(65+i), t:o.t}));
      // 旋转一位：A->B, B->C ... 让"正确答案"所在的字母位置改变，但 ans 仍写题库原字母
      const newOpts=opts.map((o,i)=>({k:String.fromCharCode(65+i), t:opts[(i+1)%opts.length].t}));
      const m={}; newOpts.forEach(o=>m[String(o.k).toUpperCase()]=o.t);
      // 真正正确的内容
      const bankAnsTexts=(()=>{ const bm={}; opts.forEach(o=>bm[String(o.k).toUpperCase()]=o.t); return String(bq.ans).toUpperCase().split('').map(L=>bm[L]).filter(Boolean); })();
      // 用户按正确内容作答：找出该内容在新选项里的字母
      const userAns=bankAnsTexts.map(t=>{ const o=newOpts.find(o=>o.t===t); return o?o.k:''; }).join('');
      const rec={round:99, mode:'level', time:'2026-12-09 15:33', obj:0, total:0,
        detail:[{key:'0_0', stem:bq.stem, options:newOpts, type:'single', per:100, ans:bq.ans /* 污染：原始字母 */,
          explain:bq.explain||'', kp:bq.kp||'综合', src:bq.src||'', checklist:[], tier:'base',
          userAns: userAns, selfScore:null, graded:true, wrong:true}]};
      const log=JSON.parse(localStorage.getItem('fx_log')||'{}');
      if(!log['s1']) log['s1']=[];
      log['s1'].push(rec); localStorage.setItem('fx_log',JSON.stringify(log));
      return {stem:bq.stem, bankAns:bq.ans, newOpts, userAns, correctContent:bankAnsTexts};
    }""")
    ck("构造污染记录成功", not setup.get('none'), str(setup)[:120])

    # 重新加载 → migrateAnsFix 应修正
    p.reload(wait_until="domcontentloaded"); p.wait_for_timeout(2000)
    fixed=p.evaluate("""(stem)=>{
      const log=JSON.parse(localStorage.getItem('fx_log')||'{}');
      const recs=(log['s1']||[]).filter(r=>r.time==='2026-12-09 15:33');
      if(!recs.length) return {notfound:true};
      const d=(recs[recs.length-1].detail||[]).find(q=>q.stem===stem);
      if(!d) return {nodetail:true};
      const m={}; (d.options||[]).forEach(o=>m[String(o.k).toUpperCase()]=o.t);
      return {ans:d.ans, wrong:d.wrong, ansText:m[String(d.ans).toUpperCase()], userAns:d.userAns, shuffled:d.shuffled};
    }""", setup['stem'])
    # 正确内容 = 用户所选内容的文本
    expText=(setup['correctContent'] or [''])[0]
    ck("污染记录自动修正为答对", fixed.get('wrong') is False, str(fixed))
    ck("修正后答案指向正确选项内容", fixed.get('ansText')==expText, f"ansText={fixed.get('ansText')} 期望={expText}")

    # ---------- 3. 回看页面能正确显示（我的作答=正确答案=答对） ----------
    p.evaluate("showView('history')"); p.wait_for_timeout(400)
    body=p.evaluate("()=>{const h=document.getElementById('view-history'); return h?h.innerText:'';}")
    ck("记录页出现该套卷", '2026-12-09' in body or '第99套' in body, body[:80])
    ck("无 JS 报错", len(errs)==0, ";".join(errs[:3]))

    # 清理：删掉这条测试记录
    p.evaluate("""()=>{
      const log=JSON.parse(localStorage.getItem('fx_log')||'{}');
      log['s1']=(log['s1']||[]).filter(r=>r.time!=='2026-12-09 15:33');
      localStorage.setItem('fx_log',JSON.stringify(log));
    }""")
    b.close()
print(f"\n==== 通过 {PASS} / 失败 {FAIL} ====")
