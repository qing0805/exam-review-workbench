# -*- coding: utf-8 -*-
"""注册带昵称 + 管理后台科目统计口径（题库/已做/正确率/可导出题数）+ 完整题库导出。"""
import os, json, time, base64, urllib.request, urllib.error

BASE = os.environ.get('BASE_URL', 'http://localhost:3108')
ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


def call(path, payload=None, token=None, method=None):
    h = {'Content-Type': 'application/json'}
    if token:
        h['Authorization'] = 'Bearer ' + token
    data = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def b64(obj):
    return 'b64:' + base64.b64encode(json.dumps(obj, ensure_ascii=False).encode()).decode()


_, a = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = a['token']
u = 'nickchk' + str(int(time.time()))[-6:]

print('== 1. 注册带昵称 ==')
s, j = call('/api/auth/register', {'username': u, 'password': '1234', 'nickname': '小清同学'})
ck('注册成功', s == 200 and j.get('ok'), str(j)[:160])
ck('注册返回昵称', (j.get('user') or {}).get('nickname') == '小清同学', str(j.get('user')))
ut = j.get('token')
s, j = call('/api/auth/login', {'username': u, 'password': '1234'})
ck('重新登录保留昵称', (j.get('user') or {}).get('nickname') == '小清同学', str(j.get('user')))
s, j = call('/api/admin/users', token=at)
me = next((x for x in j.get('users', []) if x['username'] == u), None)
ck('管理后台能看到注册昵称', me is not None and me.get('nickname') == '小清同学', str(me))

# 注册不填昵称则默认用账号
u2 = 'nickdef' + str(int(time.time()))[-6:]
s, j = call('/api/auth/register', {'username': u2, 'password': '1234'})
ck('不填昵称默认账号名', (j.get('user') or {}).get('nickname') == u2, str(j.get('user')))
ut2 = j.get('token')

print('\n== 2. 后台科目统计口径 ==')
bank = {
    'sections': [
        {'type': 'single', 'name': '单项选择题', 'per': 2, 'questions': [
            {'stem': '统计题一：单选题干', 'options': [{'k': 'A', 't': '甲'}, {'k': 'B', 't': '乙'}],
             'ans': 'A', 'explain': '解析一', 'kp': 'K1', 'src': 'S'},
            {'stem': '统计题二：单选题干', 'options': [{'k': 'A', 't': '甲'}, {'k': 'B', 't': '乙'}],
             'ans': 'B', 'explain': '解析二', 'kp': 'K2', 'src': 'S'},
        ]},
        {'type': 'short', 'name': '简答题', 'per': 10, 'questions': [
            {'stem': '统计题三：简答题干', 'ans': '参考答案', 'explain': '解析三', 'kp': 'K3', 'src': 'S'},
        ]},
    ]
}
log = {'sxstat': [{'time': '2026-12-16 10:00', 'scope': 'all', 'detail': [
    {'stem': '统计题一：单选题干', 'type': 'single', 'graded': True, 'wrong': False},
    {'stem': '统计题二：单选题干', 'type': 'single', 'graded': True, 'wrong': True},
    {'stem': '统计题三：简答题干', 'type': 'short', 'graded': True, 'wrong': False},
]}]}
sweep = {'统计题一：单选题干': {'ok': True, 't': '2026-12-16 11:00'},
         '统计题二：单选题干': {'ok': False, 't': '2026-12-16 11:01'},
         '题库里已经不存在的旧题': {'ok': False, 't': '2026-12-16 11:02'}}
data = {
    'fx_subjects': b64({'sxstat': {'name': '统计测试科', 'short': '统计', 'c': 'c1'},
                        's4': {'name': 'Python程序设计', 'short': 'Python', 'c': 'c4'}}),
    'fx_bank_sxstat': b64(bank),
    'fx_log': b64(log),
    'fx_sweep_sxstat': b64(sweep),
    'fx_cur_sxstat': b64({'sections': [{'name': '只有当前卷', 'questions': [
        {'stem': '当前卷题目'}]}]}),
}
s, j = call('/api/sync', {'data': data}, token=ut)
ck('写入测试进度', s == 200 and j.get('ok', True), str(j)[:120])

s, j = call('/api/admin/user/subjects?username=' + u, token=at)
subs = {x['sid']: x for x in j.get('subjects', [])}
c = subs.get('sxstat') or {}
ck('自定义科：题库=完整题库3题', c.get('bank') == 3, str(c))
ck('自定义科：已做=去重后3题', c.get('done') == 3, str(c))
ck('自定义科：正确率=累计2对2错=50%', c.get('acc') == 50, str(c))
ck('自定义科：可导出=3题', c.get('qcount') == 3, str(c))
p = subs.get('s4') or {}
ck('内置科：题库=102题', p.get('bank') == 102, str(p))
ck('内置科：可导出=102题', p.get('qcount') == 102, str(p))

print('\n== 3. 收进公共科目导出完整题库 ==')
s, j = call('/api/admin/import-subject', {'username': u, 'sid': 'sxstat'}, token=at)
ck('导入成功且3题', s == 200 and (j.get('material') or {}).get('questions') == 3, str(j)[:160])
mid = (j.get('material') or {}).get('id')

# 清理
if mid:
    call('/api/admin/materials/delete', {'id': mid}, token=at)
call('/api/admin/user/delete', {'username': u}, token=at)
call('/api/admin/user/delete', {'username': u2}, token=at)

print()
print('结果: %d 通过, %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
