# -*- coding: utf-8 -*-
"""交卷自动 AI 判分：配 Key 自动判、高置信度计分、低置信度留人工、未配 Key 不自动判。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3107")
MOCK = os.environ.get("MOCK_URL", "http://127.0.0.1:3199")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTAUTOGRADE"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def iso_sync(r):
    if "/api/sync" in r.request.url:
        body = '{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'
        r.fulfill(status=200, content_type="application/json", body=body)
    else:
        r.continue_()


# 构造一套含 2 道开放题的已作答卷：一题答案清晰(高置信)、一题含「模糊」(低置信)
SEED = """() => {
  state.s4={round:1,mode:'level',scope:'open',openPart:'all',submitted:false,
    sections:[{type:'short',name:'简答',per:10,questions:[
      {stem:'清晰题：简述列表与元组区别',subjective:true,type:'short',kp:'数据结构',ans:'列表可变',explain:'略'},
      {stem:'模糊题：这道题看不清，答案模糊',subjective:true,type:'short',kp:'数据结构',ans:'略',explain:'略'}
    ]}],
    ans:{'0_0':'列表可变元组不可变，清晰明确','0_1':'这里答案模糊，看不清'},
    selfScore:{},correct:{},photos:{},aiGrade:{},submittedAt:''};
  jset(LS.cur('s4'),state.s4); buildSubjectDOM(); showView('subjects'); switchSubject('s4');
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/sync**", iso_sync)
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_timeout(1400)

    print("\n== 1. 未配 Key：交卷不自动判 ==")
    pg.evaluate("saveAI({endpoint:'',apikey:'',model:''})")
    pg.evaluate(SEED)
    pg.evaluate("submitPaper('s4',true)")
    pg.wait_for_timeout(600)
    r1 = pg.evaluate("""() => {const s=state.s4;return {submitted:s.submitted,
      graded:Object.keys(s.selfScore||{}).length, hasSummary:!!s.autoGradeSummary};}""")
    ck("交卷成功", r1["submitted"] is True)
    ck("未配 Key 未自动填分", r1["graded"] == 0, str(r1))
    ck("无自动判分标记", r1["hasSummary"] is False)

    print("\n== 2. 配 Key：交卷自动判 + 置信度分流 ==")
    pg.evaluate("v=>saveAI(v)", {"endpoint": MOCK, "apikey": "sk-test", "model": "mock"})
    pg.evaluate(SEED)
    pg.evaluate("submitPaper('s4',true)")
    pg.wait_for_timeout(1800)
    r2 = pg.evaluate("""() => {const s=state.s4;
      return {submitted:s.submitted,
        s00:s.selfScore['0_0'], s01:s.selfScore['0_1'],
        g00:(s.aiGrade||{})['0_0'], g01:(s.aiGrade||{})['0_1'],
        summary:s.autoGradeSummary};}""")
    ck("交卷成功", r2["submitted"] is True)
    ck("高置信题自动计分(0_0=8)", r2["s00"] == 8, str(r2.get("s00")))
    ck("低置信题留空(0_1未填)", r2["s01"] in (None, "", "undefined"), "值="+str(r2.get("s01")))
    ck("高置信标记已采用", r2["g00"] and r2["g00"].get("confidence", 0) >= 0.75 and r2["g00"].get("auto"), str(r2.get("g00")))
    ck("低置信标记待人工", r2["g01"] and r2["g01"].get("confidence", 1) < 0.75, str(r2.get("g01")))
    ck("汇总统计正确", r2["summary"] and r2["summary"].get("applied") == 1 and r2["summary"].get("defer") == 1, str(r2.get("summary")))

    print("\n== 3. 卷面 AI 标注 ==")
    marks = pg.evaluate("""() => {
      let box=document.getElementById('paper-s4');
      if(!box){box=document.createElement('div');box.id='paper-s4';document.body.appendChild(box);}
      renderPaper('s4');
      return {ok:box.querySelectorAll('.ai-grade-mark.ok').length,
        low:box.querySelectorAll('.ai-grade-mark.low').length,
        banner:(box.querySelector('.self-banner')||{}).textContent||''};
    }""")
    ck("显示已采用标注", marks["ok"] >= 1, str(marks["ok"]))
    ck("显示待人工标注", marks["low"] >= 1, str(marks["low"]))
    ck("结果条提示自动判分", "自动 AI 判分" in marks["banner"], marks["banner"][:50])

    print("\n== 4. 无 JS 错误 ==")
    ck("页面无 JS 报错", len(errs) == 0, str(errs[:2]))

    print("\n==== 结果：%d/%d 通过 ====" % (PASS, PASS + FAIL))
    b.close()
    if FAIL:
        raise SystemExit(1)
