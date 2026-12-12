# -*- coding: utf-8 -*-
"""验证「通刷客观题」：分科逐题过一遍选择/判断，选完立即判分看解析

用户口径：引导但不强制（随时可切回三档套卷）、分科逐个刷、逐题即时判分。
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTSWEEP"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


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

    print("\n== 1. 入口 ==")
    btns = pg.locator("#paper-s2 .scope-btn").all_inner_texts()
    ck("试卷页四档含通刷客观题", len(btns) == 4 and "通刷客观题" in btns[0], btns)
    _nsubj = pg.evaluate("subjIds().length")
    ck("首页每科有通刷入口", pg.locator('#dash-box .route-actions .btn-mini').count() == _nsubj*5,
       pg.locator('#dash-box .route-actions .btn-mini').count())
    ck("首页路线卡显示通刷进度", "客观题通刷" in pg.locator("#dash-box .route-card").first.inner_text())

    print("\n== 2. 逐题即时判分 ==")
    pg.evaluate("jumpScope('s2','sweep')")
    pg.wait_for_timeout(600)
    ck("已进入通刷模式", pg.evaluate("scopeOf('s2')") == "sweep", pg.evaluate("scopeOf('s2')"))
    ck("显示逐题卡片", pg.locator("#paper-s2 .sweep-card").count() == 1)
    info = pg.evaluate("""() => ({st:sweepStat('s2'), type:sweepSession.s2.list[sweepSession.s2.idx].type,
      stem:sweepSession.s2.list[sweepSession.s2.idx].stem, n:document.querySelectorAll('#paper-s2 .sweep-card input').length})""")
    ck("题库客观题池充足", info["st"]["all"] > 20 and info["n"] >= 2, info)
    ck("起始进度为 0", info["st"]["done"] == 0, info["st"])
    ck("只出选择/判断题", info["type"] in ("single", "multiple", "judge"), info["type"])

    # 选第一个选项 -> 单选/判断应自动判分
    pg.locator("#paper-s2 .sweep-card input").first.click()
    pg.wait_for_timeout(400)
    fb = pg.locator("#paper-s2 .sweep-fb").inner_text() if pg.locator("#paper-s2 .sweep-fb").count() else ""
    st = pg.evaluate("sweepStat('s2')")
    ck("选完立即判分并出解析", ("答对" in fb or "答错" in fb) and "正确答案" in fb, fb[:90])
    ck("进度 +1", st["done"] == 1 and (st["right"] + st["wrong"]) == 1, st)
    ck("记录按科保存", pg.evaluate("Object.keys(sweepRec('s2')).length") == 1)

    pg.locator("#paper-s2 .sweep-nav button", has_text="下一题").click()
    pg.wait_for_timeout(400)
    ck("下一题切走且无旧判分", pg.evaluate("sweepSession.s2.idx") == 1 and pg.locator("#paper-s2 .sweep-fb").count() == 0)

    print("\n== 3. 多选题手动确认 ==")
    pg.evaluate("()=>{enterSweep('s1'); setScope('s1','sweep'); const ss=sweepSession.s1; const i=ss.list.findIndex(q=>q.type==='multiple'); ss.idx=i; ss.chosen=null; ss.checked=false; goExam('s1');}")
    pg.wait_for_timeout(300)
    n_before = pg.evaluate("sweepStat('s1').done")
    ck("s1 有多选题", pg.evaluate("sweepSession.s1.list[sweepSession.s1.idx].type") == "multiple")
    inputs = pg.locator("#paper-s1 .sweep-card input")
    inputs.nth(0).check()
    inputs.nth(1).check()
    pg.wait_for_timeout(100)
    ck("多选不会自动判分", pg.evaluate("sweepStat('s1').done") == n_before)
    pg.locator("#paper-s1 .sweep-actions button", has_text="确认作答").click()
    pg.wait_for_timeout(400)
    ck("确认后判分", pg.evaluate("sweepStat('s1').done") == n_before + 1, pg.evaluate("sweepStat('s1')"))

    print("\n== 4. 刷新保留进度 ==")
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(1600)
    ck("刷新后仍在通刷模式", pg.evaluate("scopeOf('s2')") == "sweep")
    ck("刷新后进度保留", pg.evaluate("sweepStat('s2').done") == 1, pg.evaluate("sweepStat('s2')"))

    print("\n== 5. 全部刷完提示 ==")
    pg.evaluate("""() => {
      const pool=sweepPool('s2'), rec={};
      pool.slice(0,-1).forEach(q=>{ rec[uid(q)]={ok:true,t:nowStr()}; });
      jset(LS_SWEEP('s2'),rec);
      const ss=sweepSession.s2; ss.idx=pool.length-1; ss.chosen=null; ss.checked=false;
      goExam('s2');
    }""")
    pg.wait_for_timeout(300)
    ck("剩余最后一题", pg.evaluate("sweepStat('s2').done") == pg.evaluate("sweepStat('s2').all") - 1)
    pg.locator("#paper-s2 .sweep-card input").first.click()
    pg.wait_for_timeout(500)
    ck("全部完成出现提示", pg.locator("#paper-s2 .sweep-done").count() == 1)
    ck("完成度 100%", pg.evaluate("sweepStat('s2').pct") == 100)

    print("\n== 6. 切回套卷 & 不污染成绩 ==")
    round_before = pg.evaluate("state.s2.round")
    log_before = pg.evaluate("(jget(LS.log,{}).s2||[]).length")
    pg.evaluate("switchScope('s2','all')")
    pg.wait_for_timeout(500)
    ck("切回整体刷", pg.evaluate("scopeOf('s2')") == "all")
    ck("通刷不写套卷成绩", pg.evaluate("(jget(LS.log,{}).s2||[]).length") == log_before, log_before)
    ck("通刷不增加卷号", pg.evaluate("state.s2.round") == round_before, (round_before, pg.evaluate("state.s2.round")))

    print("\n== 7. 重置进度 ==")
    pg.evaluate("switchScope('s2','sweep')")
    pg.wait_for_timeout(400)
    pg.locator("#paper-s2 .sweep-foot button").click()
    pg.wait_for_timeout(500)
    ck("重置后归零", pg.evaluate("sweepStat('s2').done") == 0, pg.evaluate("sweepStat('s2')"))

    print("\n== 8. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
