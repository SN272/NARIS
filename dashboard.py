from __future__ import annotations

import io
import json
import mimetypes
import zipfile
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

# NARIS v1.0 — baseline research dashboard.
# The provisional timestamp-offset result set is deliberately not loaded.

st.set_page_config(
    page_title="NARIS | Offset-adjusted Research Dashboard",
    page_icon="N",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results" / "naris_v1_offset_adjusted"
DATASET_CANDIDATES = [
    ROOT / "experiment_data" / "naris_v1" / "final_dataset",
    ROOT / "experiment_data" / "final_dataset",
]
DATASET = next((p for p in DATASET_CANDIDATES if p.exists()), DATASET_CANDIDATES[0])
REPO_URL = "https://github.com/SN272/NARIS"

# ---------------------------- Visual theme ----------------------------
st.markdown("""
<style>
:root {
  --wine:#702b3a; --wine-dark:#421b27; --rose:#a95763; --clay:#c17b70;
  --cream:#fbf8f4; --paper:#f4eee9; --ink:#332b2b; --muted:#766a68;
  --line:#e6d9d3; --gold:#bd9256; --sage:#748878;
}
.stApp {background:var(--cream); color:var(--ink);}
[data-testid="stHeader"] {background:rgba(251,248,244,.96);}
[data-testid="stSidebar"] {background:#efe4df; border-right:1px solid #ddc9c3;}
[data-testid="stSidebar"] * {color:#442b30;}
.block-container {max-width:1480px; padding-top:1.55rem; padding-bottom:3rem;}
h1,h2,h3,h4 {color:var(--wine-dark); letter-spacing:-.025em;}
h1 {font-weight:760;}
p,li {color:#514748; line-height:1.62;}
a {color:var(--wine)!important;}
.naris-kicker {font-size:.7rem; letter-spacing:.18em; text-transform:uppercase;
 color:var(--rose); font-weight:800; margin-bottom:.35rem;}
.hero {background:linear-gradient(118deg,#ead9d4 0%,#f6ece6 55%,#f8f2e8 100%);
 border:1px solid #dfc9c2; border-radius:20px; padding:2.1rem 2.25rem; margin:.35rem 0 1.5rem;}
.hero h1 {font-size:2.7rem; margin:.05rem 0 .25rem; color:#4c202b;}
.hero .subtitle {font-size:1.05rem; color:#6e3941; font-weight:650; margin-bottom:.65rem;}
.hero p {max-width:970px; font-size:1rem; margin:.35rem 0; color:#4c4140;}
.info-card {background:#fffdfb; border:1px solid var(--line); border-radius:14px;
 padding:1rem 1.1rem; min-height:132px;}
.info-card h3 {font-size:1rem; margin:0 0 .45rem; color:var(--wine);}
.info-card p {font-size:.9rem; margin:0; line-height:1.5;}
.metric-card {background:#fffdfb; border:1px solid var(--line); border-radius:13px;
 padding:.85rem 1rem; min-height:110px;}
.metric-label {font-size:.78rem; color:#78696a; font-weight:650;}
.metric-value {font-size:1.8rem; color:#49212c; font-weight:750; margin:.12rem 0;}
.metric-rank {font-size:.75rem; color:#7e5357;}
.note-box {background:#f1e5e1; border-left:4px solid var(--rose); padding:.8rem 1rem;
 border-radius:0 9px 9px 0; color:#513c3e; font-size:.9rem;}
.workflow {display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin:.7rem 0;}
.step {position:relative; background:#fffdfb; border:1px solid #e4d4ce; border-radius:13px;
 padding:1rem; min-height:130px;}
.step .num {display:inline-flex; width:29px; height:29px; border-radius:50%;
 align-items:center; justify-content:center; background:#702b3a; color:white;
 font-weight:800; font-size:.82rem; margin-bottom:.55rem;}
.step strong {display:block; color:#572532; margin-bottom:.3rem;}
.step span {display:block; color:#66595a; font-size:.82rem; line-height:1.45;}
.branch-wrap {background:#f1e6e1; border:1px solid #e2d0c9; border-radius:14px;
 padding:1rem; margin:.75rem 0;}
.branch-title {font-size:.72rem; text-transform:uppercase; letter-spacing:.14em;
 color:#8b4b54; font-weight:800; margin-bottom:.65rem;}
.branch {display:grid; grid-template-columns:repeat(3,1fr); gap:10px;}
.branch-item {background:#fffdfb; border:1px solid #ddc9c3; border-radius:10px;
 padding:.8rem; text-align:center; color:#592936; font-weight:700;}
.workflow-end {background:#542431; color:#fff8f4; border-radius:12px; padding:1rem;
 text-align:center; margin-top:.8rem; font-weight:700;}
.naris-table {border-collapse:collapse; width:100%; background:#fffdfb; font-size:.86rem;}
.naris-table th {background:#eadbd5; color:#4c202b; text-align:left; padding:.62rem .7rem;
 border-bottom:2px solid #d6bdb5;}
.naris-table td {padding:.58rem .7rem; color:#493f40; border-bottom:1px solid #eee3de;}
.naris-table tr:nth-child(even) td {background:#fbf6f2;}
.chart-card {background:#fffdfb; border:1px solid var(--line); border-radius:14px;
 padding:.85rem 1rem; height:100%;}
.chart-card h4 {margin:.1rem 0 .3rem; color:#572532; font-size:1rem;}
.chart-explain {background:#f2e8e3; border:1px solid #e5d5ce; border-radius:13px;
 padding:1rem 1.05rem; min-height:180px;}
.chart-explain strong {color:#672d3b;}
div[data-testid="stMetric"] {background:#fffdfb; border:1px solid var(--line); border-radius:12px;}
.stButton button,.stDownloadButton button {border-radius:9px; border-color:#b77b80;}
hr {border-color:#e6d9d3;}
footer {visibility:hidden;}
@media(max-width:850px){.workflow{grid-template-columns:repeat(2,minmax(0,1fr));}.branch{grid-template-columns:1fr;}}
</style>
""", unsafe_allow_html=True)

# ------------------------------- Helpers ------------------------------
def read_json(path: Path | None) -> Any:
    if not path or not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}

