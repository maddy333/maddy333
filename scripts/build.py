#!/usr/bin/env python3
"""Generates every SVG in assets/. Text is converted to outlines, so the images
look the same on every device and load no external fonts.

  python scripts/build.py          # rebuild the static artwork
  python scripts/build.py stats    # refresh the statistics card (needs GITHUB_TOKEN)

Requires: pip install fonttools brotli
"""
import json, os, re, sys, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
USER = "maddy333"
BG, PANEL, LINE = "#08090c", "#0e1116", "#232933"
FG, SOFT, DIM = "#f1f4f8", "#c3cad4", "#8f9aa9"
SKY, MINT = "#7dd3fc", "#86efac"

# ---------------------------------------------------------------- text → paths
_fonts = {}
def font(family, weight):
    if (family, weight) not in _fonts:
        f = instantiateVariableFont(TTFont(ROOT / f"scripts/fonts/{family}.woff2"), {"wght": weight})
        _fonts[family, weight] = (f.getGlyphSet(), f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)
    return _fonts[family, weight]

def width(s, size, weight=400, family="inter", track=0):
    _, cmap, hmtx, upm = font(family, weight)
    return sum(hmtx[cmap[ord(c)]][0] * size / upm + track for c in s) - track

def text(x, y, s, size, fill=FG, weight=400, family="inter", track=0, anchor="start"):
    glyphs, cmap, hmtx, upm = font(family, weight)
    k = size / upm
    if anchor != "start":
        w = width(s, size, weight, family, track)
        x -= w / 2 if anchor == "middle" else w
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for c in s:
        g = cmap[ord(c)]
        glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += hmtx[g][0] * k + track
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'

def mono(x, y, s, size, fill=DIM, weight=500, **kw):
    return text(x, y, s, size, fill, weight, "jetbrains-mono", **kw)

def wrap(s, max_w, size, weight=400):
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if cur and width(trial, size, weight) > max_w:
            lines.append(cur); cur = word
        else:
            cur = trial
    return lines + [cur]

def svg(path, w, h, title, body, style=""):
    path = OUT / path
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
        f"<title>{escape(title)}</title><defs>"
        f'<linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop stop-color="{SKY}"/><stop offset="1" stop-color="{MINT}"/></linearGradient>'
        f'<radialGradient id="glow"><stop stop-color="{SKY}" stop-opacity=".17"/><stop offset="1" stop-color="{SKY}" stop-opacity="0"/></radialGradient>'
        f'<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#fff" fill-opacity=".055"/></pattern>'
        f'<clipPath id="c"><rect width="{w}" height="{h}" rx="16"/></clipPath></defs>'
        + (f"<style>{style}</style>" if style else "") + body + "</svg>\n")

def icon(name, x, y, size, color):
    src = (ROOT / f"scripts/icons/{name}.svg").read_text()
    inner = re.search(r"<svg[^>]*>(.*)</svg>", src, re.S)[1]
    inner = re.sub(r"<title>.*?</title>", "", inner)
    inner = re.sub(r"\s+", " ", inner).strip()
    paint = (f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
             if name.startswith("lucide-") else f'fill="{color}"')
    return f'<g transform="translate({x} {y}) scale({size / 24})" {paint}>{inner}</g>'

# ---------------------------------------------------------------- header
ANIM = """
.p{stroke-dasharray:14 400;stroke-dashoffset:14;animation:p 5s linear infinite}
.b{animation:b 5s ease-in-out infinite}
@keyframes p{0%{stroke-dashoffset:14}45%,100%{stroke-dashoffset:-260}}
@keyframes b{0%,100%{opacity:.35}50%{opacity:1}}
@media(prefers-reduced-motion:reduce){.p{animation:none;opacity:0}.b{animation:none;opacity:1}}"""

