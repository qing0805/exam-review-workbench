# -*- coding: utf-8 -*-
"""考试复习工作台 - 轻量后端
1) 托管单页网站 + PWA 资源（站点根默认 dist/，可用 SITE_DIR 覆盖）
2) /api/parse  文档上传 -> 纯文本（docx / pdf / txt / md）
3) /api/grade  拍照代码题 -> 调用 OpenAI 兼容视觉模型判分
4) /api/sync   按恢复码跨设备同步进度（数据目录默认 data/，可用 DATA_DIR 覆盖）
"""
import os, io, json, re, base64, mimetypes, time, hashlib, hmac, secrets, gzip, threading
import requests
from flask import Flask, request, jsonify, send_from_directory, Response

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_DIR = os.environ.get('SITE_DIR', os.path.join(ROOT, 'dist'))  # 构建产物目录
# 线上目录没有 dist/ 子目录，index.html 直接放在根目录，自动回退
if not os.path.isfile(os.path.join(SITE_DIR, 'index.html')):
    SITE_DIR = ROOT
app = Flask(__name__, static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 24 * 1024 * 1024  # 24MB


@app.after_request
def _cors(resp):
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    # 页面与脚本每次都向服务端校验，保证改版后打开链接立刻拿到最新版本
    if not request.path.startswith('/api/'):
        resp.headers['Cache-Control'] = 'no-cache'
    # 大页面 / 同步数据压缩传输：首页约 800KB、同步包常达数百 KB，gzip 后只有 1/4 左右，
    # 手机弱网下首屏和同步会明显快很多。
    try:
        ae = (request.headers.get('Accept-Encoding') or '').lower()
        ct = (resp.mimetype or '').lower()
        if (resp.status_code == 200 and 'gzip' in ae and not resp.headers.get('Content-Encoding')
                and ct in ('text/html', 'application/json', 'application/javascript', 'text/javascript', 'text/css', 'image/svg+xml')):
            if getattr(resp, 'direct_passthrough', False):
                resp.direct_passthrough = False
            data = resp.get_data()
            if len(data) >= 1024:
                resp.set_data(gzip.compress(data, compresslevel=5))
                resp.headers['Content-Encoding'] = 'gzip'
                resp.headers['Content-Length'] = str(len(resp.get_data()))
                resp.headers['Vary'] = 'Accept-Encoding'
    except Exception:
        pass
    return resp


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def static_files(path):
    if not path or path == 'index.html':
        return send_from_directory(SITE_DIR, 'index.html')
    # 只允许 static 目录，防目录穿越
    if path.startswith('static/'):
        return send_from_directory(SITE_DIR, path)
    if path in ('manifest.json', 'sw.js', 'icon-192.png', 'icon-512.png', 'icon-180.png'):
        return send_from_directory(os.path.join(SITE_DIR, 'static'), path)
    return send_from_directory(SITE_DIR, path if os.path.isfile(os.path.join(SITE_DIR, path)) else 'index.html')


@app.route('/api/health')
def health():
    return jsonify({'ok': True, 'service': 'qing-fx'})


# ---------- 文档解析 ----------
def parse_docx(data):
    from docx import Document
    doc = Document(io.BytesIO(data))
    parts = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            parts.append(t)
    for tbl in doc.tables:
        for row in tbl.rows:
            cells = [c.text.strip() for c in row.cells]
            line = ' | '.join([c for c in cells if c])
            if line.strip(' |'):
                parts.append(line)
    return '\n'.join(parts)


def parse_pdf(data):
    try:
        import fitz  # pymupdf
        doc = fitz.open(stream=data, filetype='pdf')
        return '\n'.join(page.get_text() for page in doc)
    except Exception:
        import pdfplumber
        out = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                out.append(page.extract_text() or '')
        return '\n'.join(out)


@app.route('/api/parse', methods=['POST', 'OPTIONS'])
def api_parse():
    if request.method == 'OPTIONS':
        return Response(status=204)
    try:
        f = request.files.get('file')
        if not f:
            return jsonify({'error': '未收到文件'}), 400
        name = (f.filename or '').lower()
        data = f.read()
        if name.endswith('.docx'):
            text = parse_docx(data)
        elif name.endswith('.doc'):
            return jsonify({'error': '不支持旧版 .doc，请另存为 .docx 后上传'}), 400
        elif name.endswith('.pdf'):
            text = parse_pdf(data)
        else:
            text = data.decode('utf-8', errors='ignore')
        text = re.sub(r'\n{3,}', '\n\n', text).strip()
        if len(text) < 10:
            return jsonify({'error': '未能从文档中提取到足够文本，请确认文档内容'}), 422
        return jsonify({'ok': True, 'text': text, 'chars': len(text)})
    except Exception as e:
        return jsonify({'error': '文档解析失败：' + str(e)}), 500


# ---------- 拍照判分（OpenAI 兼容视觉模型） ----------
def build_messages(payload):
    stem = payload.get('stem', '')
    ref = payload.get('ref', '')
    per = payload.get('per', 5)
    kp = payload.get('kp', '')
    img = payload.get('image', '')  # data:image/...;base64,...
    text = str(payload.get('text', '') or '').strip()
    if img:
        sys = (
            "你是一位严谨的期末考试的阅卷老师。学生提交了作答（文字和/或照片），"
            "请你识别并对照题目和参考答案要点进行评分。\n"
            "要求：\n"
            "1) 只根据学生实际写出的内容评分，写错、空着、看不清的部分不给分；\n"
            "2) 按要点给分，合理即可给分，不要因为表述不同而全盘否定；\n"
            "3) 务必返回严格的 JSON，不要有任何多余文字；\n"
            "4) confidence 表示你对本次评分的把握程度（0到1）：答案清晰、要点明确时给 0.85 以上；"
            "照片看不清、答案模糊或只能部分判断时给 0.7 以下，方便系统留给人工复核。\n"
            "JSON 格式：\n"
            '{"score": <0到' + str(per) + '的数字>, "recognized": "<你识别到的答案文字>", '
            '"comment": "<简短点评：哪些要点答对、哪些缺失或错误>", "full": <满分' + str(per) + '>, '
            '"confidence": <0到1的把握程度>}'
        )
    else:
        sys = (
            "你是一位严谨的期末考试的阅卷老师。学生提交的是文字作答，"
            "请你对照题目和参考答案要点评分。\n"
            "要求：\n"
            "1) 只在学生实际写出内容的基础上给分，没答到的要点不给分；\n"
            "2) 按要点给分，意思对即可，不要因为表述不同而全盘否定；\n"
            "3) 务必返回严格的 JSON，不要有任何多余文字；\n"
            "4) confidence 表示你对本次评分的把握程度（0到1）：答案清晰、要点明确时给 0.85 以上；"
            "答案模糊或只能部分判断时给 0.7 以下，方便系统留给人工复核。\n"
            "JSON 格式：\n"
            '{"score": <0到' + str(per) + '的数字>, "comment": "<简短点评：哪些要点答对、哪些缺失或错误>", '
            '"full": <满分' + str(per) + '>, "confidence": <0到1的把握程度>}'
        )
    user_text = (
        "【题目】\n" + stem + "\n\n"
        "【知识点】\n" + (kp or '综合') + "\n\n"
        "【参考答案/评分要点】\n" + (ref or '（见题目解析）') + "\n\n"
        "【满分】" + str(per) + " 分\n\n"
    )
    if img:
        if text:
            user_text += "【学生文字作答】\n" + text + "\n\n"
        user_text += "下面是学生的作答照片，请识别并评分，只返回 JSON："
    else:
        user_text += "【学生文字作答】\n" + text + "\n\n请评分，只返回 JSON："
    content = [{"type": "text", "text": user_text}]
    if img:
        content.append({"type": "image_url", "image_url": {"url": img, "detail": "high"}})
    return [
        {"role": "system", "content": sys},
        {"role": "user", "content": content},
    ]


def extract_json(text):
    text = (text or '').strip()
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    m = re.search(r'\{[\s\S]*\}', text)
    if not m:
        raise ValueError('模型未返回 JSON：' + text[:200])
    obj = json.loads(m.group(0))
    return obj


@app.route('/api/grade', methods=['POST', 'OPTIONS'])
def api_grade():
    if request.method == 'OPTIONS':
        return Response(status=204)
    try:
        p = request.get_json(force=True) or {}
        endpoint = (p.get('endpoint') or '').strip()
        apikey = (p.get('apikey') or '').strip()
        model = (p.get('model') or '').strip()
        if not endpoint or not apikey or not model:
            return jsonify({'error': '请先在「AI 阅卷设置」填写接口地址、API Key 和模型名'}), 400
        # 规整 endpoint：允许填 base 或完整 chat/completions
        url = endpoint.rstrip('/')
        if not url.endswith('/chat/completions'):
            if url.endswith('/v1'):
                url += '/chat/completions'
            else:
                url += '/v1/chat/completions'
        if not (p.get('image') or str(p.get('text', '') or '').strip()):
            return jsonify({'error': '缺少作答内容：请先写答案或拍照上传'}), 400
        messages = build_messages(p)
        headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + apikey}
        body = {
            'model': model,
            'messages': messages,
            'temperature': 0.2,
            'max_tokens': 800,
        }
        # 部分视觉模型不支持 response_format，靠提示词约束即可
        r = requests.post(url, headers=headers, json=body, timeout=120)
        if r.status_code != 200:
            return jsonify({'error': '模型接口返回 ' + str(r.status_code) + '：' + r.text[:300]}), 502
        data = r.json()
        content = data['choices'][0]['message']['content']
        obj = extract_json(content)
        per = float(p.get('per', 5) or 5)
        score = obj.get('score', 0)
        try:
            score = max(0, min(per, float(score)))
        except Exception:
            score = 0
        try:
            confidence = max(0.0, min(1.0, float(obj.get('confidence', 1))))
        except Exception:
            confidence = 1.0
        return jsonify({
            'ok': True,
            'score': score,
            'full': per,
            'confidence': confidence,
            'recognized': str(obj.get('recognized', '')),
            'comment': str(obj.get('comment', '')),
            'raw': content[:1000],
        })
    except Exception as e:
        return jsonify({'error': '判分失败：' + str(e)}), 500


