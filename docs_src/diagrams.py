"""Render the architecture and routing diagrams to docs/diagrams/*.png (matplotlib only)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)
INK, MUTED = "#1F2A37", "#5B6575"
COL = {"data": "#E6F0EC", "llm": "#FDECD8", "code": "#E3EAF6", "store": "#EFE6F5", "human": "#FBE0E0", "ui": "#F1F1F1"}
EDGE = {"data": "#3F7D63", "llm": "#C46A16", "code": "#2F5DA8", "store": "#7A4A9A", "human": "#B03A3A", "ui": "#666666"}


def box(ax, x, y, w, h, title, sub="", kind="code", fs=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=COL[kind], ec=EDGE[kind], lw=1.6))
    ax.text(x + w / 2, y + h * (0.64 if sub else 0.5), title, ha="center", va="center", fontsize=fs, weight="bold", color=INK)
    if sub:
        ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center", fontsize=fs - 2.2, color=MUTED)
    return (x, y, w, h)


def arrow(ax, p, q, label="", color=INK, rad=0.0, fs=8, lpos=0.5, off=(0, 0.08)):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color=color, lw=1.4,
                                                    connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2))
    if label:
        mx, my = p[0] + (q[0] - p[0]) * lpos + off[0], p[1] + (q[1] - p[1]) * lpos + off[1]
        ax.text(mx, my, label, ha="center", va="bottom", fontsize=fs, color=color,
                bbox=dict(fc="white", ec="none", pad=0.6))


def R(b):  # right-middle
    return (b[0] + b[2], b[1] + b[3] / 2)


def L(b):
    return (b[0], b[1] + b[3] / 2)


def T(b):
    return (b[0] + b[2] / 2, b[1] + b[3])


def B(b):
    return (b[0] + b[2] / 2, b[1])


def architecture():
    fig, ax = plt.subplots(figsize=(15, 8.4))
    ax.set_xlim(0, 15); ax.set_ylim(0, 8.4); ax.axis("off")
    ax.text(0.2, 8.1, "OFFLINE  - build the knowledge base once (scripts/build_index.py)", fontsize=12, weight="bold", color=EDGE["data"])
    a = box(ax, 0.2, 6.5, 2.2, 1.1, "Policy sheet", "data/policy_sheet.md\n32 fictional sections", "data")
    b = box(ax, 2.9, 6.5, 2.3, 1.1, "Generation prompts", "dept, audience, 12 pairs,\nschema, constraints", "llm")
    c = box(ax, 5.7, 6.5, 2.3, 1.1, "48 FAQs (JSON)", "HR / IT / BIL / SHP\nstable IDs + policy_ref", "data")
    d = box(ax, 8.5, 6.5, 2.1, 1.1, "Validator", "counts, IDs, dupes,\nnumbers vs policy", "code")
    e = box(ax, 11.1, 6.5, 1.8, 1.1, "Embed", "all-MiniLM-L6-v2\n384-d, Q+A text", "code")
    f = box(ax, 13.2, 6.3, 1.7, 1.5, "Chroma", "1 collection\nmetadata: dept,\naudience + manifest", "store")
    for p, q in ((a, b), (b, c), (c, d), (d, e), (e, f)):
        arrow(ax, R(p), L(q))
    ax.plot([0.2, 14.8], [5.85, 5.85], color="#CCCCCC", lw=1, ls="--")
    ax.text(0.2, 5.5, "ONLINE  - one LangGraph run per question (shopunow/graph.py)", fontsize=12, weight="bold", color=EDGE["code"])
    u = box(ax, 0.2, 3.3, 1.9, 1.3, "Streamlit UI", "question +\ndemo audience", "ui")
    ci = box(ax, 2.5, 3.4, 1.7, 1.1, "check_input", "empty -> ask", "code")
    cl = box(ax, 4.6, 3.4, 2.0, 1.1, "classify", "LLM -> Pydantic\nsentiment, dept", "llm")
    ro = box(ax, 7.0, 3.4, 2.0, 1.1, "route", "decide_route()\nplain Python rule", "code")
    re_ = box(ax, 9.6, 4.35, 2.0, 1.0, "retrieve", "where: dept + audience", "store")
    ge = box(ax, 12.2, 4.35, 2.5, 1.0, "generate", "LLM answer + cite IDs\n+ grounding check", "llm")
    es = box(ax, 9.6, 2.65, 2.0, 1.0, "escalate", "no retrieval", "human")
    cq = box(ax, 9.6, 1.25, 2.0, 0.9, "clarify", "ambiguous only", "code")
    fo = box(ax, 12.2, 2.65, 2.5, 1.0, "Escalation form", "validate -> ticket\n(simulated, session)", "human")
    an = box(ax, 12.2, 0.4, 2.5, 1.75, "Answer + sources", "FAQ IDs, similarities,\ntrace: sentiment, dept,\nbranch, retrieval calls", "ui")
    arrow(ax, R(u), L(ci)); arrow(ax, R(ci), L(cl)); arrow(ax, R(cl), L(ro))
    arrow(ax, R(ro), L(re_), "rag", EDGE["store"], lpos=0.55)
    arrow(ax, R(ro), L(es), "escalate", EDGE["human"], lpos=0.55, off=(0, -0.25))
    arrow(ax, (9.0, 3.55), L(cq), "clarify", EDGE["code"], lpos=0.55, off=(0, -0.25))
    arrow(ax, R(re_), L(ge)); arrow(ax, R(es), L(fo))
    ax.plot([ge[0] + ge[2], 14.95, 14.95], [4.85, 4.85, 1.2], color=INK, lw=1.4)
    arrow(ax, (14.95, 1.2), (an[0] + an[2], 1.2))
    ax.plot([cq[0] + cq[2], 11.9], [1.7, 1.7], color=INK, lw=1.4)
    arrow(ax, (11.9, 1.7), (an[0], 1.7))
    ax.annotate("", xy=T(re_), xytext=(f[0] + 0.3, f[1]), arrowprops=dict(arrowstyle="-|>", color=EDGE["store"], lw=1.2, ls="--",
                                                                         connectionstyle="arc3,rad=0.2"))
    ax.text(12.0, 5.75, "query vectors", fontsize=8, color=EDGE["store"])
    for i, (k, lab) in enumerate([("llm", "LLM judgment"), ("code", "deterministic code"), ("store", "vector DB"),
                                  ("human", "human hand-off"), ("data", "data")]):
        ax.add_patch(FancyBboxPatch((0.25 + i * 2.1, 0.35), 0.3, 0.25, boxstyle="round,pad=0.01", fc=COL[k], ec=EDGE[k]))
        ax.text(0.65 + i * 2.1, 0.47, lab, fontsize=8.5, va="center", color=INK)
    ax.text(0.25, 0.9, "Gemini (OpenAI-compatible API) is the only external call; with no key the rules classifier\n"
                       "and extractive answers keep the demo running, and every trace says which path ran.", fontsize=8.5, color=MUTED)
    fig.savefig(OUT / "architecture.png", dpi=170, bbox_inches="tight"); plt.close(fig)


def routing():
    fig, ax = plt.subplots(figsize=(12, 7.2))
    ax.set_xlim(0, 12.2); ax.set_ylim(0, 7.2); ax.axis("off")
    q = box(ax, 0.2, 5.9, 3.0, 1.0, "Validated Classification", "sentiment | department | ambiguous", "llm")
    n1 = box(ax, 4.45, 5.9, 3.45, 1.0, "sentiment == negative ?", "", "code", fs=11)
    n2 = box(ax, 4.45, 4.2, 3.45, 1.0, "department == unsupported ?", "", "code", fs=10)
    n3 = box(ax, 4.45, 2.5, 3.45, 1.0, "department in audience's\nallowed list ?", "", "code", fs=10)
    n4 = box(ax, 4.45, 0.8, 3.45, 1.0, "ambiguous between >= 2\nallowed departments ?", "", "code", fs=10)
    esc = box(ax, 8.7, 4.2, 3.3, 2.7, "", "", "human", fs=14)
    ax.text(10.35, 6.55, "ESCALATE", ha="center", fontsize=14, weight="bold", color=INK)
    ax.text(10.35, 5.25, "all reasons recorded:\nnegative_sentiment\nunsupported_department\ndepartment_not_available_\nfor_audience\n\nretriever is NOT called",
            ha="center", va="center", fontsize=8.6, color=INK)
    rag = box(ax, 8.7, 0.2, 3.3, 1.15, "DEPARTMENT RAG", "filter dept + audience -> top-3", "store", fs=12)
    clr = box(ax, 8.7, 1.75, 3.3, 1.0, "CLARIFY", "ask which team", "code", fs=12)
    arrow(ax, R(q), L(n1))
    arrow(ax, R(n1), (8.7, 6.4), "yes", EDGE["human"])
    arrow(ax, B(n1), T(n2), "no", INK, off=(0.25, -0.05))
    arrow(ax, R(n2), (8.7, 4.7), "yes", EDGE["human"])
    arrow(ax, B(n2), T(n3), "no", INK, off=(0.25, -0.05))
    arrow(ax, R(n3), (8.7, 4.4), "no (customer asks HR/IT)", EDGE["human"], lpos=0.45)
    arrow(ax, B(n3), T(n4), "yes", INK, off=(0.3, -0.05))
    arrow(ax, R(n4), L(clr), "yes", EDGE["code"])
    arrow(ax, (7.9, 1.0), L(rag), "no", EDGE["store"], off=(0, -0.3))
    ax.text(0.2, 4.9, "Brief's table (all six rows tested):", fontsize=9.5, weight="bold", color=INK)
    rows = ["negative + supported     -> escalate", "negative + unsupported   -> escalate",
            "neutral  + unsupported   -> escalate", "positive + unsupported   -> escalate",
            "neutral  + supported     -> RAG", "positive + supported     -> RAG"]
    for i, r in enumerate(rows):
        ax.text(0.25, 4.5 - i * 0.36, r, fontsize=8.2, family="monospace", color=INK)
    ax.text(0.2, 0.5, "Both escalation checks always run,\nso negative + unsupported keeps\nboth reasons.\n\nCode: policy.py :: decide_route()\nTests: test_routing_contract.py", fontsize=9, color=MUTED)
    fig.savefig(OUT / "routing.png", dpi=170, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    architecture(); routing(); print("diagrams written to", OUT)
