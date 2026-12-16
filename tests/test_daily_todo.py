# -*- coding: utf-8 -*-
"""每日任务与考试安排解耦：考试安排仅设置考试时间；每日任务由用户自己添加内容/勾选/删除。"""
import os, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3000')
ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 430, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    uid = 'TESTTODO' + str(int(time.time()))[-5:]
    pg.goto(BASE + '/?sharecode=5MCIOOJZOB&u=' + uid, wait_until='domcontentloaded')
    pg.wait_for_timeout(1200)

    # 清空本机旧任务，保证从零开始
    pg.evaluate("()=>{ localStorage.removeItem('fx_daily_todo'); }")

    print('\n== 1. 每日任务页可自己添加任务内容 ==')
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    ck('有任务输入框', pg.locator('#todo-input').count() == 1)
    ck('有科目选择', pg.locator('#todo-sid').count() == 1)
    ck('初始为空提示', '还没有添加任务' in pg.inner_text('#today-box'))
    pg.fill('#todo-input', '背 50 个单词')
    pg.click('#today-box .todo-add-row .btn')
    pg.wait_for_timeout(200)
    pg.fill('#todo-input', '复习错题本第 3 章')
    pg.press('#todo-input', 'Enter')
    pg.wait_for_timeout(200)
    texts = pg.locator('#today-box .todo-item .todo-txt').all_inner_texts()
    ck('两条自定义任务都添加成功', texts == ['背 50 个单词', '复习错题本第 3 章'], texts)
    ck('进度显示 0 / 2 项', '0 / 2' in pg.inner_text('#today-box .today-goal'), pg.inner_text('#today-box .today-goal'))
    ck('输入后清空输入框', pg.input_value('#todo-input') == '')

    print('\n== 2. 勾选完成 / 绑定科目 / 进度与首页同步 ==')
    pg.locator('#today-box .todo-item input[type=checkbox]').nth(0).check()
    pg.wait_for_timeout(250)
    ck('第一项标记完成', pg.locator('#today-box .todo-item.done').count() == 1)
    ck('进度显示 1 / 2 项', '1 / 2' in pg.inner_text('#today-box .today-goal'), pg.inner_text('#today-box .today-goal'))
    dash = pg.evaluate("()=>{renderDashboard();const c=document.querySelector('#dash-box .tone-task');return c?c.innerText:'';}")
    ck('首页今日任务卡同步 1 / 2 项', '1 / 2' in dash and '每日任务' in dash, dash)
    pg.select_option('#todo-sid', 's1')
    pg.fill('#todo-input', '看一节 Python 网课')
    pg.click('#today-box .todo-add-row .btn')
    pg.wait_for_timeout(200)
    items = pg.evaluate("()=>Array.from(document.querySelectorAll('#today-box .todo-item')).map(x=>({t:x.querySelector('.todo-txt').textContent,tag:(x.querySelector('.todo-tag')||{}).textContent||''}))")
    ck('新任务带所属科目标签', len(items) == 3 and items[2]['t'] == '看一节 Python 网课' and bool(items[2]['tag']), items)

    print('\n== 3. 考试安排弹窗只设置考试时间，不含每日任务设置 ==')
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    ck('弹窗无每日题数输入框', pg.locator('#ex-goal-s1').count() == 0)
    ck('弹窗无套数方式下拉', pg.locator('#ex-smode-s1').count() == 0)
    ck('弹窗无每日套数输入框', pg.locator('#ex-sets-s1').count() == 0)
    ck('弹窗保留考试名称与日期', pg.locator('#ex-name-s1').count() == 1 and pg.locator('#ex-date-s1').count() == 1)
    hint = pg.inner_text('#cfg-modal')
    ck('弹窗说明仅用于考试时间', '仅用于设置每科的考试时间' in hint and '不会决定或覆盖每日任务' in hint, hint[:120])
    pg.fill('#ex-name-s1', 'Python 期末考')
    pg.fill('#ex-date-s1', '2026-12-28')
    pg.click('#cfg-modal .btn-primary')
    pg.wait_for_timeout(250)
    st = pg.evaluate("()=>{renderToday();const c=getExamCfg('s1');return {d:c.examDate,n:c.name,items:document.querySelectorAll('#today-box .todo-item').length,done:document.querySelectorAll('#today-box .todo-item.done').length};}")
    ck('考试日期已保存', st['d'] == '2026-12-28' and st['n'] == 'Python 期末考', st)
    ck('保存考试安排不影响每日任务（3 项、1 项完成）', st['items'] == 3 and st['done'] == 1, st)

    print('\n== 4. 刷新后任务仍在 ==')
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_timeout(1300)
    pg.evaluate("showView('today')"); pg.wait_for_timeout(250)
    ts = pg.locator('#today-box .todo-item .todo-txt').all_inner_texts()
    ck('刷新后 3 项任务内容保留', ts == ['背 50 个单词', '复习错题本第 3 章', '看一节 Python 网课'], ts)
    ck('刷新后完成状态保留', pg.locator('#today-box .todo-item.done').count() == 1)

    print('\n== 5. 删除 / 清除已完成 / 搬昨天未完成 ==')
    pg.locator('#today-box .todo-del').nth(1).click()
    pg.wait_for_timeout(200)
    ts = pg.locator('#today-box .todo-item .todo-txt').all_inner_texts()
    ck('删除单项生效', ts == ['背 50 个单词', '看一节 Python 网课'], ts)
    pg.click('#today-box .todo-clear .btn')
    pg.wait_for_timeout(200)
    ck('清除已完成只剩未完成项', pg.locator('#today-box .todo-item').count() == 1 and pg.locator('#today-box .todo-item.done').count() == 0)
    pg.evaluate("""()=>{
      const o=todoAll(); const y=prevDateStr();
      o[y]=[{id:'y1',text:'昨天的未完成任务',done:false,sid:'',ts:Date.now()}];
      jset(LS_TODO,o); renderToday();
    }""")
    pg.wait_for_timeout(200)
    ck('有昨天未完成时出现搬过来按钮', pg.locator('#today-box .todo-carry .btn').count() == 1)
    pg.click('#today-box .todo-carry .btn')
    pg.wait_for_timeout(200)
    ts = pg.locator('#today-box .todo-item .todo-txt').all_inner_texts()
    ck('昨天未完成可搬入今天', '昨天的未完成任务' in ts, ts)

    ck('全程无 JS 异常', not errs, errs[:3])
    print('\n结果: %d 通过 / %d 失败' % (ok, bad))
    b.close()
    if bad:
        raise SystemExit(1)
