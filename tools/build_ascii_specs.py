#!/usr/bin/env python3
"""Build tools/ascii_specs.json — specs chuyển ASCII flowchart thành figure.

Signature = chuỗi nhận diện block trong file; script đọc đúng nguyên block
(kể cả fence) làm `find` để cmd_specs replace chính xác.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / 'src/content/posts'


def find_block(filename: str, signature: str, occurrence: int = 0):
    """trả find-string hoặc None nếu block đã replaced"""
    t = (POSTS / filename).read_text()
    blocks = re.findall(r'^(```[^\n]*)\n(.*?)^```', t, re.M | re.S)
    hits = [b for b in blocks if signature in b[1]]
    if len(hits) <= occurrence:
        return None
    fence, body = hits[occurrence]
    return f'{fence}\n{body}```'


SPECS = []


def add(filename, signature, caption, nodes, edges, clusters=None, occurrence=0):
    find = find_block(filename, signature, occurrence)
    if find is None:
        return  # đã applied trong lượt trước
    SPECS.append({
        'file': str(POSTS / filename),
        'find': find,
        'caption': caption,
        'nodes': nodes,
        'edges': edges,
        **({'clusters': clusters} if clusters else {}),
    })


# ---- 1. backprop: training loop -------------------------------------------------
add('backpropagation-huan-luyen-mang-neuron.md', 'TRAINING LOOP',
    'Vòng lặp huấn luyện: dự đoán → đo loss → tính gradient → cập nhật weight, lặp đến hết epoch',
    [
        {'id': 's1', 'label': '1 · DỰ ĐOÁN<br/>forward pass: dữ liệu → qua từng layer → dự đoán'},
        {'id': 's2', 'label': '2 · ĐO LOSS<br/>so dự đoán với đáp án thật → loss (một con số)'},
        {'id': 's3', 'label': '3 · TÍNH GRADIENT<br/>backprop: sai số đổ ngược → gradient từng weight'},
        {'id': 's4', 'label': '4 · CẬP NHẬT<br/>weight ← weight − lr × gradient'},
        {'id': 'd', 'label': 'hết epoch chưa?', 'kind': 'diamond'},
        {'id': 'done', 'label': 'Mô hình hoàn thành'},
    ],
    [('s1', 's2'), ('s2', 's3'), ('s3', 's4'), ('s4', 'd'),
     ('d', 's1', 'chưa — quay lại bước 1', 'back'),
     ('d', 'done', 'rồi')])

# ---- 2. agent loop (kiến trúc agent) --------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'Code executes tool',
    'Agent loop: model gọi tool, result append vào context, lặp đến khi không còn tool call',
    [
        {'id': 'u', 'label': 'User request'},
        {'id': 'llm', 'label': 'LLM<br/>gọi model, nhận tool call'},
        {'id': 't', 'label': 'Code của bạn<br/>thực thi tool'},
        {'id': 'd', 'label': 'còn tool call?', 'kind': 'diamond'},
        {'id': 'f', 'label': 'final response'},
    ],
    [('u', 'llm'), ('llm', 't', 'tool call JSON'),
     ('t', 'd', 'result append vào context'),
     ('d', 'llm', 'có — lặp', 'back'),
     ('d', 'f', 'không còn')])

# ---- 3. router -------------------------------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'Router',
    'Model router: một lượt forward rẻ để định tuyến, đủ tự tin thì xử theo route, không thì escalate',
    [
        {'id': 'u', 'label': 'User request'},
        {'id': 'r', 'label': 'Router<br/>model nhỏ, rẻ'},
        {'id': 'c', 'label': 'route + confidence (JSON)<br/>1 lượt forward pass'},
        {'id': 'd', 'label': 'confidence ≥ ngưỡng?', 'kind': 'diamond'},
        {'id': 'ok', 'label': 'Xử lý theo route<br/>workflow · model nhỏ'},
        {'id': 'no', 'label': 'Escalate<br/>model đắt · agent đầy đủ · human'},
    ],
    [('u', 'r'), ('r', 'c'), ('c', 'd'),
     ('d', 'ok', 'có'), ('d', 'no', 'không')])

# ---- 4. tool cycle ----------------------------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'tool call JSON ──> [Code của bạn]',
    'Vòng gọi tool: model đề xuất call, code của bạn thực thi, result quay lại context',
    [
        {'id': 'm', 'label': 'Model'},
        {'id': 'c', 'label': 'Code của bạn<br/>execute tool'},
        {'id': 'r', 'label': 'Tool result'},
    ],
    [('m', 'c', 'tool call JSON'),
     ('c', 'r', 'execute'),
     ('r', 'm', 'append vào context', 'back')])

# ---- 5. context paging -------------------------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'MAIN CONTEXT',
    'Context paging: context window đắt giữ phần nóng, phần lạnh nằm ở external storage, qua lại bằng page in/out',
    [
        {'id': 'a', 'label': 'MAIN CONTEXT — context window (đắt)<br/>system prompt · working context · recent messages + tool results'},
        {'id': 'b', 'label': 'EXTERNAL STORAGE — rẻ, không giới hạn<br/>episodic log · semantic facts · skills · recipes'},
    ],
    [('a', 'b', 'page out: compact · archive'),
     ('b', 'a', 'page in: retrieve khi cần', 'back')])

# ---- 6. planner / executor / replan -------------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'PLANNER',
    'Planner – Executor – Replan: kế hoạch chia bước, fail thì viết lại kế hoạch, OK thì chạy đến hết',
    [
        {'id': 'g', 'label': 'Mục tiêu'},
        {'id': 'p', 'label': 'PLANNER'},
        {'id': 'k', 'label': 'Kế hoạch<br/>bước 1 · bước 2 · bước 3'},
        {'id': 'e', 'label': 'EXECUTOR<br/>chạy từng bước'},
        {'id': 'rp', 'label': 'REPLAN<br/>viết lại phần kế hoạch'},
        {'id': 'f', 'label': 'Kết quả cuối'},
    ],
    [('g', 'p'), ('p', 'k'), ('k', 'e'),
     ('e', 'rp', 'bước fail'),
     ('rp', 'e', 'kế hoạch mới', 'back'),
     ('e', 'f', 'bước OK → chạy tiếp đến hết kế hoạch')])

# ---- 7. supervisor -------------------------------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'gọi như tool│',
    'Supervisor: giao việc cho agent chuyên trách như gọi tool, nhận kết quả về rồi quyết định cuối',
    [
        {'id': 'u', 'label': 'Người dùng'},
        {'id': 's', 'label': 'Supervisor<br/>giữ context · quyết định cuối'},
        {'id': 'r', 'label': 'Researcher<br/>thu số liệu'},
        {'id': 'w', 'label': 'Writer<br/>viết bài'},
    ],
    [('u', 's'),
     ('s', 'r', 'gọi như tool'),
     ('s', 'w', 'gọi như tool'),
     ('r', 's', 'kết quả về lại', 'back'),
     ('w', 's', 'kết quả về lại', 'back')])

# ---- 8. graphrag pipeline --------------------------------------------------------------
add('kien-truc-ai-agent-cam-nang.md', 'Knowledge graph',
    'Pipeline GraphRAG: chunk → extract thực thể → knowledge graph → community summaries → local / global search',
    [
        {'id': 't', 'label': 'Tài liệu gốc'},
        {'id': 'c', 'label': 'Chunk văn bản'},
        {'id': 'x', 'label': 'LLM extract<br/>entities + relations (edges)'},
        {'id': 'k', 'label': 'Knowledge graph<br/>node = thực thể · edge = quan hệ'},
        {'id': 'cd', 'label': 'Community detection (Leiden)<br/>cụm thực thể liên quan'},
        {'id': 'cs', 'label': 'Community summaries nhiều tầng<br/>tóm tắt cụm, tóm tắt của cụm'},
        {'id': 'ls', 'label': 'Local search<br/>node + cạnh kề + doc gốc'},
        {'id': 'gs', 'label': 'Global search<br/>map-reduce qua summaries'},
    ],
    [('t', 'c'), ('c', 'x'), ('x', 'k'), ('k', 'cd'), ('cd', 'cs'),
     ('cs', 'ls', 'hỏi về thực thể cụ thể'),
     ('cs', 'gs', 'câu hỏi tổng hợp')])

# ---- 9. mini-dsh 4 phase ----------------------------------------------------------------
add('chuong-trinh-harness-engineer.md', 'PHASE 1 · SEAM',
    'Mini-dsh dựng 4 phase theo thứ tự: seam → kernel → session log → agent loop, mỗi phase một cơ chế',
    [
        {'id': 'p1', 'label': 'PHASE 1 · SEAM<br/>Message(role, content) frozen · model(messages) → chunk… → message'},
        {'id': 'p2', 'label': 'PHASE 2 · KERNEL<br/>ctx.plugin(p) → Fiber · fiber.dispose() → undo chạy ngược'},
        {'id': 'p3', 'label': 'PHASE 3 · SESSION LOG<br/>chunk / message / tool result → event types → file · compaction nén view'},
        {'id': 'p4', 'label': 'PHASE 4 · AGENT LOOP<br/>model → tool call → execute → append · forward chunks từ byte đầu'},
    ],
    [('p1', 'p2', 'seam chờ người dùng đầu tiên'),
     ('p2', 'p3', 'log mount lên kernel như một service'),
     ('p3', 'p4', 'loop là consumer đầu tiên của cả ba phase')])

# ---- 10. send(text) — một step -----------------------------------------------------------
add('chuong-trinh-harness-engineer.md', 'một step ─',
    'Một step của loop: append event → đọc log → gọi model → append kết quả; reason None thì lặp, khác None thì đóng turn',
    [
        {'id': 's', 'label': 'send(text)<br/>append user/message (model thấy) + turn/start (log-only)'},
        {'id': 'st', 'label': 'Một step<br/>step/start → derive_messages → request/header → model(messages) → assistant → step/end'},
        {'id': 'd', 'label': 'reason == None?', 'kind': 'diamond'},
        {'id': 'idle', 'label': 'append turn/end<br/>status về idle'},
    ],
    [('s', 'st'), ('st', 'd'),
     ('d', 'st', 'None — còn việc, step tiếp theo', 'back'),
     ('d', 'idle', '≠ None')])

# ---- 11. call pipeline gates ----------------------------------------------------------------
add('chuong-trinh-harness-engineer.md', '{"id", "name", "args"}',
    'Pipeline tool call: năm cổng tuần tự, qua hết hoặc bị chặn đều về một shape rồi post review',
    [
        {'id': 'c', 'label': 'call<br/>id · name · args'},
        {'id': 'gt', 'label': 'Cổng kiểm tra tuần tự<br/>resolve · pre · ask · guard · execute'},
        {'id': 'ok', 'label': 'Kết quả hợp lệ<br/>is_error: false + content'},
        {'id': 'er', 'label': 'Bị chặn hoặc lỗi<br/>is_error: true + content'},
        {'id': 'post', 'label': 'post — review<br/>có thể thay result'},
        {'id': 'f', 'label': 'Một shape duy nhất<br/>append làm tool/result'},
    ],
    [('c', 'gt'),
     ('gt', 'ok', 'qua hết cổng'),
     ('gt', 'er', 'tên lạ · không duyệt · deny · raise'),
     ('ok', 'post'), ('er', 'post'), ('post', 'f')])

# ---- 12. assemble map -------------------------------------------------------------------
add('chuong-trinh-harness-engineer.md', 'registered, ordered',
    'Assemble mỗi step: sections + variables → system text, providers → tool list, contexts → snapshot (đổi mới append)',
    [
        {'id': 'sec', 'label': 'sections<br/>-100 harness:identity · 0 persona'},
        {'id': 'var', 'label': 'variables<br/>user = "Ada"'},
        {'id': 'sys', 'label': 'system text → request<br/>byte-identical mỗi step'},
        {'id': 'tp', 'label': 'tool providers<br/>bridge'},
        {'id': 'tl', 'label': 'tool list → request'},
        {'id': 'ctx', 'label': 'contexts<br/>time: 10:01 · cwd: /home/ada'},
        {'id': 'snap', 'label': 'snapshot<br/>đối chiếu snapshot cuối'},
        {'id': 'd', 'label': 'khác snapshot cuối?', 'kind': 'diamond'},
        {'id': 'yes', 'label': 'append user/message row'},
        {'id': 'no', 'label': 'không append gì'},
    ],
    [('sec', 'sys'), ('var', 'sys'),
     ('tp', 'tl'),
     ('ctx', 'snap'), ('snap', 'd'),
     ('d', 'yes', 'có'), ('d', 'no', 'không')])

# ---- 13. MINI_BASE mount + loop ------------------------------------------------------------
add('chuong-trinh-harness-engineer.md', 'MINI_BASE',
    'Mount MINI_BASE vào kernel ctx rồi chạy 7 bước vòng loop; notice quay về inbox mở turn mới',
    [
        {'id': 'b', 'label': 'MINI_BASE (16 row data)<br/>+ profile patch + user patch'},
        {'id': 'a', 'label': 'apply_layers() → entry list phẳng<br/>→ mount_entries() (availability-driven)'},
        {'id': 'k', 'label': 'kernel ctx<br/>sessions · tools · system_prompt · skills · fs · sandbox · shell · llm · agents · subagents · jobs'},
        {'id': 's1', 'label': '1–2 · inbox claim tại boundary<br/>_step() assemble: system + tools + snapshot'},
        {'id': 's2', 'label': '3 · scheduler dispatch call<br/>abort signal riêng từng call'},
        {'id': 's3', 'label': '4 · pipeline<br/>permission + tool scope'},
        {'id': 's4', 'label': '5 · tools<br/>read/write/shell · skill · shell_job · subagent'},
        {'id': 's5', 'label': '6 · JobRegistry<br/>publish id → owner fence → settle first-wins'},
        {'id': 's6', 'label': '7 · notice<br/>followup() (idle) · inject() (busy)'},
    ],
    [('b', 'a'), ('a', 'k'), ('k', 's1'), ('s1', 's2'), ('s2', 's3'), ('s3', 's4'),
     ('s4', 's5'), ('s5', 's6'),
     ('s6', 's1', 'quay về inbox — mở turn mới', 'back')])

out = Path(__file__).resolve().parent / 'ascii_specs.json'
# bỏ qua spec đã applied (find không còn trong file)
pending = [s for s in SPECS if s['find'] in Path(s['file']).read_text()]
skipped = len(SPECS) - len(pending)
out.write_text(json.dumps(pending, ensure_ascii=False, indent=1))
print(f'{len(pending)} specs chờ apply ({skipped} đã applied trước đó) → {out}')