# ---------- AI 实时生成变式题（OpenAI 兼容文本模型） ----------
TYPE_LABELS = {
    'short': '简答题', 'think': '思考题', 'comprehensive': '综合应用题',
    'coding': '编程/程序分析题', 'blank': '填空题',
}


def build_variant_messages(payload):
    """构造『围绕知识点现场编新题』的 system/user 提示，要求严格 JSON。"""
    kps = payload.get('kps') or []
    if isinstance(kps, str):
        kps = [k.strip() for k in kps.split('|') if k.strip()]
    kps = [str(k)[:60] for k in kps][:12]
    subject = str(payload.get('subject') or '')[:60]
    requests = payload.get('requests') or []  # [{type, count, per, sample_stems:[...]}]
    if not isinstance(requests, list):
        requests = []
    requests = requests[:8]

    parts = []
    for r in requests:
        ty = str(r.get('type') or 'short')[:20]
        label = TYPE_LABELS.get(ty, '题目')
        cnt = max(1, min(6, int(r.get('count') or 2)))
        per = r.get('per')
        try:
            per = float(per)
        except Exception:
            per = 10.0
        per = max(1, min(50, per))
        samples = [str(s)[:200] for s in (r.get('sample_stems') or [])][:3]
        parts.append(
            '- 题型【' + label + '】出 ' + str(cnt) + ' 道，每题满分 ' + _fmt_num(per) + ' 分。'
            + (' 参考下列原题的考查方式，但不要照抄，要真正换情境/换数据/换问法：\n'
               + '\n'.join('  ① ' + s for s in samples) if samples else '')
        )
    req_text = '\n'.join(parts) or '- 出 2 道简答题，每题 10 分。'

    sys = (
        "你是一位严谨的大学期末考试出题老师。你的任务是为学生编『变式题』："
        "围绕指定知识点出全新的题目，换情境、换数据、换问法，但考查的知识本质不变。"
        "这些题用于考前练习，答案与评分要点必须准确、自洽。\n"
        "要求：\n"
        "1) 每道题都要给出【题干】【参考答案/评分要点】【简要解析】【知识点】；\n"
        "2) 编程/程序分析题、程序改错题的参考答案要给出可运行或逻辑正确的代码与预期输出；"
        "程序改错题要写明错在哪几处、为什么错以及改正后的完整代码；\n"
        "3) 严格按请求里列出的题型和题量出题，只出该具体题型，不要擅自改成别的题型，"
        "也不要把多个题型混成一道题；不要输出请求之外的题型；\n"
        "4) 题干、参考答案中出现的程序代码必须用 markdown 围栏（```python ... ```）包裹，"
        "代码保留原始换行与缩进，方便前端按代码块展示；\n"
        "5) 题目难度贴近原题样例；不要出现超出该知识点的偏题怪题；\n"
        "6) 参考答案和解析保持简洁准确，不要冗长展开，确保所有题都能完整输出；\n"
        "7) 务必返回严格的 JSON，不要有任何多余文字、JSON 外层不要用 markdown 代码块包裹。\n"
        "JSON 格式：\n"
        '{"sections":[{"type":"<题型英文代码>","questions":['
        '{"stem":"<题干，可用\\n换行，代码用 ```python 围栏>","ans":"<参考答案/评分要点>","explain":"<简要解析>","kp":"<知识点>"}'
        ']}]}\n'
        "其中 type 必须与请求里的题型英文代码一致（如 short/think/comprehensive/coding/blank）。"
    )
    user_text = (
        "【科目】" + (subject or '综合') + "\n\n"
        "【要围绕的知识点】\n" + ('、'.join(kps) if kps else '综合') + "\n\n"
        "【出题要求】\n" + req_text + "\n\n"
        "请编题，只返回 JSON："
    )
    return [
        {"role": "system", "content": sys},
        {"role": "user", "content": user_text},
    ]


def _fmt_num(x):
    try:
        f = float(x)
        return str(int(f)) if f == int(f) else str(f)
    except Exception:
        return str(x)


def normalize_variant_sections(obj, requests):
    """把模型返回的 JSON 规整为前端题库结构，丢弃非法题、补齐字段、限数量。"""
    out = []
    want = {}
    for r in (requests or []):
        ty = str(r.get('type') or 'short')[:20]
        try:
            cnt = max(1, min(6, int(r.get('count') or 2)))
        except Exception:
            cnt = 2
        want[ty] = cnt
    secs = obj.get('sections') if isinstance(obj, dict) else None
    if not isinstance(secs, list):
        raise ValueError('模型返回的 JSON 缺少 sections 数组')
    for sec in secs:
        if not isinstance(sec, dict):
            continue
        ty = str(sec.get('type') or '')[:20]
        if ty not in want or ty not in TYPE_LABELS:
            continue
        qs = sec.get('questions')
        if not isinstance(qs, list):
            continue
        clean = []
        for q in qs:
            if not isinstance(q, dict):
                continue
            stem = str(q.get('stem') or '').strip()
            if len(stem) < 4:
                continue
            ans = str(q.get('ans') or q.get('answer') or '').strip()
            clean.append({
                'stem': stem[:4000],
                'ans': ans[:8000],
                'explain': str(q.get('explain') or '').strip()[:8000],
                'kp': str(q.get('kp') or '').strip()[:80],
                'origin': 'adapted',
                'tier': 'variant',
                'aiVariant': True,
                'aiGen': True,
                'subjective': True,
                'score': 1,
            })
            if len(clean) >= want[ty]:
                break
        if clean:
            out.append({'type': ty, 'name': TYPE_LABELS[ty] + '·AI变式', 'questions': clean})
    # 请求了但模型没给的题型，不强行造，保证返回的都是真实生成的题
    if not out:
        raise ValueError('模型没有返回可用的题目')
    return out


