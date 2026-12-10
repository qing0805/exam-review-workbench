# -*- coding: utf-8 -*-
"""验证：正确率/统计随做题记录实时变化——删除记录后立刻回退，不留旧数字。

覆盖：
  ① 首页总正确率随记录增减变化
  ② 删除单条记录后「各科正确率」按剩余记录重算
  ③ 正确率趋势、题型雷达随记录同步减少
  ④ 统计页 DOM 在删除后即时刷新（不依赖切页）
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=TESTSTATSDEL"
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
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json", body='{"ok":true,"found":false}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1500)

    def q(ok, t="single", per=5):
        return {"graded": True, "wrong": not ok, "type": t, "per": per,
                "selfScore": per if ok else 0, "stem": "题", "kp": "基础",
                "ans": "A", "userAns": "A" if ok else "B"}

    print("\n==== 1. 造记录：s1 全对 + s2 全错 ====")
    pg.evaluate("""()=>{
      const log={s1:[],s2:[],s3:[]};
      log.s1.push({round:1,mode:'level',scope:'all',time:'2026-12-10 09:00',total:10,full:10,
        detail:[{graded:true,wrong:false,type:'single',per:5,selfScore:5,stem:'a',kp:'基础',ans:'A',userAns:'A'},
                {graded:true,wrong:false,type:'single',per:5,selfScore:5,stem:'b',kp:'基础',ans:'B',userAns:'B'}]});
      log.s2.push({round:1,mode:'level',scope:'all',time:'2026-12-10 09:10',total:0,full:10,
        detail:[{graded:true,wrong:true,type:'single',per:5,selfScore:0,stem:'c',kp:'基础',ans:'A',userAns:'B'},
                {graded:true,wrong:true,type:'single',per:5,selfScore:0,stem:'d',kp:'基础',ans:'A',userAns:'C'}]});
      jset(LS.log,log); jset('fx_del_log',{}); renderAllPanels();
    }""")
    pg.wait_for_timeout(200)
    check("总正确率 50%（2 对 / 4 题）",
          "50" in pg.locator(".dash-card.tone-acc .dc-num").inner_text(),
          pg.locator(".dash-card.tone-acc .dc-num").inner_text())
    accs = pg.evaluate("subjectAccuracy()")
    check("各科正确率含 s1/s2", {x["sid"] for x in accs} == {"s1", "s2"}, accs)
    check("趋势序列 2 条", len(pg.evaluate("accuracyTrend()")) == 2)
    radar = {x["t"]: x for x in pg.evaluate("typeRadarData()")}
    check("雷达单选统计 4 题", radar["single"]["total"] == 4, radar["single"])

    print("\n==== 2. 删除 s2 那条记录 ====")
    pg.evaluate("showView('stats')"); pg.wait_for_timeout(150)
    txt_before = pg.locator("#stats-box .acc-list").inner_text()
    check("统计页显示 s2 的 0% 正确率", "答对 0 / 2 题" in txt_before, txt_before.replace("\n", " ")[:60])
    pg.evaluate("delRecord('s2',0)"); pg.wait_for_timeout(300)
    check("记录已删除", pg.evaluate("(jget(LS.log,{}).s2||[]).length") == 0)
    check("总正确率立刻变 100%",
          "100" in pg.locator(".dash-card.tone-acc .dc-num").inner_text(),
          pg.locator(".dash-card.tone-acc .dc-num").inner_text())
    accs2 = pg.evaluate("subjectAccuracy()")
    check("各科正确率只剩 s1", [x["sid"] for x in accs2] == ["s1"], accs2)
    check("s1 正确率 100%", accs2[0]["acc"] == 100, accs2[0])
    check("趋势序列减到 1 条", len(pg.evaluate("accuracyTrend()")) == 1)
    radar2 = {x["t"]: x for x in pg.evaluate("typeRadarData()")}
    check("雷达单选统计减到 2 题", radar2["single"]["total"] == 2, radar2["single"])
    txt_after = pg.locator("#stats-box .acc-list").inner_text()
    check("统计页 DOM 删除后即时刷新", "答对 0 / 2 题" not in txt_after and txt_after != txt_before,
          txt_after.replace("\n", " ")[:60])

    print("\n==== 3. 模拟考成绩单删除同样回退统计 ====")
    pg.evaluate("""()=>{
      jset(LS_MOCK_RESULT,[{sid:'s2',time:'2026-12-10 10:00',duration:60,pct:0,total:0,full:10,
        byType:{},wrongList:[],usedMin:3}]);
      const log=jget(LS.log,{});
      log.s2=[{round:2,mode:'mock',scope:'all',time:'2026-12-10 10:00',total:0,full:10,
        detail:[{graded:true,wrong:true,type:'single',per:5,selfScore:0,stem:'e',kp:'基础',ans:'A',userAns:'B'}]}];
      jset(LS.log,log); renderAllPanels();
    }""")
    pg.wait_for_timeout(200)
    check("模拟考记录已进统计", pg.evaluate("subjectAccuracy().some(x=>x.sid==='s2')"))
    pg.evaluate("mockDelResult(0)"); pg.wait_for_timeout(300)
    check("删成绩单后 s2 记录同步清空", pg.evaluate("(jget(LS.log,{}).s2||[]).length") == 0)
    check("删成绩单后各科正确率不再含 s2", not pg.evaluate("subjectAccuracy().some(x=>x.sid==='s2')"))

    print("\n==== 4. 无 JS 异常 ====")
    check("无页面级 JS 异常", len(errs) == 0, errs[:5])

    print("\n==== 结果: %d 通过 / %d 失败 ====" % (PASS, FAIL))
    for f in fails:
        print("  -", f)
    b.close()

import sys
sys.exit(1 if FAIL else 0)
