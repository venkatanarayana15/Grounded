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

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Grounded or not — claim checker</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
         background:#0f172a; color:#e2e8f0; }}
  .wrap {{ max-width: 960px; margin: 0 auto; padding: 32px 20px 64px; }}
  h1 {{ font-size: 2rem; margin: 0 0 8px; }}
  .sub {{ color:#94a3b8; margin: 0 0 24px; line-height:1.5; }}
  .grid {{ display:grid; grid-template-columns: 1fr 1fr; gap:16px; }}
  @media (max-width: 720px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  label {{ display:block; font-weight:600; margin-bottom:8px; }}
  textarea {{ width:100%; min-height:160px; padding:12px; border-radius:12px;
             border:1px solid #334155; background:#1e293b; color:#e2e8f0;
             font: inherit; line-height:1.5; resize:vertical; }}
  textarea:focus {{ outline:2px solid #38bdf8; border-color:transparent; }}
  button {{ margin-top:20px; background:#38bdf8; color:#082f49; border:0;
           padding:12px 28px; border-radius:999px; font-weight:700; font-size:1rem;
           cursor:pointer; }}
  button:hover {{ background:#7dd3fc; }}
  .results {{ margin-top:32px; display:grid; gap:12px; }}
  .card {{ background:#1e293b; border:1px solid #334155; border-radius:14px; padding:16px; }}
  .badge {{ display:inline-block; padding:3px 10px; border-radius:999px;
           font-size:.78rem; font-weight:800; letter-spacing:.04em; }}
  .SUPPORTED {{ background:#14532d; color:#86efac; }}
  .NEEDS_A_CLOSER_LOOK {{ background:#713f12; color:#fde68a; }}
  .UNSUPPORTED {{ background:#7f1d1d; color:#fca5a5; }}
  .score {{ color:#94a3b8; font-size:.85rem; margin-left:8px; }}
  .claim {{ margin:10px 0 6px; line-height:1.55; }}
  .meta {{ color:#94a3b8; font-size:.9rem; line-height:1.55; }}
  .meta b {{ color:#cbd5e1; }}
  footer {{ margin-top:40px; color:#64748b; font-size:.85rem; }}
</style></head><body><div class="wrap">
<h1>Grounded or not</h1>
<p class="sub">Paste a reference / policy document and an AI answer.
Each claim in the answer gets a verdict — supported, needs-a-closer-look, or unsupported —
with evidence from the reference. Deterministic, no paid API.</p>
<p class="sub"><b>Workflow:</b> 1) Paste policy &nbsp;→&nbsp; 2) Paste AI answer &nbsp;→&nbsp; 3) Check claims &nbsp;→&nbsp; 4) Review flagged claims &amp; omitted facts</p>
<form method="post">
  <div class="grid">
    <div><label for="reference">Reference document</label>
    <textarea id="reference" name="reference">{reference}</textarea></div>
    <div><label for="answer">AI answer</label>
    <textarea id="answer" name="answer">{answer}</textarea></div>
  </div>
  <button type="submit">Check claims</button>
</form>
<div class="results">{cards}</div>{omitted}
<footer>Built for the ID8NXT take-home. CLI: <code>python checker.py examples/reference.txt examples/answer_supported.txt</code></footer>
</div></body></html>"""


def render_cards(verdicts) -> str:
    cards = []
    for v in verdicts:
        cards.append(
            f'<div class="card"><span class="badge {v.verdict}">{v.verdict}</span>'
            f'<span class="score">score {v.score:.2f}</span>'
            f'<p class="claim">{html.escape(v.claim)}</p>'
            f'<p class="meta"><b>Reason:</b> {html.escape(v.reason)}<br>'
            f'<b>Evidence:</b> {html.escape(v.evidence or "—")}</p></div>'
        )
    return "\n".join(cards)


@app.route("/", methods=["GET", "POST"])
def index():
    reference, answer, cards, omitted = EXAMPLE_REFERENCE, EXAMPLE_ANSWER, "", ""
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
