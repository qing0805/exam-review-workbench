# -*- coding: utf-8 -*-
"""验证新规则：客观题只在原题上反复复考（永不出变式）；主观题原题做满3遍才解锁变式，
   解锁不再要求客观题全对。用独立测试码隔离，绝不写用户真实进度。"""
import warnings, urllib3
import requests
from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
warnings.filterwarnings('ignore'); urllib3.disable_warnings()

BASE = BASE_URL
URL = BASE + '/?sharecode=5MCIOOJZOB&u=TSTOBJREV1'
CODE = 'TSTOBJREV1'
# 隔离：拦截所有同步请求，绝不读写云端
def isolate(p):
    def block(r):
        if r.request.method == 'GET':
            r.fulfill(status=200, content_type='application/json', body='{"ok":true,"found":false}')
        else:
            r.fulfill(status=200, content_type='application/json', body='{"ok":true}')
    p.route('**/api/sync**', block)

res = []
def chk(name, cond, extra=''):
    res.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(extra) if extra else ''))

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox', '--ignore-certificate-errors'])
    ctx = b.new_context(ignore_https_errors=True, viewport={'width': 400, 'height': 900})
    p = ctx.new_page(); errs = []
    p.on('pageerror', lambda e: errs.append(str(e)[:200]))
    p.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
    p.on('dialog', lambda d: d.accept())
    isolate(p)
    p.goto(URL, wait_until='domcontentloaded', timeout=60000)
    p.wait_for_timeout(1500)

    # 1. 常量与初始状态
    init = p.evaluate("""() => ({
      s2: gateState('s2'), s3: gateState('s3'),
      gateS1: gateEnabled('s1'),
      objList: gateList('s2').obj.length,
      subjList: gateList('s2').subj.length,
    })""")
    chk('三科统一闯关（s1 也启用）', init['gateS1'] is True)
    chk('s2 主观题闯关池 > 0', init['subjList'] > 0, init['subjList'])
    chk('s2 客观题复考池 > 0', init['objList'] > 0, init['objList'])
    chk('初始 s2 未解锁', init['s2']['unlocked'] is False)

    # 2. 未解锁时：客观题 + 主观题都零变式
    r = p.evaluate("""() => {
      newPaper('s2',{mode:'level'});
      const st=state.s2;
      const byType={};
      st.sections.forEach(sec=>{
        byType[sec.type]=sec.questions.map(q=>({var:(q.tier==='variant'||q.origin==='adapted'),orig:q.origin}));
      });
      return {byType};
    }""")
    allq = [x for arr in r['byType'].values() for x in arr]
    chk('未解锁：全卷 0 道变式题', all(not x['var'] for x in allq), '共%d题' % len(allq))
    obj_types = ['single', 'multiple', 'blank', 'judge']
    objq = [x for t in obj_types for x in r['byType'].get(t, [])]
    chk('未解锁：客观题 0 道变式', all(not x['var'] for x in objq), '客观%d题' % len(objq))

    # 3. 解锁条件：主观题全部刷满3遍 + 客观题全错，也应解锁
    r2 = p.evaluate("""() => {
      const orig=gateRec; window.gateRec=sid=>{
        const L=gateList(sid), rec={};
        L.subj.forEach(u=>rec[u]={n:3,ok:true,right:3,wrong:0});   // 主观题全刷满3遍
        L.obj.forEach(u=>rec[u]={n:9,ok:false,right:0,wrong:9});    // 客观题全错
        return rec;
      };
      const g=gateState('s2'); window.gateRec=orig;
      return {unlocked:g.unlocked, done:g.done, all:g.all, acc:g.acc};
    }""")
    chk('主观题刷满3遍即解锁（不看客观题全对）', r2['unlocked'] is True, r2)
    chk('解锁时主观题进度满', r2['done'] == r2['all'], (r2['done'], r2['all']))
    # 反向：主观题差1道没满3遍 -> 不解锁
    r2b = p.evaluate("""() => {
      const orig=gateRec; window.gateRec=sid=>{
        const L=gateList(sid), rec={};
        L.subj.forEach(u=>rec[u]={n:3,ok:true,right:3,wrong:0});
        if(L.subj[0]) rec[L.subj[0]]={n:2,ok:true,right:2,wrong:0};
        return rec;
      };
      const st=gateState('s2').unlocked; window.gateRec=orig; return st;
    }""")
    chk('主观题差1道未满3遍 -> 不解锁', r2b is False)
    # 4. 解锁后：主观题出变式、客观题仍零变式（注入进度：主观满3遍+客观全对 -> 正确率100% -> 变式比例50%）
    r3 = p.evaluate("""() => {
      const orig=gateRec; window.gateRec=sid=>{
        const L=gateList(sid), rec={};
        L.subj.forEach(u=>rec[u]={n:3,ok:true,right:3,wrong:0});
        L.obj.forEach(u=>rec[u]={n:9,ok:true,right:9,wrong:0});
        return rec;
      };
      let byType={}, subjVar=0, objVar=0;
      for(let k=0;k<6;k++){
        newPaper('s2',{mode:'level'});
        state.s2.sections.forEach(sec=>{
          const arr=sec.questions.map(q=>(q.tier==='variant'||q.origin==='adapted'));
          byType[sec.type]=arr;
          if(['single','multiple','blank','judge'].includes(sec.type)) objVar+=arr.filter(Boolean).length;
          else subjVar+=arr.filter(Boolean).length;
        });
      }
      const g=gateState('s2'); const ratio=gateVariantRatio('s2'); window.gateRec=orig;
      return {byType, ratio:ratio, unlocked:g.unlocked, subjVar, objVar};
    }""")
    objq3 = [v for t in obj_types for v in r3['byType'].get(t, [])]
    chk('解锁后：客观题仍 0 道变式', len(objq3) > 0 and all(v is False for v in objq3),
        '客观%d题' % len(objq3))
    # 主观题类型
    subj_types = ['short', 'think', 'comprehensive', 'coding']
    subjq3 = [v for t in subj_types for v in r3['byType'].get(t, [])]
    chk('解锁后：变式比例 > 0', r3['ratio'] > 0, r3['ratio'])
    chk('解锁后：主观题出现变式', r3['subjVar'] > 0, '6套主观题共%d道变式' % r3['subjVar'])

    # 5. 客观题反复复考：连开3套，题目都来自非变式池（允许重复，符合反复复考）
    r4 = p.evaluate("""() => {
      const sets=[];
      for(let i=0;i<3;i++){
        newPaper('s2',{mode:'level'});
        const q=state.s2.sections.filter(s=>['single','multiple','blank','judge'].includes(s.type))
                 .flatMap(s=>s.questions);
        sets.push(q.every(x=>x.tier!=='variant' && x.origin!=='adapted'));
      }
      return sets;
    }""")
    chk('连续3套客观题全为非变式原题', all(r4), r4)

    # 6. 大数据采集（s1）不受影响、能正常组卷
    r5 = p.evaluate("""() => {
      newPaper('s1',{mode:'level'});
      const n=state.s1.sections.flatMap(s=>s.questions).length;
      return {gate:gateEnabled('s1'), n};
    }""")
    chk('s1 三科统一闯关且题量正常', r5['gate'] is True and r5['n'] > 0, r5)

    # 7. UI 文案
    p.evaluate("showView('subjects')"); p.wait_for_timeout(200)
    st = p.locator('#view-subjects').inner_text()
    chk('分科页文案已更新', '客观题反复练原题' in st)
    p.evaluate("goExam('s2')"); p.wait_for_timeout(300)
    pt = p.locator('#paper-s2').inner_text()
    chk('试卷页显示开放题解锁提示', '主观题原题闯关中' in pt or '开放题已解锁变式' in pt, pt[:120])

    chk('无 JS 报错', len(errs) == 0, errs[:3])
    b.close()

ok = sum(1 for _, c in res if c)
print('\n===== 结果：%d/%d 通过 =====' % (ok, len(res)))
if ok != len(res):
    raise SystemExit(1)