def graph(ox, oy, k=1.0, label=15):
    """An agent run: plan, gather evidence in parallel, check policy, ask a human, act."""
    nodes = {"plan": (0, 130), "retrieve": (140, 30), "tools": (140, 130), "reason": (140, 230),
             "policy": (280, 130), "human": (280, 230), "act": (400, 130)}
    edges = [("plan", "retrieve", 0), ("plan", "tools", .15), ("plan", "reason", .3),
             ("retrieve", "policy", 1.1), ("tools", "policy", 1.25), ("reason", "policy", 1.4),
             ("policy", "human", 2.3), ("human", "act", 3.1)]
    P = {n: (ox + x * k, oy + y * k) for n, (x, y) in nodes.items()}
    o = ""
    for a, b, delay in edges:
        (x1, y1), (x2, y2) = P[a], P[b]
        m = (x1 + x2) / 2
        d = f"M{x1:g} {y1:g}L{x2:g} {y2:g}" if x1 == x2 or y1 == y2 else f"M{x1:g} {y1:g}C{m:g} {y1:g} {m:g} {y2:g} {x2:g} {y2:g}"
        o += f'<path d="{d}" fill="none" stroke="#33404d" stroke-width="1.5"/>'
        o += f'<path class="p" style="animation-delay:{delay}s" d="{d}" fill="none" stroke="{SKY}" stroke-width="2.5" stroke-linecap="round"/>'
    for i, (n, (x, y)) in enumerate(P.items()):
        col = MINT if n in ("human", "act") else SKY
        o += f'<circle cx="{x:g}" cy="{y:g}" r="{15*k:g}" fill="{BG}" stroke="{col}" stroke-opacity=".55" stroke-width="1.5"/>'
        o += f'<circle class="b" style="animation-delay:{i*.45:g}s" cx="{x:g}" cy="{y:g}" r="{5*k:g}" fill="{col}"/>'
        ly = y - 15 * k - 9 if n == "policy" else y + 15 * k + label + 5  # keep clear of the edge below "policy"
        o += mono(x, ly, n, label, DIM, anchor="middle")
    return o

