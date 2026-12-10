# -*- coding: utf-8 -*-
"""验证：① 专注热力图按天显示 + 今天/近三天/近七天/其他时间 四档切换
        ② 知识熟练度统计客观题（选择题/判断题），并在删记录后回退
        ③ 进入「学习进度 / 知识熟练度」时按最新数据重绘
"""
from playwright.sync_api import sync_playwright
import os
import sys

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=TESTHEATKP"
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

    print("\n==== 1. 专注热力图：四档切换 ====")
    pg.evaluate("""()=>{
      const t=todayStr(), l={};
      l[t]={min:45,count:2};
      l[dayAdd(t,-1)]={min:20,count:1};
      l[dayAdd(t,-2)]={min:5,count:1};
      l[dayAdd(t,-4)]={min:70,count:3};
      l[dayAdd(t,-9)]={min:35,count:2};
      l[dayAdd(t,-20)]={min:12,count:1};
      jset('fx_pomo_log',l);
      jset('fx_heat_scope','d7');
      HEAT_SCOPE='d7';
      showView('stats');
    }""")
    pg.wait_for_timeout(400)
    tabs = pg.locator("#stats-box .hm-tabs .btn").all_inner_texts()
    check("四个切换档位齐全", tabs == ["今天", "近三天", "近七天", "其他时间"], tabs)
    check("默认近七天", pg.locator("#stats-box .hm-tabs .btn.on").inner_text() == "近七天")
    check("近七天 7 个格子", pg.locator("#stats-box .hm-day").count() == 7,
          pg.locator("#stats-box .hm-day").count())
    check("今天格子有标记", pg.locator("#stats-box .hm-day.is-today").count() == 1)
    check("今天格显示“今天”标签",
          pg.locator("#stats-box .hm-day.is-today .hm-lb").inner_text() == "今天")
    check("今天格子分钟数 45′",
          pg.locator("#stats-box .hm-day.is-today .hm-min").inner_text() == "45′")
    check("今天格子按 45 分钟着色（lv3）",
          "lv3" in pg.evaluate("document.querySelector('#stats-box .hm-day.is-today .hm-cell').className"),
          pg.evaluate("document.querySelector('#stats-box .hm-day.is-today .hm-cell').className"))
    d7sum = pg.locator("#stats-box .hm-sum").inner_text()
    check("近七天汇总累计 140 分钟", "累计 140 分钟" in d7sum, d7sum)
    check("近七天有记录 4 天", "有记录 4 天" in d7sum, d7sum)

    pg.evaluate("setHeatScope('today')"); pg.wait_for_timeout(300)
    check("今天档 1 个格子", pg.locator("#stats-box .hm-day").count() == 1)
    check("今天档汇总 45 分钟", "累计 45 分钟" in pg.locator("#stats-box .hm-sum").inner_text())
    check("今天档选中态", pg.locator("#stats-box .hm-tabs .btn.on").inner_text() == "今天")

    pg.evaluate("setHeatScope('d3')"); pg.wait_for_timeout(300)
    check("近三天 3 个格子", pg.locator("#stats-box .hm-day").count() == 3)
    check("近三天累计 70 分钟", "累计 70 分钟" in pg.locator("#stats-box .hm-sum").inner_text(),
          pg.locator("#stats-box .hm-sum").inner_text())

    pg.evaluate("setHeatScope('other')"); pg.wait_for_timeout(300)
    check("其他时间 24 个格子（7~30 天前）", pg.locator("#stats-box .hm-day").count() == 24,
          pg.locator("#stats-box .hm-day").count())
    check("其他时间不含今天", pg.locator("#stats-box .hm-day.is-today").count() == 0)
    osum = pg.locator("#stats-box .hm-sum").inner_text()
    check("其他时间只统计更早的 2 天", "有记录 2 天" in osum and "累计 47 分钟" in osum, osum)
    check("切档记忆写入本地", pg.evaluate("jget('fx_heat_scope','')") == "other")
    check("切换档位不刷新页面（仍是统计页）",
          pg.evaluate("document.getElementById('view-stats').classList.contains('on')"))

    print("\n==== 2. 知识熟练度：客观题也要计入 ====")
    pg.evaluate("""()=>{
      jset(LS.prof,{}); jset(LS.log,{});
      localStorage.removeItem('fx_kp_v2');
      // 纯客观题记录：detail 里没有 selfScore 字段（真实情况）
      const det=[];
      for(let i=0;i<10;i++) det.push({graded:true,wrong:(i>=8),type:'single',per:1,
        stem:'题'+i,kp:'数据清洗',ans:'A',userAns:(i>=8?'B':'A')});
      jset(LS.log,{s1:[{round:1,mode:'normal',scope:'all',time:'2026-12-10 09:00',
        total:8,full:10,detail:det}],s2:[],s3:[]});
      rebuildMasteryOnce();
    }""")
    pg.wait_for_timeout(300)
    kp = pg.evaluate("getProfile()['s1'].kp")
    check("客观题写入知识点熟练度", "数据清洗" in kp, kp)
    check("熟练度按题数统计 10 题", kp.get("数据清洗", {}).get("total") == 10, kp.get("数据清洗"))
    check("答对 8 题", kp.get("数据清洗", {}).get("right") == 8, kp.get("数据清洗"))
    check("masteryOf 返回 80%", pg.evaluate("masteryOf('s1','数据清洗')") == 80,
          pg.evaluate("masteryOf('s1','数据清洗')"))
    pg.evaluate("showView('mastery')"); pg.wait_for_timeout(300)
    mtxt = pg.locator("#mastery-box").inner_text()
    check("熟练度页显示知识点与百分比", "数据清洗" in mtxt and "80%" in mtxt, mtxt.replace("\n", " ")[:80])
    check("熟练度页不再全是空提示", "做题后显示知识点熟练度" not in mtxt.split("Spark")[0])

    print("\n==== 3. 删记录后熟练度回退 ====")
    pg.evaluate("""()=>{
      const log=jget(LS.log,{});
      const det2=[];
      for(let i=0;i<4;i++) det2.push({graded:true,wrong:false,type:'judge',per:1,
        stem:'判断'+i,kp:'数据清洗',ans:'对',userAns:'对'});
      log.s1.push({round:2,mode:'normal',scope:'all',time:'2026-12-10 10:00',total:4,full:4,detail:det2});
      jset(LS.log,log); recomputeMastery('s1'); renderAllPanels();
    }""")
    pg.wait_for_timeout(250)
    kp2 = pg.evaluate("getProfile()['s1'].kp")
    check("合并后共 14 题", kp2.get("数据清洗", {}).get("total") == 14, kp2.get("数据清洗"))
    check("合并后正确率 86%", pg.evaluate("masteryOf('s1','数据清洗')") == 86,
          pg.evaluate("masteryOf('s1','数据清洗')"))
    pg.evaluate("delRecord('s1',1)"); pg.wait_for_timeout(400)
    kp3 = pg.evaluate("getProfile()['s1'].kp")
    check("删掉全对那套后回到 10 题", kp3.get("数据清洗", {}).get("total") == 10, kp3.get("数据清洗"))
    check("删记录后熟练度回到 80%", pg.evaluate("masteryOf('s1','数据清洗')") == 80,
          pg.evaluate("masteryOf('s1','数据清洗')"))
    pg.evaluate("delRecord('s1',0)"); pg.wait_for_timeout(400)
    check("记录全删后熟练度清空", pg.evaluate("Object.keys(getProfile()['s1'].kp).length") == 0,
          pg.evaluate("getProfile()['s1'].kp"))
    pg.evaluate("showView('mastery')"); pg.wait_for_timeout(250)
    check("熟练度页回到空提示", "做题后显示知识点熟练度" in pg.locator("#mastery-box").inner_text())

    print("\n==== 4. 进页面按最新数据重绘 ====")
    pg.evaluate("""()=>{
      const det=[];
      for(let i=0;i<6;i++) det.push({graded:true,wrong:(i>=3),type:'multiple',per:2,
        stem:'多选'+i,kp:'数据集成',ans:'AB',userAns:'AB'});
      jset(LS.log,{s1:[{round:3,mode:'normal',scope:'all',time:'2026-12-10 11:00',
        total:6,full:12,detail:det}],s2:[],s3:[]});
      jset(LS.prof,{});
      recomputeMastery('s1');   // 交卷时会写入熟练度，这里等价模拟
    }""")
    pg.wait_for_timeout(150)
    # 不主动 renderAllPanels，只切视图，验证进入时会重绘
    pg.evaluate("showView('progress')"); pg.wait_for_timeout(300)
    ptxt = pg.locator("#progress-box").inner_text()
    check("学习进度能打开", pg.evaluate("document.getElementById('view-progress').classList.contains('on')"))
    check("学习进度显示做题套数", "做题 1 套" in ptxt, ptxt.replace("\n", " ")[:60])
    pg.evaluate("showView('mastery')"); pg.wait_for_timeout(300)
    check("切到熟练度后按最新记录渲染", "数据集成" in pg.locator("#mastery-box").inner_text())

    print("\n==== 5. 无 JS 异常 ====")
    check("无页面级 JS 异常", len(errs) == 0, errs[:5])

    print("\n==== 结果: %d 通过 / %d 失败 ====" % (PASS, FAIL))
    for f in fails:
        print("  -", f)
    b.close()

sys.exit(1 if FAIL else 0)
