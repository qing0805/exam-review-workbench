# -*- coding: utf-8 -*-
"""管理员独立后台：不渲染用户界面、用户增删改改密、资料共享与导入、电脑端适配。"""
import os
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0
bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])

    # ===== 管理员登录 → 独立后台 =====
    ctx = b.new_context(viewport={'width': 412, 'height': 915})
    p = ctx.new_page()
    errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(BASE + '/', wait_until='domcontentloaded'); p.wait_for_timeout(500)
    p.fill('#auth-l-user', 'admin'); p.fill('#auth-l-pass', 'admin123')
    p.evaluate('authLogin()'); p.wait_for_timeout(1200)
    ck('管理员登录门关闭', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
    ck('管理后台显示', p.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block')
    ck('用户界面被隐藏', p.eval_on_selector('.app', 'e=>getComputedStyle(e).display') == 'none')
    ck('默认显示用户管理页', p.eval_on_selector('#ad-users', 'e=>e.classList.contains("on")'))
    ck('用户表格已加载', p.locator('#ad-user-list table').count() == 1)
    ck('无 JS 异常', not errs, str(errs[:3]))
    ctx.close()

    # ===== 用户端登录不显示管理后台 =====
    ctx = b.new_context(viewport={'width': 412, 'height': 915})
    p = ctx.new_page()
    p.goto(BASE + '/', wait_until='domcontentloaded'); p.wait_for_timeout(500)
    p.fill('#auth-l-user', 'liaoqing'); p.fill('#auth-l-pass', 'root')
    p.evaluate('authLogin()'); p.wait_for_timeout(1500)
    ck('普通用户管理后台隐藏', p.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'none')
    ck('普通用户界面显示', p.eval_on_selector('.app', 'e=>getComputedStyle(e).display') != 'none')
    # 科目管理里能看到共享资料导入入口（先经 API 临时加一份资料，不依赖环境预置）
    import json, urllib.request
    def api_login(u, pw):
        req = urllib.request.Request(BASE + '/api/auth/login', data=json.dumps({'username': u, 'password': pw}).encode(), headers={'Content-Type': 'application/json'})
        return json.loads(urllib.request.urlopen(req, timeout=10).read().decode())['token']
    atok = api_login('admin', 'admin123')
    req = urllib.request.Request(BASE + '/api/admin/materials', data=json.dumps({'name': 'Z测试共享资料', 'text': '这是一份测试共享资料的正文内容，用于验证用户端导入。'}).encode(), headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + atok})
    mat = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
    mid = mat.get('id')
    p.evaluate("showView('subjects'); openSubjectMgr()"); p.wait_for_timeout(900)
    ck('科目管理含课程资料选择区', p.locator('#global-mat-list').count() == 1)
    ck('列出管理员共享资料', 'Z测试共享资料' in (p.locator('#global-mat-list').inner_text()))
    ck('默认不生成该课程练题', p.evaluate("!Object.keys(SUBJ).some(k=>SUBJ[k].name==='Z测试共享资料')"))
    # 选「需要」→ 按资料生成科目与题库
    p.evaluate("matJoin('%s')" % mid); p.wait_for_timeout(1200)
    sid = p.evaluate("(Object.keys(SUBJ).find(k=>SUBJ[k].name==='Z测试共享资料'))||''")
    ck('选择「需要」后生成科目', bool(sid), sid)
    nq = p.evaluate("(function(){var s=Object.keys(SUBJ).find(k=>SUBJ[k].name==='Z测试共享资料');if(!s)return 0;return (bankOf(s).sections||[]).reduce((a,x)=>a+x.questions.length,0)})()")
    ck('并生成对应练习题', nq > 0, nq)
    # 选「不需要」→ 课堂与题目一并移除
    p.on('dialog', lambda d: d.accept())
    p.evaluate("matLeave('%s')" % mid); p.wait_for_timeout(900)
    ck('选择「不需要」后移除课程与题目', p.evaluate("!Object.keys(SUBJ).some(k=>SUBJ[k].name==='Z测试共享资料')"))
    # 清理临时资料
    req = urllib.request.Request(BASE + '/api/admin/materials/delete', data=json.dumps({'id': mid}).encode(), headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + atok})
    urllib.request.urlopen(req, timeout=10)
    ctx.close()

    # ===== 电脑端宽屏适配 =====
    ctx = b.new_context(viewport={'width': 1440, 'height': 900})
    p = ctx.new_page()
    p.goto(BASE + '/', wait_until='domcontentloaded'); p.wait_for_timeout(400)
    p.evaluate("document.getElementById('auth-gate').style.display='none'; bootApp(true)")
    p.wait_for_timeout(600)
    appw = p.eval_on_selector('.app', 'e=>e.getBoundingClientRect().width')
    ck('电脑端容器放宽到 >700px', appw > 700, 'width=%s' % appw)
    cols = p.eval_on_selector('.dash-cards', 'e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')
    ck('电脑端数据卡 4 列', cols == 4, 'cols=%s' % cols)
    ctx.close()

    b.close()

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
