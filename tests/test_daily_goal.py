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

    print("\n== 1. 设置弹窗有每日题数输入框 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    for sid in ('s1', 's2', 's3'):
        cnt = pg.locator(f'#ex-goal-{sid}').count()
        ck(f"{sid} 有每日题数输入框", cnt == 1, f"cnt={cnt}")
    ph = pg.locator('#ex-goal-s1').get_attribute('placeholder')
    ck("占位提示为自动", '自动' in ph, str(ph))

    print("\n== 2. 留空=按剩余天数自动推荐 ==")
    # 造考试日期：s1 20天后(12题)、s2 5天后(30题)、s3 2天后(40题)
    pg.fill('#ex-date-s1', dstr(20)); pg.fill('#ex-date-s2', dstr(5)); pg.fill('#ex-date-s3', dstr(2))
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(200)
    goals = pg.evaluate("['s1','s2','s3'].map(s=>recommendedGoal(s))")
    ck("自动推荐 12/30/40", goals == [12, 30, 40], str(goals))
    todaygoals = pg.evaluate("['s1','s2','s3'].map(s=>dailyOf(s).goal)")
    ck("今日目标同步为自动值", todaygoals == [12, 30, 40], str(todaygoals))

    print("\n== 3. 填数字=固定题数 ==")
    pg.evaluate("markDaily(3,'s1')")  # 造已有进度
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    pg.fill('#ex-goal-s1', '50'); pg.fill('#ex-goal-s3', '8')
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(200)
    goals = pg.evaluate("['s1','s2','s3'].map(s=>recommendedGoal(s))")
    ck("手动题数生效 50/自动30/8", goals == [50, 30, 8], str(goals))
    done = pg.evaluate("dailyOf('s1').done")
    ck("改题数不清零已完成题数", done == 3, f"done={done}")
    todaygoals = pg.evaluate("['s1','s2','s3'].map(s=>dailyOf(s).goal)")
    ck("今日目标同步为手动值", todaygoals == [50, 30, 8], str(todaygoals))
    flags = pg.evaluate("['s1','s2','s3'].map(s=>getExamCfg(s).goalAuto)")
    ck("手动科goalAuto=false/自动科=true", flags == [False, True, False], str(flags))

    print("\n== 4. 回显与改回自动 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    vals = pg.eval_on_selector_all('#cfg-modal input[type=number]', 'els=>els.map(e=>e.value)')
    ids = pg.evaluate("subjIds()")
    i1, i2, i3 = ids.index('s1') * 2, ids.index('s2') * 2, ids.index('s3') * 2
    ck("回显手动值 50/空/8", len(vals) == len(ids) * 2 and vals[i1] == '50' and vals[i3] == '8' and vals[i2] == '',
       str(vals))
    pg.fill('#ex-goal-s1', '')
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(200)
    ck("清空后恢复自动推荐", pg.evaluate("recommendedGoal('s1')") == 12, str(pg.evaluate("recommendedGoal('s1')")))

    print("\n== 5. 非法值保护 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    pg.fill('#ex-goal-s2', '999')
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(200)
    ck("超范围值视为自动", pg.evaluate("recommendedGoal('s2')") == 30, str(pg.evaluate("recommendedGoal('s2')")))

    print("\n== 6. 页面显示 ==")
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    txt = pg.locator('#view-today').inner_text()
    ck("每日任务页显示设置入口", '设置考试 / 每日任务' in txt)
    gtexts = pg.evaluate("['s1','s2','s3'].map(s=>dailyOf(s).goal+' 题')")
    ck("任务卡片显示新目标", all(x in txt for x in gtexts), str(gtexts))

    ck("无JS错误", len(errs) == 0, ";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
