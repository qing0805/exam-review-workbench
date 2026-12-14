# -*- coding: utf-8 -*-
"""后端管理接口：权限校验、用户增删改改密、共享资料的增删查。"""
import os, json, urllib.request, urllib.error
BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0; bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)
def call(path, payload=None, token=None, method=None):
    h = {'Content-Type': 'application/json'}
    if token: h['Authorization'] = 'Bearer ' + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read().decode())

_, a = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = a['token']
_, l = call('/api/auth/login', {'username': 'liaoqing', 'password': 'root'})
lt = l['token']

# 权限
s, _ = call('/api/admin/users', token=lt); ck('普通用户访问管理列表被拒 403', s == 403)
s, _ = call('/api/admin/user/add', {'username': 'x1', 'password': '1234'}, token=lt); ck('普通用户加用户被拒 403', s == 403)
s, _ = call('/api/materials', token=None); ck('未登录读资料被拒 401', s == 401)

# 用户增 / 改密 / 角色 / 删
import time
u = 'apitest' + str(int(time.time()))[-5:]
s, j = call('/api/admin/user/add', {'username': u, 'password': '1234', 'nickname': '接口测试'}, token=at)
ck('管理员添加用户', s == 200 and j.get('ok'))
uid = j['user']['uid']
s, j = call('/api/admin/user/update', {'username': u, 'password': '9999', 'nickname': '改名'}, token=at)
ck('管理员改用户密码与昵称', s == 200 and j.get('ok'))
s, j = call('/api/auth/login', {'username': u, 'password': '9999'}); ck('新密码可登录', s == 200 and j.get('ok'))
s, j = call('/api/auth/login', {'username': u, 'password': '1234'}); ck('旧密码已失效', s == 401)
# 重置进度：写入一套记录后由管理员清空
_, lg = call('/api/auth/login', {'username': u, 'password': '9999'})
ut = lg['token']
call('/api/sync', {'uid': uid, 'data': {'fx_log': json.dumps({'s1': [{'round': 1, 'time': '2026-01-01 10:00', 'mode': 'level', 'score': 10}]})}}, token=ut)
s, g = call('/api/sync', token=ut); ck('重置前该账号有进度', s == 200 and g.get('found') is True)
s, j = call('/api/admin/user/reset', {'username': u}, token=at)
ck('管理员重置用户进度', s == 200 and j.get('removed') is True, (s, j))
s, g = call('/api/sync', token=ut); ck('重置后云端进度为空', s == 200 and not g.get('found'))
s, j = call('/api/admin/user/reset', {'username': u}, token=lt); ck('普通用户不能重置进度', s == 403)
s, j = call('/api/admin/user/delete', {'username': u}, token=at); ck('管理员删除用户', s == 200 and j.get('ok'))
s, j = call('/api/auth/login', {'username': u, 'password': '9999'}); ck('删除后无法登录', s == 401)

# 管理员不能删除自己 / 不能降级最后一个管理员
s, j = call('/api/admin/user/delete', {'username': 'admin'}, token=at); ck('不能删除自己', s == 400)
s, j = call('/api/admin/user/update', {'username': 'admin', 'role': 'user'}, token=at); ck('不能降级最后管理员', s == 400)

# 资料库增删查
s, j = call('/api/admin/materials', {'name': '接口资料', 'text': '这是一份接口测试用的复习资料文本内容。'}, token=at)
ck('管理员添加资料', s == 200 and j.get('ok'))
mid = j['id']
s, j = call('/api/materials', token=lt); ck('用户可读取资料列表', s == 200 and any(m['id'] == mid for m in j['materials']))
s, j = call('/api/admin/materials', {'id': mid, 'name': '接口资料改', 'text': '更新后的资料文本内容。'}, token=at); ck('管理员编辑资料', s == 200 and j.get('ok'))
s, j = call('/api/admin/materials/delete', {'id': mid}, token=at); ck('管理员删除资料', s == 200 and j.get('ok'))
s, j = call('/api/materials', token=lt); ck('删除后用户读不到', not any(m['id'] == mid for m in j['materials']))

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
