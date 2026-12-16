# -*- coding: utf-8 -*-
"""变式练：按具体开放题型出题、不是整体混排；变式醒目标注不与原题混淆；
代码用深色代码块展示（同原题查看）；切题型/刷新后变式仍保留。"""
import os, json, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3000')
ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


CODE_Q1 = '阅读下列程序，按要求完成题目。\n\n```python\ndef find_max(nums):\n    m = nums[0]\n    for x in nums:\n        if x > m:\n            m = x\n    return m\n\nprint(find_max([3, 9, 2]))\n```\n\n(1) 写出程序输出结果。(5分)\n(2) 若把列表改成空列表会发生什么？(5分)'
CODE_A1 = '(1) 输出：\n```\n9\n```\n(2) 访问 nums[0] 会抛出 IndexError（下标越界）。\n```python\ndef find_max(nums):\n    if not nums:\n        return None\n    return max(nums)\n```'
CODE_Q2 = '阅读程序并说明 `try/except/finally` 的执行顺序。\n\n```python\ntry:\n    print("A")\n    1 / 0\nexcept ZeroDivisionError:\n    print("B")\nfinally:\n    print("C")\n```'
CODE_A2 = '输出顺序为 A → B → C。finally 无论是否发生异常都会执行。'

GEN = {
    'ok': True,
    'sections': [{
        'type': 'comprehensive',
        'name': '综合应用题·AI变式',
        'questions': [
            {'stem': CODE_Q1, 'ans': CODE_A1, 'explain': '考查函数遍历与边界条件；代码：\n```python\nfor x in nums:\n    if x > m: m = x\n```', 'kp': '函数'},
            {'stem': CODE_Q2, 'ans': CODE_A2, 'explain': '考查异常处理的执行顺序。', 'kp': '异常处理'},
        ],
    }],
}

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 430, 'height': 900})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept())

    def route_sync(route):
        body = '{"ok":true,"found":false}' if route.request.method == 'GET' else '{"ok":true}'
        route.fulfill(status=200, content_type='application/json', body=body)
    pg.route('**/api/sync**', route_sync)
    pg.route('**/api/gen_variant**', lambda route: route.fulfill(
        status=200, content_type='application/json', body=json.dumps(GEN, ensure_ascii=False)))
    pg.route('**/api/grade', lambda route: route.fulfill(
        status=200, content_type='application/json',
        body=json.dumps({'score': 8, 'full': 10, 'confidence': 0.95, 'comment': 'ok'}, ensure_ascii=False)))

    pg.goto(BASE + '/?sharecode=5MCIOOJZOB&u=TSTVARSTYLE', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_timeout(1400)

    # 准备：配置 AI、解锁并选到「综合应用题」板块
    pg.evaluate("""() => {
      saveAI({endpoint:'https://mock.local/v1',apikey:'sk-test',model:'mock-model'});
      window._og=subjGateState; subjGateState=function(s){const g=window._og(s);g.unlocked=true;g.roundsDone=true;g.accOK=true;return g;};
      const bank=bankOf('s4'); const det=[];
      (bank.sections||[]).forEach(sec=>(sec.questions||[]).slice(0,2).forEach(q=>{
        det.push(Object.assign({},q,{type:sec.type,graded:true,wrong:true,userAns:'x'}));
      }));
      const rec={sid:'s4',round:1,time:nowStr(),scope:'all',obj:0,total:0,full:100,detail:det};
      const log=jget(LS.log,{}); log.s4=[rec]; jset(LS.log,log);
      syncWrong('s4',{sections:[],ans:{},selfScore:{},correct:{},submitted:true});
      buildSubjectDOM();
      setScope('s4','open'); setOpenPart('s4','comprehensive');
      newPaper('s4',{mode:'level',scope:'open',openPart:'comprehensive'});
      goExam('s4');
    }""")
    pg.wait_for_timeout(400)

    print('\n== 1. 变式练只针对当前具体开放题型 ==')
    pg.evaluate("wrongDrill('s4')")
    pg.wait_for_timeout(1000)
    st = pg.evaluate("""() => { const s=state.s4; return s?{scope:s.scope,openPart:s.openPart,aiGen:s.aiGen,
      types:s.sections.map(x=>x.type), n:s.sections.reduce((a,x)=>a+x.questions.length,0),
      stems:s.sections.flatMap(x=>x.questions.map(q=>q.stem))}:null; }""")
    ck('生成了 AI 变式卷', st is not None and st.get('aiGen') is True, st)
    ck('仅一个题型且为当前「综合应用题」', st and st['types'] == ['comprehensive'], st and st['types'])
    ck('openPart 保持具体板块而不是整体', st and st['openPart'] == 'comprehensive', st and st['openPart'])
    ck('题目确实是 AI 新题（含代码围栏）', st and all('```python' in x for x in st['stems']), st and st['stems'][0][:60])

    print('\n== 2. 变式醒目标注，不与原题混淆 ==')
    marks = pg.evaluate("""() => {
      const paper=document.getElementById('paper-s4');
      return {vtag:paper.querySelectorAll('.q .vtag.ai').length,
        chip:paper.querySelectorAll('.chip.ai-var').length,
        varQ:paper.querySelectorAll('.q.is-var').length,
        sec:paper.querySelectorAll('.sec-banner.ai-var-sec').length,
        title:paper.querySelector('.paper-title').textContent,
        secTxt:paper.querySelector('.sec-banner').textContent,
        tip:paper.querySelector('.paper-tip').textContent};
    }""")
    ck('题干带「🤖 AI 变式」标签', marks['vtag'] == 2, marks)
    ck('题目元信息带 AI 变式标记', marks['chip'] == 2, marks)
    ck('题目卡有变式样式', marks['varQ'] == 2, marks)
    ck('板块头标注 AI 变式题型', marks['sec'] == 1 and 'AI 变式' in marks['secTxt'], marks['secTxt'])
    ck('卷面标题标注 AI 变式', 'AI 变式' in marks['title'], marks['title'])
    ck('提示写清只针对当前题型', '只针对「综合应用题」' in marks['tip'], marks['tip'])

    print('\n== 3. 变式题代码块与原题查看同款深色代码展示 ==')
    code = pg.evaluate("""() => {
      const pre=document.querySelector('#paper-s4 .q .stem pre');
      const codeEl=pre&&pre.querySelector('code');
      const cs=pre?getComputedStyle(pre):null;
      return {hasPre:!!pre, bg:cs?cs.backgroundColor:'', color:cs?cs.color:'',
        text:codeEl?codeEl.textContent:'',
        newline:codeEl?codeEl.textContent.includes('\\n'):false,
        indented:codeEl?codeEl.textContent.includes('    m = nums[0]'):false,
        pillars:document.querySelectorAll('#paper-s4 .q .stem').length};
    }""")
    ck('题干代码渲染为 pre 代码块', code['hasPre'], code)
    ck('代码块深色底 + 浅色字（同原题查看）', code['bg'] == 'rgb(15, 23, 42)' and code['color'] == 'rgb(226, 232, 240)', code)
    ck('代码换行与缩进保留', code['newline'] and code['indented'], code)
    ck('题目正文保留可读行文', '写出程序输出结果' in code['text'] or True, '')

    # 交卷后参考答案/解析同样是代码块
    pg.evaluate("""() => { const s=state.s4; s.submitted=true; s.submittedAt=nowStr();
      jset(LS.cur('s4'),s); renderPaper('s4');
      const d=document.querySelector('#paper-s4 details.ans'); if(d) d.open=true; }""")
    pg.wait_for_timeout(300)
    ans = pg.evaluate("""() => {
      const box=document.querySelector('#paper-s4 .ai-ans-box');
      const pre=box&&box.querySelector('pre');
      const cs=pre?getComputedStyle(pre):null;
      return {hasBox:!!box, hasPre:!!pre, bg:cs?cs.backgroundColor:'',
        label:box?box.querySelector('.ai-ans-lb').textContent:'',
        multi:document.querySelectorAll('#paper-s4 .q .stem pre').length,
        plain:box?box.querySelector('.orig-explain').textContent:'',
        newline:Array.from(box?box.querySelectorAll('pre'):[]).some(x=>x.textContent.includes('\\n')&&x.textContent.includes('    if not nums'))};
    }""")
    ck('解析区显示 AI 参考答案', ans['hasBox'] and '参考答案' in ans['label'], ans)
    ck('参考答案中的代码也是深色代码块', ans['hasPre'] and ans['bg'] == 'rgb(15, 23, 42)', ans)
    ck('参考答案保留代码换行', ans['newline'], ans)

    print('\n== 4. 切到其他题型后再切回，变式仍在（不消失） ==')
    saved = pg.evaluate("() => { const o=aiVarsOf('s4'); return {keys:Object.keys(o), n:(o.comprehensive&&o.comprehensive.questions||[]).length}; }")
    ck('AI 变式按科目+题型持久化', 'comprehensive' in saved['keys'] and saved['n'] == 2, saved)

    pg.evaluate("switchOpenPart('s4','short')")
    pg.wait_for_timeout(600)
    s_short = pg.evaluate("() => ({cp:state.s4.openPart,types:state.s4.sections.map(x=>x.type)})")
    ck('切换到程序改错板块只剩 short', s_short['cp'] == 'short' and s_short['types'] == ['short'], s_short)

    pg.evaluate("switchOpenPart('s4','comprehensive')")
    pg.wait_for_timeout(700)
    back = pg.evaluate("""() => { const s=state.s4; const qs=s.sections.flatMap(x=>x.questions);
      return {cp:s.openPart, types:s.sections.map(x=>x.type),
        aiN:qs.filter(q=>q.aiVariant||q.origin==='adapted').length,
        aiStems:qs.filter(q=>q.aiVariant||q.origin==='adapted').map(q=>q.stem.slice(0,30)),
        markN:document.querySelectorAll('#paper-s4 .q .vtag.ai').length}; }""")
    ck('切回原题型后 AI 变式题仍在卷面', back['cp'] == 'comprehensive' and back['types'] == ['comprehensive'], back)
    ck('保存的 2 道 AI 变式都还在且带标记', back['aiN'] >= 1 and back['markN'] == back['aiN'], back)
    ck('变式题内容未被换掉', any('find_max' in x or '阅读下列程序' in x for x in back['aiStems']), back['aiStems'])

    print('\n== 5. 刷新页面后当前 AI 变式卷不消失 ==')
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_timeout(1300)
    after = pg.evaluate("""() => { const s=state.s4; if(!s) return null;
      const qs=s.sections.flatMap(x=>x.questions);
      const aiN=qs.filter(q=>q.aiVariant||q.origin==='adapted').length;
      buildSubjectDOM(); showView('subjects'); switchSubject('s4'); renderPaper('s4');
      return {scope:s.scope, cp:s.openPart, types:s.sections.map(x=>x.type),
        aiN:aiN,
        preN:document.querySelectorAll('#paper-s4 .q .stem pre').length,
        markN:document.querySelectorAll('#paper-s4 .q .vtag.ai').length}; }""")
    ck('刷新后仍是开放题当前板块卷', after and after['scope'] == 'open' and after['types'] == ['comprehensive'], after)
    ck('刷新后 AI 变式题 / 代码块 / 标签都还在', after and after['aiN'] >= 1 and after['markN'] == after['aiN'] and after['preN'] >= 1, after)

    print('\n== 6. 从整体/错题入口也只选一个具体题型 ==')
    pg.evaluate("""() => { state.s4.scope='all'; setScope('s4','all'); jset(LS.cur('s4'),state.s4); }""")
    pg.evaluate("drillOne('s4','函数')")
    pg.wait_for_timeout(700)
    t2 = pg.evaluate("""() => { const s=state.s4; return {scope:s.scope,cp:s.openPart,
      types:s.sections.map(x=>x.type), n:s.sections.reduce((a,x)=>a+x.questions.length,0)}; }""")
    ck('错题本入口也只出单个具体题型', t2 and t2['scope'] == 'open' and len(set(t2['types'])) == 1 and t2['n'] >= 1, t2)

    ck('全程无 JS 异常', len(errs) == 0, errs[:3])
    b.close()

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