_VARIANT_SECTION_RE = re.compile(
    r'(?<!\\)"type"\s*:\s*"(short|think|comprehensive|coding|blank)"[^{}]*?(?<!\\)"questions"\s*:\s*\[',
    re.S,
)


def salvage_variant_json(content):
    """模型输出被 max_tokens 截断时，抢救已经完整生成的题目对象，避免整次出题失败。"""
    text = content or ''
    dec = json.JSONDecoder()
    sections = []
    for m in _VARIANT_SECTION_RE.finditer(text):
        ty = m.group(1)
        i = m.end()
        qs = []
        while i < len(text):
            while i < len(text) and text[i] in ' \t\r\n,':
                i += 1
            if i >= len(text) or text[i] != '{':
                break
            try:
                obj, end = dec.raw_decode(text, i)
            except Exception:
                break
            if isinstance(obj, dict) and str(obj.get('stem') or '').strip():
                qs.append(obj)
            i = end
        if qs:
            sections.append({'type': ty, 'questions': qs})
    return {'sections': sections} if sections else None


def _variant_post(url, headers, model, messages, max_tokens):
    body = {
        'model': model,
        'messages': messages,
        'temperature': 0.8,
        'max_tokens': max_tokens,
    }
    return requests.post(url, headers=headers, json=body, timeout=120)


@app.route('/api/gen_variant', methods=['POST', 'OPTIONS'])
def api_gen_variant():
    if request.method == 'OPTIONS':
        return Response(status=204)
    try:
        p = request.get_json(force=True) or {}
        endpoint = (p.get('endpoint') or '').strip()
        apikey = (p.get('apikey') or '').strip()
        model = (p.get('model') or '').strip()
        if not endpoint or not apikey or not model:
            return jsonify({'error': '请先在「AI 阅卷设置」填写接口地址、API Key 和模型名'}), 400
        url = endpoint.rstrip('/')
        if not url.endswith('/chat/completions'):
            if url.endswith('/v1'):
                url += '/chat/completions'
            else:
                url += '/v1/chat/completions'
        requests_ = p.get('requests') or []
        if not requests_:
            return jsonify({'error': '缺少出题要求'}), 400
        messages = build_variant_messages(p)
        headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + apikey}

        # 出题要返回多道完整题干+答案+解析，2400 tokens 很容易把 JSON 截断；
        # 先给足 8192，某些模型上限较低返回 400 时再逐级降档重试。
        r = None
        used_budget = 0
        last_text = ''
        for budget in (8192, 4096, 2048):
            r = _variant_post(url, headers, model, messages, budget)
            if r.status_code == 200:
                used_budget = budget
                break
            last_text = r.text[:300]
            if r.status_code == 400 and ('max_tokens' in last_text.lower() or 'token' in last_text.lower() or 'range' in last_text.lower()):
                continue
            return jsonify({'error': '模型接口返回 ' + str(r.status_code) + '：' + last_text}), 502
        if r is None or r.status_code != 200:
            return jsonify({'error': '模型接口返回 ' + str(r.status_code) + '：' + last_text}), 502

        data = r.json()
        choice = (data.get('choices') or [{}])[0]
        content = ((choice.get('message') or {}).get('content') or '')
        obj = None
        parse_err = None
        try:
            obj = extract_json(content)
        except Exception as e:
            parse_err = e

        if obj is None:
            # 截断较严重时，先从已完整输出的题目里抢救；同时再用“精简输出”提示重试一次
            salvaged = None
            try:
                salvaged = salvage_variant_json(content)
            except Exception:
                salvaged = None
            retry_msgs = [messages[0], {
                'role': 'user',
                'content': messages[1]['content'] + '\n\n注意：务必精简每道题的参考答案与解析，严格控制总篇幅，并输出完整闭合的 JSON。',
            }]
            try:
                r2 = _variant_post(url, headers, model, retry_msgs, used_budget or 8192)
                if r2.status_code == 200:
                    d2 = r2.json()
                    c2 = (((d2.get('choices') or [{}])[0].get('message') or {}).get('content') or '')
                    try:
                        obj = extract_json(c2)
                        content = c2
                    except Exception as e2:
                        parse_err = e2
                        if salvaged is None:
                            try:
                                salvaged = salvage_variant_json(c2)
                            except Exception:
                                pass
            except Exception:
                pass
            if obj is None:
                if salvaged is not None:
                    obj = salvaged
                    partial = True
                else:
                    return jsonify({'error': 'AI 出题失败：模型返回内容不完整（' + str(parse_err) + '），请重试'}), 502

        sections = normalize_variant_sections(obj, requests_)
        out = {'ok': True, 'sections': sections, 'raw': content[:1200]}
        if obj.get('sections') and sum(len(s.get('questions') or []) for s in obj.get('sections') or []) < sum(
                max(1, min(6, int(x.get('count') or 2))) for x in requests_):
            out['partial'] = True
        return jsonify(out)
    except Exception as e:
        return jsonify({'error': 'AI 出题失败：' + str(e)}), 500


# ---------- 进度云备份（按恢复码存取，数据落在服务端磁盘） ----------
DATA_DIR = os.environ.get('DATA_DIR', os.path.join(ROOT, 'data'))
# 同一账号的进度写入加锁：手机和电脑同时交卷/保存时，避免两个请求共用同一个 .tmp 文件互相覆盖报 500
_SYNC_LOCKS = {}
_SYNC_LOCKS_GUARD = threading.Lock()


def _sync_lock_for(uid):
    with _SYNC_LOCKS_GUARD:
        lk = _SYNC_LOCKS.get(uid)
        if lk is None:
            lk = threading.Lock()
            _SYNC_LOCKS[uid] = lk
        return lk
try:
    os.makedirs(DATA_DIR, exist_ok=True)
except Exception:
    pass
UID_RE = re.compile(r'^[A-Za-z0-9_-]{4,32}$')
# 默认码与链接绑定：所有设备打开同一条裸链接都用这个码，服务端映射到用户真实进度文件，
# 这样电脑 / 手机 / 平板无需手动复制同进度链接也能自动共用进度。硬编码兜底防配置文件丢失。
SYNC_ALIAS = {'SC5MCIOOJZOB': 'QQ0TGEHPO'}
try:
    SYNC_ALIAS.update(json.loads(os.environ.get('SYNC_ALIAS_JSON', '{}')))
except Exception:
    pass
try:
    with open(os.path.join(DATA_DIR, 'sync_alias.json'), 'r', encoding='utf-8') as _f:
        SYNC_ALIAS.update(json.load(_f))
except Exception:
    pass


# ---------- 用户账号系统：一人一号一密码，进度按账号隔离，管理员可查看全部账号 ----------
USERS_FILE = os.path.join(DATA_DIR, 'users.json')
SECRET_FILE = os.path.join(DATA_DIR, 'auth_secret.json')
TOKEN_TTL = 30 * 24 * 3600  # 登录态 30 天
USERNAME_RE = re.compile(r'^[\w\u4e00-\u9fa5]{2,20}$', re.UNICODE)


def pw_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', str(password).encode('utf-8'),
                                 bytes.fromhex(salt), 120000)
    return 'pbkdf2$' + salt + '$' + digest.hex()


def pw_verify(password, stored):
    try:
        alg, salt, hexdigest = stored.split('$')
        if alg != 'pbkdf2':
            return False
        digest = hashlib.pbkdf2_hmac('sha256', str(password).encode('utf-8'),
                                     bytes.fromhex(salt), 120000)
        return hmac.compare_digest(digest.hex(), hexdigest)
    except Exception:
        return False


