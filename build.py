# -*- coding: utf-8 -*-
"""构建单页网站：src/（前端源码 + 题库 + 模板） -> dist/（可直接部署的站点）。

用法：python build.py
环境变量：
  SHARECODE  分享码，默认 5MCIOOJZOB（页面、SW、manifest 会一起替换）
  SW_CACHE   Service Worker 缓存名，如 qing-fx-v25（改版时手动 +1）
"""
import json, os, re, shutil
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
DIST = os.path.join(ROOT, "dist")
SHARECODE = os.environ.get("SHARECODE", "5MCIOOJZOB")
SW_CACHE = os.environ.get("SW_CACHE", "").strip()
OLD = os.path.join(SRC, "templates", "期末复习总站.html")

old = open(OLD, encoding="utf-8").read()
soup = BeautifulSoup(old, "html.parser")
review = {}
for sid in ("s1","s2","s3"):
    panel = soup.find("div", id=f"{sid}-review")
    review[sid] = panel.decode_contents() if panel else "<p>内容缺失</p>"

# s4 Python 程序设计：内置复习大纲（源自资料库的知识点速记与考试题型说明）
review["s4"] = """
<div class="rev-block"><h3>一、考试题型（总分100）</h3>
<p><b>第一部分 理论知识（40分）</b>：单选20×1 + 填空5×2 + 判断10×1。</p>
<p><b>第二部分 编程开发（60分）</b>：程序改错2×10 + 程序开发2×10 + 综合题1×20。改错要写出错误行号、指出错误并改正；编程/综合题把代码与运行结果截图或整理进 Word 提交。</p></div>
<div class="rev-block"><h3>二、核心知识点速记（函数 · 循环 · 异常处理）</h3>
<table><thead><tr><th>知识点</th><th>要点</th></tr></thead><tbody>
<tr><td>定义函数</td><td>def 函数名(形参): ...；必须先定义后调用</td></tr>
<tr><td>形参与实参</td><td>定义时括号内是形参（局部有效）；调用时传入的是实参</td></tr>
<tr><td>参数顺序</td><td>必备参数在前、默认参数在后；个数与顺序须一致</td></tr>
<tr><td>默认参数</td><td>形参名=默认值（如 None）；调用时可省略</td></tr>
<tr><td>可变参数</td><td>*args 可接收任意个实参，含 0 个</td></tr>
<tr><td>return</td><td>返回值并结束函数；结果需 print 才能显示</td></tr>
<tr><td>print</td><td>打印输出；一次打印不会"一直执行"</td></tr>
<tr><td>break / continue / pass</td><td>break 终止所在循环；continue 跳过本次剩余代码进入下一轮；pass 空语句占位不打断执行</td></tr>
<tr><td>while / for / range</td><td>while 条件为 True 时重复；while True 无限循环；range(a,b) 含头不含尾</td></tr>
<tr><td>try / except / finally</td><td>异常由 except 捕获；finally 无论是否异常都执行</td></tr>
</tbody></table></div>
<div class="rev-block"><h3>三、数据类型与运算高频考点</h3>
<table><thead><tr><th>主题</th><th>要点</th></tr></thead><tbody>
<tr><td>集合</td><td>无序不重复；- 差集、& 交集、| 并集；add() 加单个；无索引、无 index()</td></tr>
<tr><td>字典</td><td>键:值，用 {} 定义；dict[key] 取值；键须唯一且可哈希（不能是列表）</td></tr>
<tr><td>列表 / 元组</td><td>列表可变（[]），元组不可变（()）；单元素元组要写 (5,)；pop(i) 按下标删、sort() 原地升序</td></tr>
<tr><td>字符串</td><td>不可变；upper()/strip()/split()/replace() 均返回新串；切片含头不含尾；f-string 格式化</td></tr>
<tr><td>运算符</td><td>/ 真除、// 整除、% 取余、** 幂；先乘除后加减；== 判等、= 赋值</td></tr>
<tr><td>input()</td><td>返回值一律是字符串；数值运算需 int()/float() 转换</td></tr>
</tbody></table></div>
<div class="rev-block"><h3>四、编程题参考资源</h3>
<p>配套《Python程序设计练习与参考答案》含 16 道基础编程题 + 4 道综合题的参考代码与运行结果（已在 Python 3.11 + NumPy 1.26 + Pandas 2.2 实测）。综合题统一使用 np.random.seed(123)（第3、4题用 seed(42)）保证结果可复现。逐题代码与输出见各题解析。</p></div>
"""

data = json.load(open(os.path.join(SRC, "data_tier.json"), encoding="utf-8"))
bank_js = json.dumps(data["bank"],ensure_ascii=False).replace("</","<\\/")
vg_js = json.dumps(data["vg"],ensure_ascii=False).replace("</","<\\/")
cl_js = json.dumps(data["cl"],ensure_ascii=False)

CFG = {
 "s1":[{"type":"single","name":"单项选择题","count":20,"per":1},{"type":"multiple","name":"多项选择题","count":10,"per":2},
       {"type":"short","name":"简答题","count":4,"per":4},{"type":"think","name":"思考题","count":2,"per":10},
       {"type":"comprehensive","name":"综合题（编程）","count":2,"per":12}],
 "s2":[{"type":"single","name":"单选题","count":14,"per":2},{"type":"blank","name":"填空题","count":6,"per":2},
       {"type":"judge","name":"判断题","count":6,"per":1},{"type":"short","name":"简答题","count":5,"per":8},
       {"type":"coding","name":"编程题","count":1,"per":14}],
 "s3":[{"type":"single","name":"单选题","count":20,"per":1},{"type":"blank","name":"填空题","count":10,"per":2},
       {"type":"judge","name":"判断题","count":10,"per":1},{"type":"short","name":"简答题","count":4,"per":5},
       {"type":"comprehensive","name":"综合题（编程）","count":3,"per":10}],
 "s4":[{"type":"single","name":"单项选择题","count":20,"per":2},{"type":"multiple","name":"多项选择题","count":6,"per":4},
       {"type":"judge","name":"判断题","count":15,"per":2},{"type":"short","name":"程序改错题","count":2,"per":10},
       {"type":"coding","name":"程序设计题","count":3,"per":10},{"type":"comprehensive","name":"综合应用题","count":1,"per":20}],
}
cfg_js=json.dumps(CFG,ensure_ascii=False)

js=open(os.path.join(SRC, "site.js"), encoding="utf-8").read()
review_seed_js = json.dumps(review, ensure_ascii=False).replace("</","<\\/")
js=(js.replace("__BANK__",bank_js).replace("__CFG__",cfg_js).replace("__VG__",vg_js).replace("__CL__",cl_js))
js = "const reviewSeed = "+review_seed_js+";\n"+js

# 复用原站复习资料的基础内容样式（去掉外层布局相关）
base_css = soup.find("style").get_text()

