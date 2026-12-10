# -*- coding: utf-8 -*-
"""验证「错题巩固要刷两遍」的轮次循环：
  一轮刷完（每道只答对 1 次）不算结束——点「下一轮」只把还没攻克的题
  （只答对 1 次的、答错归零的）重新组成一轮继续刷，循环到 pending 归零。
  新一轮里同一道题要重新作答，不能直接沿用上一轮的选项与判分。
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3100")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTRROUND"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def answer(pg, right=True):
    """当前题答对/答错一次"""
    pg.evaluate("""(right) => {
      const ss=sweepSession.s2, q=ss.list[ss.idx];
      let v;
      if(right){ v = (q.type==='multiple') ? String(q.ans).split('') : q.ans; }
      else if(q.type==='judge'){ v = q.ans==='对'?'错':'对'; }
      else if(q.type==='multiple'){
        const all=(q.options||[]).map(o=>o.k);
        v = all.filter(k=>String(q.ans).indexOf(k)<0).slice(0,1);
      } else {
        const keys=(q.options||[]).map(o=>o.k);
        v = keys.find(k=>k!==q.ans);
      }
      ss.checked=false; ss.chosen=v; sweepSubmit('s2');
    }""", right)
    pg.wait_for_timeout(260)


def nxt(pg):
    """点下一题（轮末会开下一轮）"""
    pg.locator("#sw-next-s2").click()
    pg.wait_for_timeout(420)


def st(pg):
    return pg.evaluate("""() => {
      const ss=sweepSession.s2, rf=reinfStat('s2');
      return {round:ss.round, n:ss.list.length, idx:ss.idx, checked:ss.checked,
              pending:rf.pending, streak1:rf.streak1, all:rf.all, mastered:rf.mastered,
              next:(document.getElementById('sw-next-s2')||{}).textContent||'',
              cnt:(document.getElementById('sweep-count-s2')||{}).textContent||'',
              done:document.querySelectorAll('#paper-s2 .sweep-done').length};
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
    pg.wait_for_timeout(1500)

    print("\n== 1. 造 3 道错题 → 进巩固第 1 轮 ==")
    pg.evaluate("""() => {
      const all={};
      sweepPool('s2').forEach((q,i)=>{ all[uid(q)]={ok:i>=3,t:nowStr()}; });
      jset(LS_SWEEP('s2'),all);
      jset(LS_REINF('s2'),{});
      enterSweep('s2','reinf'); setScope('s2','sweep'); renderPaper('s2'); renderAllPanels(); goExam('s2');
    }""")
    pg.wait_for_timeout(500)
    s = st(pg)
    ck("巩固池 3 道", s["all"] == 3 and s["pending"] == 3, s)
    ck("第 1 轮 3 题", s["round"] == 1 and s["n"] == 3, s)
    ck("进度卡显示当前轮次", "第 1 轮" in s["cnt"], s["cnt"])

    print("\n== 2. 第 1 轮全答对（各连对 1 次，都未攻克）==")
    answer(pg, True)
    fb0 = pg.locator("#paper-s2 .sweep-fb").inner_text()
    ck("第 1 题未提示本轮结束", "本轮刷完" not in fb0, fb0[-60:])
    nxt(pg)
    s1 = st(pg)
    ck("第 2 题是新题", s1["idx"] == 1 and s1["checked"] is False, s1)
    answer(pg, True)
    nxt(pg)
    answer(pg, True)
    s2 = st(pg)
    ck("3 道都只连对 1 次", s2["streak1"] == 3 and s2["pending"] == 3, s2)
    ck("没有提前通关", s2["done"] == 0 and s2["mastered"] == 0, s2)
    fb = pg.locator("#paper-s2 .sweep-fb").inner_text()
    ck("轮末提示本轮刷完", "本轮刷完" in fb, fb[-90:])
    ck("提示还剩几道", "还剩 3 道" in fb, fb[-90:])
    ck("按钮变成「下一轮」", "下一轮" in s2["next"], s2["next"])

    print("\n== 3. 点「下一轮」：只留未攻克的题，重新作答 ==")
    nxt(pg)
    s3 = st(pg)
    ck("进入第 2 轮", s3["round"] == 2, s3)
    ck("新一轮仍是 3 道未攻克题", s3["n"] == 3 and s3["pending"] == 3, s3)
    ck("回到第 1 题未作答", s3["idx"] == 0 and s3["checked"] is False, s3)
    ck("新一轮不沿用上轮选项", pg.locator("#paper-s2 .sweep-card .opt.checked").count() == 0)
    ck("新一轮没有旧判分", pg.locator("#paper-s2 .sweep-fb").count() == 0)
    ck("选项可重新点", pg.locator("#paper-s2 .sweep-card input[disabled]").count() == 0)
    ck("标题显示第 2 轮", "第 2 轮" in pg.locator("#paper-s2 .sweep-no").inner_text(),
       pg.locator("#paper-s2 .sweep-no").inner_text())

    print("\n== 4. 第 2 轮：前 2 道连对 2 次攻克，第 3 道答错归零 ==")
    answer(pg, True)
    nxt(pg)
    answer(pg, True)
    nxt(pg)
    m = pg.evaluate("reinfStat('s2')")
    ck("前 2 道已攻克", m["mastered"] == 2 and m["pending"] == 1, m)
    answer(pg, False)
    s4 = st(pg)
    ck("答错那道仍未攻克", s4["pending"] == 1, s4)
    fb4 = pg.locator("#paper-s2 .sweep-fb").inner_text()
    ck("轮末提示还剩 1 道", "还剩 1 道" in fb4, fb4[-80:])

    print("\n== 5. 第 3 轮只剩那 1 道，连对两次才通关 ==")
    nxt(pg)
    s5 = st(pg)
    ck("第 3 轮只剩 1 道", s5["round"] == 3 and s5["n"] == 1, s5)
    answer(pg, True)
    s6 = st(pg)
    ck("连对 1 次仍未攻克", s6["pending"] == 1 and s6["done"] == 0, s6)
    ck("轮末按钮仍是下一轮", "下一轮" in s6["next"], s6["next"])
    nxt(pg)
    s7 = st(pg)
    ck("进第 4 轮（同一道题继续）", s7["round"] == 4 and s7["n"] == 1, s7)
    answer(pg, True)
    s8 = st(pg)
    ck("连对 2 次后全部攻克", s8["pending"] == 0, s8)
    ck("出现通关卡片", s8["done"] == 1, s8)
    ck("通关文案", "全部连对" in pg.locator("#paper-s2 .sweep-done").inner_text(),
       pg.locator("#paper-s2 .sweep-done").inner_text().replace("\n", " "))

    print("\n== 6. 不写套卷数据 / 无报错 ==")
    ck("没有写套卷记录", pg.evaluate("(jget(LS.log,{}).s2||[]).length") == 0)
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
