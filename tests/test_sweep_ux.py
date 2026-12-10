# -*- coding: utf-8 -*-
"""验证通刷体验改动：
  ① 选完答案页面不再跳动（卡片停在原位）
  ② 上一题/下一题来回切，之前选的答案与判分结果照原样显示
  ③ 整轮通刷做完后才开放「错题巩固」
  ④ 题干/选项/标签不溢出卡片（含 ①②③④ 组合题）
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=TESTSWEEPUX"
PASS = FAIL = 0
fails = []


def ck(name, cond, extra=""):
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
    errs, dialogs = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body='{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    print("\n==== 1. 整轮没刷完时，错题巩固先锁着 ====")
    pg.evaluate("()=>{jset('fx_sweep_s1',{}); jset('fx_reinf_s1',{}); jumpScope('s1','sweep');}")
    pg.wait_for_timeout(700)
    ck("两档都在", pg.locator("#paper-s1 .sw-mode-btn").count() == 2,
       pg.locator("#paper-s1 .sw-mode-btn").count())
    ck("巩固按钮处于锁定态", pg.locator("#paper-s1 .sw-mode-btn.locked").count() == 1)
    ck("锁定文案带锁标记", "🔒" in pg.locator("#paper-s1 .sw-mode-btn").nth(1).inner_text(),
       pg.locator("#paper-s1 .sw-mode-btn").nth(1).inner_text())
    hint = pg.locator("#paper-s1 .sw-mode-hint").inner_text()
    ck("提示要先通刷完", "通刷完" in hint and "再巩固" in hint, hint)
    dialogs.clear()
    pg.evaluate("switchSweepMode('s1','reinf')")
    pg.wait_for_timeout(400)
    ck("点锁定档不会切过去", pg.evaluate("sweepSession['s1'].mode") == "all",
       pg.evaluate("sweepSession['s1'].mode"))
    ck("给出提示且说明还剩几道", bool(dialogs) and "还剩" in dialogs[-1], dialogs[-1:] )

    print("\n==== 2. 选完答案不跳动 ====")
    pg.evaluate("()=>{const c=document.querySelector('#paper-s1 .sweep-card');"
                "window.scrollTo(0,c.getBoundingClientRect().top+window.pageYOffset-140);}")
    pg.wait_for_timeout(500)
    y0 = pg.evaluate("window.pageYOffset")
    card0 = pg.evaluate("document.querySelector('#paper-s1 .sweep-card').getBoundingClientRect().top")
    pg.evaluate("document.querySelector('#paper-s1 .sweep-card input').click()")
    pg.wait_for_timeout(700)
    y1 = pg.evaluate("window.pageYOffset")
    card1 = pg.evaluate("document.querySelector('#paper-s1 .sweep-card').getBoundingClientRect().top")
    ck("判分后页面没有滚动", abs(y1 - y0) <= 2, f"{y0} -> {y1}")
    ck("题目卡片仍在原位", abs(card1 - card0) <= 2, f"{card0} -> {card1}")
    ck("判分反馈已展开", pg.locator("#paper-s1 .sweep-fb").count() == 1)
    ck("选项被锁住不可改", pg.locator("#paper-s1 .sweep-card input[disabled]").count() >= 2)
    chosen = pg.evaluate("sweepSession['s1'].chosen")
    ck("答案已记住", chosen not in (None, "", []), chosen)

    print("\n==== 3. 下一题 / 返回上一题，答案照原样 ====")
    pg.evaluate("sweepGo('s1',1)"); pg.wait_for_timeout(500)
    ck("新题是未作答状态", pg.evaluate("sweepSession['s1'].checked") is False)
    ck("新题没有高亮选项", pg.locator("#paper-s1 .sweep-card .opt.checked").count() == 0)
    pg.evaluate("sweepGo('s1',-1)"); pg.wait_for_timeout(600)
    ck("返回后恢复为已判分", pg.evaluate("sweepSession['s1'].checked") is True)
    back = pg.evaluate("sweepSession['s1'].chosen")
    ck("返回后选项选中", back == chosen, f"{chosen} vs {back}")
    ck("返回后有高亮选项", pg.locator("#paper-s1 .sweep-card .opt.checked").count() >= 1,
       pg.locator("#paper-s1 .sweep-card .opt.checked").count())
    ck("返回后仍显示对错与解析", pg.locator("#paper-s1 .sweep-fb").count() == 1)
    ck("返回后选项仍是禁用态", pg.locator("#paper-s1 .sweep-card input[disabled]").count() >= 2)

    print("\n==== 4. 再做一次：清空该题重新作答 ====")
    pg.evaluate("sweepRedo('s1')"); pg.wait_for_timeout(500)
    ck("重做后回到未作答", pg.evaluate("sweepSession['s1'].checked") is False)
    ck("重做后记录已清", pg.evaluate("Object.keys(sweepRec('s1')).length") == 0)
    ck("重做后无高亮", pg.locator("#paper-s1 .sweep-card .opt.checked").count() == 0)

    print("\n==== 5. 整轮刷完：解锁巩固并引导 ====")
    pg.evaluate("""()=>{
      // 把本科全部客观题标成已做（每 5 题留 1 题错），模拟整轮刷完
      const pool=sweepPool('s1'), rec={};
      pool.forEach((q,i)=>{ const k=uid(q); rec[k]={ok:i%5!==0,ans:'A',t:nowStr()}; });
      jset('fx_sweep_s1',rec);
      enterSweep('s1','all'); renderPaper('s1'); renderAllPanels();
    }""")
    pg.wait_for_timeout(700)
    st = pg.evaluate("sweepStat('s1')")
    ck("全部题已记录", st["done"] == st["all"], st)
    ck("通关卡片出现", pg.locator("#paper-s1 .sweep-done").count() == 1)
    done_txt = pg.locator("#paper-s1 .sweep-done").inner_text()
    ck("通关卡提示正确率", "正确率" in done_txt, done_txt.replace("\n", " "))
    ck("通关卡有「开始错题巩固」", "开始错题巩固" in done_txt, done_txt.replace("\n", " "))
    ck("通关卡也有「开始套卷考」", "开始套卷考" in done_txt)
    ck("巩固不再锁定", pg.locator("#paper-s1 .sw-mode-btn.locked").count() == 0)
    pg.evaluate("switchSweepMode('s1','reinf')"); pg.wait_for_timeout(600)
    ck("现在能进巩固模式", pg.evaluate("sweepSession['s1'].mode") == "reinf",
       pg.evaluate("sweepSession['s1'].mode"))
    ck("巩固模式显示待巩固数", "待巩固" in pg.locator("#paper-s1 .route-card").inner_text(),
       pg.locator("#paper-s1 .route-card").inner_text().replace("\n", " ")[:60])

    print("\n==== 6. 长题干 / 组合选项不溢出 ====")
    pg.evaluate("jumpScope('s2','sweep')"); pg.wait_for_timeout(700)
    w = pg.evaluate("(()=>{const c=document.querySelector('#paper-s2 .sweep-card');"
                    "return c?{sw:c.scrollWidth,cw:c.clientWidth}:null})()")
    ck("卡片内容没有横向溢出", bool(w) and w["sw"] <= w["cw"] + 1, w)
    ovf = pg.evaluate("""()=>{
      const bad=[]; document.querySelectorAll('#paper-s2 .sweep-card *').forEach(el=>{
        if(el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) bad.push(el.className||el.tagName);
      }); return bad.slice(0,5);
    }""")
    ck("没有子元素被截断", len(ovf) == 0, ovf)

    # 转到 s3 找到那道 ①②③④ 组合题，确认题干完整
    pg.evaluate("jumpScope('s3','sweep')"); pg.wait_for_timeout(700)
    found = pg.evaluate("""()=>{
      const ss=sweepSession['s3']; if(!ss) return -1;
      return ss.list.findIndex(q=>String(q.stem||'').indexOf('过拟合的模型')>=0);
    }""")
    ck("题库里有该组合题", found >= 0, found)
    if found >= 0:
        pg.evaluate("i=>{const ss=sweepSession['s3']; ss.idx=i; ss.chosen=null; ss.checked=false; ss.lastOk=null; renderPaper('s3');}", found)
        pg.wait_for_timeout(500)
        txt = pg.locator("#paper-s3 .sweep-card .stem").inner_text()
        ck("题干含 ① 条件", "①" in txt and "训练集准确率" in txt, txt.replace("\n", " ")[:60])
        ck("题干含 ④ 条件", "④" in txt, txt.replace("\n", " ")[:60])
        ck("四个选项都在", pg.locator("#paper-s3 .sweep-card .opt").count() == 4)
        ov3 = pg.evaluate("(()=>{const c=document.querySelector('#paper-s3 .sweep-card');"
                          "return {sw:c.scrollWidth,cw:c.clientWidth}})()")
        ck("组合题卡片不溢出", ov3["sw"] <= ov3["cw"] + 1, ov3)

    print("\n==== 7. 无 JS 异常 ====")
    ck("无页面级 JS 异常", len(errs) == 0, errs[:5])

    print("\n==== 结果: %d 通过 / %d 失败 ====" % (PASS, FAIL))
    for f in fails:
        print("  -", f)
    b.close()

sys.exit(1 if FAIL else 0)
