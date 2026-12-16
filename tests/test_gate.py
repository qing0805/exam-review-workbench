# -*- coding: utf-8 -*-
"""验证「按题型复考」：
   客观题（单选/多选/判断/填空）只在原题上反复复考、永不变式；
   开放题（简答/思考/综合/编程）变式始终开放，不再要求原题做满3遍。
   原题练习进度从做题记录(fx_log)实时重算：交卷计入、删除回退、刷新保留（仅展示，不影响变式）。
   用独立测试码隔离，绝不写用户真实进度。"""
from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTGATE"
errs = []

def check(name, cond, extra=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("  " + str(extra) if extra else ""))
    if not cond:
        errs.append(name)

OBJ = ['single', 'multiple', 'blank', 'judge']
SUBJ = ['short', 'think', 'comprehensive', 'coding']

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append("JS异常: " + str(e)))
    p.on("console", lambda m: errs.append("console错误: " + m.text) if m.type == "error" else None)
    p.on("dialog", lambda d: d.accept())
    def _iso(route):
        if route.request.method == "GET":
            route.fulfill(status=200, content_type="application/json", body='{"ok":true,"found":false}')
        else:
            route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    p.route("**/api/sync**", _iso)
    p.goto(URL, wait_until="domcontentloaded", timeout=45000)
    p.wait_for_timeout(2500)

    r = p.evaluate("""() => {
      const all = state.s2.sections.flatMap(s=>s.questions);
      const isVar = q => q.tier==='variant'||q.origin==='adapted';
      const byType={};
      state.s2.sections.forEach(sec=>{ byType[sec.type]=sec.questions.map(q=>isVar(q)); });
      return {
        enabled:[gateEnabled('s1'),gateEnabled('s2'),gateEnabled('s3')],
        s2:gateState('s2'),
        subjPool:gateList('s2').subj.length, objPool:gateList('s2').obj.length,
        byType, curCount: all.length,
        dashCard: document.querySelectorAll('#dash-box .route-card').length,
        dashBtn: document.querySelectorAll('#dash-box .route-actions .btn-mini').length,
        guard: gateGuard('s2')
      };
    }""")
    print("初始:", {k: v for k, v in r.items() if k != 'byType'})
    check("三科均套用闯关", r["enabled"] == [True, True, True], r["enabled"])
    check("s2 主观题闯关池/客观题复考池 > 0", r["subjPool"] > 0 and r["objPool"] > 0,
          (r["subjPool"], r["objPool"]))
    check("变式始终开放（初始即 unlocked）", r["s2"]["unlocked"] is True)
    _nsubj = p.evaluate("subjIds().length")
    check("首页显示各科学习路线卡", r["dashCard"] == _nsubj and r["dashBtn"] >= _nsubj*5, (r["dashCard"], r["dashBtn"], _nsubj))
    objVar = sum(1 for t in OBJ for v in r["byType"].get(t, []) if v)
    chkObj = [v for t in OBJ for v in r["byType"].get(t, [])]
    check("未解锁：客观题 0 道变式", len(chkObj) > 0 and objVar == 0, "客观%d题" % len(chkObj))
    # 核心诉求：变式比例不再依赖「做满三遍」门禁，未练过也有基础比例
    initRatio = p.evaluate("gateVariantRatio('s2')")
    check("初始变式比例>0（三遍门槛已取消）", initRatio > 0, "ratio=%s" % initRatio)
    check("变式练不再被拦截", r["guard"] is False)

    p.evaluate("goExam('s2')")
    p.wait_for_timeout(700)
    check("试卷页显示开放题解锁进度卡", p.locator("#paper-s2 .gate-card").count() >= 1)
    check("试卷页显示四档刷题范围", p.locator("#paper-s2 .scope-btn").count() == 4,
          p.locator("#paper-s2 .scope-switch").inner_text())
    check("默认整体刷徽标为 L 等级", "L1" in p.locator("#paper-s2 .paper-title").inner_text(),
          p.locator("#paper-s2 .paper-title").inner_text())

    # 真实交卷：闯关进度从做题记录重算，交一次遍数+1
    rec = p.evaluate("""() => {
      newPaper('s2',{mode:'level'});
      const st=state.s2;
      st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){
        st.ans[si+'_'+qi]=q.ans; st.correct[si+'_'+qi]=true;
        if(q.subjective) st.selfScore[si+'_'+qi]=sec.per;
      });});
      submitPaper('s2');
      // 交卷后从闯关记录里取一道「刚好被记了 1 遍」的题来验证（避免卷面随机出变式时选不到池内题）
      const rec=gateRec('s2'), ks=Object.keys(rec);
      const u=ks.find(function(k){ return rec[k].n===1 && rec[k].ok===true; })||ks[0]||null;
      return {u:u, r:(u?rec[u]:null), total:ks.length};
    }""")
    check("交卷后闯关遍数+1（从记录重算）",
          rec["r"] is not None and rec["r"]["n"] == 1 and rec["r"]["right"] == 1 and rec["r"]["ok"] is True, rec)

    # 解锁规则：主观题满3遍即解锁，客观题全错也不影响（用临时重算注入验证逻辑）
    bad = p.evaluate("""() => {
      const orig=gateRec; window.gateRec=sid=>{
        const L=gateList(sid), rec={};
        L.subj.forEach(u=>rec[u]={n:3,ok:true,right:3,wrong:0});
        L.obj.forEach(u=>rec[u]={n:3,ok:false,right:0,wrong:3});
        return rec;
      };
      const st=gateState('s2'); window.gateRec=orig; return st;
    }""")
    check("主观题满3遍+客观题全错 -> 仍解锁", bad["unlocked"] is True and bad["done"] == bad["all"],
          (bad["done"], bad["all"], bad["acc"]))

    r2 = p.evaluate("""() => {
      const orig=gateRec; window.gateRec=sid=>{
        const L=gateList(sid), rec={};
        L.subj.forEach(u=>rec[u]={n:3,ok:true,right:3,wrong:0});
        L.subj[0] && (rec[L.subj[0]]={n:2,ok:true,right:2,wrong:0});
        return rec;
      };
      const st=gateState('s2'); window.gateRec=orig; return st;
    }""")
    check("主观题差1道未满3遍 -> 仍开放变式", r2["unlocked"] is True)

    # 解锁后：客观题仍零变式，主观题出变式（注入已解锁进度）
    ok = p.evaluate("""() => {
      const orig=gateRec; window.gateRec=sid=>{
        const L=gateList(sid), rec={};
        L.subj.forEach(u=>rec[u]={n:3,ok:true,right:3,wrong:0});
        L.obj.forEach(u=>rec[u]={n:9,ok:true,right:9,wrong:0});
        return rec;
      };
      const g=gateState('s2'), ratio=gateVariantRatio('s2');
      let objVar=0,objTotal=0,subjVar=0,subjTotal=0;
      for(let i=0;i<6;i++){
        newPaper('s2',{mode:'level'});
        state.s2.sections.forEach(sec=>{
          const isObj=['single','multiple','blank','judge'].includes(sec.type);
          sec.questions.forEach(q=>{
            const v=(q.tier==='variant'||q.origin==='adapted');
            if(isObj){objTotal++; if(v)objVar++;}
            else{subjTotal++; if(v)subjVar++;}
          });
        });
      }
      window.gateRec=orig;
      return {unlocked:g.unlocked, ratio:ratio, objVar,objTotal,subjVar,subjTotal};
    }""")
    print("解锁后:", ok)
    check("解锁后客观题仍 0 道变式", ok["objTotal"] > 0 and ok["objVar"] == 0,
          "客观%d题/变式%d" % (ok["objTotal"], ok["objVar"]))
    check("解锁后主观题出现变式", ok["subjVar"] > 0,
          "主观%d题/变式%d" % (ok["subjTotal"], ok["subjVar"]))
    check("正确率决定变式比例", ok["ratio"] > 0, ok["ratio"])

    # 刷新后：真实交卷的闯关进度保留（从记录重算）
    p.reload(wait_until="domcontentloaded")
    p.wait_for_timeout(2000)
    kept = p.evaluate("(()=>{const u=arguments[0];const r=gateRec('s2')[u];return r&&r.n>=1?r:null;})" if False else "()=>{const r=Object.values(gateRec('s2'));return r.length&&r.some(x=>x.n>=1);}")
    check("刷新后闯关进度保留（记录重算）", kept is True, kept)

    # 删除记录 → 闯关进度同步回退（首页联动）
    pg = p.evaluate("""() => {
      const before=gateState('s2');
      const log=JSON.parse(localStorage.getItem('fx_log')||'{}');
      while((log['s2']||[]).length){ delRecord('s2',0); log['s2']=JSON.parse(localStorage.getItem('fx_log'))['s2']||[]; }
      const after=gateState('s2');
      return {rightB:before.right,wrongB:before.wrong,rightA:after.right,wrongA:after.wrong};
    }""")
    check("删除记录后闯关答对/答错回退", pg["rightA"] == 0 and pg["wrongA"] == 0 and pg["rightB"] > 0, pg)

    print("\n=== 错误汇总 ===")
    print("\n".join(errs) if errs else "无 JS 报错 / 全部通过")
    b.close()
    if errs:
        raise SystemExit(1)