CSS = r"""
/* ===== 小程序式外壳 ===== */
.workspace,.main-view{display:block}
.side-head,.side-foot{display:none}
:root{--app:#4f46e5;--app2:#7c3aed;--ink:#1f2733;--sub:#667085;--line:#eceef4;--bg:#f2f4f9;--card:#fff;
  --c1:#2563eb;--c1l:#eff4ff;--c2:#ea580c;--c2l:#fff4ed;--c3:#7c3aed;--c3l:#f5f0ff;--c4:#059669;--c4l:#ecfdf5;
  --ok:#16a34a;--okl:#eafbf0;--shadow:0 2px 14px rgba(31,39,51,.06);}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
html,body{height:100%}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  background:#e9ecf3;color:var(--ink);line-height:1.7;font-size:15px;overscroll-behavior-y:none}
/* 手机外框：桌面居中，移动端满屏 */
.app{position:relative;max-width:520px;min-height:100vh;margin:0 auto;background:var(--bg);
  box-shadow:0 0 40px rgba(31,39,51,.12);padding-bottom:78px;overflow:hidden}
@media(max-width:560px){.app{box-shadow:none;max-width:100%}}
/* 电脑端适配：宽屏放宽容器、内容多列，顶栏与导航横向铺开 */
@media(min-width:900px){
  body{background:#eef1f7}
  .app{max-width:960px;border-radius:20px;margin:18px auto;padding-bottom:24px;overflow:visible}
  .topbar{border-radius:20px 20px 0 0;padding:18px 28px}
  .tb-title{font-size:23px}
  .view{padding:24px 28px 30px}
  .pg-head h2{font-size:22px}
  .dash-cards{grid-template-columns:repeat(4,1fr);gap:16px}
  .dc-num{font-size:34px}
  .grid2{grid-template-columns:1fr 1fr;gap:16px}
  .card{padding:20px;border-radius:18px}
  .chart-card{min-height:260px}
  /* 桌面端底部导航改成顶部居中横条 */
  .tabbar{position:sticky;top:0;bottom:auto;left:auto;transform:none;max-width:960px;width:100%;
    border-radius:0 0 16px 16px;border-top:none;border-bottom:1px solid var(--line);
    padding:10px 4px;box-shadow:0 3px 16px rgba(31,39,51,.06);z-index:25}
  .tabbar-item{flex-direction:row;gap:8px;padding:10px 0;font-size:14px}
  .tabbar-item .ti-ico{font-size:18px}
}
@media(min-width:620px) and (max-width:899px){
  .app{max-width:100%;border-radius:0;overflow:visible}
  .dash-cards{grid-template-columns:repeat(4,1fr)}
}

/* 顶栏 */
.topbar{position:sticky;top:0;z-index:30;background:linear-gradient(120deg,#4f46e5,#6d5ce7 55%,#7c3aed);
  color:#fff;padding:calc(env(safe-area-inset-top) + 14px) 18px 14px;box-shadow:0 4px 18px rgba(79,70,229,.28)}
.tb-row{display:flex;align-items:center;justify-content:space-between;gap:10px}
.tb-left{flex:1;min-width:0}
.tb-title{font-size:20px;font-weight:800;letter-spacing:.5px;display:flex;align-items:center;gap:9px;white-space:nowrap}
.tb-title #page-title{overflow:hidden;text-overflow:ellipsis;display:block}
.tb-title .dot{width:9px;height:9px;background:#fbbf24;border-radius:50%;box-shadow:0 0 0 4px rgba(251,191,36,.25);flex-shrink:0}
.tb-sub{font-size:11px;opacity:.85;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tb-right{display:flex;align-items:center;gap:8px;flex-shrink:0}
.tb-exam{font-size:11px;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.3);
  padding:5px 10px;border-radius:20px;white-space:nowrap;max-width:150px;overflow:hidden;text-overflow:ellipsis}
/* 三条杠按钮 */
.menu-btn{width:40px;height:40px;border:none;border-radius:12px;background:rgba(255,255,255,.18);
  cursor:pointer;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;transition:.2s}
.menu-btn:active{background:rgba(255,255,255,.32);transform:scale(.94)}
.menu-btn i{display:block;width:19px;height:2.5px;background:#fff;border-radius:3px;transition:.28s}
.menu-wrap.open .menu-btn i:nth-child(1){transform:translateY(7.5px) rotate(45deg)}
.menu-wrap.open .menu-btn i:nth-child(2){opacity:0}
.menu-wrap.open .menu-btn i:nth-child(3){transform:translateY(-7.5px) rotate(-45deg)}
/* 下拉菜单 */
.menu-mask{position:fixed;inset:0;background:rgba(15,23,42,.42);z-index:38;opacity:0;pointer-events:none;transition:.25s;backdrop-filter:blur(2px)}
.menu-wrap.open .menu-mask{opacity:1;pointer-events:auto}
.menu-panel{position:absolute;top:0;right:0;left:0;z-index:40;background:linear-gradient(160deg,#4f46e5,#7c3aed);
  color:#fff;padding:calc(env(safe-area-inset-top) + 68px) 16px 20px;border-radius:0 0 22px 22px;
  transform:translateY(-115%);transition:transform .32s cubic-bezier(.2,.8,.2,1);box-shadow:0 14px 34px rgba(79,70,229,.35)}
.menu-wrap.open .menu-panel{transform:translateY(0)}
.menu-hint{font-size:11px;opacity:.8;margin:2px 4px 12px}
.menu-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.menu-item{border:none;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:14px;
  padding:13px 4px 11px;color:#fff;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:5px;transition:.18s}
.menu-item:active{transform:scale(.93);background:rgba(255,255,255,.26)}
.menu-item.active{background:rgba(255,255,255,.92);color:#4f46e5;border-color:#fff}
.menu-item .mi-ico{font-size:22px;line-height:1}
.menu-item .mi-txt{font-size:11px;font-weight:700;white-space:nowrap}
.menu-item .mi-badge{min-width:17px;height:17px;background:#fb7185;color:#fff;border-radius:9px;font-size:10px;
  padding:0 4px;display:flex;align-items:center;justify-content:center;position:absolute;transform:translate(22px,-12px)}

/* 内容区 */
.view{display:none;padding:16px 14px 20px;animation:fade .28s}
.view.on{display:block}
@keyframes fade{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.pg-head{display:flex;align-items:baseline;justify-content:space-between;margin:2px 2px 14px}
.pg-head h2{font-size:19px;font-weight:800}
.pg-head .pg-sub{font-size:11px;color:var(--sub)}
.sec-title{font-size:14px;font-weight:800;margin:18px 2px 10px;display:flex;align-items:center;gap:6px;color:#344054}
.sec-title:before{content:"";width:4px;height:15px;background:linear-gradient(var(--app),var(--app2));border-radius:3px}

/* 卡片 */
.card{background:var(--card);border-radius:16px;padding:16px;margin-bottom:12px;box-shadow:var(--shadow);border:1px solid var(--line)}
/* 复习资料内部样式（继承原站） */
.card h2{font-size:17px;margin-bottom:12px;padding-left:11px;border-left:4px solid var(--c1);line-height:1.4}
h3{font-size:15px;margin:16px 0 8px}h4{font-size:13px;margin:12px 0 6px;color:var(--sub)}
p{margin:7px 0}ul,ol{margin:7px 0 7px 20px}li{margin:4px 0}
table{width:100%;border-collapse:collapse;margin:10px 0;font-size:13px}
th,td{border:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top;word-break:break-word}
th{background:var(--c1l);color:#1e3a8a;font-weight:700}
tr:nth-child(even) td{background:#fafbfe}
.badge{display:inline-block;padding:1px 7px;border-radius:6px;font-size:11px;font-weight:700;background:var(--c1l);color:var(--c1);margin:0 2px}
.tip{background:#fffbeb;border-left:4px solid #f59e0b;padding:10px 12px;border-radius:8px;margin:10px 0;font-size:13px}
.note{background:var(--okl);border-left:4px solid var(--ok);padding:10px 12px;border-radius:8px;margin:10px 0;font-size:13px}
.warn{background:#fef2f2;border-left:4px solid #dc2626;padding:10px 12px;border-radius:8px;margin:10px 0;font-size:13px}
code{background:#f1f3f8;padding:1px 5px;border-radius:5px;font-family:"SFMono-Regular",Consolas,monospace;font-size:12px;color:#c026d3}
pre{background:#1e293b;color:#e2e8f0;padding:12px 14px;border-radius:10px;overflow-x:auto;margin:9px 0;font-size:12px;line-height:1.6}
pre code{background:none;color:inherit;padding:0}
.chip{display:inline-block;background:var(--ink);color:#fff;border-radius:6px;padding:1px 8px;font-size:11px;margin-right:5px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
@media(max-width:460px){.grid2{grid-template-columns:1fr}table{font-size:12px}th,td{padding:6px 6px}}

/* 总览：数据卡 */
.dash-cards{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-bottom:6px}
.dash-card{position:relative;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 15px;box-shadow:var(--shadow);overflow:hidden;transition:transform .15s}
.dash-card:active{transform:scale(.98)}
.dash-card:before{content:"";position:absolute;right:-22px;top:-22px;width:74px;height:74px;border-radius:50%;opacity:.10}
.dash-card .dc-ic{position:absolute;right:12px;top:12px;font-size:19px;opacity:.95;line-height:1}
.tone-exam:before{background:#f43f5e}.tone-task:before{background:#10b981}
.tone-paper:before{background:#3b82f6}.tone-acc:before{background:#8b5cf6}
.tone-exam .dc-num{color:#e11d48}.tone-task .dc-num{color:#059669}
.tone-paper .dc-num{color:#2563eb}.tone-acc .dc-num{color:#7c3aed}
.dc-label{font-size:12px;color:var(--sub);position:relative;z-index:1}
.dc-num{font-size:30px;font-weight:800;line-height:1.15;margin:6px 0 3px;position:relative;z-index:1}
.dc-num small{font-size:13px;font-weight:700;opacity:.72}
.dc-sub{font-size:11px;color:var(--sub);position:relative;z-index:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* 等级卡片（点击跳转） */
.level-row{display:flex;flex-direction:column;gap:10px}
.level-card{border:1px solid var(--line);border-radius:15px;padding:14px;background:var(--card);box-shadow:var(--shadow);
  border-left:4px solid var(--c1);cursor:pointer;transition:.18s;position:relative}
.level-card:active{transform:scale(.985)}
.level-card.t2{border-left-color:var(--c2)}.level-card.t3{border-left-color:var(--c3)}.level-card.t4{border-left-color:var(--c4)}
.lc-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.lc-name{font-weight:800;font-size:14px}
.lc-lv{font-size:12px;font-weight:800;color:#fff;padding:2px 9px;border-radius:12px;white-space:nowrap}
.lc-best{font-size:11px;color:var(--sub);margin-top:3px}
.lc-go{position:absolute;right:14px;bottom:14px;font-size:12px;font-weight:700;color:var(--app)}
/* 常用工具九宫格 */
.tool-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:9px;margin-bottom:6px}
.tool{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 6px 12px;box-shadow:var(--shadow);
  display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer;font-size:12px;font-weight:700;color:#344054;transition:.18s}
.tool:active{transform:scale(.94);background:var(--c1l)}
.tool-ic{font-size:24px;line-height:1}

/* 今日任务 */
.today-hero{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:#fff;border-radius:18px;padding:20px;box-shadow:0 8px 22px rgba(79,70,229,.28)}
.th-num{font-size:36px;font-weight:800;line-height:1} .th-num span{font-size:15px;opacity:.85;font-weight:600}
.th-label{font-size:12px;opacity:.9;margin-bottom:12px}
.th-bar{height:10px;background:rgba(255,255,255,.25);border-radius:8px;overflow:hidden}
.th-bar i{display:block;height:100%;background:linear-gradient(90deg,#fbbf24,#fde68a);border-radius:8px;transition:.4s}
.th-pct{text-align:right;font-size:12px;font-weight:700;margin-top:5px}
.today-advice{background:#eff6ff;border:1px solid #bfdbfe;border-radius:12px;padding:12px;margin:14px 0;font-size:13px;color:#1e40af}
.btn-row{display:flex;gap:9px;flex-wrap:wrap}
.btn{border:none;border-radius:11px;padding:10px 15px;font-weight:700;font-size:13px;cursor:pointer;transition:.18s}
.btn:active{transform:scale(.96)}
.btn-primary{background:linear-gradient(120deg,var(--app),var(--app2));color:#fff;flex:1}
.btn-ghost{background:#eef1f6;color:#475467}
.btn-change{background:#0ea5e9;color:#fff}
.btn-drill{background:#e11d48;color:#fff}
.btn:disabled{opacity:.45;cursor:not-allowed}

/* 分科练习：科目切换胶囊 + 资料/试卷切换 */
.subj-switch{display:flex;gap:7px;overflow-x:auto;padding:2px 2px 12px;scrollbar-width:none}
.subj-switch::-webkit-scrollbar{display:none}
.subj-btn{flex:0 0 auto;border:1px solid var(--line);background:var(--card);color:var(--sub);
  padding:8px 14px;border-radius:20px;font-weight:700;font-size:12px;cursor:pointer;transition:.18s;white-space:nowrap}
.subj-btn.active{background:linear-gradient(120deg,var(--app),var(--app2));color:#fff;border-color:transparent;box-shadow:0 4px 12px rgba(79,70,229,.25)}
.subject{display:none}.subject.active{display:block;animation:fade .25s}
.tabs{display:flex;gap:0;margin:2px 0 14px;background:var(--card);border-radius:12px;overflow:hidden;border:1px solid var(--line);box-shadow:var(--shadow)}
.tab{flex:1;text-align:center;padding:11px;cursor:pointer;font-weight:700;color:var(--sub);font-size:13px;transition:.2s;user-select:none}
.tab.active{color:#fff}
.tab.active.t1,.tab.active.c1{background:var(--c1)}
.tab.active.t2,.tab.active.c2{background:var(--c2)}
.tab.active.t3,.tab.active.c3{background:var(--c3)}
.tab.active.t4,.tab.active.c4{background:var(--c4)}
.tab-badge{background:#fff;color:#e11d48;border-radius:10px;padding:0 6px;font-size:10px;margin-left:3px}
.tab.active .tab-badge{background:#e11d48;color:#fff}
.panel{display:none}.panel.show{display:block;animation:fade .25s}

/* 进度 */
.prog-card{background:var(--card);border:1px solid var(--line);border-radius:15px;padding:15px;box-shadow:var(--shadow);margin-bottom:11px}
.pc-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.pc-head b{font-size:14px}
.lv-badge{font-size:11px;color:#fff;padding:2px 9px;border-radius:10px;font-weight:700}
.pc-stats{display:flex;gap:14px;font-size:12px;color:var(--sub);margin-bottom:10px}
.pc-stats b{color:var(--ink);font-size:14px}
.pc-spark{display:flex;align-items:flex-end;gap:4px;height:52px;margin-bottom:7px}
.pc-spark .sp{flex:1;background:linear-gradient(180deg,var(--app),#a5b4fc);border-radius:3px 3px 0 0;min-height:7px}
.pc-empty{color:var(--sub);font-size:12px;align-self:center}
.pc-next{font-size:11px;color:var(--sub);border-top:1px dashed var(--line);padding-top:7px}

/* 熟练度 */
.mastery-col{background:var(--card);border:1px solid var(--line);border-radius:15px;padding:15px;box-shadow:var(--shadow);margin-bottom:11px}
.mc-title{font-weight:800;font-size:14px;margin-bottom:11px;padding-bottom:8px;border-bottom:2px solid var(--c1)}
.mc-title.s2{border-color:var(--c2)}.mc-title.s3{border-color:var(--c3)}.mc-title.s4{border-color:var(--c4)}
.mc-empty{font-size:12px;color:var(--sub)}
.mkp{margin-bottom:10px}
.mkp-top{display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px}
.mkp-bar{height:7px;background:#eef1f6;border-radius:5px;overflow:hidden}
.mkp-bar i{display:block;height:100%;border-radius:5px}

/* 记录/错题 */
.summary{margin-bottom:12px;font-size:13px;color:var(--sub)}.summary b{color:var(--app);font-size:15px}
.hist-list,.wrong-list{display:flex;flex-direction:column;gap:9px}
.rec,.wi,.rw{border:1px solid var(--line);border-radius:11px;background:var(--card)}
.rec summary,.wi summary{padding:11px 13px;cursor:pointer;font-weight:600;font-size:13px;list-style:none;display:flex;gap:7px;align-items:center;flex-wrap:wrap}
.rec summary::-webkit-details-marker,.wi summary::-webkit-details-marker{display:none}
.badge.s1{background:var(--c1);color:#fff}.badge.s2{background:var(--c2);color:#fff}.badge.s3{background:var(--c3);color:#fff}.badge.s4{background:var(--c4);color:#fff}
.sc{color:var(--app);font-size:15px}.time{margin-left:auto;font-size:10px;color:var(--sub);font-weight:400}
.rec-body,.wi-body{padding:0 13px 13px}.rec-meta{font-size:11px;color:var(--sub);margin-bottom:7px}
.rw{padding:9px 11px;margin-bottom:7px;background:#fef2f2;font-size:12px}.rwmeta{font-size:10px;color:var(--sub);margin-top:4px}
.kp-cloud{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:14px}
.kpchip{border:1px solid #fecaca;background:#fef2f2;color:#b91c1c;border-radius:18px;padding:5px 11px;font-size:11px;cursor:pointer}
.kpchip:active{background:#fee2e2}
.wi-row{font-size:12px;padding:5px 0;border-bottom:1px dashed var(--line);line-height:1.6}
.wl{display:inline-block;min-width:58px;color:var(--sub);font-size:11px}.wi-ans{font-size:12px;padding:8px 0;line-height:1.7}
.empty{padding:36px 18px;text-align:center;color:var(--sub);background:var(--card);border:1px dashed var(--line);border-radius:14px;font-size:13px}

/* ===== 错题本：按科目分类 + 知识点记忆卡 ===== */
.w-stat{font-size:12px;color:var(--sub);margin-bottom:10px}
.w-stat b{color:var(--app);font-size:15px}.w-stat .red{color:#dc2626}.w-stat .red b{color:#dc2626}
.w-note{font-size:11px;color:#4338ca;background:#eef2ff;border:1px solid #e0e7ff;border-radius:9px;padding:9px 11px;margin-bottom:12px;line-height:1.7}
.w-note b{color:#b91c1c}
.w-scope{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:11px}
.w-scope button{border:1px solid var(--line);background:var(--card);color:var(--sub);border-radius:16px;padding:5px 11px;font-size:11px;font-weight:700;cursor:pointer}
.w-scope button.on{background:var(--app);border-color:var(--app);color:#fff}
.w-scope button.hot.on{background:#dc2626;border-color:#dc2626}
.w-tabs{display:flex;gap:6px;overflow-x:auto;margin-bottom:12px;padding-bottom:3px;-webkit-overflow-scrolling:touch}
.w-tab{flex:0 0 auto;border:1px solid var(--line);background:var(--card);color:var(--sub);border-radius:10px;padding:8px 12px;font-size:12px;font-weight:700;cursor:pointer;white-space:nowrap}
.w-tab.on{background:var(--app);border-color:var(--app);color:#fff}
.w-tab em{font-style:normal;opacity:.8;margin-left:3px;font-size:10px}
.w-list{display:flex;flex-direction:column;gap:12px}
.w-card{border:1px solid var(--line);border-left:4px solid var(--c1);border-radius:12px;background:var(--card);padding:12px 13px;box-shadow:var(--shadow)}
.w-card.hot{border-left-color:#dc2626;background:#fffafa}
.w-card.stubborn{border-left-color:#b91c1c;background:#fff5f5}
.w-kp-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.w-kp-name{font-size:14px;font-weight:800;line-height:1.5}
.w-cnt{flex:0 0 auto;font-size:11px;font-weight:800;border-radius:12px;padding:3px 9px;background:#f1f5f9;color:var(--sub)}
.w-cnt.red{background:#fee2e2;color:#b91c1c}.w-cnt.deep{background:#dc2626;color:#fff}
.w-src{font-size:11px;color:var(--sub);margin:5px 0 10px;line-height:1.6}
.w-memo{background:#f8fafc;border:1px dashed #cbd5e1;border-radius:9px;padding:9px 11px;margin-bottom:10px}
.w-memo-lb{font-size:11px;font-weight:800;color:var(--app);margin-bottom:5px}
.w-memo-tx{font-size:12px;line-height:1.75;color:#334155;word-break:break-word}
.w-memo-tx.hide{filter:blur(5px);opacity:.5;user-select:none;cursor:pointer}
.w-memo-tx .mm{margin-bottom:5px}.w-memo-tx .mm:last-child{margin-bottom:0}
.w-memo-tx .mm b{color:#b91c1c}
.w-hide{border:none;background:none;color:var(--app);font-size:11px;font-weight:800;cursor:pointer;padding:6px 0 0}
.w-qs{display:flex;flex-direction:column;gap:7px}
.w-q{border:1px solid var(--line);border-radius:9px;background:#fff;overflow:hidden}
.w-q.hot{border-color:#fca5a5;background:#fff6f6}
.w-q.stubborn{border-color:#dc2626;background:#fef2f2}
.w-q summary{padding:9px 10px;font-size:12px;cursor:pointer;list-style:none;display:flex;gap:7px;align-items:flex-start;line-height:1.55}
.w-q summary::-webkit-details-marker{display:none}
.w-tag{flex:0 0 auto;font-size:10px;font-weight:800;border-radius:8px;padding:2px 7px;background:#f1f5f9;color:var(--sub)}
.w-q.hot .w-tag{background:#fee2e2;color:#b91c1c}
.w-q.stubborn .w-tag{background:#dc2626;color:#fff}
.w-q-body{padding:2px 10px 10px;font-size:12px;line-height:1.75}
.w-q-body .wr{padding:4px 0;border-bottom:1px dashed var(--line)}
.w-q-body .wr:last-child{border-bottom:none}
.w-q-body .wr b{color:#dc2626}.w-q-body .wr .ok{color:var(--ok);font-weight:800}
/* 错题本：展开显示完整题干 + 选项（标出正确答案 / 你的作答） */
.w-q-body .w-q-full{max-height:none}
.w-q-stem{font-size:12.5px;line-height:1.75;color:var(--ink)}
.w-q-stem .stem-line,.w-q-stem .stem-sub{font-weight:600}
.w-opts{display:flex;flex-direction:column;gap:5px;margin:6px 0 4px}
.w-opt{display:flex;align-items:flex-start;gap:5px;flex-wrap:wrap;border:1px solid var(--line);border-radius:8px;padding:5px 8px;font-size:12px;line-height:1.6;background:#fff;color:var(--ink)}
.w-opt b{color:var(--sub);flex:0 0 auto}
.w-opt.correct{border-color:#86efac;background:#f0fdf4}
.w-opt.correct b{color:#15803d}
.w-opt.mine{border-color:#fca5a5;background:#fef2f2}
.w-opt.mine b{color:#b91c1c}
.w-opt-tag{font-size:10px;font-weight:800;border-radius:6px;padding:1px 6px;margin-left:auto;white-space:nowrap}
.w-opt-tag.ok{background:#dcfce7;color:#15803d}
.w-opt-tag.my{background:#fee2e2;color:#b91c1c}
.w-drill{width:100%;margin-top:10px;border:1px solid #fecaca;background:#fef2f2;color:#b91c1c;border-radius:9px;padding:9px;font-size:12px;font-weight:800;cursor:pointer}
.w-drill:active{background:#fee2e2}

/* ===== 做题记录：回看本套全部题目与当时的作答 ===== */
.hist-note{font-size:11px;color:#4338ca;background:#eef2ff;border:1px solid #e0e7ff;border-radius:9px;padding:9px 11px;margin-bottom:12px;line-height:1.7}
.hist-note b{color:#b91c1c}
.rec-sec{font-size:12px;font-weight:800;color:#b91c1c;margin:4px 0 7px}
.rec-allbtn{width:100%;margin-top:10px;border:1px solid #c7d2fe;background:#eef2ff;color:#4338ca;border-radius:9px;padding:9px;font-size:12px;font-weight:800;cursor:pointer}
.rec-allbtn:active{background:#e0e7ff}
.rec-all{margin-top:9px}
.rev-filters{display:flex;gap:6px;margin:10px 0 9px;flex-wrap:wrap}
.rev-fb{border:1px solid var(--line);background:#fff;color:var(--sub);border-radius:16px;padding:5px 11px;font-size:11px;font-weight:700;cursor:pointer}
.rev-fb.on{background:var(--app);border-color:var(--app);color:#fff}
.rec-w{margin-left:auto;font-size:10px;color:#dc2626;background:#fef2f2;border-radius:8px;padding:2px 7px}
.rec-del{border:none;background:transparent;font-size:14px;cursor:pointer;padding:2px 4px;border-radius:7px;line-height:1;opacity:.65}
.rec-del:hover{opacity:1;background:#fef2f2}
.ra-list{display:flex;flex-direction:column;gap:7px}
.ra{border:1px solid var(--line);border-left:3px solid #cbd5e1;border-radius:9px;background:#fff;padding:9px 10px;font-size:12px}
.ra.bad{border-left-color:#dc2626;background:#fff6f6}
.ra.ok{border-left-color:#16a34a;background:#f7fdf9}
.ra.un{border-left-color:#f59e0b;background:#fffbf3}
.ra-top{display:flex;align-items:center;gap:7px;margin-bottom:4px}
.ra-i{flex:0 0 auto;width:20px;height:20px;border-radius:6px;background:#eef1f6;color:var(--sub);font-size:11px;font-weight:800;text-align:center;line-height:20px}
.ra-st{font-size:11px;font-weight:800}
.ra.bad .ra-st{color:#dc2626}.ra.ok .ra-st{color:#16a34a}.ra.un .ra-st{color:#b45309}
.ra-kp{margin-left:auto;font-size:10px;color:var(--sub);background:#f1f5f9;border-radius:8px;padding:2px 7px}
.ra-stem{line-height:1.65;margin-bottom:4px}
.ra-opt{font-size:11px;color:var(--sub);line-height:1.6;margin-bottom:4px}
.ra-ans{line-height:1.6}.ra.bad .ra-ans b:first-child{color:#dc2626}
.ra-note{font-size:10.5px;color:#92400e;background:#fef3c7;border-radius:6px;padding:4px 8px;margin-top:5px;line-height:1.5}
.ra-meta{font-size:10px;color:var(--sub);margin-top:3px}
.ra-ex{margin-top:5px;font-size:11px}
.ra-ex summary{cursor:pointer;color:var(--app);font-weight:700;list-style:none}
.ra-ex summary::-webkit-details-marker{display:none}
.ra-ex>div{padding:6px 0 0;line-height:1.7;color:#334155}

/* 试卷工具条 */
.paper-toolbar{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:13px;margin-bottom:13px;box-shadow:var(--shadow)}
.paper-title{font-weight:800;font-size:15px}
.paper-tip{font-size:11px;color:var(--sub);font-weight:400;margin-top:2px}
.paper-btns{display:flex;gap:7px;flex-wrap:wrap;margin-top:11px}
.paper-btns .btn{flex:1;min-width:88px;text-align:center;padding:9px 8px;font-size:12px}
.opt{display:flex;align-items:flex-start;gap:9px;padding:9px 11px;border-radius:10px;cursor:pointer;transition:.15s;font-size:13px;margin:5px 0;background:#fafbfe;border:1px solid var(--line);word-break:break-word;overflow-wrap:anywhere}
.opt.checked{background:var(--c1l);border-color:var(--c1)}
.opt input{margin-top:4px;accent-color:var(--app);flex:0 0 auto}
.opt b{color:var(--app)}
.blank-input,.subj-input{width:100%;border:1px solid var(--line);border-radius:9px;padding:9px 11px;font-size:13px;font-family:inherit;margin-top:6px;background:#fff}
.subj-input{min-height:84px;resize:vertical;line-height:1.6}
.blank-input:focus,.subj-input:focus{outline:none;border-color:var(--app)}
.score-tag{float:right;font-size:11px;color:var(--sub);font-weight:400}
.locked{font-size:11px;color:#94a3b8;margin-top:7px;padding-top:6px;border-top:1px dashed var(--line)}
.chips{margin:4px 0 6px;display:flex;gap:5px;flex-wrap:wrap}
.chip{font-size:10px;padding:2px 7px;border-radius:20px;background:#f1f5f9;color:#64748b}
.chip.src{background:#eef2ff;color:#4f46e5}.chip.cl{background:#ecfdf5;color:#059669}.chip.vr{background:#fff7ed;color:#ea580c}.chip.shuf{background:#f0f9ff;color:#0369a1}
.selfscore{margin-top:9px;padding:10px 11px;background:#fffbeb;border-radius:10px;font-size:12px;display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.self-banner{background:#fff7ed;border:1px solid #fdba74;border-radius:12px;padding:10px 12px;margin-bottom:12px;font-size:12px;font-weight:700;color:#9a3412;display:flex;gap:8px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.self-banner .sb-btns{display:flex;gap:6px;flex-wrap:wrap}
.self-banner .btn{padding:6px 10px;font-size:12px;border-radius:9px}
.selfscore.need{background:#fef2f2;border:1px dashed #fca5a5}
.selfscore input{width:66px;border:1px solid #d7dbe4;border-radius:8px;padding:6px 8px;font-size:14px;font-weight:800;text-align:center;font-family:inherit}
.selfscore button{border:none;background:#fde68a;border-radius:8px;padding:6px 10px;cursor:pointer;font-size:12px;font-weight:700;font-family:inherit}
.selfscore button:active{transform:scale(.96)}
.selfscore .ss-step{background:#eef2ff;color:#3730a3;font-size:15px;padding:4px 10px;line-height:1.2}
.selfscore .ss-full{color:#6b7280;font-weight:700}
.selfscore .ss-quick.ghost{background:#f1f5f9;color:#475569}
.selfscore .ss-label{font-weight:800;color:#92400e}
.machine-mark{font-size:11px;font-weight:800;padding:2px 8px;border-radius:999px}
.machine-mark.ok{background:#dcfce7;color:#166534}
.machine-mark.no{background:#fee2e2;color:#991b1b}
.ai-grade-mark{font-size:11px;font-weight:800;padding:2px 9px;border-radius:999px;cursor:help}
.ai-grade-mark.ok{background:#ccfbf1;color:#0f766e}
.ai-grade-mark.low{background:#fef3c7;color:#b45309;border:1px dashed #f59e0b}
.q.flash{animation:qflash 1.4s ease}
@keyframes qflash{0%,100%{background:transparent}20%,60%{background:#fff7d6}}
.needtip{font-size:10px;color:#b91c1c;font-weight:700}
.right{color:var(--ok);font-weight:700;margin-left:7px}.wrong{color:#dc2626;font-weight:700;margin-left:7px}.ungraded{color:#b45309;font-weight:700;margin-left:7px}
.ansmeta{font-size:11px;color:#64748b;background:#f8fafc;padding:6px 9px;border-radius:6px;margin-bottom:6px}
details.ans{margin-top:8px;border-top:1px dashed var(--line);padding-top:8px}
details.ans summary{cursor:pointer;color:var(--app);font-weight:700;font-size:12px;list-style:none;user-select:none}
details.ans summary::-webkit-details-marker{display:none}
details.ans summary::before{content:"▸ ";transition:.2s;display:inline-block}
details.ans[open] summary::before{transform:rotate(90deg)}
details.ans .body{margin-top:8px;font-size:12px;color:var(--sub);background:#f8fafc;padding:9px 11px;border-radius:8px}
.sec-banner{background:linear-gradient(90deg,var(--c1l),transparent);padding:9px 12px;border-radius:9px;margin:16px 0 10px;font-weight:800;color:var(--c1);font-size:13px}

/* 原题查看：资料原题只读取览（不判分） */
.chip.kp{background:#fef3c7;color:#b45309}
.orig-head{background:linear-gradient(135deg,#eef2ff,#f5f0ff);border:1px solid #c7d2fe;border-radius:12px;padding:12px 14px;font-size:12.5px;color:var(--ink);line-height:1.7;margin-bottom:12px}
.orig-head span{color:var(--sub);font-size:11.5px}
details.orig-sec{background:var(--card);border:1px solid var(--line);border-radius:12px;margin-bottom:10px;overflow:hidden;box-shadow:var(--shadow)}
details.orig-sec>summary{cursor:pointer;padding:11px 13px;font-weight:800;color:var(--c1);font-size:13px;list-style:none;user-select:none;display:flex;justify-content:space-between;align-items:center;background:#fafbfe}
details.orig-sec>summary::-webkit-details-marker{display:none}
details.orig-sec>summary::before{content:"▸ ";transition:.2s;display:inline-block;margin-right:5px}
details.orig-sec[open]>summary::before{transform:rotate(90deg)}
.orig-toggle{font-size:10px;font-weight:500;color:#94a3b8}
.orig-q{padding:11px 13px;border-top:1px solid var(--line);font-size:13px}
.orig-q:first-of-type{border-top:none}
.orig-q .stem{font-weight:600;line-height:1.6;color:var(--ink);word-break:break-word}
.orig-opts{margin-top:7px;padding-left:4px}
.orig-opt{font-size:12.5px;color:#475569;line-height:1.85}
.orig-opt b{color:var(--app);display:inline-block;min-width:18px}
.orig-ans{font-size:12.5px;color:#0f766e;background:#ecfdf5;border-radius:7px;padding:6px 9px;margin-bottom:7px}
.orig-explain{line-height:1.7;word-break:break-word}
.orig-explain pre{background:#0f172a;color:#e2e8f0;padding:10px;border-radius:8px;overflow:auto;font-size:11.5px;white-space:pre-wrap;overflow-wrap:anywhere}
.orig-explain code{background:#f1f5f9;padding:1px 5px;border-radius:4px;font-size:11.5px}
.orig-explain pre code{background:none;padding:0;color:inherit}
/* AI 变式题：题干/答案/解析的代码块与原题查看一致（深色底、保留换行缩进），并醒目标注区分原题 */
.q.is-var{border-color:#ddd6fe;background:linear-gradient(180deg,#fbfaff,#fff)}
.stem pre,.ra-stem pre,.ai-ans-box pre{background:#0f172a;color:#e2e8f0;padding:10px;border-radius:8px;overflow:auto;
  font-size:11.5px;line-height:1.65;margin:7px 0;white-space:pre-wrap;overflow-wrap:anywhere;tab-size:2;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.stem pre code,.ra-stem pre code,.ai-ans-box pre code{background:none;padding:0;color:inherit;font-size:inherit}
.stem code,.ra-stem code,.ai-ans-box code{background:#eef2ff;color:#4338ca;padding:1px 5px;border-radius:4px;font-size:11.5px;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.vtag{display:inline-block;font-size:10px;font-weight:800;line-height:1.5;padding:1px 7px;border-radius:999px;margin-right:5px;vertical-align:1px;white-space:nowrap}
.vtag.ai{background:#ede9fe;color:#6d28d9;border:1px solid #c4b5fd}
.vtag.vr{background:#fff7ed;color:#c2410c;border:1px solid #fed7aa}
.chip.ai-var{background:#ede9fe;color:#6d28d9;font-weight:700}
.sec-banner.ai-var-sec{background:linear-gradient(90deg,#ede9fe,#f5f3ff 60%,transparent);color:#5b21b6}
.sec-banner .vtag{margin-left:4px;vertical-align:1px}
.ai-ans-tag{color:#6d28d9;font-weight:700}
.ai-ans-box{margin:7px 0;background:#fff;border:1px solid #e9e5ff;border-radius:9px;padding:8px 10px}
.ai-ans-lb{font-size:10.5px;font-weight:800;color:#6d28d9;margin-bottom:4px}
.ai-ans-box .orig-explain{font-size:12px;color:#334155;line-height:1.7}
/* 题干/解析排版：(1)(2) 小问各占一行，代码块保留缩进换行 */
.stem-line,.stem-sub{display:block;line-height:1.78;margin:2px 0;overflow-wrap:anywhere}
.stem-sub{padding-left:2em;text-indent:-2em;margin-top:4px}
.stem-gap{height:6px}
.orig-q .stem .stem-line,.orig-q .stem .stem-sub{font-weight:600}
.orig-explain .stem-line,.orig-explain .stem-sub{line-height:1.75}
.orig-explain .stem-sub{padding-left:2em;text-indent:-2em;margin-top:3px}
.qa .stem .stem-line,.qa .stem .stem-sub{font-weight:700;font-size:15px}
.ra.ra-ai{border-left-color:#8b5cf6}
.ra-stem{overflow-wrap:anywhere}

/* 成绩单 + 诊断 */
.scoreboard{background:linear-gradient(135deg,#eef2ff,#f5f0ff);border:1px solid #c7d2fe;border-radius:16px;padding:16px;margin-top:16px;box-shadow:var(--shadow)}
.score-main{text-align:center;padding:6px 0 12px;border-bottom:1px dashed #c7d2fe}
.score-num{font-size:46px;font-weight:800;color:var(--app);line-height:1}
.score-label{font-size:12px;color:var(--sub)}
.score-detail{font-size:13px;line-height:1.9;padding-top:10px}
.score-note{color:var(--sub);font-size:11px}
.scoreboard.pending{background:#f8fafc;border-style:dashed;text-align:center;color:var(--sub);font-size:12px}
.progress-line{height:6px;background:#eef1f6;border-radius:4px;margin-top:8px;overflow:hidden}
.progress-line i{display:block;height:100%;background:var(--app);transition:.3s}
.diag{margin-top:12px;background:#fff;border:1px solid #fecaca;border-radius:13px;padding:14px}
.diag.ok{border-color:#bbf7d0;background:#f0fdf4}
.diag-title{font-weight:800;font-size:13px;margin-bottom:10px;color:#b91c1c}.diag.ok .diag-title{color:#15803d}
.diag-item{border-left:3px solid #f87171;padding:6px 0 6px 11px;margin-bottom:10px}
.diag-kp{font-weight:700;font-size:13px}.diag-n{font-size:11px;color:#dc2626;background:#fee2e2;padding:1px 7px;border-radius:11px;margin-left:5px}
.diag-src{font-size:11px;color:#4f46e5;margin-top:2px}.dq{font-size:11px;color:#64748b;line-height:1.6}
.diag-act{margin-top:11px}.diag-act .btn{width:100%}.diag-hint{font-size:11px;color:var(--sub)}
.diag-item .btn{margin-top:6px}

/* 底部 Tab 栏 */
.tabbar{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:100%;max-width:520px;z-index:32;
  background:rgba(255,255,255,.96);backdrop-filter:blur(10px);border-top:1px solid var(--line);
  display:flex;padding:7px 4px calc(env(safe-area-inset-bottom) + 7px);box-shadow:0 -3px 16px rgba(31,39,51,.06)}
.tabbar-item{flex:1;border:none;background:none;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:2px;
  color:#98a2b3;font-size:10px;font-weight:600;transition:.18s;padding:3px 0}
.tabbar-item .ti-ico{font-size:20px;line-height:1;filter:grayscale(1);opacity:.6;transition:.18s}
.tabbar-item.active{color:var(--app)}
.tabbar-item.active .ti-ico{filter:none;opacity:1;transform:translateY(-1px)}


/* 考试安排 & 科目管理弹窗 */
.modal.wide{max-width:460px;max-height:90vh;overflow-y:auto}
.modal-hint{font-size:11px;color:var(--sub);margin:-6px 0 14px;line-height:1.6}
.exam-row{border:1px solid var(--line);border-radius:10px;padding:10px;margin-bottom:9px}
.er-name{font-size:12px;font-weight:700;margin-bottom:6px;color:var(--app)}
.er-fields{display:flex;gap:7px;align-items:center}
.er-fields input{flex:1;min-width:0;margin:0;font-size:12px;padding:7px 9px}
.er-fields input[type=number]{flex:0 0 80px;text-align:center;padding:7px 4px}
.mgr-list{max-height:200px;overflow-y:auto;margin-bottom:14px}
.mgr-row{display:flex;align-items:center;gap:8px;border:1px solid var(--line);border-radius:10px;padding:9px 11px;margin-bottom:7px}
.mgr-info{flex:1;min-width:0}.mgr-info b{font-size:13px}
.mgr-sub{font-size:11px;color:var(--sub)}
.mgr-seed{font-size:10px;color:var(--sub);background:#eef1f6;border-radius:8px;padding:2px 7px}
.mgr-add{border-top:1px dashed var(--line);padding-top:14px}
.mgr-add-title{font-size:14px;font-weight:800;margin-bottom:10px}
.btn-mini{font-size:11px;padding:5px 10px;border:none;border-radius:8px;background:#eef1f6;color:var(--app);font-weight:700;cursor:pointer}
.btn-mini.danger{background:#fef2f2;color:#dc2626}
textarea#ns-text{width:100%;border:1px solid var(--line);border-radius:9px;padding:9px;font-size:13px;font-family:inherit;margin-top:5px;min-height:96px;resize:vertical}
/* 各科今日任务卡 */
.day-subj{background:var(--card);border:1px solid var(--line);border-radius:13px;padding:12px 14px;box-shadow:var(--shadow);margin-bottom:10px}
.ds-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.ds-top b{font-size:13px}.ds-meta{font-size:11px;color:var(--sub)}
.day-subj .btn-mini{margin-top:9px}
/* 今日套数手动调整步进 */
.set-adj{display:inline-flex;gap:6px;margin-left:8px}
.set-adj .btn-mini{margin-top:0;padding:3px 10px;font-size:13px;line-height:1.2}
/* 自定义每日任务清单 */
.todo-add{background:var(--card);border:1px solid var(--line);border-radius:13px;padding:11px 12px;box-shadow:var(--shadow);margin-bottom:8px}
.todo-add input[type=text]{width:100%;border:1px solid var(--line);border-radius:9px;padding:9px 10px;font-size:13px;margin:0 0 8px}
.todo-add-row{display:flex;gap:8px;align-items:center}
.todo-add-row select{flex:1;min-width:0;border:1px solid var(--line);border-radius:8px;padding:6px 8px;font-size:12px;background:#fff;color:var(--ink)}
.todo-add-row .btn-mini{white-space:nowrap;font-size:12px;padding:7px 12px}
.todo-carry{margin:0 0 8px}
.todo-empty{background:#f8fafc;border:1px dashed var(--line);border-radius:12px;padding:14px;font-size:12px;color:var(--sub);line-height:1.7}
.todo-list{display:flex;flex-direction:column;gap:7px}
.todo-item{display:flex;align-items:flex-start;gap:9px;background:var(--card);border:1px solid var(--line);border-radius:11px;padding:10px 11px;box-shadow:var(--shadow)}
.todo-item.done{background:#f0fdf4;border-color:#bbf7d0}
.todo-chk{display:flex;align-items:center;padding-top:1px}
.todo-chk input{width:17px;height:17px;accent-color:var(--app);cursor:pointer;margin:0}
.todo-main{flex:1;min-width:0;font-size:13px;line-height:1.55;color:var(--ink);word-break:break-word}
.todo-item.done .todo-txt{color:#15803d;text-decoration:line-through;text-decoration-color:#86efac}
.todo-idx{color:var(--sub);font-size:12px;margin-right:3px}
.todo-tag{display:inline-block;margin-left:6px;font-size:10px;font-weight:700;color:var(--app);background:#eef2ff;border-radius:8px;padding:1px 7px;vertical-align:1px}
.todo-del{border:none;background:#fef2f2;color:#dc2626;border-radius:8px;width:24px;height:24px;font-size:12px;cursor:pointer;flex:0 0 auto}
.todo-clear{margin-top:9px}
.todo-practice{font-size:12px;color:var(--sub);line-height:1.8}
.tp-row{display:flex;justify-content:space-between;gap:8px;padding:4px 0;border-bottom:1px dashed var(--line)}
.tp-row:last-child{border-bottom:none}
.tp-row b{color:var(--ink)}
.tp-none{font-size:12px;color:var(--sub);line-height:1.7}

/* 弹窗 */
.modal-mask{position:fixed;inset:0;background:rgba(15,23,42,.55);z-index:60;display:flex;align-items:center;justify-content:center;padding:20px}
.modal{background:#fff;border-radius:18px;padding:22px;width:100%;max-width:380px;box-shadow:0 20px 60px rgba(0,0,0,.3)}
.modal h3{margin:0 0 16px;font-size:17px}
.pf-title{font-size:13px;font-weight:800;color:#374151;margin:16px 0 10px;padding-top:12px;border-top:1px dashed var(--line)}
.modal label{display:block;font-size:13px;font-weight:600;margin-bottom:13px}
.modal input{display:block;width:100%;border:1px solid var(--line);border-radius:9px;padding:10px 12px;font-size:14px;margin-top:5px;font-family:inherit}
.modal .hint{font-size:11px;color:var(--sub);font-weight:400;margin-top:4px}
.modal-btns{display:flex;gap:9px;margin-top:18px}.modal-btns .btn{flex:1;text-align:center}
.toTop{position:fixed;right:calc(50% - 250px);bottom:88px;width:34px;height:34px;border:none;border-radius:50%;
  background:var(--app);color:#fff;font-size:15px;cursor:pointer;box-shadow:0 4px 14px rgba(79,70,229,.35);
  z-index:25;opacity:.86}
.floatSubmit{position:fixed;right:calc(50% - 250px);bottom:136px;width:48px;min-height:48px;border:none;border-radius:24px;
  background:linear-gradient(135deg,#16a34a,#059669);color:#fff;cursor:pointer;box-shadow:0 5px 18px rgba(22,163,74,.5);
  z-index:25;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;padding:7px 4px}
.floatSubmit b{font-size:13px;line-height:1.1;white-space:nowrap}
.floatSubmit span{font-size:10px;opacity:.9;font-variant-numeric:tabular-nums}
.floatSubmit:active{transform:scale(.94)}
@media(max-width:560px){.toTop{right:14px}.floatSubmit{right:14px}}

/* 拍照判分 */
.photo-box{margin-top:10px;background:linear-gradient(135deg,#f5f3ff,#eff6ff);border:1px dashed #c7d2fe;border-radius:12px;padding:11px}
.photo-hd{font-size:12px;font-weight:700;color:#4338ca;margin-bottom:8px}
.photo-up{display:inline-flex;align-items:center;gap:6px;border:1px solid #c7d2fe;background:#fff;color:#4338ca;
  border-radius:9px;padding:8px 13px;font-size:12px;font-weight:700;cursor:pointer}
.photo-up:active{background:#eef2ff}
.photo-prev{display:block;width:100%;max-width:260px;margin:9px 0;border-radius:9px;border:1px solid var(--line)}
.photo-actions{display:flex;align-items:center;gap:9px;margin-top:6px;flex-wrap:wrap}
.btn-ai{background:linear-gradient(120deg,#7c3aed,#db2777);color:#fff;font-size:12px;padding:8px 14px}
.btn-ai:disabled{opacity:.6}
.ai-score{font-size:13px;font-weight:800;color:#7c3aed;background:#f5f3ff;padding:3px 10px;border-radius:10px}
.ai-comment{font-size:12px;color:#475467;background:#fff;border:1px solid var(--line);border-radius:9px;padding:9px 10px;margin-top:8px;line-height:1.7}
.ai-rec{font-size:11px;color:var(--sub);margin-top:5px;border-top:1px dashed var(--line);padding-top:5px}
.ai-err{font-size:11px;color:#b91c1c;background:#fef2f2;border-radius:8px;padding:7px 9px;margin-top:7px}
/* 文档上传 */
.doc-upload{display:block}
select{font-family:inherit}
/* 安装到桌面按钮 */
.install-btn{display:inline-flex;align-items:center;gap:5px;border:1px solid rgba(255,255,255,.4);background:rgba(255,255,255,.16);
  color:#fff;border-radius:20px;padding:4px 10px;font-size:11px;font-weight:700;cursor:pointer;white-space:nowrap;flex-shrink:0}
.menu-item .mi-ico2{font-size:22px;line-height:1}
.sync-strip{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:14px 0 2px;
  padding:11px 14px;background:linear-gradient(90deg,#eef2ff,#f5f3ff);border:1px solid #ddd6fe;
  border-radius:12px;font-size:12px;color:#4338ca;cursor:pointer}
.sync-strip b{font-size:13px;letter-spacing:1px}
.sync-strip span{font-weight:700;white-space:nowrap;margin-right:38px}

/* 背单词 */
.word-stats{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;text-align:center}
.word-stats>div{display:flex;flex-direction:column;gap:2px}
.word-stats b{font-size:20px;color:var(--app)}
.word-stats span{font-size:10px;color:var(--sub)}
.wl-row{display:flex;justify-content:space-between;align-items:center;font-size:13px;margin:5px 0}
.word-hint{font-size:11px;color:var(--sub);text-align:center;margin-top:5px}
.word-card{background:linear-gradient(160deg,#fff,#f5f3ff);border:2px solid #ddd6fe;border-radius:20px;
  padding:26px 18px;text-align:center;min-height:210px;cursor:pointer;box-shadow:0 6px 20px rgba(124,58,237,.12);transition:.2s}
.word-card:active{transform:scale(.99)}
.wc-progress{font-size:11px;color:var(--sub);margin-bottom:14px}
.wc-word{font-size:34px;font-weight:800;color:#4338ca;letter-spacing:1px;word-break:break-word}
.wc-phonetic{font-size:14px;color:var(--sub);margin-top:6px}
.wc-mean{font-size:15px;color:#1f2733;margin-top:18px;line-height:1.8;background:#fff;border-radius:12px;padding:12px;text-align:left}
.wc-tap{font-size:12px;color:#a5b4fc;margin-top:26px}
.wc-btns{display:flex;gap:10px;margin-top:12px}.wc-btns .btn{flex:1}

/* 番茄钟 */
.pomo-wrap{text-align:center;padding:6px 0 4px}
.pomo-ring{--p:0%;width:230px;height:230px;margin:6px auto 18px;border-radius:50%;position:relative;
  background:conic-gradient(var(--app) var(--p),#e9ecf3 0);display:flex;align-items:center;justify-content:center;
  box-shadow:0 8px 26px rgba(79,70,229,.18)}
.pomo-ring:before{content:"";position:absolute;inset:14px;background:#fff;border-radius:50%}
.pomo-inner{position:relative;z-index:1;display:flex;flex-direction:column;align-items:center}
.pomo-mode{font-size:13px;font-weight:700;color:var(--sub)}
.pomo-time{font-size:46px;font-weight:800;color:var(--app);line-height:1.15;font-variant-numeric:tabular-nums}
.pomo-sub{font-size:12px;color:var(--sub)}
.pomo-modes{display:flex;gap:8px;justify-content:center;margin-bottom:12px}
.pomo-modes .btn-mini.on{background:var(--app);color:#fff}
.pomo-ctrl{display:flex;gap:10px;justify-content:center}.pomo-ctrl .btn{min-width:100px}
.pomo-cal{display:grid;grid-template-columns:repeat(7,1fr);gap:6px}
.pomo-day{min-height:50px;border-radius:8px;background:#eef1f6;display:flex;flex-direction:column;align-items:center;
  justify-content:center;gap:1px;font-size:10px;color:var(--sub);padding:4px 1px;box-sizing:border-box;line-height:1.1}
.pomo-day span{font-size:10px}
.pomo-day b{font-size:11px;font-weight:800}
.pomo-day i{font-style:normal;font-size:9px;opacity:.9;white-space:nowrap}
.pomo-day.on{background:#dbeafe;color:#1d4ed8}
.pomo-day.on i{color:#b45309}
.pomo-day.hot{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:#fff}
.pomo-day.hot i{color:#fde68a}
.pomo-day.has-pomo:not(.hot){box-shadow:inset 0 0 0 1.5px #fdba74}
.pomo-cal-sum{font-size:11px;color:var(--sub);margin-top:10px;line-height:1.7}
.pomo-cal-sum b{color:var(--app)}

/* 顶栏专注徽标（任何页面都能看到计时在跑） */
.focus-pill{display:flex;align-items:center;gap:4px;border:1px solid rgba(255,255,255,.55);
  background:rgba(255,255,255,.22);color:#fff;border-radius:20px;padding:4px 9px;
  font-size:11px;font-weight:800;cursor:pointer;font-variant-numeric:tabular-nums;white-space:nowrap}
.focus-pill.pulse{animation:fpulse 1.8s infinite}
@keyframes fpulse{0%,100%{box-shadow:0 0 0 0 rgba(255,255,255,.45)}50%{box-shadow:0 0 0 6px rgba(255,255,255,0)}}
.menu-foot{font-size:11px;color:rgba(255,255,255,.72);margin-top:15px;text-align:center;line-height:1.6}

/* 总览：快捷入口 + 迷你图 */
.quick-row{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}
.quick-btn{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:13px 6px;
  box-shadow:var(--shadow);display:flex;flex-direction:column;align-items:center;gap:5px;
  cursor:pointer;font-size:12px;font-weight:700;color:#344054;transition:.18s}
.quick-btn:active{transform:scale(.94);background:var(--c1l)}
.quick-btn .qb-ico{font-size:23px;line-height:1}
.quick-btn .qb-sub{font-size:10px;color:var(--sub);font-weight:600}
.mini-bars{display:flex;align-items:flex-end;gap:4px;height:58px;margin-top:10px}
.mini-bar{flex:1;border-radius:4px 4px 0 0;background:#c7d2fe;min-height:3px}
.mini-bar.today{background:var(--app)}
.mini-labels{display:flex;gap:4px;margin-top:4px}
.mini-labels span{flex:1;text-align:center;font-size:9px;color:var(--sub)}

/* 统计页：汇总 + 图表 */
.stat-hero{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:#fff;border-radius:18px;
  padding:18px 20px;box-shadow:0 8px 22px rgba(79,70,229,.28);margin-bottom:12px}
.stat-hero .sh-label{font-size:12px;opacity:.85}
.stat-hero .sh-num{font-size:34px;font-weight:800;line-height:1.2;margin:4px 0}
.stat-hero .sh-num span{font-size:14px;opacity:.85;font-weight:600}
.sh-split{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:8px;font-size:11px;background:rgba(255,255,255,.15);
  border-radius:9px;padding:7px 10px;line-height:1.5}
.sh-split b{font-size:14px}
.stat-cards{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:14px}
.stat-cards>div{background:var(--card);border:1px solid var(--line);border-radius:12px;
  padding:11px 4px;text-align:center;box-shadow:var(--shadow)}
.stat-cards b{display:block;font-size:19px;color:var(--app)}
.stat-cards span{font-size:10px;color:var(--sub)}
.range-switch{display:flex;gap:6px;margin:0 0 12px}
.range-switch .btn-mini{flex:1;text-align:center;padding:7px 0}
.range-switch .btn-mini.on{background:var(--app);color:#fff}
.chart-card{background:var(--card);border:1px solid var(--line);border-radius:16px;
  padding:15px 14px;box-shadow:var(--shadow);margin-bottom:14px}
.chart-title{font-size:14px;font-weight:800;margin-bottom:4px}
.chart-sub{font-size:11px;color:var(--sub);margin-bottom:14px}
.donut-row{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.donut-svg{flex:0 0 140px;width:140px;height:140px}
.legend{flex:1;min-width:130px;display:flex;flex-direction:column;gap:8px}
.legend-item{display:flex;align-items:center;gap:7px;font-size:12px}
.legend-dot{width:10px;height:10px;border-radius:3px;flex:0 0 10px}
.legend-name{flex:1;color:#344054;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.legend-val{color:var(--sub);font-variant-numeric:tabular-nums;white-space:nowrap}
.chart-empty{font-size:12px;color:var(--sub);text-align:center;padding:22px 0;line-height:1.8}
.acc-list{display:flex;flex-direction:column;gap:13px}
.acc-row .acc-head{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px}
.acc-name{font-size:13px;font-weight:700;color:#344054}
.acc-pct{font-size:16px;font-weight:800;font-variant-numeric:tabular-nums}
.acc-bar{height:8px;background:var(--line);border-radius:8px;overflow:hidden}
.acc-bar i{display:block;height:100%;border-radius:8px;transition:width .4s}
.acc-foot{font-size:10px;color:var(--sub);margin-top:5px}
.bars{display:flex;align-items:flex-end;gap:4px;height:172px;padding-top:10px;
  border-bottom:1px solid var(--line)}
.bar-col{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:flex-end;
  align-items:center;height:100%}
.bar-val{font-size:9px;color:var(--sub);margin-bottom:2px;white-space:nowrap}
.bar-fill{width:100%;max-width:26px;border-radius:5px 5px 0 0;overflow:hidden;
  background:linear-gradient(180deg,#e5e7eb,#d1d5db);min-height:2px;transition:height .3s;
  display:flex;flex-direction:column-reverse}
.bar-fill.today{box-shadow:0 0 0 2px #fde68a}
.bar-fill i{display:block;width:100%;flex:none}
.bar-fill .bar-pomo{background:linear-gradient(180deg,#fb923c,#f97316)}
.bar-fill .bar-paper{background:linear-gradient(180deg,#818cf8,#4f46e5)}
.bar-key{display:inline-block;width:10px;height:10px;border-radius:3px;vertical-align:-1px;margin:0 3px 0 2px}
.bar-key-pomo{background:#f97316}.bar-key-paper{background:#6366f1}
.bar-labels{display:flex;gap:4px;margin-top:6px}
.bar-labels span{flex:1;min-width:0;text-align:center;font-size:9px;color:var(--sub);
  overflow:hidden;white-space:nowrap}

/* ===== 顶层板块切换（期末复习 / 考研） ===== */
.board-switch{display:flex;gap:5px;margin-top:12px;background:rgba(255,255,255,.15);
  border:1px solid rgba(255,255,255,.25);border-radius:13px;padding:4px}
.board-btn{flex:1;border:none;background:transparent;color:rgba(255,255,255,.85);border-radius:10px;
  padding:7px 6px;font-size:12px;font-weight:800;cursor:pointer;display:flex;align-items:center;
  justify-content:center;gap:6px;transition:.2s;white-space:nowrap}
.board-btn .bb-ico{font-size:15px;line-height:1}
.board-btn .bb-sub{font-size:9px;font-weight:600;opacity:.72}
.board-btn:active{background:rgba(255,255,255,.2)}
.board-btn.active{background:#fff;color:#4f46e5;box-shadow:0 2px 9px rgba(31,39,51,.16)}
.board-btn.active .bb-sub{color:#7c3aed;opacity:.9}
.board-btn.add{background:rgba(255,255,255,.08);border:1px dashed rgba(255,255,255,.5);
  color:rgba(255,255,255,.95)}
.board-btn.add .bb-sub{opacity:.8}
.board-btn.add:hover{background:rgba(255,255,255,.2)}

/* 考研板块首页 */
.ky-hero{background:linear-gradient(135deg,#7c3aed,#a855f7);color:#fff;border-radius:18px;
  padding:19px 20px;box-shadow:0 8px 22px rgba(124,58,237,.28);margin-bottom:14px}
.ky-hero .kh-label{font-size:12px;opacity:.88}
.ky-hero .kh-num{font-size:32px;font-weight:800;line-height:1.25;margin:3px 0}
.ky-hero .kh-num span{font-size:14px;opacity:.85;font-weight:600}
.ky-mod{display:flex;align-items:center;gap:12px;background:var(--card);border:1px solid var(--line);
  border-radius:14px;padding:13px;box-shadow:var(--shadow);margin-bottom:10px;cursor:pointer;transition:.18s}
.ky-mod:active{transform:scale(.98)}
.ky-mod.soon{opacity:.66;cursor:default}
.ky-mod .km-ico{font-size:27px;width:46px;height:46px;border-radius:12px;background:#f5f3ff;
  display:flex;align-items:center;justify-content:center;flex:0 0 46px}
.ky-mod .km-body{flex:1;min-width:0}
.ky-mod .km-name{font-size:14px;font-weight:800;display:flex;align-items:center;gap:7px}
.ky-mod .km-desc{font-size:11px;color:var(--sub);line-height:1.6;margin-top:2px}
.ky-mod .km-tag{font-size:10px;font-weight:700;padding:3px 8px;border-radius:10px;
  background:#eef1f6;color:var(--sub);white-space:nowrap}
.ky-mod .km-tag.live{background:#eafbf0;color:#16a34a}
.ky-mod .km-go{font-size:16px;color:var(--app);font-weight:800}
.ky-note{font-size:11px;color:#92400e;line-height:1.85;background:#fffbeb;
  border:1px solid #fde68a;border-radius:12px;padding:11px 13px;margin-top:6px}
/* 菜单内的板块切换（展开菜单时顶栏切换条被盖住，这里也能切） */
.menu-board-switch{display:flex;gap:8px;margin:0 4px 13px}
.mbs-btn{flex:1;border:1px solid rgba(255,255,255,.38);background:rgba(255,255,255,.12);
  color:#fff;border-radius:11px;padding:9px 6px;font-size:12px;font-weight:700;cursor:pointer;transition:.18s}
.mbs-btn:active{transform:scale(.96)}
.mbs-btn.active{background:#fff;color:#4f46e5;border-color:#fff}
.mbs-btn.add{border-style:dashed;background:rgba(255,255,255,.06)}

/* 主观题三遍闯关进度卡 */
.gate-card{background:var(--card);border:1px solid var(--line);border-radius:14px;
  padding:13px 15px;margin:0 0 12px;box-shadow:var(--shadow)}
.gc-top{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--ink)}
.gc-top span{font-size:11px;font-weight:700;color:#0f766e;background:#ecfdf5;
  border-radius:8px;padding:2px 8px;white-space:nowrap}
.gc-bar{height:8px;background:#eef1f6;border-radius:6px;overflow:hidden;margin:10px 0 8px}
.gc-bar i{display:block;height:100%;border-radius:6px;
  background:linear-gradient(90deg,#0ea5e9,#4f46e5);transition:width .3s}
.gc-line{font-size:11px;color:var(--sub);min-height:32px;display:flex;align-items:center;flex-wrap:wrap}
.gc-tip{font-size:12px;font-weight:700;color:#0f766e;margin-top:7px;line-height:1.6}

/* 学习路线进度卡（先主观题后开放题） */
.route-card{background:var(--card);border:1px solid var(--line);border-radius:14px;
  padding:13px 15px;margin:0 0 12px;box-shadow:var(--shadow)}
.route-top{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--ink)}
.route-top span{font-size:11px;font-weight:700;white-space:nowrap}
.route-wrap{margin:0 0 12px}
.route-wrap .route-card{margin-bottom:8px}
.route-actions{display:flex;gap:8px;margin:-2px 0 6px;flex-wrap:wrap}
.route-actions .btn-mini{flex:1;min-width:88px}
.btn-mini.disabled,.btn-mini[disabled]{opacity:.5;cursor:not-allowed}

/* 刷题范围切换条 */
.scope-switch{display:flex;align-items:center;gap:8px;margin:0 0 12px;flex-wrap:wrap;
  background:var(--card);border:1px solid var(--line);border-radius:12px;padding:9px 12px;box-shadow:var(--shadow)}
.scope-lbl{font-size:12px;font-weight:800;color:var(--sub);white-space:nowrap}
.scope-btn{border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:9px;
  padding:6px 12px;font-size:12px;font-weight:700;cursor:pointer;transition:.18s;white-space:nowrap}
.scope-btn:active{transform:scale(.97)}
.scope-btn.on{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:#fff;border-color:transparent}
.scope-btn.locked{color:var(--sub);background:#f8fafc}
.scope-btn.locked.on{background:#94a3b8;color:#fff}
/* 开放题二级板块条：整体练 / 按板块练 */
.open-part-switch{display:flex;align-items:center;gap:7px;margin:-4px 0 12px;flex-wrap:wrap;
  background:#f0fdfa;border:1px solid #99f6e4;border-radius:12px;padding:8px 12px}
.op-lbl{font-size:12px;font-weight:800;color:#0f766e;white-space:nowrap;margin-right:2px}
.op-btn{border:1px solid #5eead4;background:#fff;color:#115e59;border-radius:9px;padding:5px 11px;
  font-size:12px;font-weight:700;cursor:pointer;transition:.18s;white-space:nowrap;display:flex;
  flex-direction:column;align-items:flex-start;line-height:1.25}
.op-btn:active{transform:scale(.97)}
.op-btn .op-sub{font-size:10px;font-weight:500;color:#0d9488;opacity:.85}
.op-btn.on{background:linear-gradient(135deg,#0f766e,#115e59);color:#fff;border-color:transparent}
.op-btn.on .op-sub{color:#ccfbf1}
.rec-scope{display:inline-block;font-size:10px;font-weight:700;color:#4f46e5;background:#eef2ff;
  border-radius:6px;padding:1px 6px;margin-left:2px}
/* ===== 拓展功能样式：冲刺 / 模考 / 报告 / 成就 / 看板 ===== */
/* 冲刺计划 */
.cd-list{display:flex;flex-direction:column;gap:9px;margin-bottom:6px}
.cd-card{display:flex;align-items:center;gap:11px;background:var(--card);border:1px solid var(--line);
  border-left:4px solid #6366f1;border-radius:13px;padding:12px 14px;box-shadow:var(--shadow)}
.cd-card.hot{border-left-color:#ef4444}.cd-card.warn{border-left-color:#f59e0b}
.cd-card.done{border-left-color:#94a3b8;opacity:.7}.cd-card.ok{border-left-color:#10b981}
.cd-ic{font-size:20px}.cd-body{flex:1;min-width:0}.cd-body b{display:block;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cd-body span{font-size:11px;color:var(--sub)}
.cd-days{font-size:20px;font-weight:800;color:var(--app);white-space:nowrap}
.cd-days small{font-size:11px;font-weight:600}
.cd-card.hot .cd-days{color:#ef4444}.cd-card.warn .cd-days{color:#f59e0b}
.sprint-prog{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:12px}
.sp-top{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:10px}
.sp-top b{font-size:14px}.sp-top span{font-size:18px;font-weight:800;color:var(--app)}
.sp-hint{font-size:11px;color:var(--sub);margin-top:8px}
.sprint-list{display:flex;flex-direction:column;gap:8px}
.sp-item{display:flex;align-items:center;gap:11px;background:var(--card);border:1px solid var(--line);
  border-radius:12px;padding:11px 13px;cursor:pointer;transition:.15s}
.sp-item:active{transform:scale(.99)}
.sp-item.done{opacity:.55;background:#f8fafc}
.sp-item.done .sp-main b{text-decoration:line-through}
.sp-check{width:22px;height:22px;flex:none;border:2px solid #cbd5e1;border-radius:7px;display:flex;
  align-items:center;justify-content:center;font-size:14px;font-weight:800;color:#fff}
.sp-check.on{background:#16a34a;border-color:#16a34a}
.sp-main{flex:1;min-width:0}.sp-main b{display:block;font-size:13px}
.sp-main span{font-size:11px;color:var(--sub)}
.sp-goal{font-size:12px;font-weight:800;white-space:nowrap;padding:3px 9px;border-radius:8px;background:var(--c1l);color:var(--c1)}
.sp-goal.sp-c2{background:#fff4ed;color:#ea580c}.sp-goal.sp-c3{background:#f5f0ff;color:#7c3aed}
.sp-goal.sp-c4{background:#ecfdf5;color:#059669}
.sp-sec{display:flex;align-items:center;justify-content:space-between;gap:8px}
.sp-sec .btn{padding:5px 10px;font-size:11.5px;border-radius:9px;flex:none}
.sp-edit{flex:none;border:none;background:#eef2ff;color:#4f46e5;width:28px;height:28px;border-radius:9px;
  font-size:13px;cursor:pointer;line-height:1;margin-left:2px}
.sp-edit:active{transform:scale(.9)}
.sp-item.custom{background:#faf7ff;border-style:dashed}
.sp-foot{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.sp-foot .btn{font-size:11.5px;padding:6px 12px}
.sp-modal{max-width:420px}
.sp-ed-name{font-size:13px;font-weight:700;color:#1f2733;background:#f5f7fb;border-radius:10px;
  padding:9px 12px;margin-bottom:12px;line-height:1.5}
.modal .sp-ed-row{display:flex;align-items:center;gap:9px;margin-bottom:10px;font-size:13px}
.modal .sp-ed-row>span{flex:none;color:var(--sub);font-size:12px;min-width:56px;font-weight:600}
.modal .sp-ed-row input{display:block;width:auto;flex:1;min-width:0;border:1px solid var(--line);
  border-radius:10px;padding:8px 10px;font-size:14px;background:#fff;margin-top:0}
.modal .sp-ed-row>b{flex:none;font-size:12px;color:var(--sub);font-weight:600;margin:0}
.sp-unit-in{width:52px!important;flex:none!important;text-align:center;padding:6px 4px!important}
.sp-ed-tip{font-size:11.5px;color:var(--sub);line-height:1.6;margin:2px 0 12px}
/* 复习提醒 */
.remind-row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)}
.remind-row:last-of-type{border-bottom:none}
.remind-row b{font-size:13px}.remind-row .hint{font-size:11px;color:var(--sub);margin-top:3px}
.remind-row input[type=time]{border:1px solid var(--line);border-radius:8px;padding:6px 9px;font-size:14px;font-family:inherit;background:#fff}
/* 模拟考场 */
.mock-pick{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.mock-sub{border:1px solid var(--line);background:#f8fafc;border-radius:10px;padding:9px 14px;font-size:13px;font-weight:700;cursor:pointer}
.mock-sub.on{background:var(--app);color:#fff;border-color:var(--app)}
.mock-durs{display:flex;gap:8px}
.mock-durs .btn{flex:1}
.mock-durs .btn.on{background:var(--app);color:#fff}
.mock-custom{display:flex;align-items:center;gap:8px;margin-top:10px;font-size:13px;color:var(--sub)}
.mock-custom input{width:80px;border:1px solid var(--line);border-radius:8px;padding:7px 9px;font-size:14px;font-family:inherit;background:#fff}
.mock-rec{display:flex;align-items:center;gap:10px;background:var(--card);border:1px solid var(--line);
  border-radius:12px;padding:12px 14px;margin-bottom:8px;font-size:13px}
.mock-rec-main{flex:1;display:flex;align-items:center;justify-content:space-between;cursor:pointer;min-width:0}
.mock-rec-score{font-size:18px;font-weight:800;color:var(--app);white-space:nowrap}
.mock-rec-score small{font-size:11px;color:var(--sub);font-weight:600}
.mock-del{border:none;background:#fff1f2;color:#e11d48;border-radius:9px;width:34px;height:34px;flex:none;
  font-size:15px;cursor:pointer;line-height:1}
.mock-del:active{transform:scale(.9)}
.mock-note{font-size:12px;color:var(--sub);line-height:1.7;margin-top:4px}
.mock-bar{display:none;position:fixed;top:0;left:0;right:0;z-index:70;background:linear-gradient(120deg,#1e293b,#334155);color:#fff;
  box-shadow:0 4px 18px rgba(0,0,0,.25)}
.mock-bar.urgent{background:linear-gradient(120deg,#b91c1c,#dc2626)}
.mock-bar.paused{background:linear-gradient(120deg,#1f2937,#4b5563)}
.mock-bar.paused .mb-time{opacity:.75}
.mock-pending{display:flex;align-items:center;gap:10px;flex-wrap:wrap;background:#fffbeb;border:1px solid #fde68a;
  border-radius:14px;padding:12px 14px;margin-bottom:12px}
.mp-main{flex:1;min-width:180px;display:flex;flex-direction:column;gap:3px}
.mp-main b{font-size:13.5px;color:#92400e}
.mp-main span{font-size:12px;color:#a16207;line-height:1.5}
.mp-acts{display:flex;gap:8px;flex:none}
.mp-acts .btn{padding:7px 14px;font-size:13px}
.mb-inner{display:flex;align-items:center;gap:10px;padding:9px 14px;max-width:520px;margin:0 auto}
.mb-label{font-size:12px;font-weight:700;opacity:.9}
.mb-time{font-size:22px;font-weight:800;font-variant-numeric:tabular-nums;flex:1;text-align:center;letter-spacing:1px}
.mb-inner .btn{padding:7px 14px;font-size:13px;flex:none}
.mb-inner .btn-primary{background:#fff;color:#1e293b}
.mb-inner .btn-ghost{background:rgba(255,255,255,.18);color:#fff}
body.mock-active #paper- .scope-switch,body.mock-active .scope-switch{display:none}
body.mock-active .paper-btns .btn-change{display:none}
.mock-result-hero{display:flex;align-items:center;justify-content:space-between;background:linear-gradient(135deg,#eef2ff,#f5f0ff);
  border-radius:14px;padding:14px 16px;margin-bottom:12px}
.mock-result-hero b{display:block;font-size:15px}
.mock-result-hero span{font-size:11px;color:var(--sub)}
.mr-pct{font-size:30px;font-weight:800;color:var(--app);text-align:right}
.mr-pct small{display:block;font-size:10px;color:var(--sub);font-weight:600}
.mock-types{display:flex;flex-direction:column;gap:8px}
.mock-type{display:flex;align-items:center;gap:10px;font-size:12px}
.mock-type>div:first-child{flex:1}
.mock-type b{font-size:13px}.mock-type span{font-size:11px;color:var(--sub);margin-left:6px}
.mock-type>a{text-decoration:none}
.mock-wrong{border-bottom:1px solid var(--line);padding:8px 0;font-size:12px}
.mock-wrong:last-child{border-bottom:none}
.mock-wrong b{display:block;line-height:1.5}
.mock-wrong div{font-size:11px;color:var(--sub);margin-top:3px;line-height:1.6}
/* 学习报告 */
.report-sheet{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;box-shadow:var(--shadow)}
.rs-head{border-bottom:2px solid var(--app);padding-bottom:12px;margin-bottom:14px}
.rs-head b{display:block;font-size:16px}
.rs-head span{font-size:11px;color:var(--sub)}
.report-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin-bottom:16px}
@media(max-width:460px){.report-grid{grid-template-columns:repeat(2,1fr)}}
.rg-cell{background:#f8fafc;border-radius:11px;padding:11px 8px;text-align:center}
.rg-ic{font-size:18px;display:block}
.rg-cell b{display:block;font-size:16px;color:var(--app);margin:3px 0}
.rg-cell span:last-child{font-size:10px;color:var(--sub)}
.rs-sec{margin:13px 0}
.rs-sec b{font-size:13px;color:#344054}
.rs-sec p{font-size:12px;color:#475467;line-height:1.8;margin:5px 0 0}
.rs-foot{border-top:1px solid var(--line);margin-top:16px;padding-top:11px;font-size:10px;color:var(--sub);text-align:center}
/* 成就徽章 */
.achv-hero{display:flex;align-items:center;gap:14px;background:linear-gradient(135deg,#fff7ed,#fef3c7);
  border:1px solid #fed7aa;border-radius:16px;padding:16px;margin-bottom:14px}
.ah-flame{font-size:34px}
.achv-hero b{display:block;font-size:16px;color:#9a3412}
.achv-hero span{font-size:12px;color:#b45309}
.achv-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
@media(max-width:460px){.achv-grid{grid-template-columns:repeat(2,1fr)}}
.achv-item{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:15px 10px;
  text-align:center;box-shadow:var(--shadow);transition:.18s}
.achv-item.got{border-color:#fcd34d;background:linear-gradient(160deg,#fffbeb,#fff)}
.achv-item.lock{opacity:.5;filter:grayscale(.6)}
.ai-ic{font-size:30px;line-height:1;margin-bottom:8px}
.achv-item b{display:block;font-size:13px;margin-bottom:4px}
.achv-item>span{display:block;font-size:10px;color:var(--sub);line-height:1.5;min-height:28px}
.ai-date,.ai-prog{font-size:10px;margin-top:7px;padding-top:6px;border-top:1px dashed var(--line)}
.ai-date{color:#b45309;font-weight:700}.ai-prog{color:var(--sub)}
/* 看板升级 */
.trend-wrap{width:100%}.trend-svg{width:100%;height:auto;display:block}
.trend-foot{font-size:11px;color:var(--sub);text-align:center;margin-top:6px}
.trend-foot b{color:var(--app);font-size:13px}
.radar-wrap{display:flex;justify-content:center}.radar-svg{width:220px;height:220px}
.radar-legend{display:flex;flex-wrap:wrap;gap:7px 12px;justify-content:center;margin-top:6px}
.rl{font-size:10px;color:var(--sub);display:inline-flex;align-items:center;gap:4px}
.rl i{width:8px;height:8px;border-radius:50%;display:inline-block}
.heatmap{display:flex;flex-wrap:wrap;gap:3px;margin:8px 0}
.hm-cell{width:13px;height:13px;border-radius:3px;display:inline-block;background:#eef1f6}
.hm-cell.lv1{background:#d1fae5}.hm-cell.lv2{background:#6ee7b7}.hm-cell.lv3{background:#34d399}.hm-cell.lv4{background:#059669}
.hm-cell.future{opacity:.25}
.hm-legend{display:flex;align-items:center;gap:4px;font-size:10px;color:var(--sub);margin-top:6px}
/* 专注热力图（按天）：今天 / 近三天 / 近七天 / 其他时间 */
.hm-tabs{display:flex;gap:6px;margin:10px 0 2px;flex-wrap:wrap}
.hm-tabs .btn{flex:1;min-width:64px;text-align:center}
.hm-tabs .btn.on{background:var(--app);color:#fff;border-color:var(--app)}
.hm-days{display:grid;grid-template-columns:repeat(auto-fill,minmax(40px,1fr));gap:7px;margin:10px 0 8px}
.hm-days.one{grid-template-columns:64px}
.hm-day{display:flex;flex-direction:column;align-items:center;gap:4px}
.hm-day .hm-lb{font-size:10px;color:var(--sub);white-space:nowrap;line-height:1}
.hm-day.is-today .hm-lb{color:var(--app);font-weight:800}
.hm-day .hm-cell{width:100%;height:28px;border-radius:7px}
.hm-day .hm-min{font-size:10px;font-weight:700;color:#475467;line-height:1}
.hm-day .hm-pomo{font-size:9px;color:#c2410c;font-weight:700;line-height:1;white-space:nowrap}
.hm-sum{font-size:11px;color:var(--sub);margin:2px 0 0;line-height:1.7}
.hm-sum b{color:var(--app)}

/* 通刷客观题：一屏一题 + 即时判分 */
.sweep-card{margin:14px 0;padding:16px;border:1px solid var(--line);border-radius:14px;background:#fff;
  box-sizing:border-box;max-width:100%}
.sweep-no{display:inline-block;font-size:11px;font-weight:800;color:#4f46e5;background:#eef2ff;
  border-radius:8px;padding:3px 9px;margin-bottom:10px}
/* 题干/标签必须能换行，长句、①②③④ 组合项都不能溢出卡片 */
.sweep-card .stem{font-size:15px;font-weight:700;line-height:1.8;color:var(--ink);
  word-break:break-word;overflow-wrap:anywhere;white-space:normal;max-width:100%}
.sweep-card .chips{min-width:0;max-width:100%}
.sweep-card .chip{max-width:100%;white-space:normal;word-break:break-word;line-height:1.6}
.sweep-card .opts{min-width:0}
.sweep-actions{margin:14px 0 4px;display:flex;align-items:center;gap:10px}
.sa-tip{font-size:11px;color:var(--sub)}
.sweep-fb{margin-top:10px;padding:12px;border-radius:10px;font-size:13px;line-height:1.8}
.sweep-fb.ok{background:#ecfdf5;border:1px solid #a7f3d0;color:#065f46}
.sweep-fb.bad{background:#fff7ed;border:1px solid #fed7aa;color:#9a3412}
.sf-top{font-weight:800;margin-bottom:5px}
.sf-ex{padding:6px 0;border-top:1px dashed rgba(0,0,0,.08)}
.sf-kp{font-size:11px;opacity:.8}
.sweep-nav{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px;padding-top:12px;
  border-top:1px solid var(--line)}
.sweep-nav .btn{min-width:0;width:100%;text-align:center}
.sweep-foot{margin:12px 0 104px;text-align:center}   /* 底部留白：不被右下角「回到顶部」按钮压住 */
.sweep-done{margin:14px 0;padding:14px;border-radius:12px;background:linear-gradient(135deg,#ecfdf5,#f0fdf4);
  border:1px solid #a7f3d0;color:#065f46;font-size:13px;font-weight:800;line-height:2;text-align:center}
/* 通刷内部子标签：全部通刷 / 错题巩固 */
.sw-mode-bar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:10px 0 2px;padding:6px 8px;
  background:#f8fafc;border:1px solid var(--line);border-radius:11px}
.sw-mode-btn{border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:8px;
  padding:6px 12px;font-size:12px;font-weight:700;cursor:pointer}
.sw-mode-btn:active{transform:scale(.97)}
.sw-mode-btn.on{background:linear-gradient(135deg,#0891b2,#0e7490);color:#fff;border-color:transparent}
.sw-mode-btn.locked{background:#f1f5f9;color:#94a3b8;border-style:dashed}
.sw-mode-hint{flex:0 0 100%;margin-left:0;text-align:right;font-size:11px;color:var(--sub);
  line-height:1.5;min-height:17px}   /* 独占一行：数字变了也不会把页面顶动 */
.sf-streak{margin-top:8px;padding-top:7px;border-top:1px dashed rgba(0,0,0,.08);font-size:12px;font-weight:800;color:#0e7490}
.sf-round{margin-top:6px;font-size:12px;line-height:1.55;color:#92400e;background:#fffbeb;
  border:1px solid #fde68a;border-radius:8px;padding:7px 9px}
.sf-auto{margin-top:6px;font-size:12px;line-height:1.55;color:#0e7490}
"""

