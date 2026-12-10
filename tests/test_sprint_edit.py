# -*- coding: utf-8 -*-
"""验证「每日冲刺清单可编辑」：
  ① 每条任务可改今日目标量
  ② 可「今天不做」并恢复
  ③ 可添加/删除自定义任务，自定义任务可勾选
  ④ 自定义任务跨天保留、勾选每天清零
  ⑤ 重置今天
"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTSPRINTEDIT"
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

    print("\n==== 0. 准备任务数据 ====")
    pg.evaluate("""()=>{
      const a=jget('fx_exams',{});
      a.s1={name:'大数据期末',examDate:ymd(new Date(Date.now()+5*86400000)),dailyGoal:20,dailySets:0,setsMode:'off'};
      jset('fx_exams',a);
      localStorage.removeItem('fx_sprint_edit'); localStorage.removeItem('fx_sprint_check');
      renderSprint();
    }""")
    pg.wait_for_timeout(200)
    items = pg.evaluate("sprintItems()")
    check("清单有系统任务", len(items) >= 2, len(items))
    key = items[0]["key"]
    base_goal = items[0]["goal"]
    check("每条任务渲染了✎编辑按钮",
          pg.locator("#sprint-box .sp-edit").count() == len(items),
          pg.locator("#sprint-box .sp-edit").count())
    check("标题栏有「添加任务」", "添加任务" in pg.locator("#sprint-box .sp-sec").inner_text())

    print("\n==== 1. 改今日目标量 ====")
    pg.evaluate(f"spEditItem('{key}')"); pg.wait_for_timeout(150)
    check("编辑弹层打开", pg.locator(".sp-modal").count() == 1)
    check("弹层带目标量输入", pg.locator("#sp-ed-goal").count() == 1)
    pg.fill("#sp-ed-goal", "7")
    pg.evaluate(f"spSaveItem('{key}')"); pg.wait_for_timeout(200)
    check("弹层关闭", pg.locator(".sp-modal").count() == 0)
    it2 = pg.evaluate(f"sprintItems().find(x=>x.key==='{key}')")
    check("目标量改为 7", it2["goal"] == 7, it2.get("goal"))
    check("目标量已落盘", pg.evaluate(f"sprintEdit().goal['{key}']") == 7)
    check("DOM 显示 7", "7 " in pg.locator("#sprint-box .sp-item").first.inner_text(),
          pg.locator("#sprint-box .sp-item").first.inner_text().replace("\n", " "))
    # 0 表示今天不安排
    pg.evaluate(f"spEditItem('{key}')"); pg.wait_for_timeout(120)
    pg.fill("#sp-ed-goal", "0")
    pg.evaluate(f"spSaveItem('{key}')"); pg.wait_for_timeout(180)
    check("目标量可设为 0", pg.evaluate(f"sprintItems().find(x=>x.key==='{key}')")["goal"] == 0)
    pg.evaluate(f"spEditItem('{key}')"); pg.fill("#sp-ed-goal", str(base_goal or 1))
    pg.evaluate(f"spSaveItem('{key}')"); pg.wait_for_timeout(150)

    print("\n==== 2. 「今天不做」与恢复 ====")
    pg.evaluate(f"spEditItem('{key}')"); pg.wait_for_timeout(120)
    check("编辑弹层有「今天不做」", "今天不做" in pg.locator(".sp-modal").inner_text())
    pg.evaluate(f"spHideItem('{key}')"); pg.wait_for_timeout(200)
    check("该项已从清单移除",
          pg.evaluate(f"!sprintItems().some(x=>x.key==='{key}')"))
    check("隐藏标记已落盘", pg.evaluate(f"!!sprintEdit().hidden['{key}']"))
    check("出现恢复按钮", "恢复今天不做的 1 项" in pg.locator("#sprint-box .sp-foot").inner_text())
    pg.evaluate("spRestoreHidden()"); pg.wait_for_timeout(200)
    check("恢复后该项回到清单", pg.evaluate(f"sprintItems().some(x=>x.key==='{key}')"))
    check("隐藏标记已清空", pg.evaluate("Object.keys(sprintEdit().hidden).length") == 0)

    print("\n==== 3. 添加自定义任务 ====")
    pg.evaluate("spAddTask()"); pg.wait_for_timeout(150)
    check("添加弹层打开", pg.locator("#sp-new-text").count() == 1)
    pg.fill("#sp-new-text", "背单词 30 个")
    pg.fill("#sp-new-goal", "30")
    pg.fill("#sp-new-unit", "个")
    pg.evaluate("spSaveNew()"); pg.wait_for_timeout(250)
    cust = pg.evaluate("sprintItems().filter(x=>x.custom)")
    check("自定义任务已加入清单", len(cust) == 1, cust)
    check("自定义任务内容正确", cust[0]["text"] == "背单词 30 个")
    check("自定义任务目标量正确", cust[0]["goal"] == 30 and cust[0]["unit"] == "个")
    check("DOM 出现自定义任务卡", pg.locator("#sprint-box .sp-item.custom").count() == 1)
    check("自定义任务显示在末尾",
          "背单词" in pg.locator("#sprint-box .sp-item").last.inner_text())
    cid = cust[0]["cid"]

    print("\n==== 4. 自定义任务可勾选 ====")
    pg.evaluate(f"toggleSprintCheck('custom|{cid}')"); pg.wait_for_timeout(200)
    check("勾选写入 custom.done", pg.evaluate(f"sprintEdit().custom.find(c=>c.id==='{cid}').done") is True)
    check("DOM 划掉", pg.locator("#sprint-box .sp-item.custom.done").count() == 1)
    pg.evaluate(f"toggleSprintCheck('custom|{cid}')"); pg.wait_for_timeout(150)
    check("再次点击取消", pg.evaluate(f"sprintEdit().custom.find(c=>c.id==='{cid}').done") is False)

    print("\n==== 5. 跨天：自定义任务保留、勾选清零 ====")
    pg.evaluate(f"toggleSprintCheck('custom|{cid}')")
    pg.evaluate(f"toggleSprintCheck('{key}')"); pg.wait_for_timeout(150)
    check("当天勾选生效", pg.evaluate(f"sprintChecks()['{key}']") is True)
    # 把两份数据的日期改成昨天，模拟跨天
    pg.evaluate("""()=>{
      const e=jget(LS_SPRINT_EDIT,null); e.date='2000-01-01'; jset(LS_SPRINT_EDIT,e);
      const c=jget(LS_SPRINT,null); c.date='2000-01-01'; jset(LS_SPRINT,c);
      renderSprint();
    }""")
    pg.wait_for_timeout(200)
    check("跨天后勾选清零", pg.evaluate("Object.keys(sprintChecks()).length") == 0)
    cust2 = pg.evaluate("sprintItems().filter(x=>x.custom)")
    check("自定义任务跨天保留", len(cust2) == 1 and cust2[0]["text"] == "背单词 30 个", cust2)
    check("自定义任务勾选跨天清零", cust2[0]["done"] is False)
    check("目标量跨天重置", pg.evaluate(f"sprintEdit().goal['{key}']") is None)

    print("\n==== 6. 重置今天 ====")
    pg.evaluate(f"spEditItem('{key}')"); pg.fill("#sp-ed-goal", "9")
    pg.evaluate(f"spSaveItem('{key}')"); pg.wait_for_timeout(150)
    pg.evaluate(f"spHideItem('{key}')"); pg.wait_for_timeout(150)
    pg.evaluate("spResetToday()"); pg.wait_for_timeout(200)
    check("重置后目标量清空", pg.evaluate("Object.keys(sprintEdit().goal).length") == 0)
    check("重置后隐藏清空", pg.evaluate("Object.keys(sprintEdit().hidden).length") == 0)
    check("重置后自定义任务保留", len(pg.evaluate("sprintItems().filter(x=>x.custom)")) == 1)
    check("重置后该项回到清单", pg.evaluate(f"sprintItems().some(x=>x.key==='{key}')"))

    print("\n==== 7. 删除自定义任务 ====")
    pg.evaluate(f"spEditItem('custom|{cid}')"); pg.wait_for_timeout(150)
    check("自定义任务弹层有删除", "删除任务" in pg.locator(".sp-modal").inner_text())
    pg.evaluate(f"spDelCustom('{cid}')"); pg.wait_for_timeout(200)
    check("自定义任务已删除", len(pg.evaluate("sprintItems().filter(x=>x.custom)")) == 0)

    print("\n==== 8. 无 JS 异常 ====")
    check("无页面级 JS 异常", len(errs) == 0, errs[:5])

    print("\n==== 结果: %d 通过 / %d 失败 ====" % (PASS, FAIL))
    for f in fails:
        print("  -", f)
    b.close()

import sys
sys.exit(1 if FAIL else 0)