def read_csv(path: Path | None) -> pd.DataFrame:
    if not path or not path.exists():
        return pd.DataFrame()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return pd.read_csv(path, encoding=encoding)
        except UnicodeDecodeError:
            continue
        except Exception:
            break
    try:
        return pd.read_csv(path, encoding="utf-8-sig", engine="python", on_bad_lines="warn")
    except Exception:
        return pd.DataFrame()

def html_table(df: pd.DataFrame, index: bool = False) -> None:
    if df is None or df.empty:
        st.info("No records available for this view.")
        return
    st.markdown(
        '<div style="overflow-x:auto;">' +
        df.to_html(index=index, border=0, classes="naris-table", escape=True, na_rep="—") +
        '</div>',
        unsafe_allow_html=True,
    )

def pretty_mode(mode: Any) -> str:
    return {
        "host_only": "Host-only",
        "network_only": "Network-only",
        "combined": "Combined",
    }.get(str(mode), str(mode).replace("_", " ").title())

def metric_mean(group: pd.DataFrame, field: str) -> float:
    if field not in group:
        return float("nan")
    values = pd.to_numeric(group[field], errors="coerce").dropna()
    return float(values.mean()) if len(values) else float("nan")

def pooled_metric(group: pd.DataFrame) -> dict[str, float]:
    tp = pd.to_numeric(group.get("tp", 0), errors="coerce")
    fp = pd.to_numeric(group.get("fp", 0), errors="coerce")
    fn = pd.to_numeric(group.get("fn", 0), errors="coerce")
    tp_sum = float(tp.fillna(0).sum()) if hasattr(tp, "fillna") else 0.0
    fp_sum = float(fp.fillna(0).sum()) if hasattr(fp, "fillna") else 0.0
    fn_sum = float(fn.fillna(0).sum()) if hasattr(fn, "fillna") else 0.0
    precision = tp_sum / (tp_sum + fp_sum) if tp_sum + fp_sum else 0.0
    recall = tp_sum / (tp_sum + fn_sum) if tp_sum + fn_sum else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"TP": tp_sum, "FP": fp_sum, "FN": fn_sum,
            "Precision": precision, "Recall": recall, "F1-score": f1,
            "Completeness": recall}

def plot_bar(data: pd.DataFrame, title: str, percent: bool = True, lower_better: bool = False):
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=125)
    fig.patch.set_facecolor("#fffdfb")
    ax.set_facecolor("#fffdfb")
    colors = ["#7b3343", "#bd7c78", "#b89562"]
    vals = data.iloc[:, 0].tolist() if len(data.columns) == 1 else None
    if vals is not None:
        bars = ax.bar(data.index.astype(str), vals, color=colors[:len(vals)], width=.58)
        for bar, value in zip(bars, vals):
            if pd.notna(value):
                label = f"{value:.1%}" if percent else f"{value:.3f}"
                ax.text(bar.get_x()+bar.get_width()/2, bar.get_height(), label,
                        ha="center", va="bottom", fontsize=8, color="#49383a")
    else:
        data.plot(kind="bar", ax=ax, color=colors, width=.72)
        ax.legend(frameon=False, fontsize=8)
    ax.set_title(title, loc="left", fontsize=11, color="#542431", pad=12, weight="bold")
    ax.tick_params(axis="x", labelrotation=0, labelsize=8, colors="#57494a")
    ax.tick_params(axis="y", labelsize=8, colors="#786a69")
    ax.grid(axis="y", alpha=.2, linestyle="--")
    ax.set_axisbelow(True)
    if percent:
        ax.set_ylim(0, 1.12)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    else:
        ax.set_ylim(bottom=0)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#e4d6d0")
    fig.tight_layout()
    return fig

