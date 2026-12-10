# -*- coding: utf-8 -*-
"""删掉记录后「首页还挂着套数」的回归测试：
  · 墓碑残留：记录列表里已经看不到，但 localStorage 数组里还有 → 首页/进度/准确率都不能算它
  · 启动清理：compactLog 把墓碑记录从数组里物理删掉，老数据自动变干净
  · 今日任务套数：按今天的有效记录重算，删记录后一起退
  · 删除索引：列表页显示的是「有效记录」，点第 N 条要删对那一条（不能错位删到别套）
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3100")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTSTALELOG"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


# 造 n 条记录（今天），wrongAt = 第几条的前几题答错
SEED = """(spec) => {
  const pool=sweepPool('s1');
  const recs=spec.map((sp,i)=>{
    const qs=pool.slice(i*4,i*4+4);
    return {round:sp.round,mode:'level',scope:'all',time:sp.time,obj:sp.total,total:sp.total,full:100,
      detail:qs.map((q,j)=>({key:'0_'+j,stem:q.stem,options:q.options||[],type:q.type,per:2,
        ans:q.ans,explain:q.explain,kp:q.kp||'综合',src:q.src||'',checklist:[],tier:'base',shuffled:false,
        userAns:'A',graded:true,wrong:j<(sp.wrongAt||0)}))};
  });
  jset('fx_log',Object.assign(jget('fx_log',{}),{s1:recs}));
  const p=getProfile();
  p.s1.history=recs.map(r=>({score:r.total,full:100,pct:r.total,time:r.time}));
  p.s1.best=Math.max.apply(null,p.s1.history.map(x=>x.pct));
  saveProfile(p); refreshLevels();
  const w=jget('fx_wrong',{});
  w.s1={kps:[],items:recs.map(r=>{ const q=r.detail[0];
    return {id:uid({stem:q.stem}),stem:q.stem,ans:q.ans,explain:q.explain,kp:q.kp,src:q.src,type:q.type,
            userAns:'A',time:r.time,round:r.round,times:1,streak:0,cleared:false,lastWrong:r.time}; })};
  jset('fx_wrong',w);
  renderAllPanels();
  return {raw:(jget('fx_log',{}).s1||[]).length};
}"""


def dash(pg):
    return pg.evaluate("""() => {
      const txt=s=>{ const e=document.querySelector(s); return e?e.textContent.trim():''; };
      const log=jget('fx_log',{})||{};
      return {
        total: txt('.dash-card.tone-paper .dc-num'),
        task: txt('.dash-card.tone-task .dc-num'),
        sub: txt('.dash-card.tone-paper .dc-sub'),
        acc: txt('.dash-card.tone-acc .dc-num'),
        prog: txt('#progress-box .pc-stats div'),
        list: (document.getElementById('subjectHist-s1')||{}).textContent||'',
        raw: (log.s1||[]).length,
        eff: effLogOf('s1').length,
        sum: dailySumToday(),
        sets: ((getDaily()[todayStr()]||{}).s1||{}).sets||0,
        wrong: wrongCount(),
        badge: (document.getElementById('mb-wrong')||{}).textContent||''
      };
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
    pg.evaluate("showView('dash')")

    print("\n== 1. 3 条记录全部已删（墓碑残留）→ 首页不能还显示 3 套 ==")
    pg.evaluate(SEED, [{"round": 1, "time": "2026-12-09 10:00", "total": 80},
                       {"round": 2, "time": "2026-12-09 11:00", "total": 60},
                       {"round": 3, "time": "2026-12-09 12:00", "total": 40}])
    pg.evaluate("""() => {
      const ks=(jget('fx_log',{}).s1||[]).map(r=>delTombKey('s1',r));
      addTombstones(ks);                 // 三条都写墓碑 = 用户已经删光，但数组里还残留
    }""")
    pg.evaluate("buildSubjectDOM(); renderAllPanels(); renderSubjectHistoryBox('s1')")
    pg.wait_for_timeout(300)
    s1 = dash(pg)
    ck("原始数组里还残留 3 条（模拟脏数据）", s1["raw"] == 3, s1)
    ck("有效记录 0 条", s1["eff"] == 0, s1)
    ck("首页累计做题显示 0 套", s1["total"].startswith("0"), s1["total"])
    ck("首页共 0 题", "共 0 题" in s1["sub"], s1["sub"])
    ck("总正确率 0%", s1["acc"].startswith("0"), s1["acc"])
    ck("进度页做题 0 套", ("做题 0" in s1["prog"]) or s1["prog"] == "", s1["prog"])
    ck("科目记录页提示没有记录", "还没有做题记录" in s1["list"])
    ck("错题本随记录清空", s1["wrong"] == 0, s1)

    print("\n== 2. compactLog 把墓碑记录从本地数组里物理删掉 ==")
    got = pg.evaluate("compactLog()")
    pg.wait_for_timeout(200)
    s2 = dash(pg)
    ck("compactLog 报告有变化", got is True, got)
    ck("本地数组变成 0 条", s2["raw"] == 0, s2)
    ck("墓碑保留（防云端回灌）", pg.evaluate("Object.keys(jget('fx_del_log',{})).length") >= 3)
    ck("首页仍是 0 套", s2["total"].startswith("0"), s2["total"])

    print("\n== 2b. 记录没了但档案还挂着旧成绩 → 按记录重建（最高分/等级一起退）==")
    pg.evaluate("""() => {
      const p=getProfile();
      p.s1.history=[{score:94,full:100,pct:94,time:'2026-12-09 10:00'},
                    {score:88,full:100,pct:88,time:'2026-12-09 11:00'},
                    {score:80,full:100,pct:80,time:'2026-12-09 12:00'}];
      p.s1.best=94; saveProfile(p); refreshLevels(); renderAllPanels();
    }""")
    pg.wait_for_timeout(200)
    ck("校正前最高分还是 94", pg.evaluate("getProfile().s1.best") == 94)
    got2 = pg.evaluate("syncDerivedOnce()")
    pg.evaluate("renderAllPanels()")
    pg.wait_for_timeout(200)
    ck("syncDerivedOnce 报告有变化", got2 is True, got2)
    ck("档案历史清空", pg.evaluate("getProfile().s1.history.length") == 0)
    ck("最高分归零", pg.evaluate("getProfile().s1.best") == 0)
    ck("等级回到 L1", pg.evaluate("calcLevel('s1')") == 1)

    print("\n== 2c. 记录整体被清空（fx_log = {}）时也不能留旧档案 ==")
    pg.evaluate("""() => {
      jset('fx_log',{});
      const p=getProfile();
      p.s1.history=[{score:90,full:100,pct:90,time:'2026-12-09 10:00'}];
      p.s1.best=90; saveProfile(p); refreshLevels();
    }""")
    got3 = pg.evaluate("syncDerivedOnce()")
    pg.wait_for_timeout(200)
    ck("syncDerivedOnce 清掉残留档案", got3 is True and pg.evaluate("getProfile().s1.history.length") == 0)
    ck("最高分归零（整体清空）", pg.evaluate("getProfile().s1.best") == 0)

    print("\n== 3. 部分删除：4 条里 2 条已删 → 处处按 2 条算 ==")
    pg.evaluate("jset('fx_del_log',{}); jset('fx_wrong',{});")     # 清墓碑重新造
    pg.evaluate(SEED, [{"round": 1, "time": "2026-12-09 10:00", "total": 90, "wrongAt": 0},
                       {"round": 2, "time": "2026-12-09 11:00", "total": 80, "wrongAt": 1},
                       {"round": 3, "time": "2026-12-09 12:00", "total": 70, "wrongAt": 0},
                       {"round": 4, "time": "2026-12-09 13:00", "total": 60, "wrongAt": 2}])
    pg.evaluate("""() => {
      const arr=jget('fx_log',{}).s1;
      addTombstones([delTombKey('s1',arr[0]),delTombKey('s1',arr[1])]);   // 删掉前两套
      rebuildHistoryFromLog('s1'); rebuildWrongBook('s1'); recomputeMastery('s1');
      renderAllPanels();
    }""")
    pg.wait_for_timeout(300)
    s3 = dash(pg)
    ck("首页累计 2 套", s3["total"].startswith("2"), s3["total"])
    ck("首页共 8 题（2 套 × 4 题）", "共 8 题" in s3["sub"], s3["sub"])
    ck("进度页做题 2 套", "做题 2" in s3["prog"], s3["prog"])
    ck("记录页共完成 2 套", "共完成 2 套" in s3["list"])
    ck("等级档案按剩余 2 条重建", pg.evaluate("getProfile().s1.history.length") == 2)
    ck("最高分 70", pg.evaluate("getProfile().s1.best") == 70)

    print("\n== 4. 删除索引按「有效记录」对齐（不能错位删到已删的那条）==")
    before = pg.evaluate("jget('fx_log',{}).s1.map(r=>r.round)")
    pg.evaluate("delRecord('s1',0)")     # 列表第 1 条 = 有效记录里的第 1 条 = 第 3 套
    pg.wait_for_timeout(600)
    after = pg.evaluate("jget('fx_log',{}).s1.map(r=>r.round)")
    eff = pg.evaluate("effLogOf('s1').map(r=>r.round)")
    ck("原始数组里删掉的是第 3 套", 3 not in before or (3 not in after), {"before": before, "after": after})
    ck("有效记录只剩第 4 套", eff == [4], eff)
    ck("首页累计 1 套", dash(pg)["total"].startswith("1"), dash(pg)["total"])

    print("\n== 5. 今日任务套数：按今天的有效记录重算 ==")
    pg.evaluate("jset('fx_del_log',{}); jset('fx_log',{}); jset('fx_wrong',{});")
    pg.evaluate(SEED, [{"round": 1, "time": "(T) 10:00", "total": 80},
                       {"round": 2, "time": "(T) 11:00", "total": 80},
                       {"round": 3, "time": "(T) 12:00", "total": 80}])
    pg.evaluate("""() => {
      const t=todayStr();
      const recs=jget('fx_log',{}).s1.map((r,i)=>Object.assign({},r,{time:t+' 1'+i+':00'}));
      jset('fx_log',Object.assign(jget('fx_log',{}),{s1:recs}));
      const d=getDaily(); if(!d[t]) d[t]={}; if(!d[t].s1) d[t].s1={done:0,goal:12,sessions:[]};
      d[t].s1.sets=9; saveDaily(d);          // 故意写脏：比真实记录多
      const c=getExamCfg('s1'); c.setsMode='fixed'; c.dailySets=3; saveExamCfg('s1',c);  // 按套数计
      recalcTodaySets(); renderAllPanels();
    }""")
    pg.wait_for_timeout(300)
    s5 = dash(pg)
    ck("今日套数校正为 3", s5["sets"] == 3, s5)
    ck("今日任务合计按套计 = 3", s5["sum"]["doneSets"] == 3, s5["sum"])
    pg.evaluate("delRecord('s1',2)")
    pg.wait_for_timeout(600)
    s6 = dash(pg)
    ck("删一套后今日套数 2", s6["sets"] == 2, s6)
    pg.evaluate("delRecord('s1',1); delRecord('s1',0)")
    pg.wait_for_timeout(800)
    s7 = dash(pg)
    ck("删光后今日套数 0", s7["sets"] == 0, s7)
    ck("删光后首页 0 套", s7["total"].startswith("0"), s7["total"])
    ck("删光后今日任务显示 0", s7["task"].startswith("0"), s7["task"])

    print("\n== 6. 无报错 ==")
    ck("无 JS 错误", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