# ---------- HTML 结构 ----------
# 顶部三条杠＝「全部功能」里不与底部导航重复的次级页面
MENU_ITEMS = [
    ("today","📅","每日任务"),("progress","📈","做题进度"),("mastery","🎯","熟练度"),
    ("history","🗂","做题记录"),("wrong","📕","错题本"),("mgr","⚙️","科目管理"),
    ("ai","🤖","AI阅卷"),("help","❓","使用说明"),
]
menu_html = "".join(
    f'<button class="menu-item" data-view="{v}"><span class="mi-ico">{ic}</span><span class="mi-txt">{tx}</span>'
    + ('<span class="mi-badge" id="mb-wrong" style="display:none">0</span>' if v=="wrong" else '')
    + '</button>' for v,ic,tx in MENU_ITEMS)

# 底部导航＝每天要用的 5 个主页面（与顶部菜单零重复）
TAB_ITEMS = [("dash","🏠","首页"),("subjects","✏️","做题"),("pomo","🍅","专注"),("stats","📊","统计"),
    ("today","📅","每日任务",1),("history","🗂","做题记录",1),("mock","⏱️","模拟考场",1),("report","📋","学习报告",1)]
def _tab_html_item(it):
    v,ic,tx = it[0],it[1],it[2]
    wide = ' wide-only' if len(it)>3 and it[3] else ''
    return f'<button class="tabbar-item{wide}" data-view="{v}"><span class="ti-ico">{ic}</span><span>{tx}</span></button>'
