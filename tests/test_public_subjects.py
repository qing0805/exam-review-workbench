# -*- coding: utf-8 -*-
"""公共科目：管理员添加科目，普通用户可见并按需「需要 / 不需要」（含移除内置科目后不再自动补回）。"""
import os, json, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0; bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)

def call(path, payload=None, token=None):
    h = {'Content-Type': 'application/json'}
    if token: h['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(BASE + path, json.dumps(payload).encode() if payload is not None else None, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {}

_, a = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = a['token']
uname = 'pubu' + str(int(time.time()))[-6:]
mat = '公共测试科目' + uname[-4:]
matPy = 'Python程序设计'
created = []
try:
    s, j = call('/api/auth/register', {'username': uname, 'password': '123456'})
    ck('注册新普通用户', s == 200 and j.get('ok'))
    ut = j.get('token')

    s, j = call('/api/admin/materials', {'name': mat, 'short': '测试科',
        'text': '这是一段用于生成题目的公共科目资料正文。计算机科学导论：数据结构包括数组、链表、栈、队列、树和图。算法是解决问题的步骤，时间复杂度衡量运行时间。'}, token=at)
    ck('管理员添加公共科目（含简称）', s == 200 and j.get('ok'), (s, j))
    mid = j.get('id'); created.append(mid)

    # 确保资料库里有一门与内置科目同名的公共科目（已在练的课程直接恢复）
    _, mats = call('/api/materials', token=ut)
    py = [m for m in mats.get('materials', []) if m['name'] == matPy]
    if not py:
        s, j = call('/api/admin/materials', {'name': matPy, 'short': 'Python',
            'text': 'Python程序设计公共科目测试资料：变量、列表、字典、函数、循环、条件判断、异常处理与文件读写。'}, token=at)
        ck('管理员补充同名公共科目', s == 200 and j.get('ok'))
        created.append(j.get('id'))
    else:
        ck('管理员补充同名公共科目', True)

    s, j = call('/api/materials', token=ut)
    row = [m for m in j.get('materials', []) if m['id'] == mid]
    ck('普通用户能看到管理员新加科目且含简称', row and row[0].get('short') == '测试科', row)

    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 420, 'height': 900})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('dialog', lambda d: d.accept())
        pg.goto(BASE + '/', wait_until='domcontentloaded'); pg.wait_for_timeout(800)
        pg.fill('#auth-l-user', uname); pg.fill('#auth-l-pass', '123456')
        pg.click('#auth-form-login button[type=submit]'); pg.wait_for_timeout(2000)
        ck('普通用户登录成功', pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        pg.evaluate("openSubjectMgr()"); pg.wait_for_timeout(1600)
        ids = pg.evaluate("Object.keys(SUBJ)")
        ck('默认拥有 4 门内置科目', sorted(ids) == ['s1', 's2', 's3', 's4'], ids)
        txt = pg.inner_text('#global-mat-list')
        ck('公共科目列表显示管理员新科目', mat in txt)
        rows = pg.locator('#global-mat-list > div')
        cnt = rows.count()
        ck('管理员新科目显示未添加', any((mat in rows.nth(i).inner_text() and '未添加' in rows.nth(i).inner_text()) for i in range(cnt)))
        ck('同名已练科目显示已添加', any((matPy in rows.nth(i).inner_text() and '已添加' in rows.nth(i).inner_text()) for i in range(cnt)))

        # 点「＋ 需要」加入管理员新科目
        pg.locator('#global-mat-list > div', has_text=mat).locator('button').click(); pg.wait_for_timeout(1800)
        ids = pg.evaluate("Object.keys(SUBJ)")
        ck('点需要后生成第 5 门科目', len(ids) == 5 and any(pg.evaluate("k=>SUBJ[k].name", k) == mat for k in ids), ids)

        # 在「我的科目」里移除内置 Python
        pg.locator('.mgr-row', has_text=matPy).locator('button:has-text("移除")').click(); pg.wait_for_timeout(1600)
        ids = pg.evaluate("Object.keys(SUBJ)")
        rm = pg.evaluate("JSON.parse(localStorage.getItem('fx_removed_subj')||'[]')")
        ck('可移除内置科目并记住选择', 's4' not in ids and 's4' in rm, (ids, rm))

        # 刷新后不会自动补回
        pg.reload(wait_until='domcontentloaded'); pg.wait_for_timeout(2200)
        ids2 = pg.evaluate("Object.keys(SUBJ)")
        ck('刷新后仍不自动补回（不需要的选择被保留）', 's4' not in ids2, ids2)

        # 后台能看到该用户已有科目（首次登录已同步上云）
        s, us = call('/api/admin/users', token=at)
        me = [x for x in us.get('users', []) if x['username'] == uname]
        ck('管理后台能看到普通用户已有科目', me and me[0].get('subjectCount', 0) >= 4, me[0].get('subjectCount') if me else None)

        # 重新点「需要」→ 恢复原内置科目（不新建重复 sid）
        pg.evaluate("openSubjectMgr()"); pg.wait_for_timeout(1500)
        pg.locator('#global-mat-list > div', has_text=matPy).locator('button').click(); pg.wait_for_timeout(1600)
        ids3 = pg.evaluate("Object.keys(SUBJ)")
        cnt4 = pg.evaluate("(()=>{const b=bankOf('s4');return (b.sections||[]).reduce((a,s)=>a+s.questions.length,0)})()")
        ck('重新需要后恢复内置 s4 且不重复', 's4' in ids3 and len(ids3) == 5 and cnt4 > 50, (ids3, cnt4))
        rm2 = pg.evaluate("JSON.parse(localStorage.getItem('fx_removed_subj')||'[]')")
        ck('重新需要后移除标记被清掉', 's4' not in rm2, rm2)
        ck('全程无 JS 报错', not errs, errs)
        b.close()
finally:
    for mid in created:
        call('/api/admin/materials/delete', {'id': mid}, at)
    call('/api/admin/user/delete', {'username': uname}, at)

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
