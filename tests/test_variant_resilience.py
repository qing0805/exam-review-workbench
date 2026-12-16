# -*- coding: utf-8 -*-
"""AI 出题健壮性：默认给足 token、模型限制 max_tokens 时降档、JSON 被截断时抢救完整题目。"""
import os, sys, json, types

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import app as backend

ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


REQ = [
    {'type': 'short', 'count': 2, 'per': 10, 'sample_stems': ['原题样例一']},
    {'type': 'coding', 'count': 2, 'per': 10, 'sample_stems': ['原题样例二']},
]
PAYLOAD = {'endpoint': 'https://mock.local/v1', 'apikey': 'sk-test', 'model': 'mock-model',
           'subject': 'Python程序设计', 'kps': ['函数'], 'requests': REQ}
GOOD_OBJ = {'sections': [
    {'type': 'short', 'questions': [
        {'stem': 'AI新编简答题一', 'ans': '答案一', 'explain': '解析一', 'kp': '函数'},
        {'stem': 'AI新编简答题二', 'ans': '答案二', 'explain': '解析二', 'kp': '函数'}]},
    {'type': 'coding', 'questions': [
        {'stem': 'AI新编编程题一', 'ans': 'code', 'explain': '解析', 'kp': '函数'},
        {'stem': 'AI新编编程题二', 'ans': 'code', 'explain': '解析', 'kp': '函数'}]},
]}
GOOD_TEXT = '```json\n' + json.dumps(GOOD_OBJ, ensure_ascii=False) + '\n```'


class Resp:
    def __init__(self, status=200, obj=None, text=''):
        self.status_code = status
        self._obj = obj
        self.text = text or json.dumps(obj or {}, ensure_ascii=False)

    def json(self):
        return self._obj


def wrap(content, finish='stop'):
    return Resp(200, {'choices': [{'message': {'content': content}, 'finish_reason': finish}]})


client = backend.app.test_client()
orig_post = backend._variant_post

print('\n== 1. 默认使用足够大的 max_tokens，不再 2400 截断 ==')
calls = []
def post_ok(url, headers, model, messages, max_tokens):
    calls.append(max_tokens)
    return wrap(GOOD_TEXT)
backend._variant_post = post_ok
try:
    r = client.post('/api/gen_variant', json=PAYLOAD)
    j = r.get_json()
    ck('接口返回 200 且生成 4 道题', r.status_code == 200 and j.get('ok')
       and sum(len(s['questions']) for s in j['sections']) == 4, j)
    ck('首次请求 max_tokens >= 8000', calls and calls[0] >= 8000, calls)
    ck('题目字段完整', all(q.get('stem') and q.get('ans') and q.get('explain')
                       for s in j['sections'] for q in s['questions']))
finally:
    backend._variant_post = orig_post

print('\n== 2. 服务商限制 max_tokens 过大会自动降档重试 ==')
calls = []
def post_budget(url, headers, model, messages, max_tokens):
    calls.append(max_tokens)
    if max_tokens > 4096:
        return Resp(400, {'error': {'message': 'max_tokens is too large, max is 4096'}},
                    '{"error":{"message":"max_tokens is too large, max is 4096"}}')
    return wrap(GOOD_TEXT)
backend._variant_post = post_budget
try:
    r = client.post('/api/gen_variant', json=PAYLOAD)
    j = r.get_json()
    ck('超限后自动换小预算成功', r.status_code == 200 and j.get('ok'), (r.status_code, j))
    ck('依次尝试 8192 → 4096', calls[:2] == [8192, 4096], calls)
finally:
    backend._variant_post = orig_post

print('\n== 3. 输出被截断：先用精简提示重试一次 ==')
retry_prompts = []
calls = 0
def post_retry(url, headers, model, messages, max_tokens):
    global calls
    calls += 1
    if calls == 1:
        trunc = GOOD_TEXT[:-80]
        return wrap(trunc, 'length')
    retry_prompts.append(messages[1]['content'])
    return wrap(GOOD_TEXT)
backend._variant_post = post_retry
try:
    r = client.post('/api/gen_variant', json=PAYLOAD)
    j = r.get_json()
    ck('截断后重试成功拿全 4 题', r.status_code == 200 and j.get('ok')
       and sum(len(s['questions']) for s in j['sections']) == 4, j)
    ck('重试提示要求精简并输出完整 JSON', retry_prompts and '精简' in retry_prompts[0] and '完整闭合' in retry_prompts[0],
       retry_prompts[:1])
finally:
    backend._variant_post = orig_post

print('\n== 4. 两次都被截断：抢救已完整输出的题目，不直接报错 ==')
q1 = {'stem': '完整简答题', 'ans': '答案', 'explain': '解析', 'kp': '函数'}
q2 = {'stem': '完整简答题二', 'ans': '答案', 'explain': '解析', 'kp': '函数'}
q3 = {'stem': '完整编程题', 'ans': 'code', 'explain': '解析', 'kp': '函数'}
trunc = ('{"sections":[{"type":"short","questions":['
         + json.dumps(q1, ensure_ascii=False) + ','
         + json.dumps(q2, ensure_ascii=False) + ']},'
         + '{"type":"coding","questions":['
         + json.dumps(q3, ensure_ascii=False) + ',{"stem":"半截题目因为')
def post_trunc(url, headers, model, messages, max_tokens):
    return wrap(trunc, 'length')
backend._variant_post = post_trunc
try:
    r = client.post('/api/gen_variant', json=PAYLOAD)
    j = r.get_json()
    ck('截断抢救返回 200', r.status_code == 200 and j.get('ok'), (r.status_code, j))
    secs = j.get('sections') or []
    n = sum(len(s['questions']) for s in secs)
    ck('抢救出 3 道完整题（丢弃半截题）', n == 3, j)
    ck('响应标记 partial 供前端识别', j.get('partial') is True, j.get('partial'))
finally:
    backend._variant_post = orig_post

print('\n== 5. 完整响应不标记 partial ==')
backend._variant_post = lambda *a: wrap(GOOD_TEXT)
try:
    r = client.post('/api/gen_variant', json=PAYLOAD)
    j = r.get_json()
    ck('完整 4 题不标记 partial', 'partial' not in j, j.get('partial'))
finally:
    backend._variant_post = orig_post

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
