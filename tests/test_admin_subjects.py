# -*- coding: utf-8 -*-
"""管理后台「已有科目」：列出账号已有课程、把课程收进资料库、幂等与权限。"""
import os, json, time, base64, urllib.request, urllib.error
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
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {}

def b64(obj):
    return 'b64:' + base64.b64encode(json.dumps(obj, ensure_ascii=False).encode()).decode()

_, a = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = a['token']
_, g = call('/api/auth/login', {'username': 'gk', 'password': 'gk123'})
gt = g['token']

u = 'subjchk' + str(int(time.time()))[-6:]
s, j = call('/api/admin/user/add', {'username': u, 'password': '1234'}, token=at)
ck('新建测试账号', s == 200 and j.get('ok'))
_, lg = call('/api/auth/login', {'username': u, 'password': '1234'})
ut = lg['token']

# 造一份带答案的科目进度：一道单选题，选项顺序与解析里「正确答案」的字母不同，验证服务端会对齐
cur = {'sections': [{'name': '单项选择题', 'questions': [
    {'stem': '测试题干：下列哪项正确？', 'type': 'single', 'kp': '测试',
     'options': [{'k': 'A', 't': '错误项一'}, {'k': 'B', 't': '正确项'}, {'k': 'C', 't': '错误项二'}],
     'ans': 'A', 'explain': '正确答案 C：C. 正确项。因为其它选项都不对。'},
]}]}
data = {
    'fx_subjects': b64({'s1': {'name': '测试课程甲', 'short': '测试甲', 'c': 'c1'}}),
    'fx_cur_s1': b64(cur),
    'fx_origin_s1': b64({'测试题干：下列哪项正确？': {'n': 2, 'ok': True, 'right': 2, 'wrong': 0}}),
    'fx_sweep_s1': b64({'测试题干：下列哪项正确？': {'ok': True, 't': '2026-12-14 10:00', 'ans': 'A'}}),
    'fx_log': b64({'s1': [{'t': 1}, {'t': 2}]}),
}
s, j = call('/api/sync', {'data': data}, token=ut)
ck('写入测试账号进度', s == 200 and j.get('ok', True))

# 管理列表带出已有科目
s, j = call('/api/admin/users', token=at)
me = next((x for x in j.get('users', []) if x['username'] == u), None)
ck('列表含该账号', me is not None)
ck('带出 subjectCount=1', me and me.get('subjectCount') == 1, str(me and me.get('subjectCount')))
sub = (me or {}).get('subjects', [{}])[0]
ck('科目名正确', sub.get('name') == '测试课程甲', str(sub.get('name')))
ck('可导出题数 1', sub.get('qcount') == 1, str(sub.get('qcount')))

# 科目明细接口
s, j = call('/api/admin/user/subjects?username=' + u, token=at)
ck('科目明细接口可用', s == 200 and len(j.get('subjects', [])) == 1)
ck('未收录时无 inLibrary', not (j.get('subjects') or [{}])[0].get('inLibrary'))
s, _ = call('/api/admin/user/subjects?username=' + u, token=gt)
ck('普通用户看科目明细被拒 403', s == 403)

# 收进资料库
s, j = call('/api/admin/import-subject', {'username': u, 'sid': 's1'}, token=at)
ck('收进资料库成功', s == 200 and j.get('ok'))
mat = j.get('material') or {}
ck('导入 1 道题', mat.get('questions') == 1, str(mat.get('questions')))
mid = mat.get('id')

# 资料出现在公共资料库，且答案已对齐打乱后的选项（B）而不是解析里的旧字母（C）
s, j = call('/api/materials', token=ut)
m = next((x for x in j.get('materials', []) if x['id'] == mid), None)
ck('普通用户能读到这份资料', m is not None)
txt = (m or {}).get('text', '')
ck('资料含题干', '测试题干：下列哪项正确？' in txt)
ck('答案对齐为 B', '答案：B' in txt, txt[:200])
ck('解析不再出现旧字母 C', '正确答案 C' not in txt)
ck('资料标记来源账号', ((m or {}).get('source') or {}).get('username') == u)

# 重复导入是更新，不新增
s, j = call('/api/admin/import-subject', {'username': u, 'sid': 's1'}, token=at)
ck('重复导入返回同一份资料', (j.get('material') or {}).get('id') == mid)
s, j = call('/api/materials', token=ut)
same = [x for x in j.get('materials', []) if (x.get('source') or {}).get('username') == u]
ck('资料库不出现重复条目', len(same) == 1, str(len(same)))

# 明细里标记已收录
s, j = call('/api/admin/user/subjects?username=' + u, token=at)
ck('明细标记已收录', bool(((j.get('subjects') or [{}])[0].get('inLibrary'))))

# 批量导入
s, j = call('/api/admin/import-user-subjects', {'username': u}, token=at)
ck('批量导入成功', s == 200 and len(j.get('imported', [])) == 1)
s, _ = call('/api/admin/import-subject', {'username': u, 'sid': 's1'}, token=gt)
ck('普通用户导入被拒 403', s == 403)

# 清理：删用户与资料
call('/api/admin/materials/delete', {'id': mid}, token=at)
call('/api/admin/user/delete', {'username': u}, token=at)

print()
print('结果: %d 通过, %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
