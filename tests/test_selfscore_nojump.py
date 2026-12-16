# -*- coding: utf-8 -*-
"""自评/改判后保持页面位置：做题记录与试卷打分都不跳回顶部，展开项与筛选不丢失。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3100")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTNOJUMP"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def geom(pg):
    return pg.evaluate("""() => ({
      y: Math.round(window.pageYOffset||document.documentElement.scrollTop||document.body.scrollTop||0),
      openRec: document.querySelectorAll('#history-box details.rec[open]').length,
      filt: Array.from(document.querySelectorAll('#history-box .rev-fb.on')).map(b=>b.dataset.f).join(','),
      ansOpen: document.querySelectorAll('#paper-s1 details.ans[open]').length
    })""")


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
    pg.wait_for_timeout(1500)

    # 一条含 3 道开放题的做题记录
    pg.evaluate("""() => {
      const rec = {sid:'s1', round:1, time:'2026-01-01 10:00', scope:'all', obj:0, total:0,
        detail:[
          {stem:'简答1', type:'short', per:10, ans:'答案1', kp:'考点1', src:'资料', userAns:'作答1', graded:false},
          {stem:'简答2', type:'short', per:10, ans:'答案2', kp:'考点2', src:'资料', userAns:'作答2', graded:false},
          {stem:'简答3', type:'short', per:10, ans:'答案3', kp:'考点3', src:'资料', userAns:'作答3', graded:false}
        ]};
      const log=jget(LS.log,{}); log.s1=[rec]; jset(LS.log,log);
      showView('history');
    }""")
    pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#history-box details.rec').open=true")
    pg.wait_for_timeout(300)

    print("\n== 1. 做题记录点 + 打分：不跳顶、详情仍展开 ==")
    pg.evaluate("window.scrollTo({top:600,behavior:'instant'})")
    pg.wait_for_timeout(200)
    before = geom(pg)
    ck("打分前页面已滚动", before["y"] > 300, before)
    pg.evaluate("document.querySelectorAll('#history-box .selfscore .ss-step')[1].click()")
    pg.wait_for_timeout(600)
    after = geom(pg)
    ck("打分后没有跳回页顶", after["y"] > 300 and abs(after["y"] - before["y"]) < 50, (before, after))
    ck("打分后记录仍展开", after["openRec"] >= 1, after)
    score1 = pg.evaluate("(()=>{const r=jget(LS.log,{}).s1[0];return r.detail[0].selfScore})()")
    ck("分数确实写入", score1 == 0.5, score1)

    print("\n== 2. 输入分数触发 change：不跳顶 ==")
    pg.evaluate("window.scrollTo({top:600,behavior:'instant'})")
    pg.wait_for_timeout(200)
    b2 = geom(pg)
    pg.evaluate("""(()=>{const inp=document.querySelector('#history-box input[data-recself="0"]');inp.value='7';inp.dispatchEvent(new Event('change',{bubbles:true}));})()""")
    pg.wait_for_timeout(600)
    a2 = geom(pg)
    ck("change 后没有跳回页顶", a2["y"] > 300 and abs(a2["y"] - b2["y"]) < 50, (b2, a2))

    print("\n== 3. 回看筛选状态保持 ==")
    pg.evaluate("""() => { const w=document.querySelector('#history-box .rev-wrap'); reviewFilter(w.id.slice(4),'wrong'); }""")
    pg.wait_for_timeout(300)
    pg.evaluate("window.scrollTo({top:600,behavior:'instant'})")
    pg.wait_for_timeout(200)
    b3 = geom(pg)
    ck("筛选已切到仅看错", b3["filt"] == "wrong", b3)
    pg.evaluate("""() => { const bs=document.querySelectorAll('#history-box .selfscore .ss-step'); if(bs[0]) bs[0].click(); }""")
    pg.wait_for_timeout(600)
    a3 = geom(pg)
    ck("打分后筛选保持", a3["filt"] == "wrong", (b3, a3))
    ck("筛选下打分也不跳顶", abs(a3["y"] - b3["y"]) < 50, (b3, a3))

    print("\n== 4. 试卷内自评：不跳顶、答案展开保持 ==")
    pg.evaluate("""() => {
      const w=document.querySelector('#history-box .rev-wrap'); reviewFilter(w.id.slice(4),'all');
      buildSubjectDOM();
      showView('subjects'); switchSubject('s1'); switchTab('s1','s1-exam');
      // 进入做题页会自动换掉已交卷的旧卷，所以在这里重新放入测试卷
      state.s1={round:1, mode:'level', scope:'all', submitted:true, submittedAt:nowStr(),
        sections:[{type:'short', per:10, questions:[
          {stem:'主观题1', subjective:true, type:'short', kp:'K1', ans:'参考答案', explain:'解析内容'}
        ]}],
        ans:{}, correct:{}, selfScore:{}, photos:{}, aiGrade:{}};
      jset(LS.cur('s1'), state.s1);
      renderPaper('s1');
      const d=document.querySelector('#paper-s1 details.ans'); if(d) d.open=true;
    }""")
    pg.wait_for_timeout(500)
    pg.evaluate("window.scrollTo({top:600,behavior:'instant'})")
    pg.wait_for_timeout(200)
    b4 = geom(pg)
    ck("试卷自评前有可打分题", pg.evaluate("document.querySelectorAll('#paper-s1 .selfscore').length>0"))
    pg.evaluate("""() => { const box=document.querySelector('#paper-s1 .selfscore'); const bs=box&&box.querySelectorAll('.ss-step'); if(bs&&bs[1]) bs[1].click(); }""")
    pg.wait_for_timeout(600)
    a4 = geom(pg)
    ck("试卷自评后不跳顶", abs(a4["y"] - b4["y"]) < 50, (b4, a4))
    ck("试卷答案展开保持", a4["ansOpen"] >= 1, a4)

    ck("无 JS 异常", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
