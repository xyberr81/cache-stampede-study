#!/usr/bin/env python3
"""Build index.html and script.md. Every measured number and every request bar is read from ../results/."""
import html
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
SUM = json.loads((RESULTS / "summary.json").read_text("utf-8"))
RUNS = [json.loads((RESULTS / f"run-{i}.json").read_text("utf-8")) for i in range(1, SUM["config"]["runs"] + 1)]
LOG = (RESULTS / "latest.txt").read_text("utf-8").splitlines()

BASE, LOCK = SUM["stampede"]["baseline"], SUM["stampede"]["lock"]
CRASH, ONE_B, ONE_L = SUM["crashStall"], SUM["singleMiss"]["baseline"], SUM["singleMiss"]["lock"]
SPEAKER_STARTS = {1: 1, 6: 2, 11: 3}
WORDS_PER_SEC = 2.8  # same pace as the team's previous script
slides = []


def slide(title, main, notes, pre="", src="", cls="", extra=0):
    notes = " ".join(notes.split()).replace("Bấm. ", "\nBấm. ")
    secs = round(len(notes.split()) / WORDS_PER_SEC) + extra
    slides.append(dict(title=title, main=main, notes=notes, pre=pre, src=src, cls=cls, t=secs))


def med(s):
    return f"{s['median']:.2f}"


def rng(s):
    return f"{s['min']:.2f}–{s['max']:.2f}"


def text(x, y, s, size=34, w=400, a="start", c=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" text-anchor="{a}" class="{c}">{s}</text>'


def box(x, y, w, h, title, sub="", cls="box", tc=""):
    mid = y + h / 2
    out = f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}"/>'
    if not sub:
        return out + text(x + w / 2, mid + 14, title, 40, 700, "middle", tc)
    return out + text(x + w / 2, mid - 8, title, 40, 700, "middle", tc) + text(x + w / 2, mid + 42, sub, 30, 400, "middle", "dim")


def arrow(x1, y1, x2, y2, c="ln"):
    a = math.atan2(y2 - y1, x2 - x1)
    p, q = ((x2 - 20 * math.cos(a + d), y2 - 20 * math.sin(a + d)) for d in (0.6, -0.6))
    head = f"M{p[0]:.1f} {p[1]:.1f}L{x2} {y2}L{q[0]:.1f} {q[1]:.1f}"
    return f'<path class="{c}" d="M{x1} {y1}L{x2} {y2}{head}"/>'


# ---- The running system. Slides 2, 3 and 4 use the same positions. ----
def servers(sub):
    return (
        box(0, 385, 300, 150, "50 request", "GET /products/42")
        + arrow(310, 430, 410, 330) + arrow(310, 490, 410, 590)
        + box(420, 250, 310, 160, "app-1", sub) + box(420, 510, 310, 160, "app-2", sub)
    )


def fan(n, y0, y1, tx0, ty0, tx1, ty1, cls):
    """n straight lines from the right edge of an app to a target edge."""
    out = ""
    for k in range(n):
        f = k / (n - 1) if n > 1 else 0.5
        out += f'<path class="{cls}" style="stroke-width:2.5" d="M734 {y0+f*(y1-y0):.1f}L{tx0+f*(tx1-tx0):.1f} {ty0+f*(ty1-ty0):.1f}"/>'
    return out


def pg(sub, cls="box", tc=""):
    return box(1380, 250, 340, 420, "PostgreSQL", sub, cls, tc)


def dia(body, h=690):
    return f'<svg viewBox="0 0 1720 {h}">{body}</svg>'


# ---- 50 real requests as 50 bars. Orange = this request queried PostgreSQL. ----
def request_bars(requests, x, y, w, h, max_ms, ticks):
    rs = sorted(requests, key=lambda r: r["clientMs"])
    pitch = h / len(rs)
    out = ""
    for t in ticks:
        tx = x + t / max_ms * w
        out += f'<path class="grid" d="M{tx:.1f} {y-6}V{y+h+6}"/>' + text(f"{tx:.1f}", y + h + 44, f"{t}" + (" ms" if t == ticks[-1] else ""), 28, 400, "middle", "dim")
    for i, r in enumerate(rs):
        c = "f-ac" if r["dbQueries"] else "f-grey"
        out += f'<rect class="{c}" x="{x}" y="{y+i*pitch+1.5:.1f}" width="{r["clientMs"]/max_ms*w:.1f}" height="{pitch-3:.1f}"/>'
    return out, rs, pitch


