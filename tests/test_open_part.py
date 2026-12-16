import os
from playwright.sync_api import sync_playwright
BASE=os.environ.get('BASE_URL','http://127.0.0.1:3100')
ok=bad=0
def ck(n,c,e=''):
    global ok,bad
    if c: ok+=1; print('  OK',n)
    else: bad+=1; print('  XX',n,e)
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True,args=['--no-sandbox'])
    p=b.new_context().new_page(); errs=[]
    p.on('pageerror',lambda e: errs.append(str(e)))
    p.goto(BASE+'/',wait_until='domcontentloaded'); p.wait_for_timeout(400)
    p.fill('#auth-l-user','liaoqing'); p.fill('#auth-l-pass','root'); p.evaluate('authLogin()'); p.wait_for_timeout(1300)
    # 绕过开放题解锁
    p.evaluate("window._og=subjGateState; subjGateState=function(s){const g=window._og(s);g.unlocked=true;g.roundsDone=true;g.accOK=true;return g;}")
    # 清空历史板块状态，保证从「整体练」开始
    p.evaluate("['s1','s2','s3','s4'].forEach(s=>setOpenPart(s,'all'))")
    # 期望板块：s4=short/coding/comprehensive；s3=short/comprehensive；s2=short/coding；s1=short/think/comprehensive
    expect={'s4':['short','coding','comprehensive'],'s3':['short','comprehensive'],
            's2':['short','coding'],'s1':['short','think','comprehensive']}

    # --- s4 Python 板块按钮集合（含整体练）---
    p.evaluate("switchScope('s4','open')"); p.wait_for_timeout(400)
    btns=p.evaluate("Array.from(document.querySelectorAll('#paper-s4 .op-btn')).map(b=>b.getAttribute('onclick').match(/,'(\\w+)'\\)/)[1])")
    ck('Python板块按钮=整体+3板块', btns==['all']+expect['s4'], str(btns))
    label=p.evaluate("document.querySelector('#paper-s4 .paper-tip').innerText")
    ck('整体练文案', '整体练' in label, label)

    # --- 整体练组卷：应含 short+coding+comprehensive 三类，不含 blank/single ---
    types=p.evaluate("state['s4'].sections.map(s=>s.type)")
    # s4 无填空，整体练应含全部自评板块且不含选择
    ck('整体练组卷含3个开放板块', set(types)==set(expect['s4']), str(types))
    ck('整体练不含选择题', 'single' not in types and 'judge' not in types, str(types))

    # --- 按板块练：程序改错 short ---
    p.evaluate("switchOpenPart('s4','short')"); p.wait_for_timeout(400)
    types=p.evaluate("state['s4'].sections.map(s=>s.type)")
    ck('板块练只有short', types==['short'], str(types))
    n=p.evaluate("state['s4'].sections[0].questions.length")
    ck('单板块题量提到>=4', n>=4, 'n='+str(n))
    label=p.evaluate("document.querySelector('#paper-s4 .paper-tip').innerText")
    ck('板块练文案含板块名', '程序改错' in label, label)
    ck('板块状态持久化', p.evaluate("openPartOf('s4')")=='short')

    # --- 神经网络 s3：只有 short/comprehensive，无填空 ---
    p.evaluate("switchScope('s3','open')"); p.wait_for_timeout(300)
    btns=p.evaluate("Array.from(document.querySelectorAll('#paper-s3 .op-btn')).map(b=>b.getAttribute('onclick').match(/,'(\\w+)'\\)/)[1])")
    ck('神经网络板块=整体+简答+综合(无填空)', btns==['all']+expect['s3'], str(btns))

    # --- Spark s2：short/coding，无填空 ---
    p.evaluate("switchScope('s2','open')"); p.wait_for_timeout(300)
    btns=p.evaluate("Array.from(document.querySelectorAll('#paper-s2 .op-btn')).map(b=>b.getAttribute('onclick').match(/,'(\\w+)'\\)/)[1])")
    ck('Spark板块=整体+简答+编程(无填空)', btns==['all']+expect['s2'], str(btns))

    # --- 大数据 s1：short/think/comprehensive ---
    p.evaluate("switchScope('s1','open')"); p.wait_for_timeout(300)
    btns=p.evaluate("Array.from(document.querySelectorAll('#paper-s1 .op-btn')).map(b=>b.getAttribute('onclick').match(/,'(\\w+)'\\)/)[1])")
    ck('大数据板块=整体+简答+思考+综合', btns==['all']+expect['s1'], str(btns))

    # --- s2 点编程题板块，组卷只有 coding ---
    p.evaluate("switchOpenPart('s2','coding')"); p.wait_for_timeout(300)
    types=p.evaluate("state['s2'].sections.map(s=>s.type)")
    ck('Spark编程题板块练只有coding', types==['coding'], str(types))

    # --- 刷新后板块状态保持 ---
    p.reload(wait_until='domcontentloaded'); p.wait_for_timeout(1200)
    ck('刷新后s2板块保持coding', p.evaluate("openPartOf('s2')")=='coding', p.evaluate("openPartOf('s2')"))

    ck('无JS异常', not errs, str(errs[:3]))
    # 手机宽度下板块条可见
    p.set_viewport_size({'width':390,'height':844}); p.wait_for_timeout(300)
    p.evaluate("window._og=subjGateState; subjGateState=function(s){const g=window._og(s);g.unlocked=true;g.roundsDone=true;g.accOK=true;return g;}")
    p.evaluate("setOpenPart('s4','all')")
    p.evaluate("jumpScope('s4','open')"); p.wait_for_timeout(400)
    vis=p.evaluate("(()=>{const e=document.querySelector('#paper-s4 .open-part-switch');const r=e&&e.getBoundingClientRect();return !!(r&&r.height>0)})()")
    ck('手机端板块条可见', vis)
    p.screenshot(path='/tmp/part_mobile.png')
    b.close()
print('\n通过',ok,'失败',bad)
