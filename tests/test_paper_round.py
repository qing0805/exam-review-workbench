# -*- coding: utf-8 -*-
"""验证「第 N 套模拟卷」卷号只在交卷后递增

用户口径：换一批 / 切刷题范围 / 重做 / 刷新页面都不应该让卷号往上加，
只有真正交卷一次，下一套才变成 N+1；删掉记录后卷号同步回退。
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTROUND"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


SUBMIT = """() => {
  const st=state.s1;
  st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
    const k=si+'_'+qi;
    if(q.subjective) st.selfScore[k]=sec.per; else st.ans[k]=q.ans;
  }));
  const round=st.round;
  submitPaper('s1');
  const log=jget(LS.log,{});
  return {round:round, n:log.s1.length, last:log.s1[log.s1.length-1].round};
}"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())

    def _iso(route):
        if route.request.method == "GET":
            route.fulfill(status=200, content_type="application/json", body='{"ok":true,"found":false}')
        else:
            route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    pg.route("**/api/sync**", _iso)
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    print("\n== 1. 没交过卷：始终是第 1 套 ==")
    ck("初始第1套", pg.evaluate("state.s1.round") == 1, pg.evaluate("state.s1.round"))
    # 兼容旧版本留下来的虚高卷号
    pg.evaluate("()=>{const st=state.s1; st.round=9; jset(LS.cur('s1'),st);}")
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(1600)
    ck("旧虚高卷号打开时自动归位", pg.evaluate("state.s1.round") == 1, pg.evaluate("state.s1.round"))
    for i in range(3):
        pg.evaluate("newPaper('s1',{mode:'level'})")
    pg.evaluate("switchScope('s1','subj')")
    pg.evaluate("switchScope('s1','all')")
    pg.wait_for_timeout(300)
    ck("换一批/切范围后仍是第1套", pg.evaluate("state.s1.round") == 1, pg.evaluate("state.s1.round"))
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(1600)
    ck("刷新页面后仍是第1套", pg.evaluate("state.s1.round") == 1, pg.evaluate("state.s1.round"))
    title = pg.locator("#paper-s1 .paper-title").inner_text() if pg.locator("#paper-s1 .paper-title").count() else ""
    ck("标题显示第 1 套", "第 1 套" in title, title)

    print("\n== 2. 交一次卷才 +1 ==")
    r = pg.evaluate(SUBMIT)
    ck("第一次交卷记录为第1套", r["round"] == 1 and r["n"] == 1 and r["last"] == 1, r)
    pg.evaluate("nextPaper('s1')")
    pg.wait_for_timeout(200)
    ck("交卷后下一套变第2套", pg.evaluate("state.s1.round") == 2, pg.evaluate("state.s1.round"))
    pg.evaluate("newPaper('s1',{mode:'level'})")
    pg.evaluate("switchScope('s1','subj')")
    ck("第2套未交卷前不再累加", pg.evaluate("state.s1.round") == 2, pg.evaluate("state.s1.round"))

    print("\n== 3. 第二次交卷 -> 第3套 ==")
    r = pg.evaluate(SUBMIT)
    ck("第二次交卷记录为第2套", r["round"] == 2 and r["n"] == 2 and r["last"] == 2, r)
    pg.evaluate("nextPaper('s1')")
    pg.wait_for_timeout(200)
    ck("下一套变第3套", pg.evaluate("state.s1.round") == 3, pg.evaluate("state.s1.round"))

    print("\n== 4. 删除记录后卷号回退 ==")
    pg.evaluate("delRecord('s1',1)")
    pg.wait_for_timeout(200)
    pg.evaluate("newPaper('s1',{mode:'level'})")
    pg.wait_for_timeout(200)
    ck("删掉第2套后回到第2套", pg.evaluate("state.s1.round") == 2, pg.evaluate("state.s1.round"))

    print("\n== 5. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
