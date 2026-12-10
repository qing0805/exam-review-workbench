# -*- coding: utf-8 -*-
"""删做题记录时，连带把「学习时长」一起扣掉：
  · 老记录（没存单套时长）先按当天该科做题时长均摊补上，再逐套扣
  · 新记录直接用 studyMin 精确扣 min / bySub / paperMin
  · 混有番茄的日子按 paperMin 占比折算，不会把番茄时长当成做题时长扣掉
  · 该天该科删光后残留时长清零；统计页 / 专注速览 / 热力图跟着变
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3100")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTDELTIME"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


SEED = """(spec) => {
  const pool=sweepPool('s1');
  const t=todayStr();
  const recs=spec.map((sp,i)=>{
    const qs=pool.slice(i*4,i*4+4);
    return {round:sp.round,mode:'level',scope:'all',time:t+' 1'+i+':00',obj:80,total:80,full:100,
      detail:qs.map((q,j)=>({key:'0_'+j,stem:q.stem,options:q.options||[],type:q.type,per:2,
        ans:q.ans,explain:q.explain,kp:q.kp||'综合',src:q.src||'',checklist:[],tier:'base',shuffled:false,
        userAns:'A',graded:true,wrong:j===0}))};
  });
  jset('fx_del_log',{});      // 每一节重新造数据，先清掉上一节留下的墓碑
  jset('fx_log',{s1:recs});
  const p=getProfile();
  p.s1.history=[]; p.s1.best=0; saveProfile(p); refreshLevels();
  // 当天专注：做题 30 分钟（3 套 × 10），没有番茄
  const l={}; l[t]={min:30,count:0,bySub:{s1:30},paperMin:30};
  jset('fx_pomo_log',l);
  return {n:recs.length};
}"""


def snap(pg):
    return pg.evaluate("""() => {
      const t=todayStr(), day=pomoLog()[t]||{};
      return {min:day.min||0, paperMin:day.paperMin||0, bySub:(day.bySub||{}).s1||0,
              n:effLogOf('s1').length,
              smins:effLogOf('s1').map(r=>r.studyMin||0),
              today:(pomoToday().min||0),
              dash:(document.querySelector('.chart-card .chart-sub')||{}).textContent||''};
    }""")


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body='{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    print("\n== 1. 老记录（没存单套时长）→ 回填后逐套扣 ==")
    pg.evaluate(SEED, [{"round": 1}, {"round": 2}, {"round": 3}])
    pg.evaluate("renderAllPanels()")
    pg.wait_for_timeout(300)
    s0 = snap(pg)
    ck("3 套记录、当天 30 分钟", s0["n"] == 3 and s0["min"] == 30, s0)
    ck("老记录没有单套时长", s0["smins"] == [0, 0, 0], s0["smins"])
    got = pg.evaluate("backfillStudyMin()")
    pg.wait_for_timeout(200)
    s1 = snap(pg)
    ck("回填把 30 分钟摊到 3 套（各 10）", got is True and s1["smins"] == [10, 10, 10], s1["smins"])
    ck("回填不动当天总时长", s1["min"] == 30, s1)

    print("\n== 2. 删一套 → 学习时长同步减 10 分钟 ==")
    pg.evaluate("delRecord('s1',2)")
    pg.wait_for_timeout(600)
    s2 = snap(pg)
    ck("记录剩 2 套", s2["n"] == 2, s2)
    ck("当天时长 30 → 20", s2["min"] == 20, s2)
    ck("做题时长 paperMin 同步 20", s2["paperMin"] == 20, s2)
    ck("分科时长 bySub.s1 = 20", s2["bySub"] == 20, s2)
    ck("专注速览显示 20 分钟", s2["today"] == 20, s2["today"])

    print("\n== 3. 再删两套 → 当天时长清零 ==")
    pg.evaluate("delRecord('s1',1); delRecord('s1',0)")
    pg.wait_for_timeout(800)
    s3 = snap(pg)
    ck("记录清空", s3["n"] == 0, s3)
    ck("当天时长归零", s3["min"] == 0, s3)
    ck("分科时长归零", s3["bySub"] == 0, s3)
    ck("做题时长归零", s3["paperMin"] == 0, s3)
    ck("专注速览显示 0 分钟", s3["today"] == 0, s3["today"])

    print("\n== 4. 新记录：按 studyMin 精确扣 ==")
    pg.evaluate(SEED, [{"round": 1}, {"round": 2}])
    pg.evaluate("""() => {
      const arr=jget('fx_log',{}).s1;
      arr[0].studyMin=7; arr[1].studyMin=13; jset('fx_log',Object.assign(jget('fx_log',{}),{s1:arr}));
      const t=todayStr(); const l={}; l[t]={min:20,count:0,bySub:{s1:20},paperMin:20};
      jset('fx_pomo_log',l); renderAllPanels();
    }""")
    pg.wait_for_timeout(300)
    pg.evaluate("delRecord('s1',0)")     # 删 studyMin=7 的那套
    pg.wait_for_timeout(600)
    s4 = snap(pg)
    ck("剩 1 套（13 分钟那套）", s4["n"] == 1 and s4["smins"] == [13], s4)
    ck("总时长 20 → 13", s4["min"] == 13, s4)
    ck("分科时长 13", s4["bySub"] == 13, s4)

    print("\n== 5. 混有番茄：只扣做题那部分 ==")
    pg.evaluate(SEED, [{"round": 1}, {"round": 2}, {"round": 3}])
    pg.evaluate("""() => {
      const t=todayStr(); const l={}; 
      // 当天 30 分钟 = 做题 15 + 番茄 15
      l[t]={min:30,count:1,bySub:{s1:30},paperMin:15};
      jset('fx_pomo_log',l); renderAllPanels(); backfillStudyMin();
    }""")
    pg.wait_for_timeout(300)
    s5 = snap(pg)
    ck("3 套均摊到 15 分钟（每套 5）", s5["smins"] == [5, 5, 5], s5["smins"])
    pg.evaluate("delRecord('s1',2)")
    pg.wait_for_timeout(600)
    s6 = snap(pg)
    ck("删一套后总时长 30 → 25", s6["min"] == 25, s6)
    ck("做题时长 15 → 10", s6["paperMin"] == 10, s6)
    ck("番茄那 15 分钟没被扣掉", s6["paperMin"] == 10 and s6["min"] == 25, s6)

    print("\n== 6. 历史残留：记录早删光、只剩时长的那天要清掉 ==")
    pg.evaluate("""() => {
      const t=todayStr();
      const l=pomoLog();
      l['2026-12-08']={min:30,count:0,bySub:{s1:30},paperMin:30};        // 记录已删光、也没番茄
      l['2026-12-09']={min:52,count:1,bySub:{s1:40,s2:12},paperMin:52};  // 有番茄，分不出来 → 不动
      savePomoLog(l);
    }""")
    got = pg.evaluate("pruneOrphanTime()")
    day8 = pg.evaluate("(pomoLog()['2026-12-08'])||{}")
    day9 = pg.evaluate("(pomoLog()['2026-12-09'])||{}")
    ck("12-08（无记录无番茄）时长清零", got is True and day8.get("min") == 0 and day8.get("bySub", {}).get("s1") == 0, day8)
    ck("12-09 有番茄 → 不动", day9.get("min") == 52 and day9.get("bySub", {}).get("s1") == 40, day9)

    print("\n== 7. 统计页 / 热力图跟着重算 ==")
    pg.evaluate("showView('stats'); renderStats()")
    pg.wait_for_timeout(600)
    txt = pg.evaluate("(document.getElementById('stats-box')||{}).textContent||''")
    ck("统计页出现新的时长数字", "25" in txt or "10" in txt, txt[:80])
    pg.evaluate("showView('dash'); renderAllPanels()")
    pg.wait_for_timeout(400)

    print("\n== 8. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