def median_run(key):
    """The run whose p95 is the reported median, so the picture and the headline agree."""
    get = (lambda r: r["crashStall"]["p95Ms"]) if key == "crash" else (lambda r: r["stampede"]["baseline"]["p95Ms"])
    target = (CRASH if key == "crash" else BASE)["p95Ms"]["median"]
    return next(r for r in RUNS if abs(get(r) - target) < 0.005)


RUN, CRUN = median_run("baseline"), median_run("crash")
RB, RL = RUN["stampede"]["baseline"], RUN["stampede"]["lock"]
NRUN = len(RUNS)

# 1 -------------------------------------------------------------------------
slide(
    "Khóa Redis khi cache hết hạn",
    """<p class="q">Một key nóng vừa hết hạn, 50 request cùng tới. Khóa Redis giảm được bao nhiêu query vào PostgreSQL, và làm request chậm đi bao nhiêu?</p>
    <p class="meta">CSC13114, chủ đề C5. Nhóm 23120024, 23120046, 23120061</p>""",
    """Chào mọi người. Câu hỏi của nhóm: một key nóng trong Redis vừa hết hạn, đúng lúc đó có 50 request cùng tới.
    Nếu thêm một cái khóa trong Redis thì PostgreSQL bớt được bao nhiêu query, và request bị chậm đi bao nhiêu?""",
    cls="title",
)

# 2 -------------------------------------------------------------------------
slide(
    "Lúc cache còn hạn",
    dia(
        servers("Node")
        + fan(25, 265, 395, 880, 165, 1050, 165, "ln-dim-solid") + fan(25, 525, 655, 890, 165, 1210, 165, "ln-dim-solid")
        + box(860, 0, 400, 160, "Redis", "product:summary:42")
        + pg("0 query", "box-off")
    ),
    """Ví dụ dùng cho cả bài: trang sản phẩm số 42 đang được nhiều người xem. Trang này cần số đơn, doanh thu, điểm đánh giá,
    PostgreSQL phải cộng từ bảng 400 nghìn dòng nên khá nặng. Vì vậy hai server Node lưu kết quả vào Redis, kèm TTL.
    Khi key còn hạn, cả 50 request lấy từ Redis, PostgreSQL không phải làm gì. Vậy lúc TTL về 0 thì sao?""",
    pre="Trang sản phẩm 42 chạy trên 2 server, kết quả lưu trong Redis kèm TTL",
)

# 3 -------------------------------------------------------------------------
slide(
    "Key hết hạn đúng lúc đông người",
    dia(
        servers("miss cả 25")
        + fan(25, 262, 398, 1376, 265, 1376, 452, "ln-ac") + fan(25, 522, 658, 1376, 468, 1376, 655, "ln-ac")
        + box(860, 0, 400, 160, "Redis", "key đã hết hạn", "box-off")
        + pg("50 query giống nhau", "box-ac", "ac")
    ),
    """Lúc này cả 50 request hỏi Redis và đều miss. Request này không biết request kia cũng vừa miss,
    nên mỗi cái tự gửi một query xuống PostgreSQL. 50 query giống hệt nhau, trong khi chỉ cần một là đủ.
    Hai server chỉ có tổng cộng 10 kết nối tới PostgreSQL, nên phần lớn phải xếp hàng. Hiện tượng này gọi là cache stampede.""",
    pre="Hiện tượng này gọi là <b class='ac'>cache stampede</b>",
)

# 4 -------------------------------------------------------------------------
slide(
    "Chặn ngay trong Node được không?",
    dia(
        servers("khóa trong RAM")
        + arrow(740, 330, 1370, 330, "ln-ac") + arrow(740, 590, 1370, 590, "ln-ac")
        + text(1055, 312, "1 query", 34, 700, "middle", "ac") + text(1055, 572, "1 query", 34, 700, "middle", "ac")
        + pg("2 server, 2 query", "box-ac", "ac")
        + '<g class="frag">' + box(840, 0, 440, 160, "Redis", "cả hai server đều thấy") + text(1330, 92, "Đặt khóa ở đây", 40, 700, "start") + "</g>"
    ),
    """Cách dễ nghĩ tới là gom request ngay trong Node: ai tới sau thì chờ kết quả của người trước. Nhưng app-1 không thấy RAM của app-2,
    nên mỗi server vẫn gửi một query. 2 server thì 2 query, 20 server thì 20 query.
    Bấm. Muốn cả hệ thống chỉ gửi một query thì khóa phải nằm ở chỗ server nào cũng thấy. Redis có sẵn rồi, nên đặt ở đó.
    Khóa dùng chung giữa nhiều server như vậy gọi là distributed lock.""",
    pre="app-1 không thấy RAM của app-2, nên mỗi server vẫn gửi một query",
)