def plot_line(pivot: pd.DataFrame, title: str, percent: bool = True):
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=125)
    fig.patch.set_facecolor("#fffdfb")
    ax.set_facecolor("#fffdfb")
    palette = {"Host-only": "#702b3a", "Network-only": "#c17b70", "Combined": "#b18a4e"}
    for col in pivot.columns:
        ax.plot(pivot.index.astype(str), pivot[col], marker="o", linewidth=2.2,
                markersize=5, label=col, color=palette.get(col, "#8b7774"))
    ax.set_title(title, loc="left", fontsize=11, color="#542431", pad=12, weight="bold")
    ax.grid(axis="y", alpha=.2, linestyle="--")
    ax.tick_params(labelsize=8, colors="#57494a")
    if percent:
        ax.set_ylim(0, 1.08)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    ax.legend(frameon=False, fontsize=8)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    return fig

def chart_pair(data: pd.DataFrame, title: str, meaning: str, interpretation: str,
               percent: bool = True, lower_better: bool = False, side: str = "left"):
    left, right = st.columns([1.45, 1] if side == "left" else [1, 1.45])
    if side == "left":
        chart_col, text_col = left, right
    else:
        text_col, chart_col = left, right
    with chart_col:
        st.markdown('<div class="chart-card">', unsafe_allow_html=True)
        st.pyplot(plot_bar(data, title, percent=percent, lower_better=lower_better),
                  use_container_width=True, clear_figure=True)
        st.markdown('</div>', unsafe_allow_html=True)
    with text_col:
        st.markdown(
            f'<div class="chart-explain"><div class="naris-kicker">Reading the figure</div>'
            f'<strong>What it shows</strong><p>{meaning}</p>'
            f'<strong>Interpretation</strong><p>{interpretation}</p></div>',
            unsafe_allow_html=True,
        )

def discover_files(base: Path) -> list[Path]:
    if not base.exists():
        return []
    return sorted(p for p in base.rglob("*") if p.is_file()
                  and not any(part.startswith(".") for part in p.relative_to(base).parts))

def preview_file(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = read_csv(path)
        if df.empty:
            st.warning("The CSV could not be parsed or contains no rows.")
        else:
            st.caption(f"{len(df):,} rows · {len(df.columns)} columns · UTF-8/BOM-aware reader")
            html_table(df.head(500))
            if len(df) > 500:
                st.caption("Preview limited to the first 500 rows. Download the file for the complete dataset.")
    elif suffix == ".json":
        try:
            raw = path.read_text(encoding="utf-8-sig")
            payload = json.loads(raw)
            if isinstance(payload, list):
                df = pd.json_normalize(payload)
                st.caption(f"{len(df):,} JSON records")
                html_table(df.head(500))
            elif isinstance(payload, dict) and isinstance(payload.get("events"), list):
                st.caption(f"{len(payload['events']):,} events")
                metadata = {k: v for k, v in payload.items() if k != "events"}
                if metadata:
                    st.json(metadata)
                html_table(pd.json_normalize(payload["events"]).head(500))
            else:
                st.json(payload)
        except Exception as exc:
            st.error(f"JSON preview failed: {exc}")
            st.code(path.read_text(encoding="utf-8-sig", errors="replace")[:20000])
    elif suffix in {".txt", ".log", ".md", ".yaml", ".yml", ".xml", ".ps1", ".py", ".ini", ".conf"}:
        st.code(path.read_text(encoding="utf-8-sig", errors="replace")[:30000])
    elif suffix in {".pcap", ".pcapng", ".evtx", ".db", ".sqlite"}:
        raw = path.read_bytes()[:96]
        st.caption("Binary evidence file — showing file signature / first bytes, not decoded evidence.")
        st.code(" ".join(f"{b:02X}" for b in raw))
        st.info("Use the original evidence file in the relevant forensic/network analysis tool for full interpretation.")
    else:
        st.info(f"No in-browser parser is configured for `{suffix or 'this file type'}`. The original file is available to download.")
    data = path.read_bytes()
    st.download_button(
        "Download selected file",
        data=data,
        file_name=path.name,
        mime=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        key=f"download_{path.as_posix()}",
    )

# ------------------------------- Data ---------------------------------
summary_path = RESULTS / "run_summary.json"
metrics_path = RESULTS / "per_trial_metrics.csv"
availability_path = RESULTS / "availability.csv"
aggregate_path = RESULTS / "aggregate_metrics.json"
metrics = read_csv(metrics_path)
summary = read_json(summary_path)

def normalize_mode(value):
    text = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "host": "host_only", "hostonly": "host_only",
        "network": "network_only", "networkonly": "network_only",
        "combined_mode": "combined",
    }
    return aliases.get(text, text)