HEAD_ALT = "Madhav Mohan, Senior Machine Learning Engineer"
def header():
    w, h = 1200, 380
    b = (f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{BG}"/><rect width="{w}" height="{h}" fill="url(#dots)"/>'
         f'<ellipse cx="900" cy="150" rx="520" ry="330" fill="url(#glow)"/>'
         f'<rect y="{h-3}" width="{w}" height="3" fill="url(#g)"/></g>'
         f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="16" fill="none" stroke="{LINE}"/>')
    b += mono(60, 80, "SENIOR MACHINE LEARNING ENGINEER", 21, SKY, track=2)
    b += text(56, 170, "Madhav Mohan", 86, FG, 700, track=-2.6)
    b += text(60, 224, "Agentic AI  ·  Generative AI", 26, SOFT, 500)
    b += text(60, 260, "Multi-Agent Systems  ·  AI Infrastructure", 26, SOFT, 500)
    b += text(60, 318, "Building intelligent systems that turn complex", 20, DIM)
    b += text(60, 344, "problems into autonomous solutions.", 20, DIM)
    b += graph(728, 44, 1.0, 17)
    svg("header.svg", w, h, HEAD_ALT, b, ANIM)

    w, h = 640, 700
    b = (f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{BG}"/><rect width="{w}" height="{h}" fill="url(#dots)"/>'
         f'<ellipse cx="320" cy="520" rx="420" ry="280" fill="url(#glow)"/><rect y="{h-4}" width="{w}" height="4" fill="url(#g)"/></g>'
         f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="16" fill="none" stroke="{LINE}"/>')
    b += mono(40, 70, "SENIOR MACHINE LEARNING ENGINEER", 25, SKY, track=1)
    b += text(36, 156, "Madhav Mohan", 80, FG, 700, track=-2.4)
    b += text(40, 212, "Agentic AI  ·  Generative AI", 28, SOFT, 500)
    b += text(40, 250, "Multi-Agent Systems  ·  AI Infrastructure", 28, SOFT, 500)
    b += text(40, 306, "Building intelligent systems that turn", 26, DIM)
    b += text(40, 340, "complex problems into autonomous solutions.", 26, DIM)
    b += graph(92, 372, 1.14, 23)
    svg("header-mobile.svg", w, h, HEAD_ALT, b, ANIM)

def footer():
    w, h = 1200, 120
    b = (f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{BG}"/><rect width="{w}" height="{h}" fill="url(#dots)"/>'
         f'<ellipse cx="600" cy="130" rx="560" ry="130" fill="url(#glow)"/><rect width="{w}" height="3" fill="url(#g)"/></g>'
         f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="16" fill="none" stroke="{LINE}"/>')
    b += text(600, 71, "Engineering Intelligence. Building Autonomous Systems.", 40, "url(#g)", 600, anchor="middle", track=-.4)
    svg("footer.svg", w, h, "Engineering Intelligence. Building Autonomous Systems.", b)

# ---------------------------------------------------------------- chips
CHIPS = {  # file: (label, icon, icon colour)
    "langchain": ("LangChain", "langchain", "#7fc8ff"), "langgraph": ("LangGraph", "langgraph", "#7fc8ff"),
    "llms": ("LLMs", "lucide-message-square-code", SKY), "rag": ("RAG", "lucide-library", SKY),
    "mcp": ("MCP", "modelcontextprotocol", FG), "multi-agent": ("Multi-Agent Systems", "lucide-network", SKY),
    "python": ("Python", "python", "#5aa2dc"), "sql": ("SQL", "lucide-database", SKY),
    "gcp": ("Google Cloud", "googlecloud", "#6ea3f7"), "aws": ("AWS", "lucide-cloud", "#ff9900"),
    "docker": ("Docker", "docker", "#2f9bf0"), "kubernetes": ("Kubernetes", "kubernetes", "#5c8df0"),
    "terraform": ("Terraform", "terraform", "#9a75e0"), "cicd": ("CI/CD", "githubactions", "#4d9bff"),
    "mlflow": ("MLflow", "mlflow", "#2fa8e6"), "vllm": ("vLLM", "vllm", "#fdb515"),
    "deployment": ("Model Deployment", "lucide-rocket", SKY),
    "spark": ("Apache Spark", "apachespark", "#f0763a"), "kafka": ("Apache Kafka", "apachekafka", FG),
}
LINKS = {"link-portfolio": ("Portfolio", "lucide-globe"), "link-linkedin": ("LinkedIn", "lucide-user-round"),
         "link-email": ("Email", "lucide-mail")}

def chips():
    for f, (label, ic, col) in CHIPS.items():
        w = round(width(label, 14, 500) + 48)
        svg(f"chips/{f}.svg", w, 34, label,
            f'<rect x=".5" y=".5" width="{w-1}" height="33" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
            + icon(ic, 12, 9, 16, col) + text(36, 22, label, 14, FG, 500))
    for f, (label, ic) in LINKS.items():
        w = round(width(label, 15, 600) + 58)
        svg(f"chips/{f}.svg", w, 40, label,
            f'<rect x="1" y="1" width="{w-2}" height="38" rx="19" fill="{PANEL}" stroke="url(#g)" stroke-opacity=".7"/>'
            + icon(ic, 18, 12, 16, SKY) + text(41, 25.5, label, 15, FG, 600))

# ---------------------------------------------------------------- project cards
PROJECTS = [  # file, kicker, title, description, stack. Each claim is checked against the repository's code.
    ("aegisops", "FLAGSHIP · INCIDENT RESPONSE", "Agentic AI Operations Platform",
     "LangGraph agents investigate an outage over MCP, propose a fix, and wait for human approval before acting.",
     "LangGraph · MCP · Qdrant · PostgreSQL"),
    ("copilot", "RAG · DOCUMENT Q&A", "Enterprise AI Copilot",
     "Ask questions of your own documents: per-user retrieval, cross-encoder re-ranking and streamed answers.",
     "FastAPI · Qdrant · Celery · React"),
    ("hydralm", "LLM GATEWAY · GUARDRAILS", "HydraLM",
     "A gateway for self-hosted models that masks personal data, screens prompts, and routes by complexity.",
     "FastAPI · LiteLLM · Qdrant · Redis"),
    ("control-plane", "AGENTS · DURABLE EXECUTION", "Multi-Agent Control Plane",
     "Temporal workflows run LangGraph agents, pause for human review, and keep an audit log per tenant.",
     "Temporal · LangGraph · PostgreSQL"),
    ("vector", "SEARCH · STREAMING INGESTION", "Vector Retrieval Engine",
     "Change-data-capture ingestion feeding hybrid dense and BM25 search, merged by reciprocal rank fusion.",
     "Kafka · Debezium · Qdrant · OpenSearch"),
    ("terraform", "INFRASTRUCTURE AS CODE", "Terraform AWS AI Platform",
     "Reusable modules for EKS, RDS, Redis, S3 and load balancing across dev, staging and production.",
     "Terraform · AWS · EKS · RDS"),
]
def projects():
    w, h = 416, 208
    for f, kicker, title, desc, stack in PROJECTS:
        lead = f == "aegisops"
        b = (f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{PANEL}"/>'
             f'<ellipse cx="{w}" cy="0" rx="260" ry="150" fill="url(#glow)"/>'
             + (f'<rect width="{w}" height="3" fill="url(#g)"/>' if lead else "") + "</g>"
             f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="16" fill="none" stroke="{"#3b5563" if lead else LINE}"/>')
        b += mono(24, 40, kicker, 11.5, MINT if lead else SKY, track=.8)
        b += text(24, 71, title, 21, FG, 650, track=-.3)
        lines = wrap(desc, w - 48, 15)
        assert len(lines) <= 3, (f, lines)
        for i, line in enumerate(lines):
            b += text(24, 99 + i * 22, line, 15, SOFT)
        b += f'<path d="M24 164.5H{w-24}" stroke="{LINE}"/>' + mono(24, 188, stack, 12.5, DIM)
        assert width(stack, 12.5, 500, "jetbrains-mono") < w - 48, f
        svg(f"projects/{f}.svg", w, h, title, b)

# ---------------------------------------------------------------- statistics
QUERY = """query($u:String!){user(login:$u){createdAt
 repositories(first:100,privacy:PUBLIC,isFork:false,ownerAffiliations:OWNER){totalCount
  nodes{languages(first:20){edges{size node{name}}}}}
 contributionsCollection{contributionCalendar{totalContributions}}}}"""
SKIP = {"Jupyter Notebook"}  # notebook size is mostly saved output, not code
LANG = {"Python": SKY, "TypeScript": "#60a5fa", "HCL": "#a78bfa", "HTML": "#fb923c", "CSS": "#f472b6",
        "JavaScript": "#fcd34d", "Other": "#64748b"}

def stats():
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-stats"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if data.get("errors"):
        sys.exit(f"GitHub API error: {data['errors']}")  # keep the last good card
    u = data["data"]["user"]
    size = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            if e["node"]["name"] not in SKIP:
                size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    total = sum(size.values())
    top = sorted(size.items(), key=lambda kv: -kv[1])[:4]
    langs = [(n, s / total) for n, s in top] + [("Other", 1 - sum(s for _, s in top) / total)]
    tiles = [(f"{u['contributionsCollection']['contributionCalendar']['totalContributions']:,}", "contributions, past year"),
             (str(u["repositories"]["totalCount"]), "original public repos"),
             (u["createdAt"][:4], "on GitHub since")]
    pct = [round(p * 100) for _, p in langs[:-1]]
    pct.append(100 - sum(pct))  # labels always add up to 100
    title = ("GitHub statistics: " + ", ".join(f"{l} {v}" for v, l in tiles) + ". Languages: "
             + ", ".join(f"{n} {p}%" for (n, _), p in zip(langs, pct)))

    def card(name, w, h, k, cols):
        pad = 28
        b = (f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{PANEL}"/>'
             f'<ellipse cx="{w}" cy="0" rx="{w*.5:g}" ry="{h*.8:g}" fill="url(#glow)"/></g>'
             f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="16" fill="none" stroke="{LINE}"/>')
        step = (w - 2 * pad) / 3
        for i, (v, l) in enumerate(tiles):
            if cols:
                b += text(pad + i * step, 66, v, 38, FG, 700, track=-1) + text(pad + i * step, 92, l, 14.5, DIM)
            else:
                y = 60 + i * 54
                b += text(pad, y, v, 36, FG, 700, track=-1) + text(w - pad, y, l, 20, DIM, anchor="end")
        y = 122 if cols else 206
        b += mono(pad, y + 8, "CODE BY LANGUAGE, NOTEBOOKS EXCLUDED", 11.5 * k, SKY, track=.6)
        x, full, bar = pad, w - 2 * pad, y + 24
        b += f'<clipPath id="b"><rect x="{pad}" y="{bar}" width="{full}" height="10" rx="5"/></clipPath><g clip-path="url(#b)">'
        for n, p in langs:
            b += f'<rect x="{x:.1f}" y="{bar}" width="{p*full:.1f}" height="10" fill="{LANG.get(n, "#94a3b8")}"/>'; x += p * full
        b += "</g>"
        x, ly = pad, bar + 24 + 10 * k
        for (n, _), p in zip(langs, pct):
            lab = f"{n} {p}%"; lw = width(lab, 13.5 * k) + 16 * k + 18
            if x + lw - 18 > w - pad: x, ly = pad, ly + 28 * k
            b += f'<circle cx="{x+5*k:.1f}" cy="{ly-4.5*k:.1f}" r="{4.5*k:g}" fill="{LANG.get(n, "#94a3b8")}"/>' + text(x + 16 * k, ly, lab, 13.5 * k, SOFT)
            x += lw
        svg(name, w, h, title, b)
    card("stats.svg", 836, 206, 1.0, True)
    card("stats-mobile.svg", 480, 350, 1.4, False)

if __name__ == "__main__":
    if sys.argv[1:] == ["stats"]:
        stats()
    else:
        header(); footer(); chips(); projects()
