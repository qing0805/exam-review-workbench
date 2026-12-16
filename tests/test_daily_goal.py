from datetime import date, timedelta
from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

PASS = FAIL = 0
def ck(n, c, e=""):
    global PASS, FAIL
    if c: PASS += 1; print(f"  [OK] {n}")
    else: FAIL += 1; print(f"  [FAIL] {n} {e}")

def dstr(offset):
    return (date.today() + timedelta(days=offset)).isoformat()

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 430, 'height': 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE_URL + '/?sharecode=5MCIOOJZOB&u=TESTGOAL', wait_until='networkidle')
    pg.wait_for_timeout(1200)

    print("\n== 1. 考试安排弹窗仅设置考试名称与时间 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    for sid in ('s1', 's2', 's3'):
        ck(f"{sid} 有考试名称/日期输入", pg.locator(f'#ex-name-{sid}').count() == 1 and pg.locator(f'#ex-date-{sid}').count() == 1)
        ck(f"{sid} 无每日题数/套数设置", pg.locator(f'#ex-goal-{sid}').count() == 0 and pg.locator(f'#ex-smode-{sid}').count() == 0 and pg.locator(f'#ex-sets-{sid}').count() == 0)
    ck("弹窗明确说明仅用于考试时间", '仅用于设置每科的考试时间' in pg.inner_text('#cfg-modal'))

    print("\n== 2. 保存考试时间不影响每日任务 ==")
    pg.evaluate("todoAdd('我自己的任务 A','')"); pg.evaluate("renderAllPanels()")
    before = pg.evaluate("JSON.stringify(todoOfDay(todayStr()))")
    pg.fill('#ex-name-s1', '大数据期末考')
    pg.fill('#ex-date-s1', dstr(20))
    pg.fill('#ex-name-s2', 'Spark 期末考')
    pg.fill('#ex-date-s2', dstr(5))
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(250)
    ck("考试名称/日期已保存", pg.evaluate("getExamCfg('s1').name") == '大数据期末考' and pg.evaluate("getExamCfg('s1').examDate") == dstr(20))
    ck("倒计时按考试日期计算", pg.evaluate("daysLeft('s1')") == 20 and pg.evaluate("daysLeft('s2')") == 5)
    after = pg.evaluate("JSON.stringify(todoOfDay(todayStr()))")
    ck("自定义每日任务完全未被改动", before == after, f"{before} -> {after}")

    print("\n== 3. 每日任务页 ==")
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    ck("有自己添加任务的输入框和按钮", pg.locator('#todo-input').count() == 1 and pg.locator('#today-box .todo-add-row .btn').count() == 1)
    ck("任务清单显示自定义内容", '我自己的任务 A' in pg.inner_text('#today-box'))
    ck("不再显示按倒计时自动排的题数目标", '题 · 各科合计' not in pg.inner_text('#today-box') and '可调' not in pg.inner_text('#today-box'))
    ck("页面提供设置考试时间入口", '设置考试时间' in pg.inner_text('#today-box'))

    print("\n== 4. 清空考试日期只影响倒计时 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(150)
    pg.fill('#ex-date-s1', '')
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(200)
    ck("清空日期后倒计时为空", pg.evaluate("daysLeft('s1')") is None)
    ck("清空日期不影响自定义任务", pg.evaluate("JSON.stringify(todoOfDay(todayStr()))") == after)

    ck("无JS错误", len(errs) == 0, ";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