if "mode" in metrics.columns:
    metrics["mode"] = metrics["mode"].map(normalize_mode)

aggregate = read_json(aggregate_path)
availability = read_csv(availability_path)

for col in ["tp", "fp", "fn", "precision", "recall", "f1", "reconstruction_completeness",
            "mean_timestamp_error_seconds", "event_order_accuracy", "evidence_coverage"]:
    if col in metrics.columns:
        metrics[col] = pd.to_numeric(metrics[col], errors="coerce")
if "mode" in metrics.columns:
    metrics["mode_label"] = metrics["mode"].map(pretty_mode)

# ----------------------------- Navigation -----------------------------
st.sidebar.markdown('<div class="naris-kicker">Research prototype · v1.0</div>', unsafe_allow_html=True)
st.sidebar.title("NARIS")
st.sidebar.caption("Network-Assisted Anti-Forensics Detection & Incident Reconstruction System")
page = st.sidebar.radio(
    "Explore",
    ["Overview", "Results & Analysis", "Dataset Explorer", "Methodology", "Repository & Reproduction"],
    label_visibility="collapsed",
)
st.sidebar.divider()
st.sidebar.markdown("**Experimental scope**")
st.sidebar.caption("Scenario S1 · L0–L4 · Three reconstruction modes")
st.sidebar.caption("Offset-adjusted sensitivity-analysis view")
st.sidebar.markdown(f"[Open GitHub repository ↗]({REPO_URL})")
st.sidebar.divider()
st.sidebar.caption("NARIS v1.0 · Research prototype")