tab_html = ('<nav class="tabbar" id="tabbar"><div class="side-head"><b>📚 复习工作台</b><span>快捷导航</span></div>'
    + "".join(_tab_html_item(it) for it in TAB_ITEMS)
    + '<div class="side-foot">错题本、科目管理、AI阅卷等更多功能，点右上角 ☰ 打开。</div></nav>')

def subj_block(sid, tcls, pcls, name):
    return f"""
<div class="subject" id="{sid}">
  <div class="tabs">
    <div class="tab {tcls} active" data-tab="{sid}-review">📖 复习大纲</div>
    <div class="tab {tcls}" data-tab="{sid}-original">📄 原题查看</div>
    <div class="tab {tcls}" data-tab="{sid}-exam">📝 模拟题</div>
    <div class="tab {tcls}" data-tab="{sid}-history">🗂 做题记录</div>
  </div>
  <div class="panel {pcls} show" id="{sid}-review">
{review[sid]}
  </div>
  <div class="panel {pcls}" id="{sid}-original"><div id="originalBox-{sid}"></div></div>
  <div class="panel {pcls}" id="{sid}-exam"><div id="paper-{sid}"></div></div>
  <div class="panel {pcls}" id="{sid}-history"><div id="subjectHist-{sid}"></div></div>
</div>
"""

