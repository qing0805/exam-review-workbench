# -*- coding: utf-8 -*-
"""题干/解析排版：小问 (1)(2) 各占一行；代码块保留换行缩进；原题查看也同步整理。"""
import os, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3000')
ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


RAW = (
    '1. (14 分) HDFS 上的 /book/price.txt 每行依次为 书号、书名和单价(元)，字段之间用空格分隔。\n'
    '示例如下：\n'
    '1001 计算机系统 139.0\n'
    '1005 Hadoop 109.0\n'
    '请用 Spark Streaming 完成下列任务：\n'
    '（1）读取流数据，每条记录拆成 (书号, 单价) 并输出前 3 条（4 分）；'
    '（2）按书号创建键值对，保留最新一次价格（4 分）；'
    '（3）关联价格表并统计总批金额（3 分）；'
    '（4）把结果写入 HDFS（3 分）。\n'
    '参考代码如下：\n'
    'import org.apache.spark.streaming._\n'
    'val ssc = new StreamingContext(sc, Seconds(10))\n'
    'val lines = ssc.textFileStream("/book/orders")\n'
    'val pair = lines.flatMap(_.split(" ")).map(x => (x, 1))\n'
    'pair.foreachRDD(rdd => rdd.saveAsTextFile("/out"))\n'
    'ssc.start()\n'
    'ssc.awaitTermination()'
)

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 430, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(BASE + '/?sharecode=5MCIOOJZOB&u=TESTSTEM' + str(int(time.time()))[-5:], wait_until='domcontentloaded')
    pg.wait_for_timeout(1200)

    print('\n== 1. 题干排版函数：小问一行一个 + 代码块 ==')
    info = pg.evaluate("""(raw) => {
      const box=document.createElement('div'); box.className='stem'; box.innerHTML=richTextHTML(raw);
      document.body.appendChild(box);
      const subs=Array.from(box.querySelectorAll('.stem-sub')).map(x=>x.textContent.trim());
      const pres=Array.from(box.querySelectorAll('pre')).map(x=>({t:x.textContent,bg:getComputedStyle(x).backgroundColor}));
      const subDisp=box.querySelector('.stem-sub')?getComputedStyle(box.querySelector('.stem-sub')).display:'';
      const out={subs,pres,subDisp,html:box.innerHTML}; box.remove(); return out;
    }""", RAW)
    ck('（1）（2）（3）（4）各自单独成行', len(info['subs']) == 4 and all(x.startswith(('（1）','（2）','（3）','（4）')) for x in info['subs']), info['subs'])
    ck('小问为块级独立行显示', info['subDisp'] == 'block', info['subDisp'])
    ck('程序代码收进 <pre> 代码块', len(info['pres']) == 1 and 'import org.apache.spark' in info['pres'][0]['t'], info['pres'])
    ck('代码块保留换行和缩进', '\n' in info['pres'][0]['t'] and 'val ssc = new StreamingContext' in info['pres'][0]['t'], info['pres'][0]['t'][:120] if info['pres'] else '')
    ck('代码块深色底', info['pres'][0]['bg'] == 'rgb(15, 23, 42)', info['pres'][0] if info['pres'] else '')

    print('\n== 2. 单段内联小问也拆行（SQL 题那种） ==')
    inline = pg.evaluate("""() => {
      const raw='现有三张表：student(sid,sname)、dept(dept_id,dname)。请写出 SQL：（1）查询每个学生的姓名与院系名；（2）将结果写入新表 student_score。';
      const box=document.createElement('div'); box.innerHTML=richTextHTML(raw);
      const subs=Array.from(box.querySelectorAll('.stem-sub')).map(x=>x.textContent.trim());
      return {n:subs.length,subs, text:box.textContent};
    }""")
    ck('内联（1）（2）被拆成两行', inline['n'] == 2 and inline['subs'][0].startswith('（1）') and inline['subs'][1].startswith('（2）'), inline)
    ck('拆分后文字未丢失', '查询每个学生' in inline['text'] and '写入新表' in inline['text'])

    print('\n== 3. 已有 HTML 标签 / 代码块不被破坏 ==')
    keep = pg.evaluate("""() => {
      const raw='<code>m.floor=3</code> 能否编译？<br/>（1）<code>m.floor=3</code> 能否编译？<br/>（2）<code>m.stride=4</code> 能否执行？<pre><code>def f(n):\\n    return n+1</code></pre>';
      const box=document.createElement('div'); box.className='stem'; box.innerHTML=richTextHTML(raw);
      return {subs:box.querySelectorAll('.stem-sub').length, codes:box.querySelectorAll('code').length, pre:box.querySelectorAll('pre').length, html:box.innerHTML};
    }""")
    ck('已有 <br/> + 行内 <code> 保留', keep['subs'] == 2 and keep['codes'] >= 3 and keep['pre'] == 1, keep)
    ck('已有 <pre> 不被二次转义', 'def f(n):' in keep['html'] and 'return n+1' in keep['html'], keep['html'][-160:])

    print('\n== 4. 原题查看页同步应用排版 ==')
    pg.evaluate("showView('subjects');switchSubject('s1');switchTab('s1','s1-original');renderOriginalBank('s1')")
    pg.wait_for_timeout(300)
    orig = pg.evaluate("""() => {
      const box=document.getElementById('originalBox-s1');
      const subs=Array.from(box.querySelectorAll('.orig-q .stem-sub')).map(x=>x.textContent.trim());
      const cs=subs.length?getComputedStyle(box.querySelector('.orig-q .stem-sub')):null;
      return {n:subs.length, first:subs[0]||'', display:cs?cs.display:'', boxText:box.textContent.slice(0,4000)};
    }""")
    ck('原题查看里的小问也各占一行', orig['n'] >= 2 and orig['display'] == 'block', orig)
    ck('原题查看仍正常显示题目', 'SQL' in orig['boxText'] or '查询' in orig['boxText'], orig['boxText'])

    pg.evaluate("switchSubject('s4');switchTab('s4','s4-original');renderOriginalBank('s4')")
    pg.wait_for_timeout(250)
    orig4 = pg.evaluate("""() => {
      const pres=Array.from(document.querySelectorAll('#originalBox-s4 .orig-q .stem pre'));
      const pre=pres.find(x=>x.textContent.includes('def clean_city'))||pres[0]||null;
      return {has:!!pres.length, bg:pre?getComputedStyle(pre).backgroundColor:'', text:pre?pre.textContent.slice(0,60):''};
    }""")
    ck('原题查看的代码块仍为深色代码块', orig4['has'] and orig4['bg'] == 'rgb(15, 23, 42)', orig4)

    print('\n== 5. 做题页题干同样排版 ==')
    qpage = pg.evaluate("""() => {
      const raw='（1）第一问内容\\n（2）第二问内容\\nimport os\\nprint(1)';
      const q={stem:raw,kp:'测试',type:'short',subjective:true,origin:'original'};
      const box=document.createElement('div'); box.innerHTML=stemHTML(q);
      return {subs:box.querySelectorAll('.stem-sub').length, pre:box.querySelectorAll('pre').length, html:box.innerHTML};
    }""")
    ck('做题页 stemHTML 输出分行小问与代码块', qpage['subs'] == 2 and qpage['pre'] == 1, qpage)

    ck('全程无 JS 异常', not errs, errs[:3])
    print('\n结果: %d 通过 / %d 失败' % (ok, bad))
    b.close()
    if bad:
        raise SystemExit(1)
