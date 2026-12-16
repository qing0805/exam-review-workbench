# -*- coding: utf-8 -*-
"""测试用：模拟 OpenAI 兼容的 chat/completions 接口，按提示词里的题型返回编造的变式题 JSON。"""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 3199

FIXTURE = {
    "sections": [
        {"type": "short", "questions": [
            {"stem": "【AI新编】简述列表与元组在内存修改上的区别，并举一例说明何时必须用列表。",
             "ans": "列表可变、元组不可变；需要追加/修改元素时用列表。", "explain": "考查可变性", "kp": "数据结构"},
            {"stem": "【AI新编】说明 Python 中 == 与 is 的区别，各举一个判断结果为 True 的例子。",
             "ans": "== 比较值，is 比较身份(id)。", "explain": "考查比较运算", "kp": "数据结构"},
        ]},
        {"type": "coding", "questions": [
            {"stem": "【AI新编】编写函数 count_even(lst)，返回列表中偶数的个数，并给出调用示例。",
             "ans": "def count_even(lst):\\n    return sum(1 for x in lst if x%2==0)\\n\\nprint(count_even([1,2,3,4]))  # 2",
             "explain": "考查列表推导与条件统计", "kp": "函数与异常"},
        ]},
    ]
}


class H(BaseHTTPRequestHandler):
    def _send(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n)
        try:
            payload = json.loads(raw)
        except Exception:
            self._send({"error": "bad json"}, 400)
            return
        self.server.last_payload = payload
        msgs = payload.get("messages") or []
        sys = str(msgs[0].get("content", "")) if msgs else ""
        user = str(msgs[1].get("content", "")) if len(msgs) > 1 else ""
        if "出题老师" in sys:
            # 出题请求
            content = "```json\n" + json.dumps(FIXTURE, ensure_ascii=False) + "\n```"
        elif "阅卷老师" in sys:
            # 判分请求：题干/文本含「模糊」返回低置信度，否则高置信度
            conf = 0.5 if ("模糊" in user or "看不清" in user) else 0.95
            grade = {"score": 8, "full": 10, "confidence": conf,
                     "comment": "要点基本齐全" if conf >= 0.75 else "答案模糊，建议人工复核"}
            content = "```json\n" + json.dumps(grade, ensure_ascii=False) + "\n```"
        else:
            # 出题请求
            content = "```json\n" + json.dumps(FIXTURE, ensure_ascii=False) + "\n```"
        self._send({
            "choices": [{"message": {"role": "assistant", "content": content}}]
        })

    def do_GET(self):
        self._send({"ok": True, "mode": "mock-ai", "port": PORT})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.last_payload = None
    print("mock ai on", PORT, flush=True)
    srv.serve_forever()