body = ''
# 登录 / 注册遮罩（默认显示；登录成功后由 authHideGate 隐藏；测试恢复码自动跳过）
body += '''<div id="auth-gate">
  <div class="auth-card">
    <div class="auth-logo">📚</div>
    <h1>考试复习工作台</h1>
    <div class="auth-sub">登录后进入你的专属复习空间</div>
    <div class="auth-tabs">
      <button id="auth-tab-login" class="active" onclick="authTab('login')">登录</button>
      <button id="auth-tab-reg" onclick="authTab('reg')">注册</button>
    </div>
    <div id="auth-err"></div>
    <form id="auth-form-login" onsubmit="return authLogin(event)">
      <input id="auth-l-user" placeholder="账号" autocomplete="username">
      <input id="auth-l-pass" type="password" placeholder="密码" autocomplete="current-password">
      <button class="submit" type="submit">登 录</button>
    </form>
    <form id="auth-form-reg" style="display:none" onsubmit="return authRegister(event)">
      <input id="auth-r-user" placeholder="账号（2-20 位字母数字或中文）" autocomplete="username">
      <input id="auth-r-nick" placeholder="昵称（选填，显示在头像和管理后台）" maxlength="20" autocomplete="nickname">
      <input id="auth-r-pass" type="password" placeholder="密码（至少 4 位）" autocomplete="new-password">
      <input id="auth-r-pass2" type="password" placeholder="确认密码" autocomplete="new-password">
      <button class="submit" type="submit">注册并进入</button>
    </form>
    <div class="auth-public" onclick="authFillPublic()">
      <span class="auth-public-tag">公开体验账号</span>
      <span>账号 <b>gk</b> · 密码 <b>gk123</b></span>
      <span class="auth-public-go">点击填入 →</span>
    </div>
    <div class="auth-foot">每人一个账号，学习进度各自独立 · 已有账号请直接登录</div>
  </div>
</div>'''
body += '<div class="app">'
# 顶栏
body += f'''<div class="menu-wrap" id="menu-wrap">
<div class="topbar">
  <div class="tb-row">
    <div class="tb-left"><div class="tb-title"><span class="dot"></span><span id="page-title">学习总览</span></div>
      <div class="tb-sub" id="tb-sub">📚 期末冲刺 · 26-27学年第一学期</div></div>
    <div class="tb-right"><button class="focus-pill" id="tb-focus" onclick="showView('pomo')" style="display:none">🍅 <span id="tb-focus-time">00:00</span></button><button class="install-btn" id="install-btn" onclick="installApp()" title="安装到手机桌面">📲 桌面</button><span class="tb-exam" id="tb-exam">🎯 未设考试</span>
      <button class="auth-chip" id="auth-chip" onclick="authUserMenu()" style="display:none" title="我的账号">👤 <span id="auth-chip-name"></span></button>
      <button class="menu-btn" id="menu-btn" aria-label="菜单"><i></i><i></i><i></i></button></div>
  </div>
  <div class="board-switch" id="board-switch">
    <button class="board-btn active" data-board="final"><span class="bb-ico">📚</span>期末复习<span class="bb-sub">期末冲刺</span></button>
    <button class="board-btn add" data-ky-add="1" title="需要考研时再添加"><span class="bb-ico">＋</span>添加考研板块<span class="bb-sub">按需开启</span></button>
  </div>
</div>
<div class="menu-mask" id="menu-mask"></div>
<div class="menu-panel">
  <div class="menu-hint" id="menu-hint">全部功能 · 快捷导航以外的页面</div>
  <div class="menu-board-switch" id="menu-board-switch">
    <button class="mbs-btn active" data-board="final">📚 期末复习</button>
    <button class="mbs-btn add" data-ky-add="1">＋ 添加考研板块</button>
  </div>
  <div class="menu-grid" id="menu-grid">{menu_html}</div>
  <div class="menu-foot" id="menu-foot">首页 / 做题 / 专注 / 统计 → 用快捷导航直达</div>
</div>
</div>'''