# 5 -------------------------------------------------------------------------
slide(
    "Lấy khóa bằng một lệnh SET",
    """<div class="big">SET lock:product:summary:42 a7f3… <em>NX</em> PX 2000</div>
    <table class="parts">
      <tr><td>lock:…:42</td><td>Tên khóa, hai server dùng chung</td></tr>
      <tr><td>a7f3…</td><td>Mã ngẫu nhiên, mỗi request tự tạo một mã</td></tr>
      <tr><td class="ac">NX</td><td><em>Chỉ ghi khi key chưa tồn tại, nên chỉ một request ghi được</em></td></tr>
      <tr><td>PX 2000</td><td>Redis tự xóa khóa sau 2000 ms, phòng khi server giữ khóa bị chết</td></tr>
    </table>""",
    """Khóa thật ra chỉ là một key bình thường, tạo bằng lệnh SET. Quan trọng nhất là NX: chỉ ghi khi key chưa tồn tại.
    50 request cùng gọi lệnh này thì chỉ một request nhận OK, 49 request còn lại nhận null.
    PX 2000 để Redis tự xóa khóa sau 2 giây, phòng khi server giữ khóa bị chết. Còn mã ngẫu nhiên thì lát nữa mở khóa sẽ cần.""",
    pre="Request nào miss cũng gọi lệnh này trước khi hỏi PostgreSQL",
    src="redis.io/docs/latest/commands/set (đọc 2026-12-20)",
)

# 6 -------------------------------------------------------------------------
def seg(x, y, w, label, cls, tc="", size=32):
    return f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="96"/>' + text(x + w / 2, y + 59, label, size, 700, "middle", tc)


slide(
    "Một request đi lấy, 49 request chờ",
    dia(
        text(0, 42, "1 request lấy được khóa", 38, 700, "start", "ac")
        + seg(0, 70, 220, "SET: OK", "box-ac", "ac") + seg(224, 70, 640, "query PostgreSQL", "f-ac", "inv")
        + seg(868, 70, 330, "ghi vào Redis", "box-ac", "ac") + seg(1202, 70, 210, "mở khóa", "box-ac", "ac")
        + arrow(1190, 176, 1190, 372, "ln-ac") + text(1214, 292, "từ đây Redis có dữ liệu", 32, 400, "start", "ac")
        + text(0, 352, "49 request còn lại", 38, 700)
        + seg(0, 380, 220, "SET: null", "box") + seg(224, 380, 370, "chờ 10 ms", "f-line") + seg(598, 380, 220, "GET: null", "box")
        + seg(822, 380, 370, "chờ 10 ms", "f-line") + seg(1196, 380, 330, "GET: có dữ liệu", "box")
        + text(0, 545, "Sơ đồ không theo tỉ lệ thời gian", 28, 400, "start", "dim"),
        560,
    ),
    """Request lấy được khóa thì chạy query, ghi kết quả vào Redis, rồi mở khóa. 49 request kia chờ 10 mili giây rồi đọc lại Redis,
    chưa có thì chờ tiếp. Trong các lần đo của tụi mình, request nào cũng chờ đúng hai lượt. Nên chúng chậm hơn request giữ khóa một chút,
    nhưng không gửi query nào. Chỗ dễ sai nhất là bước mở khóa.""",
    pre="Cả 50 request vừa miss và vừa gọi lệnh SET",
)