# -------------------------------- Home ---------------------------------
if page == "Overview":
    st.markdown("""
    <div class="hero">
      <div class="naris-kicker">Digital forensics · Experimental research</div>
      <h1>NARIS</h1>
      <div class="subtitle">Network-Assisted Anti-Forensics Detection &amp; Incident Reconstruction System</div>
      <p>NARIS investigates whether independent network-side observations can strengthen the reconstruction of cyber incidents when host-based forensic artefacts have been removed, altered or degraded.</p>
      <p>Through controlled experiments, the prototype compares host-only, network-only and combined evidence reconstruction under defined levels of host-evidence degradation.</p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("The research problem")
    st.write("Host-based investigations rely on file-system metadata, event logs and execution traces. Anti-forensic activity can reduce the availability or reliability of these artefacts. NARIS examines the additional investigative value—and limitations—of independent network evidence.")
    cards = st.columns(3)
    card_data = [
        ("01 · Controlled incident", "Execute S1: Unauthorized File Access and Simulated Exfiltration in an isolated virtual laboratory."),
        ("02 · Evidence degradation", "Apply controlled host-evidence degradation while retaining independent network captures."),
        ("03 · Reconstruction & evaluation", "Compare three reconstruction modes and evaluate their outputs against ground truth."),
    ]
    for col, (heading, body) in zip(cards, card_data):
        with col:
            st.markdown(f'<div class="info-card"><h3>{heading}</h3><p>{body}</p></div>', unsafe_allow_html=True)

    st.subheader("Research workflow")
    st.markdown("""
    <div class="workflow">
      <div class="step"><div class="num">1</div><strong>Controlled lab</strong><span>Windows and Kali Linux operating in an isolated VirtualBox environment.</span></div>
      <div class="step"><div class="num">2</div><strong>Ground-truth execution</strong><span>Run S1 and record the reference sequence of incident events.</span></div>
      <div class="step"><div class="num">3</div><strong>Evidence acquisition</strong><span>Collect host artefacts and independent network traffic/PCAP evidence.</span></div>
      <div class="step"><div class="num">4</div><strong>Host degradation</strong><span>Apply the selected L0–L4 experimental condition to host evidence.</span></div>
    </div>
    <div class="branch-wrap">
      <div class="branch-title">Parallel reconstruction paths · Ground truth is not an input</div>
      <div class="branch">
        <div class="branch-item">Host-only<br><small>Surviving host artefacts</small></div>
        <div class="branch-item">Network-only<br><small>Captured network evidence</small></div>
        <div class="branch-item">Combined<br><small>Host + network corroboration</small></div>
      </div>
    </div>
    <div class="workflow">
      <div class="step"><div class="num">5</div><strong>Timeline reconstruction</strong><span>Produce event timelines separately for each reconstruction mode.</span></div>
      <div class="step"><div class="num">6</div><strong>Evaluation</strong><span>Compare reconstructed events against ground truth using defined matching rules.</span></div>
      <div class="step"><div class="num">7</div><strong>Quantitative analysis</strong><span>Calculate precision, recall, F1 and supporting reconstruction metrics.</span></div>
      <div class="step"><div class="num">8</div><strong>Research reporting</strong><span>Present findings, figures, limitations and reproducibility artefacts.</span></div>
    </div>
    <div class="workflow-end">Ground truth is reserved for evaluation — it is never supplied to the reconstruction process.</div>
    """, unsafe_allow_html=True)

    st.subheader("Study at a glance")
    cols = st.columns(4)
    cols[0].metric("Valid ground-truth trials", "49")
    cols[1].metric("Ground-truth events", "245")
    cols[2].metric("Reconstruction modes", "3")
    cols[3].metric("Degradation levels", "5")
    st.markdown('<div class="note-box">The current comparable reconstruction analysis covers 40 L1–L4 trials (10 per level). The nine L0 records contain ground truth but do not have comparable host/network evidence for this analysis.</div>', unsafe_allow_html=True)
    st.caption("NARIS v1.0 is an experimental research prototype for controlled forensic research, not a production incident-response platform.")

# ------------------------------ Results --------------------------------
elif page == "Results & Analysis":
    st.markdown('<div class="naris-kicker">Offset-adjusted sensitivity analysis</div>', unsafe_allow_html=True)
    st.title("Results & Analysis")
    st.write("Comparative reconstruction performance using the provisional timestamp-offset-adjusted result set.")
    

    if metrics.empty:
        st.error(f"Offset-adjusted per-trial metrics not found or unreadable: `{metrics_path}`")
        st.stop()
    required = {"mode", "tp", "fp", "fn"}
    if not required.issubset(metrics.columns):
        st.error(f"Metrics file is missing required columns: {', '.join(sorted(required - set(metrics.columns)))}")
        st.stop()

    mode_order = ["host_only", "network_only", "combined"]
    metrics["mode"] = metrics["mode"].map(normalize_mode)
    for col in ["tp", "fp", "fn"]:
        metrics[col] = pd.to_numeric(metrics[col], errors="coerce").fillna(0)

    def mode_summary(group):
        tp = float(group["tp"].sum())
        fp = float(group["fp"].sum())
        fn = float(group["fn"].sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        result = {
            "Trials": group["trial_id"].nunique() if "trial_id" in group else len(group),
            "TP": tp, "FP": fp, "FN": fn,
            "Precision": precision, "Recall": recall,
            "F1-score": f1, "Completeness": recall,
        }
        # Supporting metrics are averaged only over available numeric values.
        aliases = {
            "Mean timestamp error (s)": ["mean_timestamp_error_seconds"],
            "Event-order accuracy": ["event_order_accuracy"],
            "Evidence coverage": ["evidence_coverage"],
        }
        for label, candidates in aliases.items():
            col = next((c for c in candidates if c in group.columns), None)
            if col:
                vals = pd.to_numeric(group[col], errors="coerce").dropna()
                result[label] = float(vals.mean()) if len(vals) else float("nan")
        return result

    groups = {m: metrics[metrics["mode"] == m].copy() for m in mode_order}
    available_modes = [m for m in mode_order if not groups[m].empty]
    if not available_modes:
        st.error("No recognized reconstruction modes were found in the adjusted metrics file.")
        st.write("Mode values found:", sorted(metrics["mode"].dropna().unique().tolist()))
        st.stop()

    overall = pd.DataFrame({m: mode_summary(groups[m]) for m in available_modes}).T
    overall.index = [pretty_mode(m) for m in overall.index]

    st.subheader("Overall reconstruction performance")
    st.caption("TP, FP and FN are summed across evaluated trials for each mode. Precision, recall and F1 are recalculated from these totals.")
    kpi_specs = [
        ("Precision", "Precision", True),
        ("Recall", "Recall", True),
        ("F1-score", "F1-score", True),
        ("Completeness", "Completeness", True),
    ]
    st.write("\n")
    kcols = st.columns(4)
    for col, (label, field, higher) in zip(kcols, kpi_specs):
        if field in overall.columns and overall[field].notna().any():
            ranked = overall[field].dropna()
            winner = ranked.idxmax() if higher else ranked.idxmin()
            value = float(overall.loc[winner, field])
            col.markdown(
                f'<div class="metric-card"><div class="metric-label">{label}</div>'
                f'<div class="metric-value">{value:.1%}</div>'
                f'<div class="metric-rank">Highest: {winner}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            col.markdown(
                f'<div class="metric-card"><div class="metric-label">{label}</div>'
                '<div class="metric-value">—</div><div class="metric-rank">Not available</div></div>',
                unsafe_allow_html=True,
            )

    display = overall.copy()
    for c in ["Precision", "Recall", "F1-score", "Completeness"]:
        if c in display:
            display[c] = display[c].map(lambda x: f"{x:.1%}" if pd.notna(x) else "Not available")
    for c in ["TP", "FP", "FN", "Trials"]:
        if c in display:
            display[c] = display[c].map(lambda x: f"{x:,.0f}" if pd.notna(x) else "—")
    for c in ["Mean timestamp error (s)", "Event-order accuracy", "Evidence coverage"]:
        if c in display:
            display[c] = display[c].map(
                lambda x: (f"{x:.4f}" if "timestamp" in c.lower() else f"{x:.1%}") if pd.notna(x) else "Not available"
            )
    html_table(display, index=True)

    st.subheader("Event-matching counts")
    st.caption("This event-matching evaluation reports TP, FP and FN. A conventional true-negative count is not defined for this event universe.")
    counts = overall[[c for c in ["TP", "FP", "FN"] if c in overall.columns]].copy()
    html_table(counts, index=True)
    cc = st.columns(3)
    cc[0].markdown('<div class="info-card"><h3>TP · True positives</h3><p>Events reconstructed and correctly matched to the ground-truth event.</p></div>', unsafe_allow_html=True)
    cc[1].markdown('<div class="info-card"><h3>FP · False positives</h3><p>Reconstructed events that do not have a valid ground-truth match.</p></div>', unsafe_allow_html=True)
    cc[2].markdown('<div class="info-card"><h3>FN · False negatives</h3><p>Ground-truth events that were not recovered by the reconstruction.</p></div>', unsafe_allow_html=True)

    # The supplied original adjusted figures are displayed as-is, not approximated
    # by re-aggregating the per-trial table. Figure headings are placed above images.
    figure_specs = [
        ("Fig1_overall_f1_by_mode_adjusted.webp", "Figure 1 · Overall reconstruction F1-score",
         "F1-score is the harmonic mean of precision and recall. Combined is highest (approximately 0.77), followed by Host-only (approximately 0.74), then Network-only (approximately 0.33). This indicates that the combined mode gives the strongest overall balance between recovering events and avoiding unsupported matches."),
        ("Fig2_precision_recall_by_mode_adjusted.webp", "Figure 2 · Pooled precision and recall",
         "Precision measures how many reconstructed events are correct; recall measures how many ground-truth events are recovered. Network-only has the highest precision (1.00), meaning its recovered events are highly reliable, but its recall is low (0.20), so it misses many events. Combined has the highest recall (approximately 0.75), recovering the largest share of reference events."),
        ("Fig3_f1_by_level_adjusted.webp", "Figure 3 · F1-score across degradation levels",
         "This figure shows how the precision–recall balance changes from L1 to L4. Host-only and Combined remain strong through L3, while both decline at L4. Network-only remains around 0.33 across levels, reflecting the restricted event coverage of the current network reconstruction pipeline."),
        ("Fig4_event_counts_adjusted.webp", "Figure 4 · Recovered, false-positive and missed events",
         "TP counts correctly reconstructed events; FP counts unsupported reconstructed events; FN counts missed ground-truth events. Combined has the largest TP count (150) and fewer FN (50) than Host-only (60), while Network-only has only 40 TP and 160 FN. This supports the stronger event recovery of Combined."),
        ("Fig5_completeness_adjusted.webp", "Figure 5 · Reconstruction completeness by degradation level",
         "Completeness represents the fraction of ground-truth events recovered. Host-only reaches 100% at L1–L2 and 80% at L3, but falls to zero at L4. Combined reaches 80% at L3 and 20% at L4. Network-only remains at 20% across the levels shown. At L4, Combined and Network-only tie at 20%."),
        ("Fig6_timestamp_error_adjusted.webp", "Figure 6 · Mean timestamp error",
         "Mean timestamp error is the average absolute time difference for matched events; lower is better. Network-only is approximately 0.0116 seconds and Combined approximately 0.0032 seconds, while Host-only has no plotted value because there are no valid timestamp pairs for that mode in this figure. Combined therefore has the lowest available mean timestamp error."),
        ("Fig7_event_order_adjusted.webp", "Figure 7 · Event-order accuracy",
         "Event-order accuracy measures whether reconstructed events preserve the correct chronological order. Host-only and Combined are both approximately 94.7%; Network-only has no plotted value, meaning this metric was unavailable for that mode in this figure, not a measured zero."),
    ]

    st.subheader("Original experimental figures and interpretation")
    st.caption("The original seven figures are used directly. Their titles are kept outside the image area to prevent heading overlap or clipping.")
    asset_dir = ROOT / "assets" / "naris_figures"
    fallback_dir = RESULTS / "report_figures"
    for i, (filename, heading, explanation) in enumerate(figure_specs):
        path = asset_dir / filename
        if not path.exists():
            path = fallback_dir / filename
        if not path.exists():
            # Also accept a PNG export with the same stem if present.
            path = fallback_dir / (Path(filename).stem + ".png")
        st.markdown(f"### {heading}")
        left, right = st.columns([1.45, 1] if i % 2 == 0 else [1, 1.45])
        image_col, text_col = (left, right) if i % 2 == 0 else (right, left)
        with image_col:
            if path.exists():
                st.image(str(path), use_container_width=True)
            else:
                st.warning(f"Figure file not found: {filename}. Place it in `assets/naris_figures/`.")
        with text_col:
            # Explicitly identify the best mode and explain the metric meaning.
            best_line = [
                "Highest F1-score: Combined. F1 balances precision and recall.",
                "Highest precision: Network-only. Highest recall: Combined.",
                "Highest F1 at L1–L3: Host-only and Combined tie at the plotted points; at L4, Combined is higher.",
                "Highest TP recovery: Combined. TP = correctly matched events; FP = unsupported events; FN = missed events.",
                "Highest completeness: Host-only at L1–L3; at L4, Combined and Network-only tie.",
                "Lowest available timestamp error: Combined. Lower timestamp error indicates closer temporal alignment.",
                "Highest available event-order accuracy: Host-only and Combined tie.",
            ][i]
            st.markdown(
                f'<div class="chart-explain"><div class="naris-kicker">What this graph means</div>'
                f'<strong>Metric meaning</strong><p>{explanation}</p>'
                f'<strong>Highest result</strong><p>{best_line}</p></div>',
                unsafe_allow_html=True,
            )

    st.subheader("Download adjusted analysis files")
    for label, path, mime in [
        ("Per-trial metrics CSV", metrics_path, "text/csv"),
        ("Availability CSV", availability_path, "text/csv"),
        ("Aggregate metrics JSON", aggregate_path, "application/json"),
    ]:
        if path.exists():
            st.download_button(label, path.read_bytes(), path.name, mime)
    st.markdown('<div class="note-box"><strong>Research qualification:</strong> These figures are provisional sensitivity-analysis outputs. The applied timestamp shift is not an independently validated clock correction; raw results remain unchanged.</div>', unsafe_allow_html=True)

# ---------------------------- Dataset Explorer -------------------------
elif page == "Dataset Explorer":
    st.markdown('<div class="naris-kicker">Trial records · Evidence files</div>', unsafe_allow_html=True)
    st.title("Dataset Explorer")
    st.write("Select a trial, browse its evidence and experiment records, preview supported files, and download individual files or a complete collection.")
    if not DATASET.exists():
        st.error(f"Dataset folder not found: `{DATASET}`")
        st.info("Expected `experiment_data/naris_v1/final_dataset/` or `experiment_data/final_dataset/` in the deployed repository.")
        st.stop()
    files = discover_files(DATASET)
    trials = sorted(p.name for p in DATASET.iterdir() if p.is_dir())
    st.caption(f"{len(trials)} trial folders · {len(files)} files available")
    scope = st.selectbox("Dataset scope", ["All trials"] + trials)
    scoped = files if scope == "All trials" else [p for p in files if scope in p.relative_to(DATASET).parts]
    ext_list = ["All file types"] + sorted({p.suffix.lower() or "(no extension)" for p in scoped})
    ext_choice = st.selectbox("File type", ext_list)
    if ext_choice != "All file types":
        suffix = "" if ext_choice == "(no extension)" else ext_choice
        scoped = [p for p in scoped if p.suffix.lower() == suffix]
    labels = [p.relative_to(DATASET).as_posix() for p in scoped]
    if not labels:
        st.warning("No files match the selected filters.")
        st.stop()
    selected = st.selectbox("Select file to preview", labels)
    selected_path = DATASET / Path(selected)
    st.markdown(f"**Selected:** `{selected}` · **Size:** {selected_path.stat().st_size:,} bytes")
    preview_file(selected_path)

    st.divider()
    st.subheader("Download dataset collection")
    archive_files = files if scope == "All trials" else [p for p in files if scope in p.relative_to(DATASET).parts]
    if archive_files:
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in archive_files:
                zf.write(file_path, file_path.relative_to(DATASET).as_posix())
        st.download_button("Download selected dataset scope (.zip)", archive.getvalue(),
                           "NARIS_dataset.zip" if scope == "All trials" else f"NARIS_{scope}.zip",
                           "application/zip")

# ------------------------------- Methodology ---------------------------
elif page == "Methodology":
    st.markdown('<div class="naris-kicker">Experimental design</div>', unsafe_allow_html=True)
    st.title("Methodology")
    st.write("NARIS uses a controlled virtual laboratory to compare incident reconstruction under defined host-evidence conditions.")
    st.subheader("Scenario S1")
    st.write("Unauthorized File Access and Simulated Exfiltration. The scenario models controlled file creation/access, staging and simulated transfer activity. It is intended for forensic experimentation and does not perform real-world data exfiltration.")
    st.subheader("Host-evidence degradation")
    html_table(pd.DataFrame({
        "Level": ["L0", "L1", "L2", "L3", "L4"],
        "Description": ["Baseline / no intentional degradation", "Degradation level 1: File deletion", "Degradation level 2: L1 + timestamp manipulation", "Degradation level 3: L2 + log-record removal", "Degradation level 4: L3 + log-timestamp modification"],
    }))
    st.caption("The precise operations at each level are defined by the experiment configuration and degradation manifests.")
    st.subheader("Reconstruction modes")
    html_table(pd.DataFrame({
        "Mode": ["Host-only", "Network-only", "Combined"],
        "Evidence used": ["Surviving host forensic artefacts", "Captured network evidence",
                          "Host evidence with network evidence for corroboration and reconstruction"],
    }))
    st.subheader("Evaluation metrics")
    st.markdown("""
    - **Precision:** proportion of reconstructed events that correctly match ground truth.
    - **Recall:** proportion of ground-truth events recovered.
    - **F1-score:** harmonic mean of precision and recall.
    - **Reconstruction completeness:** coverage of ground-truth incident events.
    - **Timestamp error:** difference between reconstructed and matched ground-truth timestamps.
    - **Event-order accuracy:** correctness of reconstructed chronological ordering.
    - **Evidence coverage:** coverage of relevant events by available evidence sources.
    """)
    st.markdown('<div class="note-box">Ground truth is reserved for evaluation and is never supplied to the reconstruction process.</div>', unsafe_allow_html=True)

# ----------------------- Repository & Reproduction ---------------------
elif page == "Repository & Reproduction":
    st.markdown('<div class="naris-kicker">Open research artefacts</div>', unsafe_allow_html=True)
    st.title("Repository & Reproduction")
    st.write("NARIS source code, experiment scripts and result artefacts are maintained in the public GitHub repository.")
    st.markdown(f"### [Open NARIS on GitHub ↗]({REPO_URL})")
    st.code("git clone https://github.com/SN272/NARIS.git\ncd NARIS", language="powershell")
    st.subheader("Set up the Python environment")
    st.code("python -m venv .venv\n.venv\\Scripts\\activate\npython -m pip install -r requirements.txt", language="powershell")
    st.subheader("Run baseline reconstruction")
    st.code("python run_naris_reconstruction.py --dataset experiment_data/naris_v1/final_dataset --output results/naris_v1", language="powershell")
    st.subheader("Launch the dashboard")
    st.code("python -m streamlit run dashboard.py", language="powershell")
    st.subheader("Reproducibility principles")
    st.markdown("""
    - Preserve original PCAP files, host artefacts and ground-truth records.
    - Keep original and degraded evidence distinguishable.
    - Retain trial identifiers, scenario identifiers and degradation metadata.
    - Record software and configuration revisions.
    - Use ground truth only for evaluation, not as reconstruction input.
    - Report missing evidence and excluded trials explicitly.
    """)
    
    st.markdown('<div class="note-box">This dashboard displays the provisional timestamp-offset-adjusted sensitivity-analysis result set. It must be interpreted separately from the unadjusted baseline results.</div>', unsafe_allow_html=True)

