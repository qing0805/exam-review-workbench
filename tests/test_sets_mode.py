# -*- coding: utf-8 -*-
# 旧「每日套数/题数模式」配置兼容：不再暴露在考试安排弹窗，也不再影响每日任务。
import json, os
from playwright.sync_api import sync_playwright
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

PASS = FAIL = 0
def ck(n, c, e=""):
    global PASS, FAIL
    if c: PASS += 1; print(f"  [OK] {n}")
    else: FAIL += 1; print(f"  [FAIL] {n} {e}")

with sync_playwright() as p:
    b = p.chromium.launch(headless=True); pg = b.new_page(viewport={'width': 430, 'height': 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(f'{BASE_URL}/?sharecode=5MCIOOJZOB&u=TESTSMODE', wait_until='networkidle'); pg.wait_for_timeout(1200)

    print("== 1. 旧配置读取仍安全（不报错、不影响渲染） ==")
    pg.evaluate("saveExamCfg('s1',{name:'大数据期末考',examDate:'2026-12-23',dailyGoal:20,goalAuto:true,dailySets:2})")
    pg.evaluate("saveExamCfg('s2',{name:'Spark期末考',examDate:'2026-12-27',dailyGoal:20,goalAuto:true,dailySets:0,setsMode:'manual'})")
    pg.evaluate("renderAllPanels()")
    ck("旧套数字段仍可读取（仅数据兼容）", pg.evaluate("getExamCfg('s1').dailySets") == 2 and pg.evaluate("getExamCfg('s2').setsMode") == 'manual')

    print("== 2. 考试安排弹窗不再暴露模式/套数设置 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    ck("无模式下拉", pg.locator('#ex-smode-s1').count() == 0 and pg.locator('#ex-smode-s2').count() == 0)
    ck("无题数/套数输入框", pg.locator('#ex-goal-s1').count() == 0 and pg.locator('#ex-sets-s1').count() == 0)
    ck("保留考试名称与日期回显", pg.input_value('#ex-name-s1') == '大数据期末考' and pg.input_value('#ex-date-s1') == '2026-12-23')

    print("== 3. 保存考试时间保留旧字段但不改动每日任务 ==")
    pg.fill('#ex-date-s1', '2026-12-30')
    pg.evaluate("todoAdd('我自己加的每日任务','s1')")
    before = pg.evaluate("JSON.stringify(todoOfDay(todayStr()))")
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(200)
    c1 = pg.evaluate("getExamCfg('s1')")
    ck("日期更新为新值", c1['examDate'] == '2026-12-30', str(c1))
    ck("旧字段原样保留不参与任务", c1.get('dailySets') == 2 and c1.get('dailyGoal') == 20, str(c1))
    ck("自定义每日任务不受影响", pg.evaluate("JSON.stringify(todoOfDay(todayStr()))") == before)

    print("== 4. 每日任务页只有自定义清单，没有自动套数/题数目标 ==")
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    txt = pg.inner_text('#today-box')
    ck("有自定义任务输入框", pg.locator('#todo-input').count() == 1)
    ck("无 .set-adj 手动套数按钮", pg.locator('#today-box .set-adj').count() == 0)
    ck("无按套数计的自动目标", ('可调' not in txt) and ('固定' not in txt))
    ck("页面显示自定义任务内容", '我自己加的每日任务' in txt)
    ck("首页今日任务卡按自定义清单计", '项' in pg.evaluate("()=>{renderDashboard();return document.querySelector('#dash-box .tone-task').innerText;}"))

    ck("无JS错误", len(errs) == 0, ";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