# 7 -------------------------------------------------------------------------
slide(
    "Mở khóa thế nào cho đúng?",
    dia(
        text(0, 62, "A", 44, 700) + text(0, 212, "B", 44, 700)
        + seg(70, 0, 560, "request A giữ khóa", "box") + seg(634, 0, 520, "query vẫn chưa xong", "f-line")
        + f'<path class="ln-dim" d="M632 -20V300"/>' + text(632, 336, "hết 2000 ms, Redis tự xóa khóa", 32, 400, "middle", "dim")
        + seg(700, 150, 540, "request B giữ khóa", "box")
        + seg(1158, 0, 190, "DEL", "f-ac", "inv", 36) + arrow(1210, 100, 1210, 146, "ln-ac")
        + text(1270, 212, "xóa nhầm khóa của B", 38, 700, "start", "ac"),
        350,
    )
    + """<div class="frag"><p class="cap" style="margin-bottom:18px">Cách đúng: gửi cho Redis một script Lua, khóa còn đúng mã của mình (ARGV[1]) thì mới xóa</p>
<pre class="code">if redis.call("get", KEYS[1]) == <b>ARGV[1]</b> then
  return redis.call("del", KEYS[1])
else return 0 end</pre></div>""",
    """Khóa chỉ là một key, nên muốn mở khóa thì xóa key đó đi. Redis có lệnh DEL để xóa key. Nhưng gọi thẳng DEL thì có lúc xóa nhầm.
    Giả sử request A chạy query lâu hơn 2 giây. Redis tự xóa khóa của A, và B lấy được khóa mới. Lúc này A mới xong và gọi DEL,
    nó xóa luôn khóa của B, rồi request khác lại chui vào được.
    Bấm. Đây là lúc cần mã ngẫu nhiên. Tài liệu Redis dùng một đoạn Lua ngắn: đọc khóa, đúng mã của mình thì mới xóa.
    Redis chạy cả đoạn này một lần, không ai chen vào giữa được. Từ Redis 8.4 thì có sẵn lệnh DELEX làm việc này, tụi mình dùng bản 7.4 nên vẫn cần Lua.""",
    pre="Khóa là một key, nên cách đơn giản nhất là xóa key đó bằng lệnh <code>DEL</code>",
    src="redis.io/docs/latest/develop/clients/patterns/distributed-locks (đọc 2026-12-23). Từ Redis 8.4 có lệnh DELEX thay cho script này",
)

# 8 -------------------------------------------------------------------------
slide(
    "Tụi mình đo thế nào?",
    f"""<table class="fair">
      <tr><th></th><th>Không khóa</th><th>Có khóa</th></tr>
      <tr class="chg"><td class="ac">Khi miss</td><td>Hỏi PostgreSQL luôn</td><td>Lấy khóa Redis trước</td></tr>
      <tr><td>Server</td><td colspan="2">2 process Node, mỗi process 5 kết nối PostgreSQL</td></tr>
      <tr><td>Dữ liệu</td><td colspan="2">400.000 dòng, tính tổng cho sản phẩm 42</td></tr>
      <tr><td>Tải</td><td colspan="2">50 request cùng lúc, ngay sau khi key hết hạn</td></tr>
      <tr><td>Số lần</td><td colspan="2">{NRUN} lần, đổi thứ tự chạy sau mỗi lần</td></tr>
      <tr><td>Đếm query</td><td colspan="2">Theo thống kê của PostgreSQL (pg_stat_statements)</td></tr>
    </table>""",
    """Hai bên chỉ khác một chỗ: khi miss thì hỏi PostgreSQL luôn, hay lấy khóa trước. Còn lại giống hệt nhau:
    cùng hai process Node, cùng dữ liệu, cùng 50 request. Trước mỗi lần đo, tụi mình chờ key hết hạn thật trong Redis.
    Đo 7 lần, đổi thứ tự để không bên nào được lợi vì chạy sau. Số query thì lấy từ thống kê của chính PostgreSQL.""",
    pre="Hai bên chỉ khác nhau một dòng",
    src="postgresql.org/docs/17/pgstatstatements.html (đọc 2026-12-20)",
)

# 9 -------------------------------------------------------------------------
X, W, H = 0, 1150, 610
bars, rs, pitch = request_bars(RB["requests"], X, 0, W, H, 160, [0, 40, 80, 120, 160])
y50, y95 = 25 * pitch, 48 * pitch


def mark(y, name, val, desc, c):
    x = X + val / 160 * W
    return f'<path class="{"ln-ac" if c else "ln"}" d="M{x+6:.0f} {y-pitch/2:.1f}H1185"/>' + text(1205, y - 8, f"{name} = {val:.2f} ms", 42, 700, "start", c) + text(1205, y + 36, desc, 32, 400, "start", "dim")