body += '<div class="workspace"><div class="main-view">'
body += '<div class="view on" id="view-dash"><div class="pg-head"><h2>学习总览</h2><span class="pg-sub">按得分自动升级难度</span></div><div id="dash-box"></div></div>'
body += '<div class="view" id="view-today"><div class="pg-head"><h2>每日任务</h2><span class="pg-sub">按考试倒计时安排</span></div><div id="today-box"></div></div>'
body += '<div class="view" id="view-subjects"><div class="pg-head"><h2>分科练习</h2><span class="pg-sub">客观题反复练原题 · 开放题三遍后变式</span></div>'
body += '<div class="subj-switch" id="subj-switch"></div><div id="subjects-wrap"></div>'
body += '</div>'
body += '<div class="view" id="view-progress"><div class="pg-head"><h2>学习进度</h2><span class="pg-sub">做题与成绩趋势</span></div><div id="progress-box"></div></div>'
body += '<div class="view" id="view-mastery"><div class="pg-head"><h2>知识熟练度</h2><span class="pg-sub">红=薄弱 绿=掌握</span></div><div id="mastery-box"></div></div>'
body += '<div class="view" id="view-history"><div class="pg-head"><h2>做题记录</h2><span class="pg-sub">交卷自动保存 · 含全部作答回看</span></div><div id="history-box"></div></div>'
body += '<div class="view" id="view-wrong"><div class="pg-head"><h2>我的错题本</h2><span class="pg-sub">按科目分类 · 反复错标红 · 按知识点记</span></div><div id="wrong-box"></div></div>'
body += '<div class="view" id="view-words"><div id="words-box"></div></div>'
body += '<div class="view" id="view-pomo"><div id="pomo-box"></div></div>'
body += '<div class="view" id="view-stats"><div id="stats-box"></div></div>'
body += '<div class="view" id="view-kyhome"><div id="kyhome-box"></div></div>'
body += '<div class="view" id="view-sprint"><div id="sprint-box"></div></div>'
body += '<div class="view" id="view-mock"><div id="mock-box"></div></div>'
body += '<div class="view" id="view-report"><div id="report-box"></div></div>'
body += '</div><!-- /main-view -->'
body += tab_html
body += '</div><!-- /workspace -->'
body += '<button id="floatSubmit" class="floatSubmit" onclick="floatSubmitClick()" style="display:none"><b>交卷</b><span>0/0</span></button>'
body += '<button class="toTop" onclick="window.scrollTo({top:0,behavior:\'smooth\'})">↑</button>'
body += '<div id="cfg-modal" style="display:none"></div>'
body += '<div id="mgr-modal" style="display:none"></div>'
body += '</div><!-- /app -->'

