import glob,os
from playwright.sync_api import sync_playwright
BASE=os.environ.get('BASE_URL','http://127.0.0.1:3100')
ok=bad=0
def ck(n,c,e=''):
    global ok,bad
    if c: ok+=1; print('  OK',n)
    else: bad+=1; print('  XX',n,e)

with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True,args=['--no-sandbox'])
    ctx=b.new_context()
    p=ctx.new_page(); errs=[]
    p.on('pageerror',lambda e: errs.append(str(e)))
    p.goto(BASE+'/',wait_until='domcontentloaded'); p.wait_for_timeout(500)
    p.fill('#auth-l-user','liaoqing'); p.fill('#auth-l-pass','root'); p.evaluate('authLogin()'); p.wait_for_timeout(1500)

    # 注入一条含 2 道未评分开放题 + 1 道客观题的记录
    p.evaluate("""(()=>{
      const rec={round:9, mode:'level', scope:'open', time:'2026-12-16 10:00:00',
        obj:0, total:0, full:10, studyMin:2,
        detail:[
          {key:'0_0',stem:'开放题甲：简述大数据4V特征',options:[],type:'short',per:5,ans:'',explain:'要点...',kp:'概念',src:'测试',userAns:'我的回答甲',selfScore:undefined,graded:false,wrong:false},
          {key:'0_1',stem:'开放题乙：简述Spark特点',options:[],type:'short',per:5,ans:'',explain:'要点...',kp:'Spark',src:'测试',userAns:'我的回答乙',selfScore:undefined,graded:false,wrong:false}
        ]};
      const log=jget('fx_log',{}); log.s1=[rec]; jset('fx_log',log); try{window.__fxDirty=true;}catch(e){}
      showView('history');
    })()""")
    p.wait_for_timeout(500)
    # 展开第一条记录
    p.evaluate("document.querySelector('.hist-list details.rec').open=true")
    p.wait_for_timeout(300)

    cnt=p.evaluate("document.querySelectorAll('#history-box .selfscore').length")
    ck('做题记录里出现2个自评框', cnt==2, 'cnt='+str(cnt))
    ck('本套未评分提示出现', p.evaluate("document.querySelector('#history-box').innerText.includes('未评分')"))

    # 给第1题满分：input onchange
    p.evaluate("""(()=>{const inp=document.querySelector('#history-box input[data-recself=\"0\"]'); inp.value='5'; inp.dispatchEvent(new Event('change',{bubbles:true}));})()""")
    p.wait_for_timeout(400)
    st1=p.evaluate("(()=>{const r=jget('fx_log',{}).s1[0];return {ss:r.detail[0].selfScore,graded:r.detail[0].graded,total:r.total}})()")
    ck('自评写回记录 selfScore=5', st1['ss']==5, str(st1))
    ck('该题变已评分 graded=true', st1['graded']==True, str(st1))
    ck('总分重算为5', st1['total']==5, str(st1))

    # 给第2题 2分（ Half）
    p.evaluate("""(()=>{const inps=document.querySelectorAll('#history-box input[data-recself=\"1\"]'); if(inps[0]){inps[0].value='2';inps[0].dispatchEvent(new Event('change',{bubbles:true}));}})()""")
    p.wait_for_timeout(400)
    st2=p.evaluate("(()=>{const r=jget('fx_log',{}).s1[0];return {ss:r.detail[1].selfScore,total:r.total,wrong:r.detail[1].wrong}})()")
    ck('第2题 selfScore=2', st2['ss']==2, str(st2))
    ck('总分重算为7', st2['total']==7, str(st2))
    ck('2<5 判错', st2['wrong']==True, str(st2))

    # 清除第2题（应回到未评分、总分回退到5）
    p.evaluate("""(()=>{const inp=document.querySelector('#history-box input[data-recself="1"]'); const box=inp&&inp.closest('.selfscore'); const b=box&&box.querySelector('button.ghost'); if(b) b.click();})()""")
    p.wait_for_timeout(400)
    st3=p.evaluate("(()=>{const r=jget('fx_log',{}).s1[0];return {ss:r.detail[0].selfScore,ss2:r.detail[1].selfScore,total:r.total}})()")
    ck('清除后第2题无分', st3['ss2'] is None or st3['ss2']=='', str(st3))
    ck('清除后总分回退到5', st3['total']==5, str(st3))

    # 刷新验证持久化（localStorage）
    p.reload(wait_until='domcontentloaded'); p.wait_for_timeout(1200)
    p.evaluate("showView('history')"); p.wait_for_timeout(400)
    pers=p.evaluate("(()=>{const r=jget('fx_log',{}).s1[0];return {ss:r.detail[0].selfScore,total:r.total}})()")
    ck('刷新后分数持久化', pers['ss']==5 and pers['total']==5, str(pers))

    ck('无JS异常', not errs, str(errs[:3]))
    ctx.close(); b.close()
print('\n通过',ok,'失败',bad)
