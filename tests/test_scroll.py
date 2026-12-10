# -*- coding: utf-8 -*-
"""验证「通刷/巩固切题不跳顶」：点下一题/跳到未做后，页面固定在题目卡片处，
而不是回到页顶。判分后仍能滚到解析、完成后仍看通关卡片。
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTSCROLL"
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
    pg = b.new_page(viewport={"width": 430, "height": 760})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())

    def _iso(route):
        body = '{"ok":true,"found":false}' if route.request.method == "GET" else '{"ok":true}'
        route.fulfill(status=200, content_type="application/json", body=body)
    pg.route("**/api/sync**", _iso)
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    def geom():
        return pg.evaluate("""() => {
          const card=document.querySelector('#paper-s2 .sweep-card');
          const bar=document.querySelector('.topbar');
          return {y:Math.round(window.pageYOffset||document.documentElement.scrollTop||0),
                  cardTop:card?Math.round(card.getBoundingClientRect().top):null,
                  barH:bar?Math.round(bar.getBoundingClientRect().height):0};
        }""")

    print("\n== 1. 通刷：下一题不跳顶，固定在卡片 ==")
    pg.evaluate("jumpScope('s2','sweep')")
    pg.wait_for_timeout(700)
    # 先滚到一个明显非 0 的位置（模拟用户在题目处）
    pg.evaluate("window.scrollTo({top:520,behavior:'instant'})")
    pg.wait_for_timeout(200)
    pre = geom()
    ck("切题前页面已滚动", pre["y"] > 300, pre)
    idx0 = pg.evaluate("sweepSession.s2.idx")
    pg.locator("#paper-s2 .sweep-nav button", has_text="下一题").click()
    pg.wait_for_timeout(900)  # 等 smooth 滚动结束
    post = geom()
    ck("下一题已切换", pg.evaluate("sweepSession.s2.idx") == idx0 + 1, (idx0, pg.evaluate("sweepSession.s2.idx")))
    ck("切题后没有跳回页顶", post["y"] > 100, post)
    ck("题目卡片停在顶栏下方固定位置", post["cardTop"] is not None and 0 <= post["cardTop"] <= post["barH"] + 30, post)

    print("\n== 2. 上一题同样固定 ==")
    pg.evaluate("window.scrollTo({top:500,behavior:'instant'})")
    pg.wait_for_timeout(150)
    pg.locator("#paper-s2 .sweep-nav button", has_text="上一题").click()
    pg.wait_for_timeout(900)
    post2 = geom()
    ck("上一题后仍在卡片处", post2["y"] > 100 and 0 <= post2["cardTop"] <= post2["barH"] + 30, post2)

    print("\n== 3. 跳到未做同样固定 ==")
    pg.evaluate("window.scrollTo({top:500,behavior:'instant'})")
    pg.wait_for_timeout(150)
    pg.locator("#paper-s2 .sweep-nav button", has_text="跳到未做").click()
    pg.wait_for_timeout(900)
    post3 = geom()
    ck("跳到未做后仍在卡片处", post3["y"] > 100 and 0 <= post3["cardTop"] <= post3["barH"] + 30, post3)

    print("\n== 4. 判分后仍能看解析（未破坏） ==")
    pg.evaluate("""() => {
      const ss=sweepSession.s2,q=ss.list[ss.idx];
      ss.chosen=(q.type==='multiple')?String(q.ans).split(''):q.ans; sweepSubmit('s2');
    }""")
    pg.wait_for_timeout(700)
    fbg = pg.evaluate("""() => {const fb=document.querySelector('#paper-s2 .sweep-fb');
      return fb?Math.round(fb.getBoundingClientRect().top):null;}""")
    ck("判分反馈在视口内", fbg is not None and 0 <= fbg < 760, fbg)

    print("\n== 5. 巩固模式切题同样不跳顶 ==")
    pg.evaluate("""() => {
      const pool=sweepPool('s2'), rec={};
      pool.forEach((q,i)=>{ rec[uid(q)]={ok:i>=5,t:nowStr()}; });
      jset(LS_SWEEP('s2'),rec);
      jumpScope('s2','reinf');
    }""")
    pg.wait_for_timeout(700)
    ck("已进入巩固模式", pg.evaluate("sweepSession.s2.mode") == "reinf")
    pg.evaluate("window.scrollTo({top:520,behavior:'instant'})")
    pg.wait_for_timeout(150)
    pg.locator("#paper-s2 .sweep-nav button", has_text="下一题").click()
    pg.wait_for_timeout(900)
    post4 = geom()
    ck("巩固下一题后仍在卡片处", post4["y"] > 100 and 0 <= post4["cardTop"] <= post4["barH"] + 30, post4)

    print("\n== 6. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
