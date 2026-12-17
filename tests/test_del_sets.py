from playwright.sync_api import sync_playwright
import json,base64,gzip,requests
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

PASS=FAIL=0
def ck(n,c,e=""):
    global PASS,FAIL
    if c: PASS+=1;print(f"  [OK] {n}")
    else: FAIL+=1;print(f"  [FAIL] {n} {e}")

UID='TESTDEL1'
with sync_playwright() as p:
    b=p.chromium.launch(headless=True); pg=b.new_page(viewport={'width':430,'height':900})
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.on("dialog",lambda d:d.accept())
    pg.goto(f'{BASE_URL}/?sharecode=5MCIOOJZOB&u={UID}',wait_until='networkidle'); pg.wait_for_timeout(1200)

    print("== 删除记录 ==")
    pg.evaluate("showView('history')"); pg.wait_for_timeout(300)
    # 先造两套记录（s1、s2 各一套）
    pg.evaluate("""()=>{
      ['s1','s2'].forEach(sid=>{
        const st=newPaper(sid,{mode:'level'});
        st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){st.ans[si+'_'+qi]=q.ans;st.correct[si+'_'+qi]=(qi%2===0);});});
        submitPaper(sid);
      });
      showView('history');
    }"""); pg.wait_for_timeout(800)
    n0=pg.evaluate("(()=>{const l=JSON.parse(localStorage.getItem('fx_log')||'{}');let n=0;Object.keys(l).forEach(k=>n+=(l[k]||[]).length);return n;})()")
    ck("初始有记录可删",n0>=2,f"n0={n0}")
    # v94: 做题记录按科目分组，默认显示当前科目的刷题记录
    cnt0=pg.locator('#history-box details.rec').count()
    # 用第一条真实记录测删除（点垃圾桶按钮）
    pg.locator('#history-box .rec-del').first.click(); pg.wait_for_timeout(600)
    n1=pg.evaluate("(()=>{const l=JSON.parse(localStorage.getItem('fx_log')||'{}');let n=0;Object.keys(l).forEach(k=>n+=(l[k]||[]).length);return n;})()")
    ck("删除后记录数-1",n1==n0-1,f"{n0}->{n1}")
    tom=pg.evaluate("JSON.parse(localStorage.getItem('fx_del_log')||'{}')")
    ck("墓碑已写入",len(tom)>=1,str(tom)[:120])
    # 当前科目列表不再显示已删记录（v94 分科展示，按当前视图计数）
    cnt=pg.locator('#history-box details.rec').count()
    ck("列表少了一条",cnt==cnt0-1,f"显示{cnt}条 vs 删除前{cnt0}条")

    print("== 云端墓碑同步 ==")
    # 等 pushSync 上传
    pg.wait_for_timeout(1500)
    r=requests.get(f'{BASE_URL}/api/sync?sharecode=5MCIOOJZOB&uid={UID}',timeout=10).json()
    cdata=r.get('data',{})
    clog=cdata.get('fx_log','')
    if isinstance(clog,str) and clog.startswith('b64:'):
        try: clog=json.loads(gzip.decompress(base64.b64decode(clog[4:])).decode())
        except Exception: clog=json.loads(base64.b64decode(clog[4:]).decode())
    cn=sum(len(v) for v in (clog or {}).values() if isinstance(v,list))
    ck("云端记录数同步为删除后数量",cn==n1,f"cloud={cn} local={n1}")
    cdel=cdata.get('fx_del_log','')
    if isinstance(cdel,str) and cdel.startswith('b64:'):
        try: cdel=json.loads(gzip.decompress(base64.b64decode(cdel[4:])).decode())
        except Exception: cdel=json.loads(base64.b64decode(cdel[4:]).decode())
    ck("云端保存了墓碑并集",isinstance(cdel,dict) and len(cdel)>=1,str(cdel)[:120])

    print("== 拉取不会把已删记录带回来 ==")
    pg.evaluate("pullSync(true)"); pg.wait_for_timeout(1200)
    n2=pg.evaluate("(()=>{const l=JSON.parse(localStorage.getItem('fx_log')||'{}');let n=0;Object.keys(l).forEach(k=>n+=(l[k]||[]).length);return n;})()")
    ck("拉取后记录数不变",n2==n1,f"{n1}->{n2}")

    print("== 今日练习记录（参考） ==")
    pg.evaluate("showView('subjects');switchSubject('s1');switchTab('s1','s1-exam')")
    pg.evaluate("""()=>{const st=state['s1'];st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){st.ans[si+'_'+qi]=q.ans;st.correct[si+'_'+qi]=true;});});}""")
    def sets_today():
        return pg.evaluate("(()=>{const d=JSON.parse(localStorage.getItem('fx_daily')||'{}');const t=new Date();const key=t.getFullYear()+'-'+String(t.getMonth()+1).padStart(2,'0')+'-'+String(t.getDate()).padStart(2,'0');return (d[key]&&d[key]['s1']||{}).sets||0;})()")
    sets_before=sets_today()
    pg.evaluate("submitPaper('s1')"); pg.wait_for_timeout(500)
    sets_after=sets_today()
    ck("交卷后今日套数+1",sets_after==sets_before+1,f"{sets_before}->{sets_after}")
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    txt=pg.inner_text('#today-box')
    ck("今日页练习记录显示做了套数",('做了 '+str(sets_after)+' 套') in txt,txt[:200])
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    ck("考试安排弹窗不再有题数/套数设置",pg.locator('#ex-goal-s1').count()==0 and pg.locator('#ex-sets-s1').count()==0)

    print("== 无报错 ==")
    ck("无JS错误",len(errs)==0,";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