# 管理员独立后台：登录后 role=admin 时显示，完全不渲染用户的刷题视图
body += '''<div id="admin-app">
  <div class="ad-top">
    <div class="ad-brand"><span class="ad-shield">🛡️</span><span>考试复习 · 管理后台</span></div>
    <div class="ad-who"><span id="ad-who-name">管理员</span><button class="ad-logout" onclick="authLogout()">退出登录</button></div>
  </div>
  <div class="ad-tabs">
    <button class="ad-tab active" data-ad="users" onclick="adSwitch('users')">👥 用户管理</button>
    <button class="ad-tab" data-ad="materials" onclick="adSwitch('materials')">📚 公共科目</button>
  </div>
  <div class="ad-wrap">
    <div class="ad-page on" id="ad-users">
      <div class="ad-card">
        <h3>👥 全部用户</h3>
        <div class="ad-toolbar">
          <input class="ad-search" id="ad-user-search" placeholder="搜索账号 / 昵称" oninput="adRenderUsers()">
          <button class="btn btn-primary" onclick="adEditUser()" style="flex:none">＋ 添加用户</button>
        </div>
        <div id="ad-user-list"><div class="ad-empty">加载中…</div></div>
      </div>
    </div>
    <div class="ad-page" id="ad-materials">
      <div class="ad-card">
        <h3>📚 公共科目</h3>
        <div class="ad-toolbar">
          <input class="ad-search" id="ad-mat-search" placeholder="搜索科目名称" oninput="adRenderMaterials()">
          <button class="btn btn-ghost" onclick="adImportFromUsers()" style="flex:none">⤓ 从账号导入</button>
          <button class="btn btn-primary" onclick="adEditMaterial()" style="flex:none">＋ 添加科目</button>
        </div>
        <div class="ad-hint">这里添加的科目会出现在所有用户的「科目管理 → 公共科目」里，用户选「需要」才生成练习题，选「不需要」就不生成、可随时移除；用户自己也能添加自己的科目。上面「从账号导入」可以把某个账号已经在练的课程直接收进来。</div>
        <div id="ad-mat-list"><div class="ad-empty">加载中…</div></div>
      </div>
    </div>
  </div>
</div>
<div id="ad-modal" style="display:none"></div>
<div class="ad-toast" id="ad-toast"></div>'''
body += '<script>\n'+js+'\n</script>\n'
# 注册 Service Worker（PWA 可安装 + 离线）
body += """<script>
if('serviceWorker' in navigator){ window.addEventListener('load',function(){
  navigator.serviceWorker.register('./sw.js?sharecode=5MCIOOJZOB').catch(function(){});
});}
</script>"""

