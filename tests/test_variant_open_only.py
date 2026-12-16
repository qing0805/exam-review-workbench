# -*- coding: utf-8 -*-
"""错题/薄弱点变式练只针对开放题出卷：scope=open、无客观题混入、不受开放题范围门槛拦截。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3104")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTVAROPEN"
OBJ = set(["single", "multiple", "judge", "blank"])
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def seed_wrong(pg):
    pg.evaluate("""() => {
      const bank=bankOf('s4'); const det=[];
      (bank.sections||[]).forEach(sec=>(sec.questions||[]).slice(0,3).forEach(q=>{
        det.push(Object.assign({},q,{graded:true,wrong:true,userAns:'x'}));
      }));
      const rec={sid:'s4',round:1,time:nowStr(),scope:'all',obj:0,total:0,full:100,detail:det};
      const log=jget(LS.log,{});log.s4=[rec];jset(LS.log,log);
      syncWrong('s4',{sections:[],ans:{},selfScore:{},correct:{},submitted:true});
    }""")
    pg.wait_for_timeout(250)


def paper(pg):
    return pg.evaluate("""() => {
      const s=state.s4;
      if(!s) return null;
      const types=s.sections.map(x=>x.type);
      return {mode:s.mode, scope:s.scope, openPart:s.openPart, types,
        total:s.sections.reduce((a,x)=>a+x.questions.length,0)};
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())

    def _iso(route):
        body = '{"ok":true,"found":false}' if route.request.method == "GET" else '{"ok":true}'
        route.fulfill(status=200, content_type="application/json", body=body)
    pg.route("**/api/sync**", _iso)
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1500)
    seed_wrong(pg)

    print("\n== 1. 错题变式练 ==")
    pg.evaluate("wrongDrill('s4')")
    pg.wait_for_timeout(300)
    s1 = paper(pg)
    ck("生成了卷子", s1 is not None, s1)
    ck("范围为开放题", s1 and s1["scope"] == "open", s1)
    ck("只针对具体开放题型（不再整体混排）", s1 and s1["openPart"] in ("short", "coding", "comprehensive"), s1)
    ck("卷面只有一个具体题型", s1 and len(set(s1["types"])) == 1, s1["types"] if s1 else None)
    ck("没有混入客观题", s1 and not OBJ.intersection(s1["types"]), s1["types"] if s1 else None)
    ck("有题目产出", s1 and s1["total"] > 0, s1)

    print("\n== 2. 薄弱点变式练(诊断入口) ==")
    pg.evaluate("drillKps('s4','循环|函数')")
    pg.wait_for_timeout(300)
    s2 = paper(pg)
    ck("范围为开放题", s2 and s2["scope"] == "open", s2)
    ck("没有混入客观题", s2 and not OBJ.intersection(s2["types"]), s2["types"] if s2 else None)

    print("\n== 3. 错题本分组变式练 ==")
    pg.evaluate("drillOne('s4','循环')")
    pg.wait_for_timeout(300)
    s3 = paper(pg)
    ck("范围为开放题", s3 and s3["scope"] == "open", s3)
    ck("没有混入客观题", s3 and not OBJ.intersection(s3["types"]), s3["types"] if s3 else None)

    print("\n== 4. 正常「只刷开放题」范围入口仍受门槛 ==")
    guard = pg.evaluate("typeof scopeOpenGuard==='function' && typeof subjGateState==='function'")
    ck("范围门禁函数仍在", guard)

    ck("无 JS 异常", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
