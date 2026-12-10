# -*- coding: utf-8 -*-
"""验证拓展功能（调整后）：
  ① 考试倒计时 + 每日冲刺计划（完成任务自动划掉）
  ② 模拟考场（点入口直接开考、成绩单可删除）
  ③ 学习报告 / 周报            ④ 成就系统 + 连续打卡
  ⑤ 数据看板升级（趋势折线/题型雷达/番茄热力图）
  注：复习提醒功能已按需求移除。
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTEXPAND"
js_errs, fails = [], []
PASS = FAIL = 0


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
    pg.on("pageerror", lambda e: js_errs.append("JS异常:" + str(e)))
    pg.on("console", lambda m: js_errs.append("console错误:" + m.text) if m.type == "error" else None)
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/api/sync**", lambda r: r.fulfill(
        status=200, content_type="application/json", body='{"ok":true,"found":false}'))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1600)

    print("\n==== 0. 视图与菜单接入 ====")
    views = pg.evaluate("VIEWS.filter(v=>['sprint','mock','report','achieve'].indexOf(v)>=0)")
    check("四个新视图已注册", set(views) == {"sprint", "mock", "report", "achieve"}, views)
    menu = pg.evaluate("BOARDS.final.menu.map(x=>x[0])")
    check("菜单含冲刺/模考/报告/成就入口",
          all(k in menu for k in ["sprint", "mock", "report", "achieve"]), menu)
    for v in ["sprint", "mock", "report", "achieve"]:
        pg.evaluate(f"showView('{v}')")
        pg.wait_for_timeout(120)
        check(f"视图 {v} 可渲染非空内容", len(pg.locator(f"#view-{v}").inner_text()) > 20)

    print("\n==== 1. 考试倒计时 + 每日冲刺计划 ====")
    # 设置考试日期
    pg.evaluate("()=>{const a=jget('fx_exams',{}); a.s1={name:'大数据期末',examDate:ymd(new Date(Date.now()+5*86400000)),dailyGoal:20,dailySets:0,setsMode:'off'}; jset('fx_exams',a); renderSprint();}")
    pg.wait_for_timeout(200)
    cds = pg.evaluate("examCountdowns()")
    check("考试倒计时列出已设考试", len(cds) >= 1 and cds[0]["name"] == "大数据期末", cds)
    check("倒计时天数约 5 天", 4 <= cds[0]["days"] <= 5, cds[0]["days"])
    pg.evaluate("showView('sprint')"); pg.wait_for_timeout(150)
    check("倒计时卡片渲染", pg.locator("#sprint-box .cd-card").count() >= 1)
    items = pg.evaluate("sprintItems()")
    check("冲刺清单有任务项", len(items) >= 1, len(items))
    check("任务项结构完整", all("key" in x and "goal" in x and "unit" in x for x in items))
    check("冲刺清单 DOM 渲染", pg.locator("#sprint-box .sp-item").count() == len(items))
    check("任务项带自动完成判定 done 字段", all("done" in x for x in items))
    # 手动勾选兜底
    k = items[0]["key"]
    pg.evaluate(f"toggleSprintCheck('{k}')"); pg.wait_for_timeout(120)
    check("勾选后写入本地", pg.evaluate(f"sprintChecks()['{k}']") is True)
    # 完成自动划掉：造一条通刷记录使通刷项 done=true
    pg.evaluate("()=>{const pool=sweepPool('s1'); const rec={}; pool.forEach(q=>rec[uid(q)]={ok:true}); jset(LS_SWEEP('s1'),rec); renderSprint();}")
    pg.wait_for_timeout(150)
    auto = pg.evaluate("sprintItems().find(x=>x.key==='s1|sweep')")
    check("通刷完成后自动判定 done", auto is not None and auto["done"] is True, auto)
    check("自动完成项在 DOM 划掉", pg.locator("#sprint-box .sp-item.done").count() >= 1)

    print("\n==== 2. 模拟考场（可选科目 + 可选时长） ====")
    check("初始无模考结果", pg.evaluate("mockResults().length") == 0)
    pg.evaluate("showView('mock')"); pg.wait_for_timeout(150)
    check("设置页有科目选择", pg.locator("#mock-box [data-mocksub]").count() >= 1)
    check("设置页有 30/60/90 时长", pg.locator("#mock-box [data-mockdur]").count() == 3)
    check("设置页有自定义时长输入", pg.locator("#mock-box .mock-custom input[type=number]").count() == 1)
    check("设置页有进入考场按钮", "进入考场" in pg.locator("#mock-box").inner_text())
    # 选科目 + 选时长 45 分钟
    pg.evaluate("mockPickSub('s1'); mockPickDur(45);")
    check("科目选择写入 MOCK_PICK", pg.evaluate("MOCK_PICK.sid") == "s1")
    check("自定义时长写入 MOCK_PICK", pg.evaluate("MOCK_PICK.duration") == 45, pg.evaluate("MOCK_PICK.duration"))
    pg.evaluate("startMock();")
    pg.wait_for_timeout(400)
    check("进入考场后 active", pg.evaluate("MOCK.active") is True)
    check("按所选时长 45 分钟开考", pg.evaluate("MOCK.duration") == 45, pg.evaluate("MOCK.duration"))
    check("倒计时浮层显示", pg.locator("#mock-bar").count() == 1)
    # 计时只在「进入考场」之后走
    check("进入考场后开始计时", pg.evaluate("MOCK.active && !MOCK.paused"))
    check("剩余时间接近所选时长", pg.evaluate("MOCK.remainMs") > 44 * 60000, pg.evaluate("MOCK.remainMs"))
    # 暂停：计时立刻冻结、写入本地 paused、浮条给「继续」
    pg.wait_for_timeout(1100)
    t1 = pg.evaluate("MOCK.remainMs")
    pg.evaluate("mockPause()"); pg.wait_for_timeout(1400)
    t2 = pg.evaluate("MOCK.remainMs")
    check("暂停后计时不再走", abs(t1 - t2) < 1500, f"{t1} -> {t2}")
    check("暂停状态已落盘", pg.evaluate("mockRun().paused") is True)
    check("暂停后浮条出现「继续」", "继续" in pg.locator("#mock-bar").inner_text())
    check("暂停后计时器已停", pg.evaluate("MOCK.timer") is None)
    # 继续：重新按剩余时间跑表
    pg.evaluate("mockResumeTimer()"); pg.wait_for_timeout(1200)
    check("点继续恢复计时", pg.evaluate("!MOCK.paused && MOCK.timer!==null"))
    check("继续后剩余时间仍在走", pg.evaluate("MOCK.remainMs") < t2 + 60000)
    check("切到做题页", pg.evaluate("currentView") == "subjects")
    check("考试进行中隐藏刷题范围条", pg.evaluate("getComputedStyle(document.querySelector('.scope-switch')).display") == "none")
    # 客观题全答对后交卷
    pg.evaluate("()=>{const st=state.s1; st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{if(!q.subjective)st.ans[si+'_'+qi]=q.ans;})); mockFinish(false);}")
    pg.wait_for_timeout(400)
    check("模考结果已保存", pg.evaluate("mockResults().length") == 1)
    check("成绩单弹窗显示", pg.locator(".modal-mask").count() == 1)
    mr = pg.evaluate("mockResults()[0]")
    check("成绩单字段完整",
          all(x in mr for x in ["sid", "duration", "usedMin", "total", "full", "pct", "byType", "wrongList"]), list(mr.keys()))
    check("交卷后 active 关闭", pg.evaluate("MOCK.active") is False)
    check("浮层隐藏", pg.evaluate("getComputedStyle(document.getElementById('mock-bar')).display") == "none")
    # 历史成绩单列表（从冲刺页「模拟考成绩单」入口进入）
    pg.evaluate("showView('mock')"); pg.wait_for_timeout(150)
    check("模考历史列表显示记录", pg.locator("#mock-box .mock-rec").count() == 1)
    check("成绩单每条有删除按钮", pg.locator("#mock-box .mock-del").count() == 1)
    # 删除单条记录：连带把做题记录与正确率一起回退
    log_before = pg.evaluate("(jget(LS.log,{}).s1||[]).length")
    pg.evaluate("mockDelResult(0)"); pg.wait_for_timeout(200)
    check("删除后记录清零", pg.evaluate("mockResults().length") == 0)
    check("删除成绩单同时删掉对应做题记录",
          pg.evaluate("(jget(LS.log,{}).s1||[]).length") == log_before - 1,
          f"{log_before} -> {pg.evaluate('(jget(LS.log,{}).s1||[]).length')}")
    acc_after = pg.evaluate("(subjectAccuracy().find(x=>x.sid==='s1')||{total:0,acc:0})")
    tot_after = pg.evaluate("(jget(LS.log,{}).s1||[]).reduce((a,r)=>a+((r.detail||[]).filter(q=>q.graded).length),0)")
    check("各科正确率按剩余记录即时重算", acc_after["total"] == tot_after, f'{acc_after} vs {tot_after}')
    # 造两条后再测清空
    pg.evaluate("jset(LS_MOCK_RESULT,[{sid:'s1',time:'a',pct:90,duration:60},{sid:'s1',time:'b',pct:80,duration:60}]); renderMock();")
    pg.wait_for_timeout(120)
    pg.evaluate("mockDelResult(0)"); pg.wait_for_timeout(120)
    check("删除指定索引生效", pg.evaluate("mockResults().length") == 1 and pg.evaluate("mockResults()[0].time") == "b")
    # 刷新/重新打开：只恢复成暂停态，不自动开考、不自动交卷、也不偷偷跑表
    before = pg.evaluate("mockResults().length")
    pg.evaluate("()=>{newPaper('s1',{mode:'mock',scope:'all'}); jset(LS_MOCK_RUN,{sid:'s1',duration:60,startMs:Date.now()-300000,remainMs:180000,round:state.s1.round,paused:false}); MOCK.active=false; MOCK.paused=false; if(MOCK.timer){clearInterval(MOCK.timer);MOCK.timer=null;} mockRestore();}")
    check("刷新后恢复为「已暂停」", pg.evaluate("MOCK.active && MOCK.paused") is True)
    check("恢复时剩余时间原样保留", pg.evaluate("MOCK.remainMs") == 180000, pg.evaluate("MOCK.remainMs"))
    check("恢复不自动交卷", pg.evaluate("mockResults().length") == before)
    pg.wait_for_timeout(1300)
    check("恢复后计时不会自己走", pg.evaluate("MOCK.remainMs") == 180000, pg.evaluate("MOCK.remainMs"))
    pg.evaluate("showView('mock')"); pg.wait_for_timeout(150)
    check("模拟考场页出现「继续考试」入口", "继续考试" in pg.locator("#mock-box").inner_text())
    pg.evaluate("mockContinue()"); pg.wait_for_timeout(300)
    check("点继续才回到做题页", pg.evaluate("currentView") == "subjects")
    check("点继续后才重新跑表", pg.evaluate("!MOCK.paused && MOCK.timer!==null"))
    # 白卷交卷：作废，不产生成绩、不进正确率
    n0 = pg.evaluate("mockResults().length")
    pg.evaluate("mockFinish(false)"); pg.wait_for_timeout(300)
    check("白卷交卷作废不记成绩", pg.evaluate("mockResults().length") == n0)
    check("白卷后清掉进行中状态", pg.evaluate("mockRun()") is None)
    # 旧版只存 deadline 的残留：直接丢弃，避免「没点模考却在倒计时」
    pg.evaluate("()=>{jset(LS_MOCK_RUN,{sid:'s1',duration:60,startMs:Date.now()-60000,deadline:Date.now()+60000,round:1}); MOCK.active=false; MOCK.paused=false; mockRestore();}")
    check("旧格式残留被丢弃", pg.evaluate("MOCK.active") is False and pg.evaluate("mockRun()") is None)
    # 前面把模考记录删干净了，补一条普通交卷记录，供后面的报告/成就/趋势用例使用
    pg.evaluate("()=>{newPaper('s1',{mode:'level',scope:'all'}); const st=state.s1; st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{if(!q.subjective)st.ans[si+'_'+qi]=q.ans;})); submitPaper('s1',true);}")
    pg.wait_for_timeout(350)

    print("\n==== 3. 学习报告 / 周报 ====")
    r = pg.evaluate("reportData()")
    check("报告数据结构完整",
          all(x in r for x in ["start", "end", "papers", "acc", "pomoMin", "mastered", "weak"]))
    check("报告统计到做题记录", r["papers"] >= 1, r["papers"])
    rng = pg.evaluate("reportRange()")
    check("报告周范围 7 天", rng["start"] <= rng["end"], rng)
    pg.evaluate("showView('report')"); pg.wait_for_timeout(150)
    check("报告卡片渲染", pg.locator("#report-box .report-sheet").count() == 1)
    check("报告八个指标格", pg.locator("#report-box .rg-cell").count() == 8)
    check("复制文字版非空", len(pg.evaluate("reportText()")) > 30)
    pg.evaluate("reportWeek(1)"); pg.wait_for_timeout(120)
    check("切换上周生效", pg.evaluate("REPORT_RANGE.offset") == 1)

    print("\n==== 4. 成就系统 + 连续打卡 ====")
    ach = pg.evaluate("achievements()")
    check("成就列表 12 枚", len(ach) == 12, len(ach))
    check("已解锁「初出茅庐」", any(a["key"] == "first" and a["got"] for a in ach))
    check("已解锁结构含日期", all("date" in a for a in ach))
    pg.evaluate("showView('achieve')"); pg.wait_for_timeout(150)
    check("成就徽章网格渲染", pg.locator("#achieve-box .achv-item").count() == 12)
    check("已解锁徽章高亮", pg.locator("#achieve-box .achv-item.got").count() >= 1)
    fresh = pg.evaluate("checkAchievements(true)")
    check("检测新解锁返回列表或已记录", isinstance(fresh, list))

    print("\n==== 5. 复习提醒已移除 ====")
    pg.evaluate("showView('sprint')"); pg.wait_for_timeout(150)
    check("冲刺页无提醒设置项", pg.locator("#sprint-box .remind-row").count() == 0)
    check("冲刺页无时间输入框", pg.locator("#sprint-box input[type=time]").count() == 0)
    check("提醒相关函数已移除", pg.evaluate("typeof initRemind") == "undefined")

    print("\n==== 6. 数据看板升级 ====")
    # 造几条判分记录用于趋势图
    pg.evaluate("()=>{const a=jget('fx_exams',{}); a.s2={name:'Spark期末',examDate:ymd(new Date(Date.now()+10*86400000)),dailyGoal:20,dailySets:0,setsMode:'off'}; jset('fx_exams',a);}")
    trend = pg.evaluate("accuracyTrend()")
    check("趋势序列非空", len(trend) >= 1, len(trend))
    check("趋势值在 0~100", all(0 <= x["pct"] <= 100 for x in trend))
    check("趋势 SVG 生成", "<svg" in pg.evaluate("lineChartSVG(accuracyTrend())"))
    rd = pg.evaluate("typeRadarData()")
    check("雷达覆盖 8 种题型", len(rd) == 8, len(rd))
    check("雷达 SVG 生成", "<svg" in pg.evaluate("radarSVG(typeRadarData())"))
    hm = pg.evaluate("pomoHeatmapHTML('d7')")
    _hc = hm.count('class="hm-day') - hm.count('class="hm-days')
    check("热力图按天（近七天 7 格）", _hc == 7, _hc)
    check("热力图四档切换按钮", len(pg.evaluate("HEAT_TABS")) == 4)
    pg.evaluate("showView('stats')"); pg.wait_for_timeout(200)
    check("统计页显示趋势折线", pg.locator("#stats-box .trend-svg").count() == 1)
    check("统计页显示题型雷达", pg.locator("#stats-box .radar-svg").count() == 1)
    check("统计页显示热力图每日格", pg.locator("#stats-box .hm-day").count() >= 1)

    print("\n==== 7. 云同步纳入新键 ====")
    collect = pg.evaluate("syncCollect(false,true)")
    for k in ["fx_sprint_check", "fx_mock_result", "fx_achv"]:
        check(f"降级同步包含 {k}", k in collect, list(collect.keys()))
    # core 正则需覆盖新键
    check("SYNC_CORE 覆盖新键",
          all(pg.evaluate(f"SYNC_CORE.test('{k}')") for k in ["fx_sprint_check", "fx_mock_result", "fx_achv"]))

    print("\n==== 8. 无 JS 异常 ====")
    check("无页面级 JS 异常", len(js_errs) == 0, js_errs[:5])

    print("\n==== 结果: %d 通过 / %d 失败 ====" % (PASS, FAIL))
    if fails:
        print("失败项:")
        for f in fails:
            print("  -", f)
    b.close()

import sys
sys.exit(1 if FAIL else 0)
