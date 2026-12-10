# -*- coding: utf-8 -*-
"""删除做题记录后的「连带回退」：
  · 卷号：删一套退回一套，删光回到第 1 套（已交卷的卷直接换成回退后的新卷）
  · 最高分 / 等级档案：按剩余记录重算
  · 错题本：记录里已不存在的错题一起消失，连对/已巩固状态重算
  · 准确率、累计套数：随剩余记录变化
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3100")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTDELRB"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


SEED = """(spec) => {
  const pool=sweepPool('s1');
  const recs=spec.map((sp,i)=>{
    const qs=pool.slice(i*5,i*5+5);
    return {round:sp.round,mode:'level',scope:'all',time:sp.time,obj:sp.total,total:sp.total,full:100,
      detail:qs.map((q,j)=>({key:'0_'+j,stem:q.stem,options:q.options||[],type:q.type,per:2,
        ans:q.ans,explain:q.explain,kp:q.kp||'综合',src:q.src||'',checklist:[],tier:'base',shuffled:false,
        userAns:'A',selfScore:undefined,graded:true,wrong:j<sp.wrongAt}))};
  });
  jset('fx_log',Object.assign(jget('fx_log',{}),{s1:recs}));
  const p=getProfile();
  p.s1.history=recs.filter(r=>r.total>0).map(r=>({score:r.total,full:100,pct:r.total,time:r.time}));
  p.s1.best=Math.max.apply(null,p.s1.history.map(x=>x.pct));
  saveProfile(p); refreshLevels();
  // 错题本里塞三条（每套一条），模拟交卷时收录
  const w=jget('fx_wrong',{});
  w.s1={kps:[],items:recs.map(r=>{ const q=r.detail[0];
    return {id:uid({stem:q.stem}),stem:q.stem,ans:q.ans,explain:q.explain,kp:q.kp,src:q.src,type:q.type,
            userAns:'A',time:r.time,round:r.round,times:1,streak:0,cleared:false,lastWrong:r.time}; })};
  jset('fx_wrong',w);
  const st=state.s1; st.submitted=false; st.round=99; jset(LS.cur('s1'),st);
  renderAllPanels(); renderPaper('s1');
  return {log:jget('fx_log',{}).s1.length,best:getProfile().s1.best,wrong:jget('fx_wrong',{}).s1.items.length};
}"""


def snap(pg):
    return pg.evaluate("""() => {
      const p=getProfile(), w=jget('fx_wrong',{}), log=jget('fx_log',{})||{};
      const recs=log.s1||[];
      // 剩余记录里应有的错题（按题干去重）与正确率
      const stems={}; let right=0,tot=0;
      recs.forEach(r=>(r.detail||[]).forEach(q=>{ if(!q.graded) return; tot++; if(q.wrong) stems[uid({stem:q.stem})]=1; else right++; }));
      return {n:recs.length, next:nextRoundOf('s1'), round:state.s1&&state.s1.round,
              submitted:!!(state.s1&&state.s1.submitted), best:p.s1.best, hist:p.s1.history.length,
              wrong:((w.s1||{}).items||[]).length, expWrong:Object.keys(stems).length,
              badge:(document.getElementById('mb-wrong')||{}).textContent||'',
              title:(document.querySelector('#paper-s1 .paper-title')||{}).textContent||'',
              tot:tot, right:right,
              acc:(subjectAccuracy().find(x=>x.sid==='s1')||{acc:0,total:0})};
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body='{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    print("\n== 1. 造 3 套记录（60 / 80 / 40 分，分别错 1 / 3 / 1 题）==")
    seed = pg.evaluate(SEED, [
        {"round": 1, "time": "2026-12-08 10:00", "total": 60, "wrongAt": 1},
        {"round": 2, "time": "2026-12-08 11:00", "total": 80, "wrongAt": 3},
        {"round": 3, "time": "2026-12-09 09:00", "total": 40, "wrongAt": 1},
    ])
    pg.wait_for_timeout(300)
    s0 = snap(pg)
    ck("3 套记录", s0["n"] == 3 and s0["next"] == 4, s0)
    ck("最高分=80", s0["best"] == 80, s0)
    ck("题目标题跟着 state 走（造数据时置为 99）", "第 99 套" in s0["title"], s0["title"])
    ck("初始正确率 10/15", s0["right"] == 10 and s0["acc"]["acc"] == 67, s0["acc"])

    print("\n== 2. 删掉最新一套 → 退回上一套，统计同步回退 ==")
    gone = pg.evaluate("uid({stem:sweepPool('s1')[10].stem})")
    pg.evaluate("delRecord('s1',2)")
    pg.wait_for_timeout(600)
    s1 = snap(pg)
    ck("记录剩 2 套", s1["n"] == 2, s1)
    ck("下一套卷号退回第 3 套", s1["next"] == 3 and s1["round"] == 3, s1)
    ck("题目标题显示第 3 套", "第 3 套" in s1["title"], s1["title"])
    ck("最高分仍是 80（删的是 40 分）", s1["best"] == 80, s1)
    ck("等级档案剩 2 条", s1["hist"] == 2, s1)
    ck("错题本按剩余记录重建", s1["wrong"] == s1["expWrong"] == 4, s1)
    ck("被删那套的错题已移出错题本", pg.evaluate("(id)=>{const w=jget('fx_wrong',{});return !((w.s1||{}).items||[]).some(it=>it.id===id);}", gone))
    ck("错题角标同步", s1["badge"] == str(s1["expWrong"]), s1["badge"])
    ck("准确率按剩余 10 题重算", s1["acc"]["total"] == 10 and s1["acc"]["acc"] == 60, s1["acc"])

    print("\n== 3. 再删一套 → 最高分跟着降 ==")
    pg.evaluate("delRecord('s1',1)")     # 删掉 80 分那套
    pg.wait_for_timeout(600)
    s2 = snap(pg)
    ck("记录剩 1 套", s2["n"] == 1, s2)
    ck("卷号退回第 2 套", s2["next"] == 2 and s2["round"] == 2, s2)
    ck("最高分降为 60", s2["best"] == 60, s2)
    ck("错题本剩 1 条", s2["wrong"] == s2["expWrong"] == 1, s2)
    ck("正确率 = 5 题里 4 对", s2["acc"]["total"] == 5 and s2["acc"]["acc"] == 80, s2["acc"])

    print("\n== 4. 删光 → 从第 1 套开始 ==")
    pg.evaluate("delRecord('s1',0)")
    pg.wait_for_timeout(700)
    s3 = snap(pg)
    ck("记录清空", s3["n"] == 0, s3)
    ck("卷号回到第 1 套", s3["next"] == 1 and s3["round"] == 1, s3)
    ck("题目标题显示第 1 套", "第 1 套" in s3["title"], s3["title"])
    ck("最高分归零", s3["best"] == 0, s3)
    ck("等级档案清空", s3["hist"] == 0, s3)
    ck("错题本清空", s3["wrong"] == 0 and pg.evaluate("!jget('fx_wrong',{}).s1"))
    ck("错题角标隐藏", s3["badge"] in ("", "0"), s3["badge"])
    ck("准确率无数据", s3["acc"]["total"] == 0, s3["acc"])
    ck("首页累计做题归零", pg.evaluate("subjIds().reduce((a,s)=>a+((jget('fx_log',{})[s]||[]).length),0)") == 0)

    print("\n== 5. 已交卷的卷：删记录后直接换成回退后的新卷 ==")
    pg.evaluate(SEED, [
        {"round": 1, "time": "2026-12-09 10:00", "total": 70, "wrongAt": 1},
        {"round": 2, "time": "2026-12-09 11:00", "total": 90, "wrongAt": 1},
    ])
    pg.evaluate("""() => { const st=state.s1; st.submitted=true; st.round=3; st.submittedAt='2026-12-09 12:00';
        jset(LS.cur('s1'),st); renderPaper('s1'); }""")
    pg.wait_for_timeout(300)
    pg.evaluate("delRecord('s1',1)")
    pg.wait_for_timeout(700)
    s4 = snap(pg)
    ck("删后剩 1 套且未交卷", s4["n"] == 1 and s4["submitted"] is False, s4)
    ck("换回第 2 套的新卷", s4["next"] == 2 and s4["round"] == 2, s4)
    ck("标题同步第 2 套", "第 2 套" in s4["title"], s4["title"])
    ck("最高分降为 70", s4["best"] == 70, s4)
    ck("错题本只剩 1 条", s4["wrong"] == s4["expWrong"] == 1, s4)

    print("\n== 6. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