slide(
    "Không khóa: 50 request mất bao lâu?",
    dia(bars + mark(y50, "p50", RB["p50Ms"], "25 request xong trước mốc này", "") + mark(y95, "p95", RB["p95Ms"], "95% request xong trước mốc này", "ac"), 660),
    f"""Đây là một lần chạy không khóa. Mỗi thanh là một request, xếp từ nhanh tới chậm. Màu cam nghĩa là request đó có gửi query, ở đây là cả 50.
    p50 là mốc mà một nửa số request đã xong, khoảng {RB['p50Ms']:.0f} mili giây. p95 là mốc mà 95 phần trăm đã xong, khoảng {RB['p95Ms']:.0f}.
    Tụi mình nhìn p95, vì khi phải xếp hàng thì người cuối hàng mới là người chờ lâu nhất.""",
    pre="Mỗi thanh là một request, màu cam là có gửi query xuống PostgreSQL",
    src=f"results/run-{RUN['run']}.json, lần chạy có p95 bằng trung vị của {NRUN} lần",
)

# 10 ------------------------------------------------------------------------
start = next(i for i, l in enumerate(LOG) if l.startswith("Hot key expires"))
end = next(i for i, l in enumerate(LOG) if l.startswith("holder dies: lock TTL"))
term = []
for line in LOG[start:end]:
    e = html.escape(line)
    if line.startswith(("no lock", "redis lock")):
        e = f"<b>{e}</b>"
    elif line.startswith(("Hot", "run", "Median", " ")):
        e = f"<i>{e}</i>"
    term.append(e)
slide(
    "Chạy đo thật",
    f"""<div class="term"><i>$ npm run measure</i>\n{chr(10).join(term)}</div>""",
    """Demo: mở clip chạy npm run demo, khoảng 15 giây. Một lệnh này chạy đủ 7 lần. Cột NO LOCK lần nào cũng 50 query,
    cột REDIS LOCK lần nào cũng đúng 1. Cột cuối là trường hợp server giữ khóa bị chết, lát nữa tụi mình quay lại.
    Bên dưới là trung vị của 7 lần, trong ngoặc là lần thấp nhất và cao nhất.""",
    src="results/latest.txt",
    cls="nopre",
    extra=12,
)

# 11 ------------------------------------------------------------------------
b1, _, _ = request_bars(RB["requests"], 0, 150, 780, 440, 160, [0, 40, 80, 120, 160])
b2, _, _ = request_bars(RL["requests"], 920, 150, 780, 440, 160, [0, 40, 80, 120, 160])
slide(
    "Có khóa: 50 query còn 1",
    dia(
        text(0, 44, "Không khóa: 50 query", 44, 700) + text(0, 104, f"p95 {med(BASE['p95Ms'])} ms ({rng(BASE['p95Ms'])})", 36)
        + text(920, 44, "Có khóa: 1 query", 44, 700, "start", "ac") + text(920, 104, f"p95 {med(LOCK['p95Ms'])} ms ({rng(LOCK['p95Ms'])})", 36)
        + b1 + b2 + '<rect x="1130" y="336" width="440" height="66" fill="#faf8f3"/>' + text(1150, 380, "49 thanh xám lấy từ Redis", 36, 400, "start", "dim"),
        640,
    ),
    f"""Đặt hai bên cạnh nhau, cùng thang thời gian. Bên phải chỉ còn một thanh cam: một query. 49 request kia phải chờ,
    nhưng vẫn xong sớm hơn nhiều, vì query duy nhất đó không phải tranh PostgreSQL với ai.
    p95 giảm từ khoảng {BASE['p95Ms']['median']:.0f} xuống {LOCK['p95Ms']['median']:.0f} mili giây, gần {BASE['p95Ms']['median']/LOCK['p95Ms']['median']:.0f} lần.
    Vậy trong lúc đông, khóa không làm chậm mà còn nhanh hơn. Thế cái giá nằm ở đâu?""",
    pre=f"Số là trung vị {NRUN} lần chạy, trong ngoặc là thấp nhất và cao nhất",
    src=f"results/summary.json, hình vẽ từ results/run-{RUN['run']}.json",
)

# 12 ------------------------------------------------------------------------
def chips(names, new=()):
    return '<div class="chips">' + "".join(f'<code class="{"new" if i in new else ""}">{n}</code>' for i, n in enumerate(names)) + "</div>"


