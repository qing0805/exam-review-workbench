# -*- coding: utf-8 -*-
"""冒烟测试：对运行中的服务做端到端检查，使用独立恢复码，不碰真实进度数据。

用法：
  python3 tests/test_smoke.py
  BASE_URL=http://localhost:3001 python3 tests/test_smoke.py
"""
import os, json, urllib.request
from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
SHARECODE = os.environ.get("SHARECODE", "5MCIOOJZOB")
UID = "TESTSMOKE"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  [OK] " + name)
    else:
        FAIL += 1
        print("  [FAIL] " + name + " " + str(extra)[:200])


def http_json(url, payload=None):
    if payload is None:
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


print("== 服务与页面 ==")
try:
    h = http_json(BASE_URL + "/api/health")
    ck("健康检查 /api/health", h.get("ok") is True, h)
except Exception as e:
    ck("健康检查 /api/health", False, e)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    url = BASE_URL + "/?sharecode=" + SHARECODE + "&u=" + UID
    resp = pg.goto(url, wait_until="networkidle")
    pg.wait_for_timeout(1200)
    ck("首页可访问", resp is not None and resp.status == 200,
       resp.status if resp else "无响应")
    ck("页面标题正确", "考试复习工作台" in pg.title(), pg.title())
    ck("无 JS 报错", len(errs) == 0, ";".join(errs[:2]))

    print("== 关键能力 ==")
    fns = pg.evaluate("""() => ['getExamCfg','setsModeOf','setsGoalOf','adjSetsGoal',
        'gateRecComputed','delRecord','submitPaper','pullSync','reviewBlockHTML']
        .filter(f => typeof window[f] !== 'function')""")
    ck("核心函数齐全", len(fns) == 0, fns)
    pg.evaluate("openExamCfg()")
    ck("考试安排仅设置考试时间", pg.locator("#ex-date-s1").count() == 1 and pg.locator("#ex-smode-s1").count() == 0)
    pg.evaluate("closeCfg()")

    print("== 交卷与删除联动 ==")
    before = pg.evaluate("document.getElementById('dash-box').innerText")
    pg.evaluate("""() => {
      const st=newPaper('s1',{mode:'level'});
      st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){
        st.ans[si+'_'+qi]=q.ans; st.correct[si+'_'+qi]=(qi%2===0);
      });});
      submitPaper('s1');
    }""")
    pg.wait_for_timeout(500)
    after_submit = pg.evaluate("document.getElementById('dash-box').innerText")
    ck("交卷后首页统计变化", before != after_submit)
    pg.evaluate("""() => {
      const l=JSON.parse(localStorage.getItem('fx_log')||'{}');
      delRecord('s1',(l['s1']||[]).length-1);
    }""")
    pg.wait_for_timeout(400)
    after_del = pg.evaluate("document.getElementById('dash-box').innerText")
    ck("删除后首页统计回退", after_del != after_submit)
    ck("删除后闯关进度归零", pg.evaluate("gateState('s1').right") == 0,
       pg.evaluate("gateState('s1')"))
    ck("无残留 JS 报错", len(errs) == 0, ";".join(errs[:2]))
    b.close()

print("== 云同步 API ==")
try:
    r = http_json(BASE_URL + "/api/sync", {"uid": UID, "data": {"fx_smoke": "ok"}})
    ck("POST /api/sync 写入成功", r.get("ok") is True, r)
    g = http_json(BASE_URL + "/api/sync?uid=" + UID)
    ck("GET /api/sync 读回成功", g.get("found") is True and g.get("data", {}).get("fx_smoke") == "ok", g)
except Exception as e:
    ck("云同步 API", False, e)

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
raise SystemExit(0 if FAIL == 0 else 1)
