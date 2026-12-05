import glob
import html
import os
import re

import pandas as pd
import streamlit as st

from search_engine import STOP_WORDS, SearchEngine, analyze, fmt, skip_pointers, stem

st.set_page_config(page_title="Search Engine", page_icon="🔎", layout="wide")
HERE = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(HERE, "documents")   # <- put your .txt files here

# ------------------------------------------------------------------ style
st.markdown("""
<style>
.block-container { padding-top: 4.6rem; max-width: 1400px; }

/* hero banner */
.hero { background: linear-gradient(120deg, #4f46e5 0%, #0ea5e9 55%, #14b8a6 100%);
        color: #fff; border-radius: 20px; padding: 1.5rem 1.8rem; margin-bottom: .9rem;
        box-shadow: 0 10px 30px rgba(79,70,229,.25); }
.hero-title { font-size: 2.2rem; font-weight: 800; letter-spacing: -.5px; margin: 0; line-height: 1.15; }
.hero-sub { margin: .35rem 0 0 0; opacity: .92; font-size: 1rem; }
.chip { display: inline-block; background: rgba(255,255,255,.2); border-radius: 999px;
        padding: .18rem .8rem; margin: .7rem .45rem 0 0; font-size: .85rem; font-weight: 600; }

/* pinned query bar */
[data-testid="stLayoutWrapper"]:has(> .st-key-search_bar),
[data-testid="stElementContainer"]:has(> .st-key-search_bar),
.st-key-search_bar { position: sticky; top: 3.5rem; z-index: 999; }
.st-key-search_bar {
    background-color: var(--st-background-color, var(--background-color, Canvas));
    padding: .75rem .9rem .5rem .9rem; border-radius: 16px;
    border: 1px solid rgba(99,102,241,.35);
    box-shadow: 0 8px 22px rgba(0,0,0,.14);
}

/* section headers */
.sec { font-size: 1.35rem; font-weight: 800; margin: 1.1rem 0 .4rem 0; }
.model-head { font-size: 1.2rem; font-weight: 800; padding: .35rem .8rem; margin: .1rem 0 .5rem 0;
              border-left: 6px solid #6366f1; background: rgba(99,102,241,.10); border-radius: 8px; }
.model-head small { font-weight: 500; opacity: .75; }
.m-bool { border-color: #6366f1; background: rgba(99,102,241,.10); }
.m-inv  { border-color: #0ea5e9; background: rgba(14,165,233,.10); }
.m-phr  { border-color: #14b8a6; background: rgba(20,184,166,.10); }
.m-sdx  { border-color: #f59e0b; background: rgba(245,158,11,.12); }
.m-q    { border-color: #ec4899; background: rgba(236,72,153,.10); }

/* result cards */
[data-testid="stMetric"] { background: rgba(99,102,241,.08); border: 1px solid rgba(99,102,241,.25);
                           border-radius: 14px; padding: .6rem .9rem; }
[data-testid="stMetricValue"] { font-size: 1.7rem; font-weight: 800; }
[data-testid="stMetricLabel"] p { font-weight: 700; }
[data-testid="stExpander"] { border-radius: 14px; margin-bottom: .6rem; }
[data-testid="stExpander"] summary p { font-weight: 700; font-size: 1.02rem; }

/* tabs */
button[data-baseweb="tab"] { font-weight: 700; }

/* document viewer */
.docview { line-height: 1.65; white-space: normal; }
.docview mark { background: #fde047; color: #111; border-radius: 4px; padding: 0 .15rem; }

/* footer */
.app-footer {
    margin-top: 2.2rem;
    padding: 1.7rem 1.4rem 1.45rem;
    border-radius: 20px;
    text-align: center;
    color: #e5e7eb;
    background: linear-gradient(120deg, #1e1b4b 0%, #312e81 50%, #134e4a 100%);
    box-shadow: 0 10px 28px rgba(30, 27, 75, .16);
}
.app-footer .ft-title {
    font-size: 1.3rem;
    font-weight: 800;
    margin: 0 0 1.05rem;
    color: #fff;
}
.app-footer .ft-section-label {
    color: rgba(255,255,255,.82);
    font-size: .88rem;
    font-weight: 750;
    letter-spacing: .08em;
    text-transform: uppercase;
    margin: 1.05rem 0 .65rem;
}
.app-footer .ft-supervisors {
    display: flex;
    justify-content: center;
    align-items: center;
    flex-wrap: wrap;
    gap: .65rem;
}
.app-footer .ft-team {
    display: flex;
    justify-content: center;
    align-items: center;
    flex-wrap: wrap;
    gap: .65rem;
    max-width: 1120px;
    margin: 0 auto;
}
.app-footer .ft-chip {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin: 0;
    padding: .48rem .95rem;
    border-radius: 999px;
    color: #f4f5ff;
    background: rgba(255,255,255,.12);
    border: 1px solid rgba(255,255,255,.22);
    font-size: .9rem;
    font-weight: 650;
    line-height: 1.35;
    white-space: nowrap;
    transition: background .2s ease, transform .2s ease;
}
.app-footer .ft-chip:hover {
    background: rgba(255,255,255,.22);
    transform: translateY(-2px);
}
.app-footer .ft-divider {
    width: 54px;
    height: 3px;
    margin: 1.15rem auto .85rem;
    border-radius: 5px;
    background: #f6d978;
}
@media (max-width: 768px) {
    .app-footer { padding: 1.35rem .85rem; }
    .app-footer .ft-chip {
        white-space: normal;
        font-size: .8rem;
        padding: .42rem .7rem;
    }
}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ corpus (loaded automatically)
@st.cache_resource
def load_engine(folder, signature):
    docs = {}
    for f in sorted(glob.glob(os.path.join(folder, "*.txt"))):
        with open(f, encoding="utf-8", errors="ignore") as fh:
            docs[os.path.basename(f)] = html.unescape(fh.read())
    return SearchEngine(docs) if docs else None


os.makedirs(DOCS_DIR, exist_ok=True)
files = sorted(glob.glob(os.path.join(DOCS_DIR, "*.txt")))
signature = tuple((os.path.basename(f), os.path.getmtime(f)) for f in files)  # reload if files change
engine = load_engine(DOCS_DIR, signature)

if engine is None:
    st.error(f"No .txt files found. Put your documents in:  {DOCS_DIR}")
    st.stop()

n_tokens = sum(len(r) for r in engine.analysis.values())
st.markdown(f"""
<div class="hero">
  <div class="hero-title">🔎 Search Engine</div>
  <div class="hero-sub">Index construction · Boolean retrieval · Inverted index (with &amp; without skip pointers) · Phrase queries · Soundex</div>
  <span class="chip">📄 {len(engine.names)} documents</span>
  <span class="chip">🔤 {n_tokens:,} tokens</span>
  <span class="chip">📚 {len(engine.inverted):,} index terms</span>
</div>
""", unsafe_allow_html=True)

RENDERED = set()   # dataframe keys drawn in this run


@st.cache_data
def matrix_df(sig):
    ids = list(engine.names)
    rows = []
    for t, postings in engine.inverted.items():
        ps = set(postings)
        row = {"Term": t, "DF": len(ps)}
        row.update({f"D{i}": int(i in ps) for i in ids})
        rows.append(row)
    return pd.DataFrame(rows)


def dname(i):
    return f"D{i}"


def dlist(ids):
    return ", ".join(dname(d) for d in ids) or "∅"


# ------------------------------------------------------------------ document viewer (click a row)
query_stems = set()   # filled below, used for highlighting


def highlight_html(text, stems):
    out, last = [], 0
    for m in re.finditer(r"[A-Za-z0-9'’]+", text):
        tok = m.group().lower().replace("'", "").replace("’", "")
        out.append(html.escape(text[last:m.start()]).replace("\n", "<br>"))
        w = html.escape(m.group())
        if tok and tok not in STOP_WORDS and stem(tok) in stems:
            w = f"<mark>{w}</mark>"
        out.append(w)
        last = m.end()
    out.append(html.escape(text[last:]).replace("\n", "<br>"))
    return "".join(out)


def open_doc(doc_id):
    @st.dialog(f"📄 {dname(doc_id)} · {engine.names[doc_id]}", width="medium")
    def _show():
        c1, c2 = st.columns([3, 2])
        size = c1.radio("Window size", ["Small", "Medium", "Large", "Full"], index=1, horizontal=True)
        font = c2.slider("Text size", 12, 26, 15)
        width = {"Small": "380px", "Medium": "640px", "Large": "920px", "Full": "96vw"}[size]
        st.markdown(
            "<style>div[data-testid='stDialog'] div[role='dialog']"
            f"{{width:{width};max-width:96vw;resize:both;overflow:auto;min-width:300px;}}</style>",
            unsafe_allow_html=True)
        body = highlight_html(engine.texts[doc_id], query_stems)
        st.markdown(f'<div class="docview" style="font-size:{font}px">{body}</div>', unsafe_allow_html=True)
        st.caption("Tip: drag the bottom-right corner of this window to resize it freely."
                   + (" Words matching your query are highlighted." if query_stems else ""))
    _show()


def doc_table(ids, key, with_tokens=False):
    """Table of documents; click a row to open the file in a resizable window."""
    rows = []
    for i in ids:
        text = engine.texts[i]
        row = {"Doc": dname(i), "File": engine.names[i]}
        if with_tokens:
            row["Tokens"] = len(engine.analysis[i])
        row["Preview"] = text[:160].replace("\n", " ") + ("…" if len(text) > 160 else "")
        rows.append(row)
    ev = st.dataframe(pd.DataFrame(rows), hide_index=True, on_select="rerun",
                      selection_mode="single-row", key=key)
    RENDERED.add(key)
    last = st.session_state.setdefault("_last_pick", {})
    sel = ev.selection.rows
    if sel:
        token = (sel[0], ids[sel[0]])
        if last.get(key) != token:
            last[key] = token
            st.session_state["_open_doc"] = ids[sel[0]]
    else:
        last.pop(key, None)


def show_result(ids, key):
    if ids:
        st.success(f"Result: {fmt(ids)}  —  {len(ids)} document(s)   ·   click a row to open the file")
        doc_table(ids, key)
    else:
        st.warning("Result: ∅ — no document matches this query.")


def render_matrix(steps):
    """Boolean (incidence) matrix: one row per term / sub-expression, one column per document."""
    rows, seen = [], set()
    for s in steps:
        if s["expr"] in seen:
            continue
        seen.add(s["expr"])
        row = {"Term / expression": s["expr"], "DF": len(s["result"])}
        row.update({dname(i): int(i in s["result"]) for i in engine.names})
        rows.append(row)
    dfm = pd.DataFrame(rows)
    doc_cols = [dname(i) for i in engine.names]
    try:  # colouring needs jinja2; fall back to a plain table if it is not installed
        styler = dfm.style
        mark = getattr(styler, "map", None) or styler.applymap
        styler = mark(lambda v: "background-color: rgba(46,160,67,.35)" if v == 1 else "", subset=doc_cols)
        st.dataframe(styler, hide_index=True)
    except (AttributeError, ImportError):
        st.dataframe(dfm, hide_index=True)


def tokens_table(tokens):
    st.dataframe(pd.DataFrame(tokens).rename(columns={"token": "token", "type": "type", "stem": "stem"}),
                 hide_index=True)


# ------------------------------------------------------------------ model renderers
def run_boolean(query):
    out = engine.boolean_search(query)
    st.markdown("**Step 1 · Parse the query** (operators, parentheses, terms → stop-word removal → stemming). "
                "Two terms side by side mean AND.")
    tokens_table(out["tokens"])

    terms = [s for s in out["steps"] if s["op"] == "TERM"]
    st.markdown("**Step 2 · Take each term's row from the Boolean matrix** (1 = the document contains the term)")
    render_matrix(terms)

    ops = [s for s in out["steps"] if s["op"] != "TERM"]
    st.markdown("**Step 3 · Apply the operators bitwise on those rows** (NOT → AND → OR)")
    if not ops:
        st.write("Single term: its row is the answer.")
    for n, s in enumerate(ops, 1):
        st.markdown(f"**3.{n} · {s['op']}** — `{s['expr']}`")
        st.write(s["detail"])
        st.code("→ " + fmt(s["result"]))

    st.markdown("**Step 4 · Full matrix** (terms + every intermediate result)")
    render_matrix(out["steps"])
    st.markdown("**Step 5 · Final result**")
    show_result(out["result"], "res_boolean")
    return out["result"]


def trace_expander(label, trace):
    rows = trace["rows"]
    with st.expander(f"{label} — {trace['comparisons']} comparisons, {len(rows)} steps", expanded=len(rows) <= 25):
        st.dataframe(pd.DataFrame(rows), hide_index=True)


def run_inverted(query):
    out = engine.index_search(query)
    st.markdown("**Step 1 · Parse the query** (operators, parentheses, terms → stop-word removal → stemming)")
    tokens_table(out["tokens"])

    terms = [s for s in out["steps"] if s["op"] == "TERM"]
    st.markdown("**Step 2 · Look each term up in the Inverted Index** — with the skip pointers built on its postings list "
                "(a pointer from every ⌊√L⌋-th entry to the entry ⌊√L⌋ places ahead)")
    st.dataframe(pd.DataFrame([{
        "term": t["word"], "stem": t["stem"], "DF": len(t["postings"]),
        "postings list": dlist(t["postings"]),
        "skip every": str(t["skip_step"]) if t["skip_step"] else "— (list too short)",
        "skip pointers": " | ".join(f"{dname(a)}→{dname(b)}" for a, b in t["skips"]) or "—"} for t in terms]),
        hide_index=True)

    ops = [s for s in out["steps"] if s["op"] != "TERM"]
    st.markdown("**Step 3 · Merge the postings lists, operator by operator** — AND is shown "
                "**without** and **with** skip pointers")
    tot_plain = tot_skip = 0
    if not ops:
        st.write("Single term: its postings list is the answer.")
    for n, s in enumerate(ops, 1):
        st.markdown(f"**3.{n} · {s['op']}** — `{s['expr']}`")
        st.write(s["detail"])
        if s["op"].startswith("AND"):
            p, k = s["plain"], s["skip"]
            tot_plain += p["comparisons"]
            tot_skip += k["comparisons"]
            c1, c2 = st.columns(2)
            c1.metric("Comparisons — without skip pointers", p["comparisons"])
            c2.metric("Comparisons — with skip pointers", k["comparisons"],
                      delta=k["comparisons"] - p["comparisons"], delta_color="inverse")
            trace_expander("Merge WITHOUT skip pointers", p)
            trace_expander("Merge WITH skip pointers", k)
        elif s["op"].startswith("OR"):
            st.caption("A union must output every entry of both lists, so skip pointers cannot help here.")
            trace_expander("Union merge", s["union"])
        st.code("→ " + fmt(s["result"]))
    if tot_plain:
        st.info(f"Total AND comparisons — without skip pointers: **{tot_plain}** · with skip pointers: **{tot_skip}**. "
                "Skips pay off on long postings lists; on short ones the extra skip tests can cost more. "
                "Both give exactly the same result.")
    st.markdown("**Step 4 · Final result**")
    show_result(out["result"], "res_inverted")
    return out["result"]


def run_phrase(query):
    out = engine.phrase_search(query)
    if out["cleaned"] != query.strip():
        st.caption(f"Operators / parentheses / quotes were ignored → phrase used: `{out['cleaned']}`")
    st.markdown("**Step 1 · Process the query** (tokenize → remove stop words → stem). "
                "Original positions are kept so gaps left by stop words are respected.")
    st.dataframe(pd.DataFrame([{"pos": r["pos"], "token": r["token"],
                                "stop word?": "yes (removed)" if r["stop"] else "no",
                                "stem": r["stem"] or "—"} for r in out["query_rows"]]), hide_index=True)
    st.markdown("**Step 2 · Fetch each term's postings from the Positional Index**")
    st.dataframe(pd.DataFrame([{
        "term (stem)": t["term"], "offset in phrase": t["offset"],
        "positional postings": " | ".join(f"{dname(d)}: {p}" for d, p in t["postings"].items()) or "∅"}
        for t in out["terms"]]), hide_index=True)
    st.markdown("**Step 3 · Intersect the document lists** (documents containing ALL the terms)")
    st.code("→ " + fmt(out["candidates"]))
    st.markdown("**Step 4 · Positional check** — term *i* must appear at `start + offset`")
    if not out["checks"]:
        st.write("No candidate documents to check.")
    for c in out["checks"]:
        if c["starts"]:
            st.write(f"✅ {dname(c['doc'])}: phrase found, starting at position(s) {c['starts']}")
        else:
            st.write(f"❌ {dname(c['doc'])}: all terms occur, but never in the required order/adjacency")
    st.markdown("**Step 5 · Final result**")
    show_result(out["result"], "res_phrase")
    return out["result"]


def run_soundex(query):
    out = engine.soundex_search(query)
    st.markdown("**Step 1 · Parse the query** — `AND` / `OR` / `NOT` and parentheses are operators; "
                "every other word is encoded with Soundex. Words written side by side are combined with AND.")
    tokens_table([{**t, "stem": "-"} for t in out["tokens"]])
    terms = [s for s in out["steps"] if s["op"] == "TERM"]
    st.markdown("**Step 2 · Soundex code of every word and the vocabulary terms that share it**")
    for t in terms:
        with st.expander(f"“{t['word']}”  →  Soundex {t['code'] or '—'}  ·  {len(t['matches'])} matching term(s)  ·  "
                         f"{len(t['result'])} document(s)", expanded=len(terms) <= 2):
            if t["trace"]:
                st.dataframe(pd.DataFrame(t["trace"]), hide_index=True)
            if t["matches"]:
                st.dataframe(pd.DataFrame([{"term": m["term"], "documents": dlist(m["docs"])}
                                           for m in t["matches"]]), hide_index=True)
            else:
                st.write("No term in the corpus has this code.")
            st.code("→ " + fmt(t["result"]))
    ops = [s for s in out["steps"] if s["op"] != "TERM"]
    st.markdown("**Step 3 · Combine the document sets with the operators** (NOT → AND → OR)")
    if not ops:
        st.write("Single word: its document set is the answer.")
    for n, s in enumerate(ops, 1):
        st.markdown(f"**3.{n} · {s['op']}** — `{s['expr']}`")
        st.write(s["detail"])
        st.code("→ " + fmt(s["result"]))
    st.markdown("**Step 4 · Final result**")
    show_result(out["result"], "res_soundex")
    return out["result"]


MODELS = {
    "Boolean Matrix": ("Boolean Retrieval <small>· term–document incidence matrix</small>", "m-bool", run_boolean),
    "Inverted Index": ("Inverted Index Retrieval <small>· postings merge, with &amp; without skip pointers</small>", "m-inv", run_inverted),
    "Phrase Query": ("Phrase Query <small>· positional index</small>", "m-phr", run_phrase),
    "Soundex": ("Soundex Phonetic Search <small>· AND / OR / NOT aware</small>", "m-sdx", run_soundex),
}

# ------------------------------------------------------------------ pinned query bar — live results
with st.container(key="search_bar"):
    c_q, c1, c2, c3, c4 = st.columns([5.5, 1.6, 1.6, 1.1, 1.2], vertical_alignment="center")
    query = c_q.text_input("Query", label_visibility="collapsed",
                           placeholder="🔍 Type a query, press Enter  ·  e.g.  coffee AND (brazil OR colombia)")
    flags = {
        "Boolean Matrix": c1.checkbox("Boolean Matrix", value=True),
        "Inverted Index": c2.checkbox("Inverted Index", value=True),
        "Phrase Query": c3.checkbox("Phrase", value=True),
        "Soundex": c4.checkbox("Soundex", value=True),
    }
chosen = [m for m, on in flags.items() if on]

st.caption(f"{len(engine.names)} documents loaded from the `documents` folder · "
           "Operators: `AND` `OR` `NOT` + parentheses (words side by side = AND) — used by Boolean, Inverted Index and Soundex · "
           "Phrase: the words in order, adjacent · Results update instantly when you tick/untick a model · "
           "Click any file row to open it.")

if not query.strip():
    st.info("Type a query above and press Enter.")
elif not chosen:
    st.warning("Tick at least one retrieval model.")
else:
    st.markdown('<div class="sec">📋 Results</div>', unsafe_allow_html=True)
    summary_box = st.container()

    # --- the query goes through the SAME pipeline as the documents
    cleaned = re.sub(r"\s+", " ", re.sub(r"\b(?:AND|OR|NOT)\b|[()\"]", " ", query)).strip()
    qrows = analyze(cleaned)
    query_stems = {r["stem"] for r in qrows if not r["stop"]}
    with st.container(border=True):
        st.markdown('<div class="model-head m-q">Query processing <small>· the same pipeline applied to the documents</small></div>',
                    unsafe_allow_html=True)
        if cleaned != query.strip():
            st.caption("Operators `AND` `OR` `NOT`, parentheses and quotes are not part of the text, so they are left out here.")
        q1, q2, q3 = st.columns(3)
        q1.markdown("**1 · Tokenization**")
        q1.write(" · ".join(r["token"] for r in qrows) or "—")
        q2.markdown("**2 · Stop-word removal**")
        q2.write(" · ".join(r["token"] for r in qrows if not r["stop"]) or "—")
        q3.markdown("**3 · Stemming (Porter)**")
        q3.write(" · ".join(r["stem"] for r in qrows if not r["stop"]) or "—")

    summary = []
    for name in chosen:
        heading, css, runner = MODELS[name]
        with st.container(border=True):
            st.markdown(f'<div class="model-head {css}">{heading}</div>', unsafe_allow_html=True)
            try:
                res = runner(query)
                summary.append({"Model": name, "Documents": fmt(res), "Count": len(res)})
            except ValueError as e:
                st.error(str(e))
                summary.append({"Model": name, "Documents": f"error: {e}", "Count": 0})
    with summary_box:
        cols = st.columns(len(summary))
        for col, row in zip(cols, summary):
            col.metric(row["Model"], f"{row['Count']} docs" if not row["Documents"].startswith("error") else "error")
        with st.expander("Result sets of the selected models", expanded=False):
            st.dataframe(pd.DataFrame(summary), hide_index=True)

# ------------------------------------------------------------------ index construction
st.divider()
st.markdown('<div class="sec">🏗️ Index construction (step by step)</div>', unsafe_allow_html=True)
tabs = st.tabs(["Documents", "Processing", "Inverted Index", "Boolean Matrix", "Positional Index", "Soundex Index"])

with tabs[0]:
    st.caption("Click a row to open the file.")
    doc_table(list(engine.names), "docs_tab", with_tokens=True)

with tabs[1]:
    doc_id = st.selectbox("Document", list(engine.names), format_func=lambda i: f"{dname(i)} — {engine.names[i]}")
    rows = engine.analysis[doc_id]
    st.markdown("**1 · Tokenization** (lower-case, split on non-alphanumerics)")
    st.write(" · ".join(r["token"] for r in rows))
    st.markdown("**2 · Stop-word removal**")
    st.write(" · ".join(r["token"] for r in rows if not r["stop"]))
    st.markdown("**3 · Stemming (Porter)**")
    st.write(" · ".join(r["stem"] for r in rows if not r["stop"]))
    with st.expander("Token table (with original positions)"):
        st.dataframe(pd.DataFrame([{"pos": r["pos"], "token": r["token"],
                                    "stop word?": "yes" if r["stop"] else "no",
                                    "stem": r["stem"] or "—"} for r in rows]), hide_index=True)

with tabs[2]:
    st.caption("Skip pointers: from every ⌊√L⌋-th entry of a postings list to the entry ⌊√L⌋ places ahead (lists shorter than 4 get none).")
    inv_rows = []
    for t, p in engine.inverted.items():
        step, ptrs = skip_pointers(p)
        inv_rows.append({"Term": t, "DF": len(p), "Postings": dlist(p), "Skip every": str(step) if step else "—",
                         "Skip pointers": " | ".join(f"{dname(a)}→{dname(b)}" for a, b in ptrs) or "—"})
    st.dataframe(pd.DataFrame(inv_rows), hide_index=True)

with tabs[3]:
    st.caption("Term–document incidence matrix of the whole corpus: 1 = the term occurs in the document.")
    st.dataframe(matrix_df(signature), hide_index=True)

with tabs[4]:
    st.dataframe(pd.DataFrame([{"Term": t, "Postings (doc: positions)": " | ".join(f"{dname(d)}: {p}" for d, p in docs_.items())}
                               for t, docs_ in engine.positional.items()]), hide_index=True)

with tabs[5]:
    st.dataframe(pd.DataFrame([{"Soundex": c, "Terms": ", ".join(t)} for c, t in engine.soundex_index.items()]),
                 hide_index=True)

# ------------------------------------------------------------------ footer
st.markdown("""
<div class="app-footer">
  <div class="ft-title">Our Team</div>
  <div class="ft-team">
    <span class="ft-chip">Mohamed Fathy Sayed</span>
    <span class="ft-chip">Mohamed Fathy Mahmoud</span>
    <span class="ft-chip">Youssef Yasser</span>
    <span class="ft-chip">Omar Mohamed Mohamed Madi</span>
    <span class="ft-chip">Amr Ramadan</span>
    <span class="ft-chip">Shahd Hany</span>
  </div>

  <div class="ft-divider"></div>
  <div class="ft-section-label">Under the Supervision of</div>
  <div class="ft-supervisors">
    <span class="ft-chip">Dr. Azza</span>
    <span class="ft-chip">Eng. Fibi</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------ open the clicked file (once)
last_picks = st.session_state.get("_last_pick", {})
for k in [k for k in last_picks if k not in RENDERED]:
    del last_picks[k]
pending = st.session_state.pop("_open_doc", None)
if pending is not None:
    open_doc(pending)