# -*- coding: utf-8 -*-
"""错题本：选择题展示完整题目/选项/正确答案原文；做对一次即抵消删除，再错重新收录。
覆盖：错题本展开内容、反复错题单次做对抵消、套卷交卷、通刷客观题做对/做错、刷新保留。"""
import os, sys, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3000')
URL = BASE + '/?sharecode=5MCIOOJZOB&u=TESTWDYN' + str(int(time.time()))[-5:]
ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


SEED = """() => {
  const pool = bankOf('s3').sections[0].questions.filter(q=>q.origin==='original');
  const qA = pool.find(q=>q.stem.indexOf('神经网络的训练是指？')>=0) || pool[0];
  const qB = pool.find(q=>q.stem.indexOf('梯度下降算法的基本思想')>=0) || pool[1];
  const qC = pool.find(q=>q!==qA && q!==qB) || pool[2];
  const mkDetail = (q, wrong, ans) => ({key:'0_0',stem:q.stem,options:q.options||[],type:'single',per:2,ans:q.ans,
    explain:q.explain||'',kp:q.kp||'综合',src:q.src||'',checklist:[],tier:'base',origin:'original',shuffled:false,
    userAns:ans||'A',selfScore:undefined,graded:true,wrong:!!wrong});
  jset('fx_log', Object.assign(jget('fx_log',{}), {s3:[
    {round:1,mode:'level',scope:'all',time:'2026-12-10 10:00',obj:2,total:2,full:100,detail:[mkDetail(qA,true,'A')]},
    {round:2,mode:'level',scope:'all',time:'2026-12-10 11:00',obj:2,total:2,full:100,detail:[mkDetail(qA,true,'D')]},
    {round:3,mode:'level',scope:'all',time:'2026-12-10 12:00',obj:2,total:2,full:100,detail:[mkDetail(qB,true,'B')]}
  ]}));
  jset('fx_wrong',{}); jset('fx_qres_s3',{});
  const p=getProfile();
  p.s3=p.s3||{level:1,best:0,history:[],kp:{}};
  p.s3.history=[{score:2,full:100,pct:2,time:'2026-12-10 10:00'},{score:2,full:100,pct:2,time:'2026-12-10 11:00'},{score:2,full:100,pct:2,time:'2026-12-10 12:00'}];
  saveProfile(p);
  rebuildWrongBook('s3'); refreshSUBJ(); renderAllPanels();
  return {a:{stem:qA.stem,ans:qA.ans,opts:qA.options},
          b:{stem:qB.stem,ans:qB.ans,opts:qB.options},
          c:{stem:qC.stem,ans:qC.ans,opts:qC.options}};
}"""


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 430, 'height': 1000})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept())
    pg.route('**/api/sync**', lambda r: r.fulfill(status=200, content_type='application/json',
        body='{"ok":true,"found":false}' if r.request.method == 'GET' else '{"ok":true}'))
    pg.goto(URL, wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_timeout(1500)

    qs = pg.evaluate(SEED)
    pg.wait_for_timeout(300)

    print('\n== 1. 错题本 选择题：完整题目 + 选项 + 正确答案原文 ==')
    pg.evaluate("showView('wrong'); WRONG_UI.sid='s3'; WRONG_UI.scope='todo'; renderWrongPanel()")
    pg.wait_for_timeout(400)
    box_txt = pg.locator('#wrong-box').inner_text()
    ck('两条错题（qA 反复错 2 次 + qB 1 次）', '当前错题 2 条' in box_txt and '反复错 1 条' in box_txt, box_txt[:160])
    ck('记忆要点直接给出正确选项原文，不再显示暂无解析',
       ('✅ 正确答案：B．从训练数据自动获取最优参数' in box_txt) or ('✅ 正确答案：' in box_txt and '暂无文字解析' not in box_txt), box_txt[:600])
    # 展开两道题
    pg.evaluate("document.querySelectorAll('#wrong-box .w-q').forEach(d=>d.open=true)")
    pg.wait_for_timeout(200)
    body = pg.locator('#wrong-box').inner_text()
    ck('展开后能看到完整题干', '梯度下降算法的基本思想' in body and '神经网络的训练是指' in body, body[:400])
    ck('展开后列出全部选项文本', '全局最大值' in body and '局部的最小值' in body and '学习率的最优值' in body, body[:800])
    ck('正确选项被标注且原文可见', pg.locator('#wrong-box .w-opt.correct').count() >= 2)
    cor = pg.evaluate("""() => {
      const el=Array.from(document.querySelectorAll('#wrong-box .w-opt.correct')).find(x=>x.textContent.includes('局部的最小值'));
      return el?el.textContent:''; }""")
    ck('正确答案高亮 + 标签', '✅ 正确答案' in cor, cor)
    mine = pg.locator('#wrong-box .w-opt.mine').count()
    ck('你的作答选项也标出', mine >= 1)
    ck('你的作答显示内容而非只有字母', '特征的最优组合' in body or '从测试数据中自动获取' in body or '从测试数据获取最优参数' in body, body[:800])
    ck('答案行显示「字母．内容」', ('正确答案：B．从训练数据' in body) or ('正确答案：' in body and '．' in body), body[:900])
    ck('已巩固 tab 已移除（做对即删除）', '已巩固' not in box_txt)

    print('\n== 2. 反复错 2 次的题：做对一次就抵消删除（不需要连对 2 次）==')
    r = pg.evaluate("""() => {
      const qA = bankOf('s3').sections[0].questions.find(q=>q.stem.indexOf('神经网络的训练是指？')>=0);
      state.s3 = {round:10, mode:'level', scope:'subj', sections:[{type:'single',per:2,name:'单选题',questions:[Object.assign({},qA)]}],
        ans:{'0_0':'B'}, selfScore:{}, correct:{}, submitted:false, objScore:null, photos:{}, aiGrade:{}, studyMin:0};
      submitPaper('s3', true);
      const items = wrongItemsOf('s3', wrongLogStats());
      return {ids:items.map(x=>x.stem.slice(0,20)), times:items.map(x=>x.times),
              raw:((jget('fx_wrong',{}).s3||{}).items||[]).length,
              badge:(document.getElementById('mb-wrong')||{}).textContent};
    }""")
    pg.wait_for_timeout(300)
    ck('做对一次后 qA 从错题本删除', not any('神经网络的训练是指' in x for x in r['ids']), r)
    ck('qB 仍在错题本', any('梯度下降' in x for x in r['ids']), r)
    ck('fx_wrong 同步移除', r['raw'] == 1, r)
    ck('角标同步减少', r['badge'] == '1', r)

    print('\n== 3. 做错重新收录（抵消后再次做错会加回来，次数重新计）==')
    r2 = pg.evaluate("""() => {
      const qA = bankOf('s3').sections[0].questions.find(q=>q.stem.indexOf('神经网络的训练是指？')>=0);
      state.s3 = {round:11, mode:'level', scope:'subj', sections:[{type:'single',per:2,name:'单选题',questions:[Object.assign({},qA)]}],
        ans:{'0_0':'A'}, selfScore:{}, correct:{}, submitted:false, objScore:null, photos:{}, aiGrade:{}, studyMin:0};
      submitPaper('s3', true);
      return wrongItemsOf('s3', wrongLogStats()).map(x=>({s:x.stem.slice(0,20),t:x.times}));
    }""")
    pg.wait_for_timeout(250)
    back = [x for x in r2 if '神经网络的训练是指' in x['s']]
    ck('qA 重新进入错题本', len(back) == 1, r2)
    ck('重新收录后错次从 1 开始（旧账已抵消）', back and back[0]['t'] == 1, back)

    print('\n== 4. 通刷客观题：做对抵消 / 做错重新收录 ==')
    pg.evaluate("jset('fx_qres_s3',{}); rebuildWrongBook('s3'); renderAllPanels()")
    r3 = pg.evaluate("""() => {
      // 先造一道不在错题本里的题 qC
      const pool = bankOf('s3').sections[0].questions;
      const qC = pool.find(q=>q.origin==='original' && q.stem.indexOf('神经网络的训练是指')<0 && q.stem.indexOf('梯度下降算法的基本思想')<0);
      jset('fx_sweep_s3',{});
      const st = {round:20, mode:'level', scope:'subj', sections:[{type:'single',per:2,name:'单选题',questions:[Object.assign({},qC)]}],
        ans:{'0_0':'Z'}, selfScore:{}, correct:{}, submitted:false, objScore:null, photos:{}, aiGrade:{}, studyMin:0};
      // 直接调通刷判分：把 qC 放进 sweepSession 选错
      jset('fx_launch_guard',1);
      enterSweep('s3','all');
      const ss=sweepSession.s3; ss.list=[Object.assign({type:'single',per:2},qC)]; ss.idx=0; ss.checked=false;
      ss.chosen = (qC.options||[]).map(o=>o.k).find(k=>k!==qC.ans);
      renderPaper('s3');
      sweepSubmit('s3');
      const afterWrong = wrongItemsOf('s3', wrongLogStats()).map(x=>x.stem.slice(0,16));
      // 再做一次答对 → 抵消
      ss.checked=false; ss.chosen=qC.ans; sweepSubmit('s3');
      const afterRight = wrongItemsOf('s3', wrongLogStats()).map(x=>x.stem.slice(0,16));
      return {c:qC.stem.slice(0,16), afterWrong, afterRight};
    }""")
    pg.wait_for_timeout(300)
    ck('通刷做错会收录进错题本', any(r3['c'] in x for x in r3['afterWrong']), r3)
    ck('通刷再做对即抵消删除', not any(r3['c'] in x for x in r3['afterRight']), r3)

    print('\n== 4b. 错题巩固：沿用原逻辑，不影响错题本（做对不删、做错不收录）==')
    r5 = pg.evaluate("""() => {
      // 重置错题本状态：qA/qB 来自套卷记录，qC 已被通刷抵消
      jset('fx_qres_s3',{}); jset('fx_reinf_s3',{}); jset('fx_sweep_s3',{});
      rebuildWrongBook('s3'); renderAllPanels();
      const before = wrongItemsOf('s3', wrongLogStats()).map(x=>x.stem.slice(0,16));
      // 构造通刷错题池：让 qB 在 sweepRec 里标记为做错，才会进入错题巩固题源
      const qB = bankOf('s3').sections[0].questions.find(q=>q.stem.indexOf('梯度下降算法的基本思想')>=0);
      const qA = bankOf('s3').sections[0].questions.find(q=>q.stem.indexOf('神经网络的训练是指？')>=0);
      const rec = sweepRec('s3');
      rec[uid(qB)] = {ok:false,t:nowStr(),ans:'A'}; rec[uid(qA)] = {ok:false,t:nowStr(),ans:'A'};
      jset('fx_sweep_s3', rec);
      // 进入错题巩固模式，答对 qB（原本在错题本里）
      enterSweep('s3','reinf');
      const ss = sweepSession['s3'];
      ss.list = [Object.assign({type:'single',per:2}, qB, {options:qB.options})];
      ss.idx = 0; ss.chosen = qB.ans; ss.checked = false;
      renderPaper('s3');
      sweepSubmit('s3');
      const afterRight = wrongItemsOf('s3', wrongLogStats()).map(x=>x.stem.slice(0,16));
      const qres = jget('fx_qres_s3',{});
      const rr = jget('fx_reinf_s3',{});
      // 再做一次错题巩固：这题答错
      ss.checked=false; ss.chosen = (qB.options||[]).map(o=>o.k).find(k=>k!==qB.ans) || 'A';
      sweepSubmit('s3');
      const afterWrong = wrongItemsOf('s3', wrongLogStats()).map(x=>x.stem.slice(0,16));
      const rr2 = jget('fx_reinf_s3',{});
      return {before, afterRight, afterWrong, qresCount:Object.keys(qres).length,
              streakAfterRight:(rr[uid(qB)]||{}).streak, streakAfterWrong:(rr2[uid(qB)]||{}).streak,
              b:qB.stem.slice(0,16)};
    }""")
    pg.wait_for_timeout(300)
    ck('错题巩固答对后，错题本里的题仍在（不删）', any(r5['b'] in x for x in r5['afterRight']), r5)
    ck('错题巩固答错后，错题本不变（不收录/不计数）', r5['afterRight'] == r5['afterWrong'], r5)
    ck('错题巩固不写 fx_qres（不影响错题本同步）', r5['qresCount'] == 0, r5['qresCount'])
    ck('错题巩固仍走自己的连对/归零逻辑', r5['streakAfterRight'] == 1 and r5['streakAfterWrong'] == 0, r5)

    print('\n== 5. 刷新后抵消状态保留 ==')
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_timeout(1500)
    r4 = pg.evaluate("() => ({n:wrongCount(), items:wrongItemsOf('s3', wrongLogStats()).map(x=>x.stem.slice(0,16))})")
    ck('刷新后错题数保持 2 条（qA/qB）', r4['n'] == 2, r4)
    ck('已抵消的题刷新后不会复活', not any(r3['c'] in x for x in r4['items']), r4)

    ck('全程无 JS 异常', not errs, errs[:3])
    print('\n结果: %d 通过 / %d 失败' % (ok, bad))
    b.close()
    if bad:
        raise SystemExit(1)