slide(
    "Lúc vắng, khóa tốn thêm 3 lệnh Redis",
    f"""<div class="cmds">
      <div class="k">Không khóa</div>{chips(["GET", "SET"])}<div class="v">{med(ONE_B['latencyMs'])} ms<small>{rng(ONE_B['latencyMs'])}</small></div>
      <div class="k ac">Có khóa</div>{chips(["GET", "SET NX", "GET", "SET", "EVAL"], (1, 2, 4))}<div class="v">{med(ONE_L['latencyMs'])} ms<small>{rng(ONE_L['latencyMs'])}</small></div>
    </div>
    <p class="cap">Redis ở đây chạy cùng máy. Ở máy khác, mỗi lệnh thêm một lượt đi về qua mạng.</p>""",
    f"""Cái giá đầu tiên là lúc vắng, chỉ có một request miss. Có khóa thì phải lấy khóa, đọc lại cache phòng khi người trước vừa ghi xong,
    rồi mở khóa bằng EVAL, tức là đoạn Lua lúc nãy. Thêm ba lệnh. Trung vị chỉ chậm hơn {ONE_L['latencyMs']['median']-ONE_B['latencyMs']['median']:.1f} mili giây,
    nằm trong khoảng dao động giữa các lần chạy. Nhưng đó là vì Redis nằm cùng máy. Ở máy khác thì cộng thêm ba lượt đi về.""",
    pre="Chỉ một request miss, không có ai để chờ hay để tiết kiệm query",
    src="results/summary.json (singleMiss)",
)

# 13 ------------------------------------------------------------------------
CW = 1640
cb, _, _ = request_bars(CRUN["crashStall"]["requests"], 0, 60, CW, 470, 600, [0, 100, 200, 300, 400, 500, 600])
xb = BASE["p95Ms"]["median"] / 600 * CW
x5 = 500 / 600 * CW
slide(
    "Nếu server giữ khóa bị chết?",
    dia(
        cb
        + f'<rect x="{xb+22:.0f}" y="196" width="590" height="66" fill="#faf8f3"/><path class="ln" d="M{xb:.0f} 40V536"/>'
        + text(f"{xb+42:.0f}", 242, f"Không khóa: p95 {med(BASE['p95Ms'])} ms", 38, 700)
        + f'<path class="ln-ac" d="M{x5:.0f} 40V536"/>' + text(f"{x5-14:.0f}", 32, "500 ms: khóa tự hết hạn", 36, 700, "end", "ac"),
        590,
    ),
    f"""Cái giá thứ hai lớn hơn. Tụi mình giả lập một server lấy khóa xong thì chết, khóa có hạn 500 mili giây.
    Không ai mở khóa, nên cả 50 request đứng chờ tới khi khóa tự hết hạn. Sau đó một request lấy khóa mới, gửi một query, và mọi thứ chạy lại, không có lỗi nào.
    Nhưng p95 là khoảng {CRASH['p95Ms']['median']:.0f} mili giây, chậm gần {CRASH['p95Ms']['median']/BASE['p95Ms']['median']:.0f} lần so với không khóa.
    Có một lần đo lên tới 747, vì phía gửi request nhận trả lời trễ, server vẫn xong ở khoảng 527. Nếu để hạn 10 giây thì người dùng chờ 10 giây.""",
    pre=f"Cả 50 request chờ hết hạn khóa: p95 {med(CRASH['p95Ms'])} ms ({rng(CRASH['p95Ms'])})",
    src=f"results/summary.json (crashStall), hình vẽ từ results/run-{CRUN['run']}.json. Giả lập với PX 500",
)

# 14 ------------------------------------------------------------------------
slide(
    "Khi nào nên dùng khóa Redis?",
    """<table class="dec">
      <tr class="yes"><td>Nhiều server, key nóng, query nặng</td><td>Dùng khóa Redis<small>PX chỉ dài hơn query chậm nhất một chút</small></td></tr>
      <tr><td>Chỉ một vài server</td><td>Gom request trong RAM<small>Mỗi server một query, không cần thêm lệnh Redis</small></td></tr>
      <tr><td>Query nhẹ, hoặc ít khi miss cùng lúc</td><td>Không cần khóa</td></tr>
      <tr><td>Dữ liệu cũ vài giây vẫn dùng được</td><td>Trả bản cũ, làm mới phía sau<small>Không ai phải chờ, kể cả khi lần làm mới bị lỗi</small></td></tr>
    </table>""",
    """Vậy khi nào nên dùng? Khi có nhiều server, key nóng và query nặng. Nhớ đặt PX dài hơn query chậm nhất một chút thôi, vì đó là thời gian mọi người phải chờ nếu server chết.
    Nếu chỉ có một vài server thì gom trong RAM là đủ. Query nhẹ thì khỏi cần khóa. Còn nếu dữ liệu cũ vài giây vẫn dùng được,
    thì trả bản cũ rồi làm mới phía sau, không ai phải chờ. Hai cách này tụi mình không đo, chỉ suy ra từ cách chúng hoạt động.""",
    src="Tụi mình chỉ đo khóa Redis, các cách còn lại suy ra từ cách chúng hoạt động",
    cls="nopre",
)

