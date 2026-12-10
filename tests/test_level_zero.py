# -*- coding: utf-8 -*-
"""验证：0 分空卷不拉低等级 + 一次性清理历史 0 分记录。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=TESTLEVELZERO"
PASS = FAIL = 0
fails = []


def check(name, cond, extra=""):
    global PASS, FAIL
    print(("PASS  " if cond else "FAIL  ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1
        fails.append(name)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 412, "height": 915}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("JS异常:" + str(e)))
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json", body='{"ok":true,"found":false}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1500)

    print("\n==== 1. calcLevel 忽略 0 分空卷 ====")
    # 造档案：两次高分 + 一次 0 分空卷
    pg.evaluate("""()=>{
      const p=getProfile();
      p.s1.history=[
        {score:90,full:100,pct:90,time:'2026-12-09 10:00'},
        {score:95,full:100,pct:95,time:'2026-12-09 11:00'},
        {score:0,full:100,pct:0,time:'2026-12-10 14:56'}
      ];
      p.s1.best=95; saveProfile(p);
    }""")
    lv = pg.evaluate("calcLevel('s1')")
    check("含0分空卷时等级仍按有效成绩(L3)", lv == 3, lv)
    check("isValidHist 判定0分为无效", pg.evaluate("isValidHist({pct:0})") is False)
    check("isValidHist 判定正分为有效", pg.evaluate("isValidHist({pct:88})") is True)

    print("\n==== 2. cleanZeroHistory 清理并恢复等级 ====")
    pg.evaluate("localStorage.removeItem('fx_prof_clean'); cleanZeroHistory();")
    pg.wait_for_timeout(120)
    hist = pg.evaluate("getProfile().s1.history")
    check("0分记录被清除", len(hist) == 2, hist)
    check("清理后无0分", all(x.get("pct", 0) > 0 for x in hist))
    check("清理标记已写入", pg.evaluate("localStorage.getItem('fx_prof_clean')") == "1")
    check("清理后等级 L3", pg.evaluate("calcLevel('s1')") == 3)
    check("best 保留最高分", pg.evaluate("getProfile().s1.best") == 95)

    print("\n==== 3. 幂等：重复清理不再改动 ====")
    pg.evaluate("cleanZeroHistory();")
    check("重复调用安全", len(pg.evaluate("getProfile().s1.history")) == 2)

    print("\n==== 4. 0分成绩不写入档案 ====")
    pg.evaluate("""()=>{
      const p=getProfile(); p.s2.history=[{score:90,full:100,pct:90,time:'x'}]; p.s2.best=90; saveProfile(p);
    }""")
    # 直接调用 logRecord 需要 state，改用验证 isValidHist 过滤 + calcLevel
    pg.evaluate("""()=>{
      const p=getProfile();
      p.s3.history=[{score:88,full:100,pct:88,time:'a'},{score:92,full:100,pct:92,time:'b'},{score:0,full:100,pct:0,time:'c'}];
      p.s3.best=92; saveProfile(p); refreshLevels();
    }""")
    check("三科中 s3 含0分仍 L3", pg.evaluate("calcLevel('s3')") == 3)

    print("\n==== 5. 同步核心含清理标记 ====")
    check("fx_prof_clean 纳入同步", pg.evaluate("SYNC_CORE.test('fx_prof_clean')"))

    print("\n==== 6. 无 JS 异常 ====")
    check("无页面级 JS 异常", len(errs) == 0, errs[:5])

    print("\n==== 结果: %d 通过 / %d 失败 ====" % (PASS, FAIL))
    for f in fails:
        print("  -", f)
    b.close()

import sys
sys.exit(1 if FAIL else 0)