def auth_secret():
    try:
        if os.path.isfile(SECRET_FILE):
            return open(SECRET_FILE, encoding='utf-8').read().strip()
    except Exception:
        pass
    secret = secrets.token_hex(32)
    try:
        with open(SECRET_FILE, 'w', encoding='utf-8') as f:
            f.write(secret)
    except Exception:
        pass
    return secret


AUTH_SECRET = auth_secret()


def b64u(raw):
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


def unb64u(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))


def token_make(user):
    # v = 密码版本：改密码后旧令牌立即失效（老账号没有该字段时按 0 处理，不影响已有登录）
    payload = {'u': user['username'], 'r': user['role'], 'uid': user['uid'],
               'e': int(time.time()) + TOKEN_TTL,
               'v': int(user.get('pwd_ver', 0) or 0)}
    raw = json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    part = b64u(raw)
    sig = b64u(hmac.new(AUTH_SECRET.encode(), part.encode('utf-8'), hashlib.sha256).digest())
    return part + '.' + sig


def token_parse(token):
    try:
        part, sig = token.split('.', 1)
        expect = b64u(hmac.new(AUTH_SECRET.encode(), part.encode('utf-8'), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expect):
            return None
        payload = json.loads(unb64u(part).decode('utf-8'))
        if int(payload.get('e', 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def load_users():
    if os.path.isfile(USERS_FILE):
        try:
            obj = json.load(open(USERS_FILE, encoding='utf-8'))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def save_users(users):
    tmp = USERS_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)
    os.replace(tmp, USERS_FILE)


def seed_users():
    """首次运行预置：清的现有进度绑定到 liaoqing/root；另建管理员账号。"""
    users = load_users()
    changed = False
    if 'liaoqing' not in users:
        users['liaoqing'] = {
            'username': 'liaoqing', 'password': 'root', 'pass_hash': pw_hash('root'),
            'role': 'user', 'uid': 'QQ0TGEHPO', 'nickname': '清',
            'created': int(time.time() * 1000),
        }
        changed = True
    if 'admin' not in users:
        users['admin'] = {
            'username': 'admin', 'password': 'admin123', 'pass_hash': pw_hash('admin123'),
            'role': 'admin', 'uid': 'ADMINFX0001', 'nickname': '管理员',
            'created': int(time.time() * 1000),
        }
        changed = True
    if 'gk' not in users:
        # 公开体验账号：任何人可用 gk/gk123 登录，进度独立，互不影响
        users['gk'] = {
            'username': 'gk', 'password': 'gk123', 'pass_hash': pw_hash('gk123'),
            'role': 'user', 'uid': 'PUBLICGK0001', 'nickname': '公开体验',
            'created': int(time.time() * 1000),
        }
        changed = True
    if changed:
        save_users(users)
    return users


seed_users()


# ---------- 管理员维护的全局复习资料库（所有用户可读取、导入生成科目） ----------
MATERIALS_FILE = os.path.join(DATA_DIR, 'materials.json')


def load_materials():
    if os.path.isfile(MATERIALS_FILE):
        try:
            obj = json.load(open(MATERIALS_FILE, encoding='utf-8'))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def save_materials(mats):
    tmp = MATERIALS_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(mats, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MATERIALS_FILE)


def require_admin():
    """返回 (auth, None) 表示管理员；(None, Response) 表示拒绝。

    区分两种情况，前端据此决定是「回登录页」还是「提示换账号」：
      need_login    令牌缺失/过期/签名失效，账号被删或角色被降级 → 401
      no_permission 令牌有效但当前账号不是管理员 → 403
    """
    auth = auth_from_request()
    if not auth:
        return None, (jsonify({'ok': False, 'code': 'need_login',
                               'error': '登录状态已过期，请重新登录'}), 401)
    if auth.get('r') != 'admin':
        return None, (jsonify({'ok': False, 'code': 'no_permission',
                               'error': '当前账号不是管理员，请用管理员账号登录'}), 403)
    # 令牌里的 role 可能已过时：账号被删/被降级后旧令牌仍带 admin，这里以账号库为准
    user = load_users().get(auth.get('u'))
    if not user or user.get('role') != 'admin':
        return None, (jsonify({'ok': False, 'code': 'need_login',
                               'error': '管理员身份已失效，请重新登录'}), 401)
    return auth, None


def auth_from_request():
    """解析并校验令牌：签名/过期之外，还要求账号仍存在、进度码未变、密码未改。

    这样管理员在后台删号、改密、改角色后，旧令牌立刻失效，不会出现「人已删还能同步」。
    注意：公网预览网关会把请求头里的 Authorization 改写成平台自己的令牌（Bearer sit_...），
    所以不能只认 Authorization 头。前端统一在 /api/ 请求的 query 里也带上 token，
    这里按候选依次尝试，取第一个能通过签名校验的。
    """
    cands = []
    header = request.headers.get('Authorization', '')
    if header.startswith('Bearer '):
        cands.append(header[7:].strip())
    xt = request.headers.get('X-Auth-Token', '')
    if xt:
        cands.append(xt.strip())
    # query / 表单参数（GET 与 POST 都支持；网关不会改写 query）
    try:
        vals = request.values
    except Exception:
        vals = None
    if vals is not None:
        for key in ('token', 'access_token', 'auth_token'):
            v = vals.get(key, '')
            if v:
                cands.append(str(v))
    if request.is_json:
        body = request.get_json(silent=True) or {}
        if isinstance(body, dict):
            for key in ('token', 'access_token'):
                if body.get(key):
                    cands.append(str(body.get(key)))
    auth = None
    for token in cands:
        if not token:
            continue
        parsed = token_parse(token)
        if parsed:
            auth = parsed
            break
    if not auth:
        return None
    user = load_users().get(auth.get('u', ''))
    if not user:
        return None
    if str(user.get('uid', '')) != str(auth.get('uid', '')):
        return None
    if int(user.get('pwd_ver', 0) or 0) != int(auth.get('v', 0) or 0):
        return None
    # 角色以账号库为准：令牌签发后被降级的管理员立即失去管理权限
    auth = dict(auth)
    auth['r'] = user.get('role', 'user')
    auth['uid'] = user.get('uid', '')
    auth['u'] = user.get('username', auth.get('u', ''))
    return auth


def public_user(user):
    return {'username': user['username'], 'role': user['role'],
            'uid': user['uid'], 'nickname': user.get('nickname', user['username'])}


def new_uid(users):
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    used = {u.get('uid') for u in users.values()}
    while True:
        uid = ''.join(secrets.choice(alphabet) for _ in range(10))
        if uid not in used and not os.path.isfile(os.path.join(DATA_DIR, 'sync_' + uid + '.json')):
            return uid


@app.route('/api/auth/config')
def api_auth_config():
    return jsonify({'ok': True, 'auth': True})


@app.route('/api/auth/login', methods=['POST', 'OPTIONS'])
def api_auth_login():
    if request.method == 'OPTIONS':
        return Response(status=204)
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    password = str(p.get('password', ''))
    user = load_users().get(username)
    if not user or not pw_verify(password, user.get('pass_hash', '')):
        return jsonify({'ok': False, 'error': '账号或密码错误'}), 401
    return jsonify({'ok': True, 'token': token_make(user), 'user': public_user(user)})


@app.route('/api/auth/register', methods=['POST', 'OPTIONS'])
def api_auth_register():
    if request.method == 'OPTIONS':
        return Response(status=204)
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    password = str(p.get('password', ''))
    nickname = str(p.get('nickname', '')).strip()
    if not USERNAME_RE.match(username):
        return jsonify({'ok': False, 'error': '账号需 2-20 位字母、数字、下划线或中文'}), 400
    if len(password) < 4:
        return jsonify({'ok': False, 'error': '密码至少 4 位'}), 400
    if len(nickname) > 20:
        return jsonify({'ok': False, 'error': '昵称最多 20 个字'}), 400
    users = load_users()
    if username in users:
        return jsonify({'ok': False, 'error': '该账号已存在，请直接登录'}), 409
    user = {
        'username': username, 'password': password, 'pass_hash': pw_hash(password),
        'role': 'user', 'uid': new_uid(users), 'nickname': nickname or username,
        'created': int(time.time() * 1000),
    }
    users[username] = user
    save_users(users)
    return jsonify({'ok': True, 'token': token_make(user), 'user': public_user(user)})


@app.route('/api/auth/me')
def api_auth_me():
    auth = auth_from_request()
    if not auth:
        return jsonify({'ok': False, 'error': '未登录或登录已过期'}), 401
    user = load_users().get(auth.get('u', ''))
    if not user:
        return jsonify({'ok': False, 'error': '账号不存在'}), 401
    return jsonify({'ok': True, 'user': public_user(user)})


@app.route('/api/auth/profile', methods=['POST', 'OPTIONS'])
def api_auth_profile():
    """当前登录用户自行修改昵称 / 密码；与管理员后台改的是同一份账号数据。"""
    if request.method == 'OPTIONS':
        return Response(status=204)
    auth = auth_from_request()
    if not auth:
        return jsonify({'ok': False, 'error': '未登录或登录已过期'}), 401
    p = request.get_json(silent=True) or {}
    users = load_users()
    username = auth.get('u', '')
    if username not in users:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    u = users[username]
    changed_pwd = False
    if 'nickname' in p:
        nickname = str(p.get('nickname') or '').strip()
        if len(nickname) > 20:
            return jsonify({'ok': False, 'error': '昵称最多 20 个字'}), 400
        u['nickname'] = nickname or username
    if str(p.get('password') or ''):
        new_pw = str(p.get('password'))
        old_pw = str(p.get('oldPassword') or '')
        if not old_pw:
            return jsonify({'ok': False, 'error': '请输入当前密码'}), 400
        if not pw_verify(old_pw, u.get('pass_hash', '')):
            return jsonify({'ok': False, 'error': '当前密码不正确'}), 400
        if len(new_pw) < 4:
            return jsonify({'ok': False, 'error': '新密码至少 4 位'}), 400
        if new_pw == old_pw:
            return jsonify({'ok': False, 'error': '新密码不能和当前密码相同'}), 400
        u['password'] = new_pw
        u['pass_hash'] = pw_hash(new_pw)
        # 改密后旧令牌失效；同时把新令牌返回给当前设备，避免自己立刻被踢下线
        u['pwd_ver'] = int(time.time() * 1000)
        changed_pwd = True
    save_users(users)
    out = {'ok': True, 'user': public_user(u)}
    if changed_pwd:
        out['token'] = token_make(u)
    return jsonify(out)


# ---------- 读取账号云端进度里「已经有的科目」：给管理员看，并可一键收进资料库 ----------
def _read_sync_data(uid):
    """读某个账号的云端进度 data（解不出就返回空字典，不影响管理后台）。"""
    try:
        path = os.path.join(DATA_DIR, 'sync_' + str(uid) + '.json')
        obj = json.load(open(path, encoding='utf-8'))
        data = obj.get('data') or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _pc_val(data, key, default=None):
    """进度值可能是 b64: 前缀的 JSON 串，统一解成对象。"""
    v = data.get(key)
    if isinstance(v, str):
        if v.startswith('b64:'):
            try:
                v = base64.b64decode(v[4:]).decode('utf-8')
            except Exception:
                return default
        if not v:
            return default
        try:
            return json.loads(v)
        except Exception:
            return default
    return v if v is not None else default


# 内置科目的默认名称：名称匹配时才使用站点内联题库，避免把 s1 指向自定义课程时统计错位。
BUILTIN_SUBJ = {
    's1': '大数据采集与预处理技术A',
    's2': 'Spark 大数据计算',
    's3': '神经网络与深度学习',
    's4': 'Python程序设计',
}
_OBJ_TYPES = ('single', 'multiple', 'judge')
_SITE_BANK_CACHE = {'mtime': None, 'data': {}}


def _load_site_bank():
    """读取站点 index.html 里内联的完整题库（内置科目），按文件修改时间缓存。"""
    path = os.path.join(SITE_DIR, 'index.html')
    try:
        mtime = os.path.getmtime(path)
    except Exception:
        return {}
    if _SITE_BANK_CACHE['mtime'] == mtime and _SITE_BANK_CACHE['data'] is not None:
        return _SITE_BANK_CACHE['data']
    data = {}
    try:
        html = open(path, encoding='utf-8', errors='ignore').read()
        key = 'const BANK = '
        i = html.find(key)
        if i >= 0:
            obj, _ = json.JSONDecoder().raw_decode(html[i + len(key):])
            if isinstance(obj, dict):
                data = obj
    except Exception:
        data = {}
    _SITE_BANK_CACHE['mtime'] = mtime
    _SITE_BANK_CACHE['data'] = data
    return data


def _q_uid(q):
    s = q if isinstance(q, str) else str((q or {}).get('stem') or '')
    return re.sub(r'\s+', '', s)[:50]


def _subject_bank_questions(sid, data=None, name=None):
    """某科完整题库：自定义科读 fx_bank_<sid>，内置科读站点内联 BANK。
    返回 [(板块名, 题型, 题目字典), ...]；拿不到完整题库时返回 None。"""
    bank = None
    if data is not None:
        b = _pc_val(data, 'fx_bank_' + sid, None)
        if isinstance(b, dict) and b.get('sections'):
            bank = b
    if bank is None and sid in BUILTIN_SUBJ and (not name or name == BUILTIN_SUBJ[sid]):
        b = _load_site_bank().get(sid)
        if isinstance(b, dict) and b.get('sections'):
            bank = b
    if bank is None:
        return None
    out = []
    for sec in (bank.get('sections') or []):
        if not isinstance(sec, dict):
            continue
        sec_name = sec.get('name') or ''
        ty = sec.get('type') or 'single'
        for q in (sec.get('questions') or []):
            if not isinstance(q, dict):
                continue
            if not (q.get('stem') or '').strip():
                continue
            out.append((sec_name, ty, q))
    return out


def _subjects_digest(uid, data=None):
    """账号已有的科目 + 每科题库 / 已做 / 累计正确率 / 可导出题数。

    口径：
      题库   = 该科完整题库题数（内置科读内联题库，自定义科读 fx_bank_）
      已做   = 做题记录 + 通刷里真正练过的不同题目数（限定在本科题库内）
      正确率 = 已判分的客观题累计答对次数 / 累计作答次数（做题记录 + 通刷）
      可导出 = 能收进公共科目的完整题库题数
    """
    if data is None:
        data = _read_sync_data(uid)
    subs = _pc_val(data, 'fx_subjects', {}) or {}
    if not isinstance(subs, dict):
        return []
    log = _pc_val(data, 'fx_log', {}) or {}
    out = []
    for sid, meta in subs.items():
        if not isinstance(meta, dict):
            continue
        name = meta.get('name') or sid
        bank_qs = _subject_bank_questions(sid, data, name)
        bank_uids = {_q_uid(q) for _, _, q in bank_qs} if bank_qs is not None else None
        bank_total = len(bank_qs) if bank_qs is not None else 0
        practiced = set()
        right = wrong = 0
        recs = log.get(sid) if isinstance(log, dict) else None
        if isinstance(recs, list):
            for rec in recs:
                if not isinstance(rec, dict):
                    continue
                for q in (rec.get('detail') or []):
                    if not isinstance(q, dict):
                        continue
                    k = _q_uid(q)
                    if not k:
                        continue
                    if bank_uids is None or k in bank_uids:
                        practiced.add(k)
                    if q.get('graded') and (q.get('type') or '') in _OBJ_TYPES:
                        if q.get('wrong'):
                            wrong += 1
                        else:
                            right += 1
        swp = _pc_val(data, 'fx_sweep_' + sid, {}) or {}
        if isinstance(swp, dict):
            for k, v in swp.items():
                kk = _q_uid(k)
                in_bank = (not kk) or bank_uids is None or kk in bank_uids
                if kk and in_bank:
                    practiced.add(kk)
                if isinstance(v, dict) and in_bank:
                    if v.get('ok'):
                        right += 1
                    else:
                        wrong += 1
        # 老版本只有 fx_origin_ 累计记录（没有做题记录/通刷）时兜底
        if right + wrong == 0:
            org = _pc_val(data, 'fx_origin_' + sid, {}) or {}
            if isinstance(org, dict):
                for k, v in org.items():
                    if not isinstance(v, dict):
                        continue
                    kk = _q_uid(k)
                    if kk and (bank_uids is None or kk in bank_uids):
                        practiced.add(kk)
                    right += int(v.get('right') or 0)
                    wrong += int(v.get('wrong') or 0)
        # 可导出题数 = 完整题库题数；没有完整题库时退回当前卷题数
        qcount = bank_total
        if not qcount:
            cur = _pc_val(data, 'fx_cur_' + sid, {}) or {}
            if isinstance(cur, dict):
                for sec in (cur.get('sections') or []):
                    qcount += len(sec.get('questions') or [])
        total_ans = right + wrong
        out.append({
            'sid': sid,
            'name': name,
            'short': meta.get('short') or name,
            'bank': bank_total or qcount,
            'done': len(practiced),
            'right': right,
            'acc': round(right * 100.0 / total_ans) if total_ans else 0,
            'qcount': qcount,
        })
    return out


def _clean_tag(s):
    return re.sub(r'<[^>]+>', '', s or '').strip()


def _align_answer(q):
    """应用里选项会打乱，答案字母可能还是打乱前的。用解析里「正确答案 X：文本」重新对齐到当前选项。"""
    ans = q.get('ans') or ''
    opts = q.get('options') or []
    expl = _clean_tag(q.get('explain'))
    if opts and expl:
        m = re.search(r'正确答案\s*[A-Da-d]?\s*[：:]\s*[A-Da-d]?\s*[.．、]?\s*(.+)', expl)
        if m:
            txt = re.split(r'[。；;\n]', m.group(1).strip())[0].strip().rstrip('。').strip()
            for o in opts:
                ot = (o.get('t') or '').strip().rstrip('。').strip()
                if txt and ot and (txt == ot or (len(ot) >= 2 and (txt.startswith(ot) or ot.startswith(txt)))):
                    if o.get('k'):
                        ans = o['k']
                    break
            # 解析里的旧字母会误导，统一改成不带字母的说明
            expl = re.sub(r'正确答案\s*[A-Da-d]?\s*[：:]\s*[A-Da-d]?\s*[.．、]?\s*', '正确答案：', expl, count=1)
    return ans, expl


def _subject_questions(uid, sid):
    """抽出某科目带答案的题目（题干 / 选项 / 答案 / 解析）。
    优先用完整题库（内置内联题库 / 自定义 fx_bank_），避免只导出「当前一张卷子」的几道题；
    拿不到完整题库时退回当前卷 fx_cur（兼容老数据与测试数据）。"""
    data = _read_sync_data(uid)
    subs = _pc_val(data, 'fx_subjects', {}) or {}
    meta = subs.get(sid) if isinstance(subs, dict) else None
    name = (meta or {}).get('name') if isinstance(meta, dict) else None
    qs = []
    bank_qs = _subject_bank_questions(sid, data, name)
    if bank_qs:
        for sec_name, ty, q in bank_qs:
            opts = []
            for o in (q.get('options') or []):
                if isinstance(o, dict):
                    opts.append({'k': o.get('k') or '', 't': (o.get('t') or '').strip()})
            item = {
                'stem': (q.get('stem') or '').strip(), 'options': opts,
                'ans': q.get('ans') or '', 'explain': q.get('explain') or '',
                'type': q.get('type') or ty or 'single',
                'kp': q.get('kp') or '', 'src': q.get('src') or '',
                'section': sec_name,
            }
            item['ans'], item['explain'] = _align_answer(item)
            qs.append(item)
        return qs
    cur = _pc_val(data, 'fx_cur_' + sid, {}) or {}
    if not isinstance(cur, dict):
        return qs
    for sec in (cur.get('sections') or []):
        sec_name = sec.get('name') or ''
        for q in (sec.get('questions') or []):
            stem = (q.get('stem') or '').strip()
            if not stem:
                continue
            opts = []
            for o in (q.get('options') or []):
                if isinstance(o, dict):
                    opts.append({'k': o.get('k') or '', 't': (o.get('t') or '').strip()})
            item = {
                'stem': stem, 'options': opts, 'ans': q.get('ans') or '',
                'explain': q.get('explain') or '', 'type': q.get('type') or 'single',
                'kp': q.get('kp') or '', 'src': q.get('src') or '', 'section': sec_name,
            }
            item['ans'], item['explain'] = _align_answer(item)
            qs.append(item)
    return qs


def _subject_material_text(sub, owner, qs):
    lines = ['【%s】题目整理' % sub.get('name', '')]
    lines.append('来源账号：%s · 共 %d 题' % (owner, len(qs)))
    lines.append('')
    idx = 0
    last_sec = None
    for q in qs:
        sec = q.get('section') or ''
        if sec and sec != last_sec:
            last_sec = sec
            lines.append('')
            lines.append('一、' + sec)
        idx += 1
        lines.append('%d. %s' % (idx, q['stem']))
        for o in q.get('options') or []:
            lines.append('%s. %s' % (o.get('k'), o.get('t')))
        if q.get('ans'):
            lines.append('答案：%s' % q['ans'])
        if q.get('explain'):
            lines.append('解析：%s' % re.sub(r'<[^>]+>', '', q['explain']))
        lines.append('')
    return '\n'.join(lines).strip()


def _save_subject_material(owner, uid, sid):
    """把某账号某科目收进全局资料库；同名（同来源同科目）则更新。"""
    subs = {s['sid']: s for s in _subjects_digest(uid)}
    sub = subs.get(sid)
    if not sub:
        return None, '该账号没有这个科目'
    qs = _subject_questions(uid, sid)
    if not qs:
        return None, '这个科目还没有可导出的题目（先在应用里做过题再导入）'
    text = _subject_material_text(sub, owner, qs)
    mats = load_materials()
    mid = None
    for k, m in mats.items():
        src = m.get('source') or {}
        if src.get('username') == owner and src.get('sid') == sid:
            mid = k
            break
    now = int(time.time() * 1000)
    if not mid:
        mid = 'm' + secrets.token_hex(5)
    mats[mid] = {
        'name': sub['name'], 'text': text, 'chars': len(text),
        'source': {'username': owner, 'sid': sid, 'kind': 'subject', 'questions': len(qs)},
        'created': (mats.get(mid) or {}).get('created', now), 'updated': now,
        'by': 'admin',
    }
    save_materials(mats)
    return {'id': mid, 'name': sub['name'], 'questions': len(qs), 'chars': len(text)}, None


@app.route('/api/admin/users')
def api_admin_users():
    _, err = require_admin()
    if err:
        return err
    out = []
    for name, user in load_users().items():
        records = 0
        uid = user.get('uid', '')
        data = _read_sync_data(uid)
        try:
            log = _pc_val(data, 'fx_log', {}) or {}
            if isinstance(log, dict):
                records = sum(len(v) for v in log.values() if isinstance(v, list))
        except Exception:
            pass
        try:
            subjects = _subjects_digest(uid)
        except Exception:
            subjects = []
        last_sync = 0
        try:
            sp = os.path.join(DATA_DIR, 'sync_' + uid + '.json')
            if uid and os.path.isfile(sp):
                last_sync = int(os.path.getmtime(sp) * 1000)
        except Exception:
            pass
        out.append({
            'username': name, 'password': user.get('password', ''),
            'role': user.get('role', 'user'), 'uid': uid,
            'nickname': user.get('nickname', name), 'records': records,
            'created': user.get('created', 0), 'lastSync': last_sync,
            'subjects': subjects, 'subjectCount': len(subjects),
        })
    return jsonify({'ok': True, 'users': out})


@app.route('/api/admin/user/subjects')
def api_admin_user_subjects():
    """单个账号已有的科目明细（含可导出题数）。"""
    _, err = require_admin()
    if err:
        return err
    username = str(request.args.get('username', '')).strip()
    user = load_users().get(username)
    if not user:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    subs = _subjects_digest(user.get('uid', ''))
    mats = load_materials()
    imported = {}
    for mid, m in mats.items():
        src = m.get('source') or {}
        if src.get('username') == username:
            imported[src.get('sid')] = {'id': mid, 'name': m.get('name')}
    for s in subs:
        s['inLibrary'] = imported.get(s['sid'])
    return jsonify({'ok': True, 'username': username, 'subjects': subs})


@app.route('/api/admin/import-subject', methods=['POST', 'OPTIONS'])
def api_admin_import_subject():
    if request.method == 'OPTIONS':
        return Response(status=204)
    _, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    sid = str(p.get('sid', '')).strip()
    user = load_users().get(username)
    if not user:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    ok, msg = _save_subject_material(username, user.get('uid', ''), sid)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    return jsonify({'ok': True, 'material': ok})


@app.route('/api/admin/import-user-subjects', methods=['POST', 'OPTIONS'])
def api_admin_import_user_subjects():
    """把一个账号里已有的科目全部收进资料库，返回每科结果。"""
    if request.method == 'OPTIONS':
        return Response(status=204)
    _, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    user = load_users().get(username)
    if not user:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    done, failed = [], []
    for s in _subjects_digest(user.get('uid', '')):
        ok, msg = _save_subject_material(username, user.get('uid', ''), s['sid'])
        if ok:
            done.append(ok)
        else:
            failed.append({'sid': s['sid'], 'name': s['name'], 'error': msg})
    return jsonify({'ok': True, 'imported': done, 'failed': failed})


@app.route('/api/admin/user/add', methods=['POST', 'OPTIONS'])
def api_admin_user_add():
    if request.method == 'OPTIONS':
        return Response(status=204)
    _, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    password = str(p.get('password', ''))
    role = 'admin' if p.get('role') == 'admin' else 'user'
    nickname = str(p.get('nickname', '')).strip() or username
    if not USERNAME_RE.match(username):
        return jsonify({'ok': False, 'error': '账号需 2-20 位字母、数字、下划线或中文'}), 400
    if len(password) < 4:
        return jsonify({'ok': False, 'error': '密码至少 4 位'}), 400
    users = load_users()
    if username in users:
        return jsonify({'ok': False, 'error': '该账号已存在'}), 409
    users[username] = {
        'username': username, 'password': password, 'pass_hash': pw_hash(password),
        'role': role, 'uid': new_uid(users), 'nickname': nickname,
        'created': int(time.time() * 1000), 'pwd_ver': 0,
    }
    save_users(users)
    return jsonify({'ok': True, 'user': public_user(users[username])})


@app.route('/api/admin/user/update', methods=['POST', 'OPTIONS'])
def api_admin_user_update():
    if request.method == 'OPTIONS':
        return Response(status=204)
    auth, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    users = load_users()
    if username not in users:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    u = users[username]
    changed_pwd = False
    if 'password' in p and str(p.get('password') or ''):
        pw = str(p.get('password'))
        if len(pw) < 4:
            return jsonify({'ok': False, 'error': '密码至少 4 位'}), 400
        u['password'] = pw
        u['pass_hash'] = pw_hash(pw)
        # 改密后旧令牌全部失效：管理员重置密码后，对方设备需要重新登录
        u['pwd_ver'] = int(time.time() * 1000)
        changed_pwd = True
    if 'nickname' in p:
        nickname = str(p.get('nickname') or u['username']).strip() or u['username']
        if len(nickname) > 20:
            return jsonify({'ok': False, 'error': '昵称最多 20 个字'}), 400
        u['nickname'] = nickname
    if 'role' in p:
        # 不允许把最后一个管理员降级，避免无人可管理
        new_role = 'admin' if p.get('role') == 'admin' else 'user'
        if username == auth.get('u') and new_role != u.get('role'):
            return jsonify({'ok': False, 'error': '不能修改自己的角色，请让另一个管理员操作'}), 400
        if u.get('role') == 'admin' and new_role != 'admin':
            admins = [n for n, x in users.items() if x.get('role') == 'admin']
            if len(admins) <= 1:
                return jsonify({'ok': False, 'error': '至少要保留一个管理员'}), 400
        u['role'] = new_role
    save_users(users)
    out = {'ok': True, 'user': public_user(u)}
    # 管理员改自己的密码：把新令牌带回给当前后台页面，其它设备的旧令牌仍会失效
    if changed_pwd and username == auth.get('u'):
        out['token'] = token_make(u)
    return jsonify(out)


@app.route('/api/admin/user/delete', methods=['POST', 'OPTIONS'])
def api_admin_user_delete():
    if request.method == 'OPTIONS':
        return Response(status=204)
    auth, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    users = load_users()
    if username not in users:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    if username == auth.get('u'):
        return jsonify({'ok': False, 'error': '不能删除当前登录的管理员自己'}), 400
    u = users[username]
    if u.get('role') == 'admin':
        admins = [n for n, x in users.items() if x.get('role') == 'admin']
        if len(admins) <= 1:
            return jsonify({'ok': False, 'error': '至少要保留一个管理员'}), 400
    uid = u.get('uid', '')
    del users[username]
    save_users(users)
    # 连带删除该账号的云端进度与别名
    for fn in ['sync_' + uid + '.json']:
        try:
            path = os.path.join(DATA_DIR, fn)
            if os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass
    return jsonify({'ok': True})


@app.route('/api/admin/user/reset', methods=['POST', 'OPTIONS'])
def api_admin_user_reset():
    """清空某个账号的云端进度（回到全新 0 进度），账号与密码保留。"""
    if request.method == 'OPTIONS':
        return Response(status=204)
    _, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    username = str(p.get('username', '')).strip()
    users = load_users()
    if username not in users:
        return jsonify({'ok': False, 'error': '账号不存在'}), 404
    uid = users[username].get('uid', '')
    path = os.path.join(DATA_DIR, 'sync_' + uid + '.json')
    removed = False
    if os.path.isfile(path):
        try:
            os.remove(path)
            removed = True
        except Exception:
            return jsonify({'ok': False, 'error': '进度文件删除失败'}), 500
    save_users(users)
    return jsonify({'ok': True, 'removed': removed, 'uid': uid})


@app.route('/api/materials', methods=['GET'])
def api_materials_list():
    """任何登录用户都能读取全局资料库（含正文），用于导入生成科目。"""
    auth = auth_from_request()
    if not auth:
        return jsonify({'ok': False, 'error': '未登录'}), 401
    mats = load_materials()
    out = []
    for mid, m in mats.items():
        out.append({
            'id': mid, 'name': m.get('name', ''), 'short': m.get('short', ''),
            'text': m.get('text', ''),
            'chars': m.get('chars', len(m.get('text', ''))),
            'created': m.get('created', 0), 'updated': m.get('updated', 0),
            'source': m.get('source') or None,
        })
    out.sort(key=lambda x: x.get('updated', 0), reverse=True)
    return jsonify({'ok': True, 'materials': out})


@app.route('/api/admin/materials', methods=['POST', 'OPTIONS'])
def api_admin_material_save():
    if request.method == 'OPTIONS':
        return Response(status=204)
    auth, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    name = str(p.get('name', '')).strip()
    short = str(p.get('short', '')).strip()[:12]
    text = str(p.get('text', ''))
    if not name:
        return jsonify({'ok': False, 'error': '请填写科目名称'}), 400
    if len(text) < 10:
        return jsonify({'ok': False, 'error': '资料正文至少 10 个字'}), 400
    mats = load_materials()
    mid = str(p.get('id', '')).strip()
    now = int(time.time() * 1000)
    if mid and mid in mats:
        mats[mid]['name'] = name
        mats[mid]['short'] = short
        mats[mid]['text'] = text
        mats[mid]['chars'] = len(text)
        mats[mid]['updated'] = now
    else:
        mid = 'm_' + secrets.token_hex(6)
        mats[mid] = {'name': name, 'short': short, 'text': text, 'chars': len(text),
                     'author': auth.get('u', 'admin'), 'created': now, 'updated': now}
    save_materials(mats)
    return jsonify({'ok': True, 'id': mid})


@app.route('/api/admin/materials/delete', methods=['POST', 'OPTIONS'])
def api_admin_material_delete():
    if request.method == 'OPTIONS':
        return Response(status=204)
    _, err = require_admin()
    if err:
        return err
    p = request.get_json(silent=True) or {}
    mid = str(p.get('id', '')).strip()
    mats = load_materials()
    if mid not in mats:
        return jsonify({'ok': False, 'error': '资料不存在'}), 404
    del mats[mid]
    save_materials(mats)
    return jsonify({'ok': True})


@app.route('/api/sync', methods=['GET', 'POST', 'OPTIONS'])
def api_sync():
    if request.method == 'OPTIONS':
        return Response(status=204)
    # 已登录：一律使用账号绑定的 uid，忽略请求里带的 uid，
    # 这样即使别人知道恢复码也读不到/改不到别的账号进度，做到真正隔离。
    auth = auth_from_request()
    if auth and auth.get('uid'):
        uid = str(auth['uid']).strip()
    else:
        if request.method == 'GET':
            uid = str(request.args.get('uid', '')).strip()
        else:
            uid = str((request.get_json(silent=True) or {}).get('uid', '')).strip()
        uid = SYNC_ALIAS.get(uid, uid)
    if not UID_RE.match(uid):
        return jsonify({'error': '恢复码不合法'}), 400
    path = os.path.join(DATA_DIR, 'sync_' + uid + '.json')
    if request.method == 'GET':
        if not os.path.isfile(path):
            return jsonify({'ok': True, 'found': False})
        try:
            with open(path, 'r', encoding='utf-8') as f:
                obj = json.load(f)
            # 轮询优化：客户端带上已知版本 since，云端没变化时只回一个几十字节的 notModified，
            # 不再反复传输几百 KB 的整包进度，人多了也不会把带宽和手机渲染拖慢。
            try:
                since = int(request.args.get('since') or 0)
            except Exception:
                since = 0
            if since and int(obj.get('ts') or 0) <= since:
                return jsonify({'ok': True, 'found': True, 'notModified': True, 'ts': obj.get('ts', 0)})
            return jsonify({'ok': True, 'found': True,
                            'ts': obj.get('ts', 0), 'data': obj.get('data', {})})
        except Exception:
            return jsonify({'ok': True, 'found': False})
    # 同一账号同一时刻只处理一个保存请求，防止并发写入竞态
    with _sync_lock_for(uid):
        return _sync_save_locked(path)




def _sync_save_locked(path):
    payload = request.get_json(silent=True) or {}
    data = payload.get('data')
    if not isinstance(data, dict):
        return jsonify({'error': '数据格式错误'}), 400
    # 兜底 + 合并：切恢复码 / 清缓存刷新时，可能有一帧空数据请求抢先到达；
    # 两台设备也可能各自做过卷子。云端已有记录时绝不允许被空记录覆盖，
    # 并把两边做题记录按「科目 + 轮次 + 时间」去重合并，谁做的都不丢。
    if os.path.isfile(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                old = (json.load(f).get('data') or {})
            def dec(v):
                if isinstance(v, str) and v.startswith('b64:'):
                    try:
                        return base64.b64decode(v[4:]).decode('utf-8')
                    except Exception:
                        return ''
                return v if isinstance(v, str) else ''
            def has_records(v):
                try:
                    o = json.loads(dec(v) or '{}')
                    return bool(isinstance(o, dict) and
                                any(isinstance(a, list) and len(a) > 0 for a in o.values()))
                except Exception:
                    return False
            if has_records(old.get('fx_log')):
                # 1) 上传包里缺失/为空的键，用云端旧值补齐
                for k, v in old.items():
                    if k.startswith('fx_') and not k.startswith(
                            ('fx_sync_', 'fx_ai', 'fx_bank_', 'fx_cfg_', 'fx_review_')):
                        if k not in data or not data[k]:
                            data[k] = v
                # 2) 做题记录取并集，避免整包覆盖丢掉另一台设备刚交的卷；
                #    同时按「删除墓碑」fx_del_log 剔除已删除的记录（任一端删除即双端生效），
                #    墓碑清单本身取并集持久保存，防止旧数据把删除的记录带回来。
                try:
                    def load_map(v):
                        try:
                            o = json.loads(dec(v) or '{}')
                            return o if isinstance(o, dict) else {}
                        except Exception:
                            return {}
                    old_del = load_map(old.get('fx_del_log'))
                    new_del = load_map(data.get('fx_del_log'))
                    all_del = {str(k) for k in list(old_del.keys()) + list(new_del.keys())}
                    old_log = json.loads(dec(old.get('fx_log')) or '{}')
                    new_log = json.loads(dec(data.get('fx_log')) or '{}')
                    for sid, arr in old_log.items():
                        if not isinstance(arr, list):
                            continue
                        cur = new_log.get(sid)
                        if not isinstance(cur, list):
                            cur = []
                            new_log[sid] = cur
                        seen = {(r.get('round'), r.get('time'), r.get('mode'))
                                for r in cur if isinstance(r, dict)}
                        for r in arr:
                            if not isinstance(r, dict):
                                continue
                            k2 = (r.get('round'), r.get('time'), r.get('mode'))
                            if sid + '|' + str(r.get('round') or 0) + '|' + str(r.get('time') or '') + '|' + str(r.get('mode') or '') in all_del:
                                continue
                            if k2 not in seen:
                                cur.append(r)
                                seen.add(k2)
                    # 上传包里本来就在的记录也按墓碑剔除（防本机墓碑未同步时回写）
                    for sid, arr in list(new_log.items()):
                        if isinstance(arr, list):
                            new_log[sid] = [r for r in arr if not (isinstance(r, dict) and
                                sid + '|' + str(r.get('round') or 0) + '|' + str(r.get('time') or '') + '|' + str(r.get('mode') or '') in all_del)]
                    data['fx_log'] = 'b64:' + base64.b64encode(
                        json.dumps(new_log, ensure_ascii=False).encode('utf-8')).decode('ascii')
                    data['fx_del_log'] = 'b64:' + base64.b64encode(
                        json.dumps({k: 1 for k in all_del}, ensure_ascii=False).encode('utf-8')).decode('ascii')
                except Exception:
                    data['fx_log'] = old['fx_log']
        except Exception:
            pass
    ts = int(time.time() * 1000)
    blob = json.dumps({'ts': ts, 'data': data}, ensure_ascii=False)
    if len(blob.encode('utf-8')) > 8 * 1024 * 1024:
        return jsonify({'error': '备份过大'}), 413
    try:
        tmp = path + '.tmp.%d.%d' % (os.getpid(), threading.get_ident())
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(blob)
        os.replace(tmp, path)
    except Exception as e:
        return jsonify({'error': '保存失败：' + str(e)}), 500
    return jsonify({'ok': True, 'ts': ts})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3000))
    app.run(host=os.environ.get('HOST', '0.0.0.0'), port=port, debug=False, threaded=True)