# 15 ------------------------------------------------------------------------
def final_bar(y, label, q, s, cls, tc=""):
    w = s["median"] / 600 * 840
    return (
        text(0, y + 60, label, 42, 700, "start", tc) + text(480, y + 60, q, 42, 700, "start", tc)
        + f'<rect class="{cls}" x="700" y="{y}" width="{w:.1f}" height="90"/>'
        + (text(f"{700+w+24:.0f}", y + 60, f"{med(s)} ms", 42, 700, "start", tc))
    )


slide(
    "Kết luận",
    dia(
        text(480, 30, "Query", 32, 400, "start", "dim") + text(700, 30, "p95", 32, 400, "start", "dim")
        + final_bar(60, "Không khóa", "50", BASE["p95Ms"], "f-grey")
        + final_bar(210, "Có khóa", "1", LOCK["p95Ms"], "f-ac", "ac")
        + final_bar(360, "Server giữ khóa chết", "1", CRASH["p95Ms"], "f-grey"),
        470,
    )
    + '<p class="cap" style="color:var(--dim)">Giới hạn: mọi thứ chạy trên một máy, một Redis, và 50 request tới đúng cùng một lúc.</p>',
    f"""Trả lời câu hỏi đầu bài: khóa Redis giảm từ 50 query còn 1, và p95 từ khoảng {BASE['p95Ms']['median']:.0f} xuống {LOCK['p95Ms']['median']:.0f} mili giây.
    Đổi lại, nếu server giữ khóa chết thì mọi người chờ hết hạn khóa. Kết quả này đo trên một máy, một Redis, và 50 request tới cùng lúc.
    Qua mạng thật thì số mili giây sẽ khác. Code và log nằm trong repo, chạy một lệnh là đo lại được. Cảm ơn mọi người.""",
    pre=f"50 request cùng tới lúc key hết hạn, trung vị {NRUN} lần chạy",
    src="results/summary.json",
)

# ---- Assemble -------------------------------------------------------------
css = (HERE / "fonts.css").read_text("utf-8") + (HERE / "style.css").read_text("utf-8")
n = len(slides)
sections = "".join(
    f'<section class="slide {s["cls"]}" data-t="{s["t"]}" data-n="{i} / {n}"><h1>{s["title"]}</h1>'
    + (f'<p class="pre">{s["pre"]}</p>' if s["pre"] else "")
    + f'<div class="main">{s["main"]}</div>'
    + (f'<p class="src">{s["src"]}</p>' if s["src"] else "")
    + f'<aside class="notes">{html.escape(s["notes"])}</aside></section>'
    for i, s in enumerate(slides, 1)
)
(HERE / "index.html").write_text(
    '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Khóa Redis khi cache hết hạn</title>'
    f'<style>{css}</style><div id="deck">{sections}<div id="counter"></div></div>'
    f'<script>{(HERE / "deck.js").read_text("utf-8")}</script></html>',
    "utf-8",
)

total, md, per = 0, ["# Script: Khóa Redis khi cache hết hạn"], {}
for i, s in enumerate(slides, 1):
    if i in SPEAKER_STARTS:
        who = SPEAKER_STARTS[i]
        md.append(f"# Người {who}")
    md += [f"## {i}. {s['title']} ({total//60}:{total%60:02d}, {s['t']} giây)", s["notes"]]
    total += s["t"]
    per[who] = per.get(who, 0) + s["t"]
md.append(f"Tổng: khoảng {total//60}:{total%60:02d}, giới hạn 8:00")
(HERE / "script.md").write_text("\n\n".join(md) + "\n", "utf-8")
print(f"{n} slides, {total//60}:{total%60:02d}, seconds per speaker {per}")
if total > 480:
    raise SystemExit("script is longer than 8 minutes")
