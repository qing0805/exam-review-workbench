# -*- coding: utf-8 -*-
"""验证「错题巩固」：把通刷里做错的题单独拿出来，逐题即时判分，
连续答对 2 次才攻克移出，中途答错连对次数归零。

用户口径：逐题即时判分 + 答错归零、连对 2 次才移出；不强制、不污染套卷数据。
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTREINF"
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

    print("\n== 1. 无错题时巩固入口不可用 ==")
    ck("s2 初始无错题", pg.evaluate("reinfStat('s2').all") == 0, pg.evaluate("reinfStat('s2')"))
    ck("首页巩固按钮置灰", pg.evaluate("""() => {
      const b=[...document.querySelectorAll('#dash-box .route-wrap')].find(x=>x.dataset.gosub==='s2')
        .querySelectorAll('.route-actions .btn-mini')[1];
      return b.disabled;
    }"""))
    # 点子标签应被拦截并提示
    pg.evaluate("jumpScope('s2','sweep')")
    pg.wait_for_timeout(400)
    ck("通刷页有子标签", pg.locator("#paper-s2 .sw-mode-bar .sw-mode-btn").count() == 2)
    ck("巩固子标签在无错题时也在", pg.locator("#paper-s2 .sw-mode-btn", has_text="错题巩固").count() == 1)

    print("\n== 2. 构造通刷错题 → 生成巩固池 ==")
    # 把 s2 前 6 道客观题标记为通刷做错，其余做对
    info = pg.evaluate("""() => {
      const pool=sweepPool('s2'), rec={};
      pool.forEach((q,i)=>{ rec[uid(q)]={ok: i>=6, t:nowStr()}; });
      jset(LS_SWEEP('s2'),rec);
      // 直接进巩固模式
      enterSweep('s2','reinf'); setScope('s2','sweep'); renderPaper('s2'); renderAllPanels(); goExam('s2');
      return {all:reinfStat('s2').all, pending:reinfStat('s2').pending, listN:sweepSession.s2.list.length};
    }""")
    pg.wait_for_timeout(400)
    ck("巩固池=做错的6道", info["all"] == 6 and info["pending"] == 6, info)
    ck("巩固列表只含错题", info["listN"] == 6, info)
    ck("进入错题巩固模式", pg.evaluate("sweepSession.s2.mode") == "reinf")
    ck("标题为错题巩固", "错题巩固" in pg.locator("#paper-s2 .paper-title").inner_text(),
       pg.locator("#paper-s2 .paper-title").inner_text())
    ck("显示连对规则提示", "连对" in pg.locator("#paper-s2 .paper-tip").inner_text())
    ck("首页巩固按钮已解锁", pg.evaluate("""() => {
      const b=[...document.querySelectorAll('#dash-box .route-wrap')].find(x=>x.dataset.gosub==='s2')
        .querySelectorAll('.route-actions .btn-mini')[1];
      return !b.disabled && b.textContent.includes('6');
    }"""))

    print("\n== 3. 逐题判分 + 连对计数 ==")
    # 定位一个已知正确答案的题，用 JS 精确作答以控制对错
    # 先答对第 1 题：streak 应为 1，未攻克，仍在列表
    pg.evaluate("""() => {
      const ss=sweepSession.s2, q=ss.list[ss.idx];
      ss.chosen = (q.type==='multiple') ? String(q.ans).split('') : q.ans;
      sweepSubmit('s2');
    }""")
    pg.wait_for_timeout(400)
    r1 = pg.evaluate("""() => {
      const ss=sweepSession.s2, q=ss.list[ss.idx], r=reinfRec('s2')[uid(q)]||{};
      return {ok:ss.lastOk, streak:r.streak||0, mastered:!!r.mastered, pending:reinfStat('s2').pending,
              fb:(document.getElementById('sweep-fb-s2')||{}).textContent||''};
    }""")
    ck("答对判为正确", r1["ok"] is True, r1)
    ck("连对次数=1", r1["streak"] == 1, r1)
    ck("连对1次未攻克", r1["mastered"] is False and r1["pending"] == 6, r1)
    ck("反馈提示还需1次", "再对 1 次" in r1["fb"], r1["fb"][:120])

    print("\n== 4. 同一题再答对 → 连对2次攻克移出 ==")
    pg.evaluate("""() => {
      const ss=sweepSession.s2, q=ss.list[ss.idx];
      ss.checked=false; ss.chosen=(q.type==='multiple')?String(q.ans).split(''):q.ans;
      sweepSubmit('s2');
    }""")
    pg.wait_for_timeout(500)
    r2 = pg.evaluate("""() => {
      const rr=reinfRec('s2');
      const mastered=Object.values(rr).filter(x=>x.mastered).length;
      return {mastered, pending:reinfStat('s2').pending, all:reinfStat('s2').all,
              streakNow:(function(){const ss=sweepSession.s2,q=ss.list[ss.idx],r=rr[uid(q)]||{};return r.streak||0;})()};
    }""")
    ck("1 题已攻克", r2["mastered"] == 1, r2)
    ck("待巩固减为5", r2["pending"] == 5, r2)

    print("\n== 5. 答错归零 ==")
    # 换到第 2 题（尚未巩固），先答对一次，再答错，验证归零
    pg.evaluate("""() => {
      const ss=sweepSession.s2;
      let i=ss.list.findIndex((q,j)=>!(reinfRec('s2')[uid(q)]||{}).mastered && j!==ss.idx);
      if(i<0) i=0; ss.idx=i; ss.chosen=null; ss.checked=false; goExam('s2');
    }""")
    pg.wait_for_timeout(300)
    # 答对一次
    pg.evaluate("""() => {
      const ss=sweepSession.s2,q=ss.list[ss.idx];
      ss.chosen=(q.type==='multiple')?String(q.ans).split(''):q.ans; sweepSubmit('s2');
    }""")
    pg.wait_for_timeout(300)
    s1 = pg.evaluate("""() => {const ss=sweepSession.s2,q=ss.list[ss.idx],r=reinfRec('s2')[uid(q)]||{};return r.streak||0;}""")
    ck("先答对连对=1", s1 == 1, s1)
    # 再答错：选一个错误答案
    pg.evaluate("""() => {
      const ss=sweepSession.s2,q=ss.list[ss.idx];
      let wrong;
      if(q.type==='judge') wrong = q.ans==='对'?'错':'对';
      else if(q.type==='multiple'){ const all=['A','B','C','D']; wrong=all.filter(k=>String(q.ans).indexOf(k)<0).slice(0,1); }
      else { const keys=(q.options||[]).map(o=>o.k); wrong=keys.find(k=>k!==q.ans); }
      ss.checked=false; ss.chosen=wrong; sweepSubmit('s2');
    }""")
    pg.wait_for_timeout(400)
    z = pg.evaluate("""() => {
      const ss=sweepSession.s2,q=ss.list[ss.idx],r=reinfRec('s2')[uid(q)]||{};
      return {ok:ss.lastOk, streak:r.streak||0, mastered:!!r.mastered,
              fb:(document.getElementById('sweep-fb-s2')||{}).textContent||''};
    }""")
    ck("答错判定为错误", z["ok"] is False, z)
    ck("答错连对归零", z["streak"] == 0, z)
    ck("未攻克仍在池", z["mastered"] is False)
    ck("反馈提示归零", "归零" in z["fb"], z["fb"][:120])

    print("\n== 6. 刷新保留巩固记录 ==")
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(1600)
    ck("刷新后仍在通刷模式", pg.evaluate("scopeOf('s2')") == "sweep")
    ck("刷新后巩固进度保留", pg.evaluate("reinfStat('s2').mastered") == 1, pg.evaluate("reinfStat('s2')"))
    ck("刷新后默认回到全部通刷子标签", pg.evaluate("sweepSession.s2.mode") == "all")

    print("\n== 7. 全部攻克 ==")
    pg.evaluate("""() => {
      const pool=reinfPool('s2'), rr={};
      pool.forEach(q=>{ rr[uid(q)]={streak:2,mastered:true,t:nowStr()}; });
      jset(LS_REINF('s2'),rr);
      enterSweep('s2','reinf'); setScope('s2','sweep'); renderPaper('s2'); renderAllPanels(); goExam('s2');
    }""")
    pg.wait_for_timeout(400)
    ck("全部攻克后 pending=0", pg.evaluate("reinfStat('s2').pending") == 0)
    ck("出现通关提示", pg.locator("#paper-s2 .sweep-done").count() == 1)
    ck("首页按钮显示已完成", pg.evaluate("""() => {
      const b=[...document.querySelectorAll('#dash-box .route-wrap')].find(x=>x.dataset.gosub==='s2')
        .querySelectorAll('.route-actions .btn-mini')[1];
      return b.textContent.includes('✅');
    }"""))

    print("\n== 8. 重置巩固进度 ==")
    # 全部攻克后页面显示通关卡片、无重置按钮；先切回有题的巩固态再验证重置入口
    pg.evaluate("""() => {
      const rr={}; reinfPool('s2').forEach(q=>{ rr[uid(q)]={streak:1,mastered:false,t:nowStr()}; });
      jset(LS_REINF('s2'),rr);
      enterSweep('s2','reinf'); renderPaper('s2'); goExam('s2');
    }""")
    pg.wait_for_timeout(300)
    ck("巩固页有重置按钮", pg.locator("#paper-s2 .sweep-foot button").count() == 1)
    pg.locator("#paper-s2 .sweep-foot button").click()
    pg.wait_for_timeout(500)
    ck("重置后巩固记录清空", pg.evaluate("Object.keys(reinfRec('s2')).length") == 0)
    ck("重置后 pending 恢复=错题数", pg.evaluate("reinfStat('s2').pending") == pg.evaluate("reinfStat('s2').all"))

    print("\n== 9. 不污染套卷数据 ==")
    round_before = pg.evaluate("state.s2.round")
    log_before = pg.evaluate("(jget(LS.log,{}).s2||[]).length")
    daily_before = pg.evaluate("JSON.stringify(jget(LS.daily,{}))")
    # 巩固判一次分
    pg.evaluate("""() => {
      const ss=sweepSession.s2,q=ss.list[ss.idx];
      ss.chosen=(q.type==='multiple')?String(q.ans).split(''):q.ans; sweepSubmit('s2');
    }""")
    pg.wait_for_timeout(300)
    ck("巩固不写套卷成绩", pg.evaluate("(jget(LS.log,{}).s2||[]).length") == log_before)
    ck("巩固不增加卷号", pg.evaluate("state.s2.round") == round_before)
    ck("巩固不改每日任务", pg.evaluate("JSON.stringify(jget(LS.daily,{}))") == daily_before)

    print("\n== 10. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
