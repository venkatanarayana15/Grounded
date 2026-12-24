"""Web UI for the groundedness checker (Render deployment)."""
import html
import os

from flask import Flask, jsonify, request

from checker import check, omitted_facts, summarize

app = Flask(__name__)

EXAMPLE_REFERENCE = (
    "Refund Policy: Customers may request a full refund within 30 days of purchase. "
    "Refunds are processed to the original payment method within 7 business days. "
    "Digital downloads are not refundable after the download link is used. "
    "Shipping charges are refunded only when the item arrives damaged."
)
EXAMPLE_ANSWER = (
    "You may request a full refund within 30 days of purchase. "
    "You can also get a refund within 90 days and 500 rupees store credit."
)


SAMPLES = {
    "supported": "You may request a full refund within 30 days of purchase. Refunds are processed to the original payment method within 7 business days.",
    "unsupported": "You can get a refund within 90 days of purchase. We also give 500 rupees store credit for every return.",
    "in-between": "Refunds are processed within 7 business days, and our support team replies quickly on chat.",
    "contradiction": "Digital downloads are refundable after the download link is used.",
    "off-topic": "Our office is open on Sundays and the cafeteria serves free lunch.",
}

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Grounded or not — claim checker</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
         background:#f8fafc; color:#0f172a; }}
  .wrap {{ max-width: 960px; margin: 0 auto; padding: 32px 20px 64px; }}
  h1 {{ font-size: 2rem; margin: 0 0 8px; color:#0c4a6e; }}
  h2 {{ font-size:1.1rem; margin:28px 0 10px; color:#0c4a6e; }}
  .sub {{ color:#475569; margin: 0 0 16px; line-height:1.5; }}
  .panel {{ background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:16px; margin-bottom:16px; }}
  .panel ul {{ margin:8px 0 0; padding-left:20px; line-height:1.7; color:#334155; }}
  .steps {{ display:flex; flex-wrap:wrap; gap:8px; }}
  .step {{ background:#e0f2fe; color:#075985; border-radius:999px; padding:6px 14px; font-weight:600; font-size:.9rem; }}
  .grid {{ display:grid; grid-template-columns: 1fr 1fr; gap:16px; }}
  @media (max-width: 720px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  label {{ display:block; font-weight:600; margin-bottom:8px; }}
  textarea {{ width:100%; min-height:160px; padding:12px; border-radius:12px;
             border:1px solid #cbd5e1; background:#ffffff; color:#0f172a;
             font: inherit; line-height:1.5; resize:vertical; }}
  textarea:focus {{ outline:2px solid #0284c7; border-color:transparent; }}
  button {{ margin-top:20px; background:#0284c7; color:#ffffff; border:0;
           padding:12px 28px; border-radius:999px; font-weight:700; font-size:1rem;
           cursor:pointer; }}
  button:hover {{ background:#0369a1; }}
  .results {{ margin-top:24px; display:grid; gap:12px; }}
  .card {{ background:#ffffff; border:1px solid #e2e8f0; border-radius:14px; padding:16px; }}
  .badge {{ display:inline-block; padding:3px 10px; border-radius:999px;
           font-size:.78rem; font-weight:800; letter-spacing:.04em; }}
  .SUPPORTED {{ background:#dcfce7; color:#166534; }}
  .NEEDS_A_CLOSER_LOOK {{ background:#fef9c3; color:#854d0e; }}
  .UNSUPPORTED {{ background:#fee2e2; color:#991b1b; }}
  .score {{ color:#64748b; font-size:.85rem; margin-left:8px; }}
  .claim {{ margin:10px 0 6px; line-height:1.55; }}
  .meta {{ color:#475569; font-size:.9rem; line-height:1.55; }}
  .meta b {{ color:#0f172a; }}
  code {{ background:#f1f5f9; padding:2px 6px; border-radius:6px; }}
  
  .topbar {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:28px; }}
  .brand {{ font-weight:800; color:#0c4a6e; font-size:1.05rem; }}
  .brand span {{ color:#0284c7; }}
  .nav a {{ color:#0369a1; text-decoration:none; font-weight:600; margin-left:16px; font-size:.92rem; }}
  .hero {{ background:linear-gradient(135deg,#e0f2fe,#f0f9ff); border:1px solid #bae6fd;
          border-radius:18px; padding:28px; margin-bottom:20px; }}
  .hero h1 {{ margin:0 0 10px; }}
  .stats {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin:16px 0; }}
  @media (max-width:720px) {{ .stats {{ grid-template-columns:repeat(2,1fr); }} }}
  .stat {{ background:#fff; border:1px solid #e2e8f0; border-radius:14px; padding:14px; text-align:center; }}
  .stat b {{ display:block; font-size:1.35rem; color:#0c4a6e; }}
  .stat span {{ color:#64748b; font-size:.82rem; }}
  .samples {{ display:flex; flex-wrap:wrap; gap:8px; margin:10px 0 4px; }}
  .samples a {{ background:#fff; border:1px solid #7dd3fc; color:#0369a1; text-decoration:none;
               padding:7px 14px; border-radius:999px; font-weight:600; font-size:.88rem; }}
  .samples a:hover {{ background:#e0f2fe; }}
  .bar {{ height:8px; background:#e2e8f0; border-radius:999px; overflow:hidden; margin-top:10px; }}
  .bar i {{ display:block; height:100%; background:#0284c7; }}
  footer {{ margin-top:40px; color:#64748b; font-size:.85rem; }}
</style></head><body><div class="wrap">
<div class="topbar"><div class="brand">Grounded<span>OrNot</span></div>
<div class="nav"><a href="https://github.com/venkatanarayana15/Grounded">GitHub</a><a href="/health">Health</a></div></div>
<div class="hero"><h1>Grounded or not</h1>
<p class="sub">A support AI answers customers from a policy document — but sometimes adds
things the document never said. This checker takes the <b>reference document</b> and the
<b>AI answer</b>, and verdicts every claim against the reference only.</p>
<div class="stats">
  <div class="stat"><b>3</b><span>verdict types</span></div>
  <div class="stat"><b>5</b><span>example cases</span></div>
  <div class="stat"><b>10/10</b><span>labelled eval cases</span></div>
  <div class="stat"><b>₹0</b><span>no paid API</span></div>
</div></div>

<div class="panel"><b>Workflow</b>
  <div class="steps" style="margin-top:10px">
    <span class="step">1 · Paste policy</span><span class="step">2 · Paste AI answer</span>
    <span class="step">3 · Check claims</span><span class="step">4 · Review flagged + omitted</span>
  </div>
</div>

<div class="panel"><b>What this covers</b>
  <ul>
    <li>Per-claim verdict: <span class="badge SUPPORTED">SUPPORTED</span>
        <span class="badge NEEDS_A_CLOSER_LOOK">NEEDS A CLOSER LOOK</span>
        <span class="badge UNSUPPORTED">UNSUPPORTED</span></li>
    <li>Evidence snippet from the reference for every claim</li>
    <li>Three example cases: supported, unsupported, in-between (plus contradiction &amp; off-topic in the repo)</li>
    <li>Tests: <code>python tests/test_checker.py</code> · Accuracy: <code>python evaluate.py</code> (10 labelled cases)</li>
    <li>Stretch: possibly omitted reference facts, flagged below</li>
    <li>Deterministic, no paid API · CLI: <code>python checker.py examples/reference.txt examples/answer_supported.txt</code></li>
  </ul>
</div>

<div class="panel"><b>Try an example case</b>
  <div class="samples">
    <a href="/?sample=supported">Supported</a><a href="/?sample=unsupported">Unsupported</a>
    <a href="/?sample=in-between">In-between</a><a href="/?sample=contradiction">Contradiction</a>
    <a href="/?sample=off-topic">Off-topic</a>
  </div>
  <p class="sub" style="margin:8px 0 0">Loads the case below — then press Check claims.</p>
</div>
<form method="post">
  <div class="grid">
    <div><label for="reference">1 · Reference document</label>
    <textarea id="reference" name="reference">{reference}</textarea></div>
    <div><label for="answer">2 · AI answer</label>
    <textarea id="answer" name="answer">{answer}</textarea></div>
  </div>
  <button type="submit">3 · Check claims</button>
</form>
<div class="results">{cards}</div>{omitted}
<footer>Built for the ID8NXT take-home · <a href="https://github.com/venkatanarayana15/Grounded">GitHub repo</a></footer>
</div></body></html>"""


def render_cards(verdicts) -> str:
    cards = []
    for v in verdicts:
        cards.append(
            f'<div class="card"><span class="badge {v.verdict}">{v.verdict}</span>'
            f'<span class="score">score {v.score:.2f}</span>'
            f'<p class="claim">{html.escape(v.claim)}</p>'
            f'<div class="bar"><i style="width:{int(v.score*100)}%"></i></div>'
            f'<p class="meta"><b>Reason:</b> {html.escape(v.reason)}<br>'
            f'<b>Evidence:</b> {html.escape(v.evidence or "—")}</p></div>'
        )
    return "\n".join(cards)


@app.route("/", methods=["GET", "POST"])
def index():
    reference, answer, cards, omitted = EXAMPLE_REFERENCE, EXAMPLE_ANSWER, "", ""
    sample = request.args.get("sample")
    if sample in SAMPLES:
        answer = SAMPLES[sample]
    if request.method == "POST":
        reference = request.form.get("reference", "")
        answer = request.form.get("answer", "")
        verdicts = check(reference, answer)
        counts = summarize(verdicts)
        cards = (
            f'<div class="card"><b>Summary:</b> {counts["SUPPORTED"]} supported · '
            f'{counts["NEEDS_A_CLOSER_LOOK"]} needs a closer look · '
            f'{counts["UNSUPPORTED"]} unsupported</div>'
        ) + render_cards(verdicts)
        facts = omitted_facts(reference, answer)
        if facts:
            items = "".join(f"<li>{html.escape(f)}</li>" for f in facts)
            omitted = f'<div class="card" style="margin-top:12px"><b>Possibly omitted reference facts</b><ul>{items}</ul></div>'
    return PAGE.format(
        reference=html.escape(reference), answer=html.escape(answer), cards=cards, omitted=omitted
    )


@app.route("/api/check", methods=["POST"])
def api_check():
    data = request.get_json(force=True)
    verdicts = check(data.get("reference", ""), data.get("answer", ""))
    return jsonify({"summary": summarize(verdicts), "claims": [v.__dict__ for v in verdicts], "omitted_facts": omitted_facts(data.get("reference", ""), data.get("answer", ""))})


@app.route("/health")
def health():
    return {"ok": True}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