CSS += """
/* ===== 账号登录 / 注册 ===== */
#auth-gate{position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;padding:24px 18px;
  background:linear-gradient(135deg,#1e3a8a,#2563eb 55%,#7c3aed);overflow:auto}
.auth-card{width:100%;max-width:390px;background:#fff;border-radius:22px;padding:30px 24px 26px;box-shadow:0 22px 60px rgba(0,0,0,.3)}
.auth-logo{text-align:center;font-size:42px;line-height:1}
.auth-card h1{font-size:19px;text-align:center;margin:10px 0 2px;color:#1e3a8a;font-weight:800}
.auth-sub{text-align:center;font-size:12px;color:#6b7280;margin-bottom:18px}
.auth-tabs{display:flex;background:#f1f3f8;border-radius:11px;padding:4px;margin-bottom:14px}
.auth-tabs button{flex:1;border:none;background:none;padding:10px;border-radius:8px;font-size:14px;font-weight:800;color:#6b7280;cursor:pointer;transition:.2s}
.auth-tabs button.active{background:#fff;color:#4f46e5;box-shadow:0 2px 8px rgba(0,0,0,.09)}
.auth-card input{width:100%;padding:12px 14px;border:1px solid #d1d5db;border-radius:11px;font-size:14px;margin-bottom:10px;outline:none;box-sizing:border-box}
.auth-card input:focus{border-color:#4f46e5;box-shadow:0 0 0 3px rgba(79,70,229,.13)}
.auth-card button.submit{width:100%;padding:13px;border:none;border-radius:11px;background:#4f46e5;color:#fff;font-size:15px;font-weight:800;cursor:pointer;letter-spacing:2px}
.auth-card button.submit:active{transform:scale(.99)}
#auth-err{min-height:18px;text-align:center;color:#dc2626;font-size:12px;margin-bottom:6px}
.auth-foot{text-align:center;font-size:11px;color:#9ca3af;margin-top:16px;line-height:1.7}
.auth-public{display:flex;align-items:center;gap:6px;flex-wrap:wrap;justify-content:center;margin-top:14px;padding:10px 12px;background:#eef2ff;border:1px dashed #a5b4fc;border-radius:11px;font-size:12px;color:#4338ca;cursor:pointer;transition:.2s}
.auth-public:active{transform:scale(.99);background:#e0e7ff}
.auth-public b{color:#3730a3}
.auth-public-tag{background:#4f46e5;color:#fff;border-radius:6px;padding:2px 7px;font-size:11px;font-weight:800}
.auth-public-go{margin-left:auto;color:#6366f1;font-size:11px;white-space:nowrap}
.auth-chip{background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.38);color:#fff;border-radius:20px;padding:5px 10px;font-size:12px;cursor:pointer;white-space:nowrap;max-width:130px;overflow:hidden;text-overflow:ellipsis}
/* 窄屏顶栏控件多，标题容易被挤断：账号只留头像，考试按钮收窄 */
@media(max-width:520px){#auth-chip-name{display:none}.auth-chip{padding:6px 9px;max-width:none}.tb-exam{max-width:104px}}

/* ===== 管理员独立后台（不加载用户界面） ===== */
#admin-app{display:none;min-height:100vh;background:#f2f4f9;padding-bottom:40px}
.ad-top{background:linear-gradient(120deg,#0f172a,#334155 60%,#475569);color:#fff;padding:16px 20px;
  display:flex;align-items:center;justify-content:space-between;gap:12px;position:sticky;top:0;z-index:20;box-shadow:0 4px 18px rgba(15,23,42,.25)}
.ad-top .ad-brand{font-size:18px;font-weight:800;display:flex;align-items:center;gap:9px}
.ad-top .ad-brand .ad-shield{width:34px;height:34px;border-radius:10px;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center;font-size:19px}
.ad-top .ad-who{font-size:12px;opacity:.9;display:flex;align-items:center;gap:10px}
.ad-top .ad-logout{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.3);color:#fff;
  border-radius:9px;padding:6px 12px;font-size:12px;cursor:pointer;font-weight:700}
.ad-top .ad-logout:active{transform:scale(.96)}
.ad-tabs{display:flex;gap:6px;background:#e9ecf3;padding:10px 14px 0;position:sticky;top:66px;z-index:19}
.ad-tab{flex:1;border:none;background:none;padding:11px 6px;border-radius:11px 11px 0 0;font-size:13px;font-weight:800;
  color:var(--sub);cursor:pointer;transition:.18s}
.ad-tab.active{background:#fff;color:var(--app);box-shadow:0 -2px 10px rgba(31,39,51,.05)}
.ad-wrap{max-width:1040px;margin:0 auto;padding:18px 14px}
.ad-page{display:none}.ad-page.on{display:block;animation:fade .25s}
.ad-card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px;margin-bottom:14px;box-shadow:var(--shadow)}
.ad-card h3{font-size:16px;margin:0 0 14px;display:flex;align-items:center;gap:8px}
.ad-toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
.ad-toolbar .btn{flex:none}
.ad-search{flex:1;min-width:160px;border:1px solid var(--line);border-radius:10px;padding:9px 12px;font-size:13px;font-family:inherit}
.ad-table{width:100%;border-collapse:collapse;font-size:13px}
.ad-table th,.ad-table td{border-bottom:1px solid var(--line);padding:10px 8px;text-align:left;vertical-align:middle}
.ad-table th{color:var(--sub);font-size:12px;font-weight:700;background:#fafbff}
.ad-table td .u-name{font-weight:800}
.ad-role{display:inline-block;border-radius:6px;padding:2px 8px;font-size:11px;font-weight:700;white-space:nowrap}
#ad-modal .modal.wide{max-width:720px}
#ad-modal .ad-table th,#ad-modal .ad-table td{white-space:nowrap}
.ad-role.admin{background:#fef3c7;color:#b45309}.ad-role.user{background:var(--c1l);color:var(--c1)}
.ad-acts{display:flex;gap:5px;flex-wrap:wrap}
.sm-only{display:none}
@media(max-width:700px){
  .ad-top{padding:12px 12px;gap:8px}
  .ad-top .ad-brand{font-size:14px;gap:7px;min-width:0;letter-spacing:-.2px}
  .ad-top .ad-brand>span{white-space:nowrap}
  .ad-top .ad-brand .ad-shield{width:28px;height:28px;font-size:16px;flex:none}
  .ad-top .ad-who{font-size:11px;gap:6px;white-space:nowrap;flex:none}
  .ad-top .ad-logout{padding:5px 9px;white-space:nowrap}
  .ad-tabs{top:52px}
  .ad-wrap{padding:12px 10px}
  .ad-card{padding:12px;overflow-x:auto}
  #ad-users .ad-table{min-width:100%}
  .sm-hide{display:none}
  .sm-only{display:inline}
  #ad-users .ad-acts{flex-direction:column;gap:4px;align-items:stretch}
  #ad-users .ad-acts .btn-mini{font-size:10px;padding:4px 5px;white-space:nowrap}
  #ad-users .ad-table th,#ad-users .ad-table td{white-space:nowrap;padding:9px 6px;font-size:12px}
  #ad-users .ad-table th:nth-child(2),#ad-users .ad-table td:nth-child(2),
  #ad-users .ad-table th:nth-child(4),#ad-users .ad-table td:nth-child(4){display:none}
  #ad-users .ad-table .u-name{font-size:13px;white-space:nowrap}
  #ad-modal .modal.wide{max-width:100%;padding:14px}
  #ad-modal .ad-table{min-width:100%}
  #ad-modal .ad-table th:nth-child(2),#ad-modal .ad-table td:nth-child(2),
  #ad-modal .ad-table th:nth-child(3),#ad-modal .ad-table td:nth-child(3),
  #ad-modal .ad-table th:nth-child(5),#ad-modal .ad-table td:nth-child(5){display:none}
  #ad-modal .ad-table th,#ad-modal .ad-table td{white-space:normal;font-size:11px}
  #ad-modal .ad-table th,#ad-modal .ad-table td{padding:8px 5px;font-size:11px}
}
.ad-empty{text-align:center;color:var(--sub);padding:28px 10px;font-size:13px}
.ad-mat-text{font-size:12px;color:var(--sub);line-height:1.6}
.ad-src{display:inline-block;font-size:11px;color:#7c3aed;background:#f3eeff;border:1px solid #e4d9ff;border-radius:8px;padding:1px 7px;margin:3px 0 2px}
.ad-sub-btn{display:block;text-align:left;border:1px solid #dbe3ff;background:#f5f7ff;color:var(--app);border-radius:9px;padding:5px 9px;font-size:12px;font-weight:800;cursor:pointer;font-family:inherit;max-width:210px}
.ad-sub-btn:hover{background:#ecefff;border-color:#bcc9ff}
.ad-sub-btn b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-weight:600;color:#6b7280;font-size:11px;line-height:1.5;margin-top:2px;white-space:normal}
.ad-sub-btn.ad-sub-empty{font-weight:600;color:#9aa4b8;background:#f8fafc;border-color:#e5e9f2;font-size:11px;padding:6px 9px}
.ad-link{cursor:pointer;color:#4338ca;text-decoration:underline dotted;text-underline-offset:3px}
.ad-link:hover{color:#6d28d9}
.ad-kv{display:grid;grid-template-columns:1fr 1fr;gap:8px 14px;margin-bottom:14px}
.ad-kv>div{background:#f7f9fc;border:1px solid #e9edf5;border-radius:10px;padding:8px 10px;font-size:12px;color:#6b7280;min-width:0}
.ad-kv b{display:block;color:#1f2937;font-size:13px;margin-top:3px;word-break:break-all}
.ad-sub-title{font-size:13px;font-weight:800;color:#374151;margin:2px 0 8px}
.ad-field-tip{font-size:11px;font-weight:500;color:#9ca3af;margin-top:4px}
.ad-field{display:block;font-size:13px;font-weight:700;margin-bottom:12px}
.ad-field input,.ad-field select,.ad-field textarea{display:block;width:100%;border:1px solid var(--line);
  border-radius:10px;padding:10px 12px;font-size:14px;margin-top:5px;font-family:inherit;box-sizing:border-box}
.ad-field textarea{resize:vertical;min-height:150px;line-height:1.7}
.ad-hint{font-size:11px;color:var(--sub);margin:-4px 0 12px;line-height:1.6}
.ad-toast{position:fixed;left:50%;top:80px;transform:translateX(-50%);z-index:100;background:#111827;color:#fff;
  font-size:13px;padding:10px 18px;border-radius:22px;box-shadow:0 6px 22px rgba(0,0,0,.28);display:none;max-width:90vw;text-align:center}
@media(min-width:900px){
  #admin-app{padding-bottom:0}
  .ad-wrap{padding:24px 28px}
  .ad-tabs{justify-content:center;gap:12px}
  .ad-tab{flex:none;padding:13px 30px}
  .ad-table{font-size:14px}
  .ad-grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  /* 用户工作台宽屏：这些规则放在最后，覆盖前面的手机端定义 */
  .app{max-width:960px;border-radius:20px;margin:18px auto;padding-bottom:24px;overflow:visible}
  .topbar{border-radius:20px 20px 0 0;padding:18px 28px}
  .tb-title{font-size:23px}
  .view{padding:24px 28px 30px}
  .pg-head h2{font-size:22px}
  .dash-cards{grid-template-columns:repeat(4,1fr);gap:16px}
  .grid2{grid-template-columns:1fr 1fr;gap:16px}
  .card{padding:20px;border-radius:18px}
  .tabbar{position:sticky;top:0;bottom:auto;left:auto;transform:none;max-width:960px;width:100%;
    border-radius:0 0 16px 16px;border-top:none;border-bottom:1px solid var(--line);
    padding:10px 4px;box-shadow:0 3px 16px rgba(31,39,51,.06);z-index:25}
  .tabbar-item{flex-direction:row;gap:8px;padding:10px 0;font-size:14px}
  /* 电脑端板块切换按内容自适应，不拉满整行 */
  .board-switch{display:inline-flex;max-width:100%;margin-top:10px}
  .board-btn{flex:0 0 auto;padding:8px 18px;font-size:13px}
  .board-btn .bb-sub{opacity:.85}
}
/* ===== 电脑端网页式布局：首页/做题/专注/统计导航固定在左侧，主内容在右 ===== */
@media(min-width:1000px){
  body{background:linear-gradient(180deg,#eef1f8,#e7ebf5);min-height:100vh}
  .app{max-width:1260px;margin:24px auto;padding-bottom:0;background:#eef1f7;border:1px solid #e2e7f1;
    border-radius:24px;overflow:visible;box-shadow:0 18px 60px rgba(30,41,59,.12)}
  .topbar{border-radius:24px 24px 0 0;padding:20px 30px}
  .workspace{display:grid;grid-template-columns:236px minmax(0,1fr);gap:20px;align-items:start;padding:20px 24px 26px}
  .main-view{min-width:0;background:#f7f8fc;border:1px solid #e7eaf2;border-radius:20px;
    padding:24px 26px 28px;min-height:calc(100vh - 240px);box-shadow:inset 0 1px 0 #fff}
  .main-view .view{padding:0}
  .tabbar{order:-1;display:flex;flex-direction:column;gap:8px;position:sticky;top:24px;bottom:auto;left:auto;right:auto;
    transform:none;width:auto;max-width:none;border:1px solid var(--line);border-radius:20px;padding:14px;
    background:#fff;box-shadow:0 8px 28px rgba(31,39,51,.07);z-index:5}
  .side-head{display:flex;flex-direction:column;gap:2px;padding:4px 8px 12px;border-bottom:1px solid var(--line);margin-bottom:4px}
  .side-head b{font-size:15px;color:#1f2937;letter-spacing:.2px}
  .side-head span{font-size:11px;color:#94a3b8}
  .tabbar-item{flex:none;width:100%;flex-direction:row;justify-content:flex-start;align-items:center;gap:12px;
    padding:13px 14px;border-radius:12px;font-size:15px;font-weight:700;color:#475569;text-align:left;transition:.15s}
  .tabbar-item:hover{background:#f5f7ff;color:var(--app)}
  .tabbar-item.active{background:linear-gradient(120deg,#eef2ff,#f5f3ff);color:var(--app);box-shadow:inset 0 0 0 1px #e0e7ff}
  .tabbar-item .ti-ico{font-size:20px;filter:none;opacity:1;transform:none}
  .side-foot{display:block;margin-top:8px;padding:10px 8px 2px;border-top:1px dashed var(--line);font-size:11px;color:#94a3b8;line-height:1.6}
  .toTop,.floatSubmit{right:calc((100vw - min(1260px, 100vw - 48px))/2 + 30px)}
  .toTop{bottom:56px}.floatSubmit{bottom:104px}
}
/* ===== v94: 快捷导航(平板/电脑)、做题记录分科分类型、学习报告进度 ===== */
/* 手机端默认隐藏新增快捷导航项，平板/电脑端显示 */
.tabbar-item.wide-only{display:none}
@media(min-width:620px){
  .tabbar-item.wide-only{display:flex}
}
/* 做题记录：科目标签 + 刷题/模拟卷切换 */
.hist-tabs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
.hist-tab{border:1px solid var(--line);background:#fff;color:var(--sub);border-radius:18px;padding:5px 13px;font-size:12px;font-weight:700;cursor:pointer;transition:.15s}
.hist-tab.on{background:var(--app);color:#fff;border-color:var(--app)}
.hist-kind-tabs{display:flex;gap:8px;margin-bottom:10px}
.hk-tab{flex:1;border:1px solid var(--line);background:#fff;color:var(--sub);border-radius:11px;padding:9px 6px;font-size:12px;font-weight:700;cursor:pointer;transition:.15s}
.hk-tab b{color:var(--app)}
.hk-tab.on{background:linear-gradient(120deg,#eef2ff,#f5f3ff);color:var(--app);border-color:#c7d2fe}
.hk-tab.on b{color:var(--app)}
.hist-summary{background:#f8fafc;border:1px solid var(--line);border-radius:10px;padding:9px 12px;font-size:12px;color:var(--sub);line-height:1.7;margin-bottom:10px}
.hist-summary b{color:var(--app);font-size:13px}
/* 学习报告里的学习进度卡片 */
.report-prog{margin-bottom:14px}
.report-prog .pc-head{margin-bottom:6px}

"""



head = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
<meta name="theme-color" content="#4f46e5">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="考试复习工作台">
<meta name="mobile-web-app-capable" content="yes">
<meta name="application-name" content="考试复习工作台">
<link rel="manifest" href="./manifest.json?sharecode=5MCIOOJZOB">
<link rel="apple-touch-icon" href="./icon-180.png?sharecode=5MCIOOJZOB">
<link rel="icon" type="image/png" href="./icon-192.png?sharecode=5MCIOOJZOB">
<title>考试复习工作台</title>
<style>
""" + CSS + """
</style></head><body>
"""
html = head + body + "</body>\n</html>\n"
# 分享码统一注入：页面内脚本、PWA 注册、帮助文案一次替换
html = html.replace("5MCIOOJZOB", SHARECODE)

# 产物：dist/index.html + dist/static/（PWA 资源）
os.makedirs(DIST, exist_ok=True)
shutil.copytree(os.path.join(SRC, "static"), os.path.join(DIST, "static"), dirs_exist_ok=True)
for name in ("sw.js", "manifest.json"):
    fp = os.path.join(DIST, "static", name)
    txt = open(fp, encoding="utf-8").read().replace("5MCIOOJZOB", SHARECODE)
    if name == "sw.js" and SW_CACHE:
        txt = re.sub(r"const CACHE = '[^']*';", "const CACHE = '" + SW_CACHE + "';", txt)
    open(fp, "w", encoding="utf-8").write(txt)
out = os.path.join(DIST, "index.html")
open(out, "w", encoding="utf-8").write(html)
print("生成:", out)
print("大小:", len(html), "字节 | 分享码:", SHARECODE, "| SW:", SW_CACHE or "沿用现有版本")
