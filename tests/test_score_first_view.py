# -*- coding: utf-8 -*-
"""做题记录：点开有未评分开放题的卷子，默认进入「开放题自评」视图；
评完可切「全部」看整卷；改分时不强行切回自评视图。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3103")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTSCOREFIRST"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def setup(pg):
    pg.evaluate("""() => {
      const det=[];
      for(let i=0;i<43;i++) det.push({stem:'客观题'+i,type:'single',options:[{k:'A',t:'x'},{k:'B',t:'y'}],ans:'A',per:1,kp:'K',src:'S',graded:true,wrong:false});
      det.push({stem:'开放A(未评)',type:'short',per:10,ans:'',explain:'答案A',kp:'K',src:'S',userAns:'略',graded:false});
      det.push({stem:'开放B(未评)',type:'think',per:10,ans:'',explain:'答案B',kp:'K',src:'S',userAns:'略',graded:false});
      det.push({stem:'开放C(未评)',type:'coding',per:10,ans:'',explain:'<pre><code>print(1)</code></pre>',kp:'K',src:'S',userAns:'略',graded:false});
      det.push({stem:'开放D(已评)',type:'short',per:10,ans:'',explain:'答案D',kp:'K',src:'S',userAns:'略',selfScore:8,graded:true,wrong:false});
      const rec={sid:'s4',round:6,time:'2026-12-16 16:57',scope:'all',obj:92,total:100,full:164,detail:det};
      const log=jget(LS.log,{});log.s4=[rec];jset(LS.log,log);showView('history');
    }""")
    pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#history-box details.rec').open=true")
    pg.wait_for_timeout(300)


def state(pg):
    return pg.evaluate("""() => {
      const w=document.querySelector('#history-box .rev-wrap');
      const on=w.querySelector('.rev-fb.on');
      return {filter:on&&on.dataset.f, count:w.querySelectorAll('.ra').length,
        first:(w.querySelector('.ra-stem')||{}).textContent||'',
        btns:Array.from(w.querySelectorAll('.rev-fb')).map(b=>b.textContent.trim())};
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def _iso(route):
        body = '{"ok":true,"found":false}' if route.request.method == "GET" else '{"ok":true}'
        route.fulfill(status=200, content_type="application/json", body=body)
    pg.route("**/api/sync**", _iso)
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1400)
    setup(pg)

    print("\n== 1. 默认进入开放题自评视图 ==")
    s1 = state(pg)
    ck("默认筛选为自评", s1["filter"] == "score", s1)
    ck("只列开放题(4道)", s1["count"] == 4, s1)
    ck("未评分题排最前", s1["first"].startswith("开放A"), s1["first"])
    ck("有开放题自评按钮带待评数", any("开放题自评 3" in x for x in s1["btns"]), s1["btns"])

    print("\n== 2. 逐题打分：停留自评视图、待评数递减 ==")
    pg.evaluate("""() => {const inp=document.querySelector('#history-box input[data-recself]');inp.value='5';inp.dispatchEvent(new Event('change',{bubbles:true}));}""")
    pg.wait_for_timeout(500)
    s2 = state(pg)
    ck("仍在自评视图", s2["filter"] == "score", s2)
    ck("待评数从3降到2", any("开放题自评 2" in x for x in s2["btns"]), s2["btns"])
    score = pg.evaluate("(()=>{const r=jget(LS.log,{}).s4[0];return r.detail[43].selfScore})()")
    ck("分数写回记录", score == 5, score)

    print("\n== 3. 切全部看整卷 ==")
    pg.evaluate("""() => {const w=document.querySelector('#history-box .rev-wrap');w.querySelector('.rev-fb[data-f=\"all\"]').click();}""")
    pg.wait_for_timeout(300)
    s3 = state(pg)
    ck("切到全部", s3["filter"] == "all", s3)
    ck("显示全部47题", s3["count"] == 47, s3)

    print("\n== 4. 全部视图改分不被拽回 ==")
    pg.evaluate("""() => {const inp=document.querySelector('#history-box input[data-recself]');if(inp){inp.value='6';inp.dispatchEvent(new Event('change',{bubbles:true}));}}""")
    pg.wait_for_timeout(500)
    s4 = state(pg)
    ck("改分后仍在全部视图", s4["filter"] == "all", s4)
    ck("仍显示全部47题", s4["count"] == 47, s4)

    print("\n== 5. 全部评完后自评视图可改分 ==")
    pg.evaluate("""() => {
      const log=jget(LS.log,{});const det=log.s4[0].detail;
      det[44].selfScore=6;det[44].graded=true;det[45].selfScore=6;det[45].graded=true;
      jset(LS.log,log);renderAllPanels();
    }""")
    pg.wait_for_timeout(300)
    pg.evaluate("document.querySelector('#history-box details.rec').open=true")
    pg.wait_for_timeout(250)
    pg.evaluate("""() => {const w=document.querySelector('#history-box .rev-wrap');w.querySelector('.rev-fb[data-f=\"score\"]').click();}""")
    pg.wait_for_timeout(250)
    s5 = state(pg)
    ck("可手动进自评视图改分", s5["filter"] == "score", s5)
    ck("评完后无待评数标记", not any("开放题自评 " in x and any(c.isdigit() for c in x.split("自评")[1]) for x in s5["btns"]), s5["btns"])

    ck("无 JS 异常", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
