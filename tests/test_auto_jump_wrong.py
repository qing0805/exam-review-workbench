# -*- coding: utf-8 -*-
"""通刷「答对自动跳、答错停留」+ 错题本随记录清理：
  ① 答对：约 0.8s 后自动进入下一题
  ② 答错：停在原地看解析，必须手动点「下一题」
  ③ 轮末最后一题答对：不自动跳（留给「下一轮 / 通关」）
  ④ 旧版残留错题（记录里已不存在）不再出现在错题本/角标里，prune 一次性清掉
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3100")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTAUTOJUMP"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def answer(pg, right=True):
    pg.evaluate("""(right) => {
      const ss=sweepSession.s2, q=ss.list[ss.idx];
      let v;
      if(right){ v = (q.type==='multiple') ? String(q.ans).split('') : q.ans; }
      else if(q.type==='judge'){ v = q.ans==='对'?'错':'对'; }
      else if(q.type==='multiple'){
        const all=(q.options||[]).map(o=>o.k);
        v = all.filter(k=>String(q.ans).indexOf(k)<0).slice(0,1);
      } else { const keys=(q.options||[]).map(o=>o.k); v = keys.find(k=>k!==q.ans); }
      ss.checked=false; ss.chosen=v; sweepSubmit('s2');
    }""", right)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 412, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body='{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    print("\n== 1. 通刷：答对自动跳到下一题 ==")
    pg.evaluate("()=>{jset('fx_sweep_s2',{}); jset('fx_reinf_s2',{}); jumpScope('s2','sweep');}")
    pg.wait_for_timeout(700)
    ck("进入通刷第 1 题", pg.evaluate("sweepSession.s2.idx") == 0, pg.evaluate("sweepSession.s2.idx"))
    answer(pg, True)
    pg.wait_for_timeout(300)
    ck("答对后先停在原题（给看解析）", pg.evaluate("sweepSession.s2.idx") == 0)
    ck("提示会说明自动跳", "自动进入下一题" in pg.evaluate("(document.getElementById('sweep-fb-s2')||{}).textContent||''"))
    pg.wait_for_timeout(900)
    ck("约 0.8s 后自动到第 2 题", pg.evaluate("sweepSession.s2.idx") == 1, pg.evaluate("sweepSession.s2.idx"))
    ck("新题未作答、选项可点", pg.evaluate("sweepSession.s2.checked") is False
       and pg.locator("#paper-s2 .sweep-card input[disabled]").count() == 0)
    ck("题号跟着变", "第 2 /" in pg.locator("#paper-s2 .sweep-no").inner_text(),
       pg.locator("#paper-s2 .sweep-no").inner_text())

    print("\n== 2. 通刷：答错停在原题，必须手动点下一题 ==")
    answer(pg, False)
    pg.wait_for_timeout(1400)
    ck("答错 1.4s 后仍停在原题", pg.evaluate("sweepSession.s2.idx") == 1, pg.evaluate("sweepSession.s2.idx"))
    ck("判分反馈在", pg.locator("#paper-s2 .sweep-fb").count() == 1)
    ck("没有自动跳提示", "自动进入下一题" not in pg.locator("#paper-s2 .sweep-fb").inner_text())
    pg.locator("#paper-s2 .sweep-nav button", has_text="下一题").click()
    pg.wait_for_timeout(500)
    ck("手动点下一题才走", pg.evaluate("sweepSession.s2.idx") == 2, pg.evaluate("sweepSession.s2.idx"))

    print("\n== 3. 手动快速切题会取消自动跳 ==")
    answer(pg, True)
    pg.wait_for_timeout(150)
    pg.evaluate("sweepGo('s2',-1)")      # 立刻返回上一题
    pg.wait_for_timeout(1100)
    ck("不会被上一次的定时器带走", pg.evaluate("sweepSession.s2.idx") == 1, pg.evaluate("sweepSession.s2.idx"))
    ck("返回后也没被改写 checked", pg.evaluate("sweepSession.s2.checked") is True)

    print("\n== 4. 最后一题答对不自动跳 ==")
    pg.evaluate("""() => {
      const ss=sweepSession.s2; ss.idx=ss.list.length-1; ss.chosen=null; ss.checked=false; renderPaper('s2');
    }""")
    pg.wait_for_timeout(300)
    answer(pg, True)
    pg.wait_for_timeout(1200)
    ck("停在最后一题", pg.evaluate("sweepSession.s2.idx") == pg.evaluate("sweepSession.s2.list.length-1"))
    ck("仍停在最后一题不跳顶", pg.evaluate("window.pageYOffset") >= 0)

    print("\n== 5. 巩固模式同样：答对自动跳、轮末不跳 ==")
    pg.evaluate("""() => {
      const pool=sweepPool('s2'), all={};
      pool.forEach((q,i)=>{ all[uid(q)]={ok:i>=3,t:nowStr()}; });
      jset('fx_sweep_s2',all); jset('fx_reinf_s2',{});
      enterSweep('s2','reinf'); setScope('s2','sweep'); renderPaper('s2'); goExam('s2');
    }""")
    pg.wait_for_timeout(600)
    n = pg.evaluate("sweepSession.s2.list.length")
    ck("巩固池 3 道", n == 3, n)
    answer(pg, True)
    pg.wait_for_timeout(1000)
    ck("答对自动跳到第 2 题", pg.evaluate("sweepSession.s2.idx") == 1, pg.evaluate("sweepSession.s2.idx"))
    pg.evaluate("()=>{const ss=sweepSession.s2; ss.idx=ss.list.length-1; ss.chosen=null; ss.checked=false; renderPaper('s2');}")
    pg.wait_for_timeout(300)
    answer(pg, True)
    pg.wait_for_timeout(1200)
    ck("轮末答对不自动开下一轮", pg.evaluate("sweepSession.s2.round") == 1, pg.evaluate("sweepSession.s2.round"))
    ck("轮末提示仍在", "本轮刷完" in pg.locator("#paper-s2 .sweep-fb").inner_text())

    print("\n== 6. 旧版残留错题随记录一起清掉 ==")
    info = pg.evaluate("""() => {
      // 只留 1 套记录（含 1 道错题），另外往错题本里塞 2 条「记录里找不到」的旧错题
      const q0=sweepPool('s2')[0], q1=sweepPool('s2')[1];
      jset('fx_log',Object.assign(jget('fx_log',{}),{s2:[{round:1,mode:'level',scope:'all',time:'2026-12-09 10:00',
        obj:60,total:60,full:100,detail:[{key:'0_0',stem:q0.stem,options:q0.options||[],type:q0.type,per:2,
        ans:q0.ans,explain:q0.explain,kp:q0.kp||'综合',src:q0.src||'',checklist:[],tier:'base',shuffled:false,
        userAns:'A',selfScore:undefined,graded:true,wrong:true}]}]}));
      const w=jget('fx_wrong',{});
      w.s2={kps:['综合'],items:[
        {id:uid({stem:q0.stem}),stem:q0.stem,ans:q0.ans,explain:q0.explain,kp:q0.kp,src:q0.src,type:q0.type,userAns:'A',time:'2026-12-09 10:00',round:1,times:1,streak:0,cleared:false},
        {id:uid({stem:q1.stem}),stem:q1.stem,ans:q1.ans,explain:q1.explain,kp:q1.kp,src:q1.src,type:q1.type,userAns:'A',time:'2026-12-05 10:00',round:9,times:3,streak:0,cleared:false},
        {id:'legacy-gone',stem:'早就删掉的那套卷里的题目',ans:'A',explain:'x',kp:'综合',src:'',type:'single',userAns:'B',time:'2026-12-01 09:00',round:1,times:2,streak:0,cleared:false}
      ]};
      jset('fx_wrong',w);
      jset('fx_wrong_v1',0);
      renderChrome();
      return {raw:w.s2.items.length, shown:wrongItemsOf('s2',wrongLogStats()).length, count:wrongCount()};
    }""")
    pg.wait_for_timeout(300)
    ck("残留条目不参与展示", info["shown"] == 1 and info["count"] == 1, info)
    ck("角标只算有效错题", pg.evaluate("document.getElementById('mb-wrong').textContent") == "1",
       pg.evaluate("document.getElementById('mb-wrong').textContent"))
    pg.evaluate("pruneWrongOnce(true)")
    pg.wait_for_timeout(300)
    left = pg.evaluate("(jget('fx_wrong',{}).s2.items||[]).map(x=>x.id)")
    ck("prune 后只剩记录里的那道", len(left) == 1, left)
    pg.evaluate("showView('wrong')")
    pg.wait_for_timeout(600)
    box = pg.locator("#wrong-box").inner_text()
    ck("错题本页显示 1 条", "错题 1 条" in box, box[:60])
    ck("旧题不再出现", "早就删掉的那套卷" not in box)

    print("\n== 7. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
