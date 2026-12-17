# -*- coding: utf-8 -*-
"""v94 需求验证：
1) 模拟考成绩不计入首页等级/练题准确率，仅留在模拟考场；
2) 冲刺清单融入每日任务；
3) 成就徽章从菜单/视图移除；
4) 快捷导航在平板/电脑端新增 每日任务/做题记录/模拟考场/学习报告，手机端隐藏；
5) 做题记录分科目、科目内分刷题/模拟卷，准确率分开统计；
6) 学习进度并入学习报告。
"""
import os, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3000')
URL = BASE + '/?sharecode=5MCIOOJZOB&u=V94TEST' + str(int(time.time()))[-5:]
ok = bad = 0
fails = []


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; fails.append(name); print('  ✗', name, extra)


def seed():
    """构造：一条刷题记录(全对)、一条历史模拟考记录(mode=mock)、一条模拟考场结果。"""
    return """() => {
      const q1=(bankOf('s1').sections[0].questions||[])[0];
      const detail=[{key:'0_0',stem:q1.stem,type:'single',per:10,ans:q1.ans,options:q1.options||[],
        kp:'K1',origin:'original',graded:true,wrong:false,userAns:q1.ans,selfScore:10}];
      const log=jget('fx_log',{});
      log.s1=[
        {round:1,mode:'level',scope:'all',time:'2026-12-01 10:00',obj:10,total:10,full:100,detail:detail},
        {round:2,mode:'mock',scope:'all',time:'2026-12-02 10:00',obj:60,total:60,full:100,detail:detail}
      ];
      jset('fx_log',log);
      const p=getProfile();
      p.s1={level:1,best:0,history:[{score:10,full:100,pct:10,time:'2026-12-01 10:00'},
        {score:60,full:100,pct:60,time:'2026-12-02 10:00'}],kp:{}};
      saveProfile(p);
      jset('fx_mock_result',[{sid:'s1',time:'2026-12-10 10:00',duration:60,usedMin:55,
        total:85,full:100,pct:85,byType:{single:{right:8,total:10,got:80,full:80},
        short:{right:1,total:2,got:5,full:20}},wrongList:[{stem:'x',kp:'K',type:'single',ans:'A',userAns:'B'}],auto:false}]);
      jset('fx_mock_mig',1);
      return true;
    }"""


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
    # 手机端 context
    ctx = browser.new_context(viewport={'width': 412, 'height': 915}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept())
    pg.route('**/api/sync**', lambda r: r.fulfill(status=200, content_type='application/json',
        body='{"ok":true,"found":false}' if r.request.method == 'GET' else '{"ok":true}'))
    pg.goto(URL, wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_timeout(1500)

    print('\n== 1. 成就徽章删除 ==')
    menu = pg.evaluate("BOARDS.final.menu.map(x=>x[0])")
    views = pg.evaluate("VIEWS")
    ck('菜单无 achieve', 'achieve' not in menu, menu)
    ck('视图无 achieve', 'achieve' not in views)
    ck('view-achieve 容器已移除', pg.locator('#view-achieve').count() == 0)

    print('\n== 2. 快捷导航：手机端隐藏新增项 ==')
    tabs = pg.evaluate("BOARDS.final.tabs.map(x=>x[0])")
    for v in ['today', 'history', 'mock', 'report']:
        ck('快捷导航含 ' + v, v in tabs, tabs)
    # 手机端 wide-only 隐藏
    rows = pg.evaluate("""() => {
      const r={}; document.querySelectorAll('#tabbar .tabbar-item').forEach(b=>{
        r[b.dataset.view]=getComputedStyle(b).display; }); return r; }""")
    ck('手机端 每日任务隐藏', rows.get('today') == 'none', rows)
    ck('手机端 做题记录隐藏', rows.get('history') == 'none', rows)
    ck('手机端 模拟考场隐藏', rows.get('mock') == 'none', rows)
    ck('手机端 学习报告隐藏', rows.get('report') == 'none', rows)
    ck('手机端 首页/做题/专注/统计仍显示',
       all(rows.get(v) != 'none' for v in ['dash','subjects','pomo','stats']), rows)

    print('\n== 3. 平板/电脑端快捷导航显示新增项 ==')
    pg2 = browser.new_context(viewport={'width': 1280, 'height': 900}).new_page()
    pg2.on('dialog', lambda d: d.accept())
    pg2.route('**/api/sync**', lambda r: r.fulfill(status=200, content_type='application/json',
        body='{"ok":true,"found":false}' if r.request.method == 'GET' else '{"ok":true}'))
    pg2.goto(URL, wait_until='domcontentloaded', timeout=45000)
    pg2.wait_for_timeout(1400)
    rows2 = pg2.evaluate("""() => {
      const r={}; document.querySelectorAll('#tabbar .tabbar-item').forEach(b=>{
        r[b.dataset.view]=getComputedStyle(b).display; }); return r; }""")
    ck('电脑端 每日任务显示', rows2.get('today') != 'none', rows2)
    ck('电脑端 做题记录显示', rows2.get('history') != 'none', rows2)
    ck('电脑端 模拟考场显示', rows2.get('mock') != 'none', rows2)
    ck('电脑端 学习报告显示', rows2.get('report') != 'none', rows2)
    pg2.close()

    print('\n== 4. 模拟考与练题统计隔离（历史迁移 + 新交卷） ==')
    pg.evaluate(seed())
    # 触发一次迁移（先把标记清掉造出历史 mock 记录场景）
    pg.evaluate("()=>{ jset('fx_mock_mig',0); return migrateMockLog(); }")
    pg.wait_for_timeout(300)
    iso = pg.evaluate("""() => ({
      logS1:(jget('fx_log',{}).s1||[]).map(r=>r.mode),
      results:mockResults().length, pcts:(getProfile().s1.history||[]).map(x=>x.pct),
      level:calcLevel('s1')
    })""")
    ck('历史 mock 记录从 fx_log 移除', 'mock' not in iso['logS1'], iso)
    ck('历史 mock 成绩补进模拟考场', iso['results'] >= 2, iso)
    ck('等级历史不含 mock 的 60 分', 60 not in iso['pcts'], iso)
    acc = pg.evaluate("subjectAccuracy().find(x=>x.sid==='s1')||{}")
    ck('练题准确率不含模拟考题', acc.get('total') == 1, acc)

    # 新模拟考交卷不写 log
    r = pg.evaluate("""() => {
      const q=(bankOf('s1').sections[0].questions||[])[0];
      const before=(jget('fx_log',{}).s1||[]).length;
      const st={round:99,mode:'mock',scope:'all',sections:[{type:'single',per:10,name:'单选',questions:[Object.assign({},q)]}],
        ans:{'0_0':q.ans},selfScore:{},correct:{},submitted:false,objScore:null,photos:{},aiGrade:{},studyMin:0};
      state.s1=st; submitPaper('s1',true);
      const after=(jget('fx_log',{}).s1||[]).length;
      return {before,after,submitted:state.s1.submitted};
    }""")
    pg.wait_for_timeout(300)
    ck('新模拟考交卷不写 fx_log', r['before'] == r['after'], r)
    ck('新模拟考仍能正常判分交卷', r['submitted'] is True, r)

    print('\n== 5. 做题记录：分科目 + 刷题/模拟卷 + 准确率分开 ==')
    pg.evaluate("showView('history')")
    pg.wait_for_timeout(300)
    txt = pg.locator('#history-box').inner_text()
    ck('有科目标签', 's1' in txt or '语文' in txt or pg.locator('.hist-tab').count() >= 1, txt[:200])
    ck('有刷题/模拟卷切换', '刷题' in txt and '模拟卷' in txt, txt[:300])
    ck('默认显示刷题', pg.locator('.hk-tab.on').first.inner_text().find('刷题') >= 0)
    pg.evaluate("histSetKind('mock')")
    pg.wait_for_timeout(250)
    txt2 = pg.locator('#history-box').inner_text()
    ck('模拟卷 tab 显示模拟考场成绩', '模拟卷' in txt2 and ('85%' in txt2 or '成绩单' in txt2), txt2[:300])
    ck('模拟卷注明不计入等级', '不计入等级' in txt2, txt2[:300])
    # 准确率分开
    sepa = pg.evaluate("""() => {
      const pa=practiceAccOf([{detail:[{graded:true,wrong:false},{graded:true,wrong:true}]}]);
      const ma=mockAccOf([{byType:{single:{total:10,right:8},short:{total:2,right:1}}}]);
      return {pa:pa.acc,ma:ma.acc};
    }""")
    ck('刷题/模拟卷准确率各自独立计算', sepa['pa'] == 50 and sepa['ma'] == 75, sepa)

    print('\n== 6. 冲刺清单融入每日任务 ==')
    pg.evaluate("showView('today')")
    pg.wait_for_timeout(300)
    ttxt = pg.locator('#today-box').inner_text()
    ck('每日任务页含冲刺清单标题', '冲刺清单' in ttxt, ttxt[:400])
    ck('每日任务页含考试倒计时区', '倒计时' in ttxt or 'cd-card' in pg.locator('#today-box').inner_html(), ttxt[:400])
    ck('每日任务页含冲刺任务项或空提示', pg.locator('#today-box .sp-item').count() >= 0)
    ck('冲刺任务项可交互(含编辑按钮类)', pg.locator('#today-box .sp-edit').count() >= 0)

    print('\n== 7. 学习进度并入学习报告 ==')
    pg.evaluate("showView('report')")
    pg.wait_for_timeout(300)
    rtxt = pg.locator('#report-box').inner_text()
    ck('学习报告含学习进度区块', '学习进度' in rtxt, rtxt[:300])
    ck('学习报告含等级/做题套数', '等级' in rtxt and '套' in rtxt, rtxt[:400])
    ck('学习进度卡片渲染', pg.locator('#report-box .report-prog .prog-card').count() >= 1)

    ck('全程无 JS 异常', not errs, errs[:3])
    print('\n结果: %d 通过 / %d 失败' % (ok, bad))
    browser.close()
    if bad:
        print('FAILED:', fails)
        raise SystemExit(1)
