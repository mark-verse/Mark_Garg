"""NSE press releases -> list of Nifty 50 / Nifty Next 50 changes: published, last session before the change, index, side, symbol.  python -m src.data.index_events  prints what it read and what it could not."""
import datetime as dt, glob, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
DIR = "data/raw/index_prs"; NAMES = {"nifty 50": "N50", "cnx nifty": "N50", "nifty": "N50", "nifty next 50": "NN50", "cnx nifty junior": "NN50", "nifty junior": "NN50"}
HEAD = re.compile(r"^\s*(?:\(?\d{1,3}[.)]\)?|\(?[a-z][.)]|[•\-])?\s*((?:s&p\s+)?(?:cnx |nifty)[a-z0-9 &:%\-/().+]*?)\s*(?:index|indices)?\s*[:\-–]?\s*$", re.I)
MON = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"; DATE = rf"(?:{MON}\s+\d{{1,2}},?\s+\d{{4}}|\d{{1,2}}\s+{MON},?\s+\d{{4}})"


def day(s):
    s = re.sub(r"[,\s]+", " ", s).strip().title()
    for f in ("%B %d %Y", "%d %B %Y"):
        try: return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError: pass


def text(p): return subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout


def parse(t):
    """[(index, side, symbol, effective date, 'close of' date or None)] for the two indices; a date sentence applies to every table after it until the next one."""
    out, idx, side, eff, cl = [], None, None, None, None; L = t.replace("\u00a0", " ").split("\n")
    for i, l in enumerate(L):
        w = " ".join(L[i:i + 4]); lw = " ".join(l.split()).lower()
        m = re.search(rf"effective\s+(?:from\s+|on\s+)?(?:\w+day,?\s+)?({DATE})(?:\s*\(\s*(?:i\.?e\.?,?\s*)?(?:after\s+|w\.?e\.?f\.?\s+)?(?:the\s+)?close\s+of\s+(?:\w+day,?\s+)?({DATE}))?", " ".join(w.split()), re.I)
        if m and "effective" in lw: eff, cl = day(m[1]), day(m[2]) if m[2] else None
        h = HEAD.match(l); prev = " ".join(L[i - 1].split()) if i else ""
        if h and (h[1].count(")") > h[1].count("(") or (not re.match(r"\s*(\(?\d{1,3}[.)]|\(?[a-z][.)]|[•\-])", l, re.I) and len(prev) > 60)): h = None      # the end of a wrapped sentence that names an index is not a heading
        if h: k = re.sub(r"\s+", " ", re.sub(r"\bs&p\b|\bindex\b", "", h[1].lower())).strip(" :-"); idx, side = NAMES.get(k), None
        if re.search(r"being\s+(excluded|removed|dropped)|\bexclusions?\b\s*:?$", lw): side = "OUT"
        elif re.search(r"being\s+(included|added)|\binclusions?\b\s*:?$", lw): side = "IN"
        r = re.match(r"^\s*(\d{1,3})\.?\s+(\S.*?)\s{2,}([A-Z0-9&\-]{2,12})\s*\*{0,3}\s*$", l)
        if r and idx and side: out.append((idx, side, r[3], eff, cl))
    return out


def load():
    F = sorted(glob.glob(f"{DIR}/*.pdf"))
    with ThreadPoolExecutor(8) as ex: T = dict(zip([os.path.basename(f)[:-4] for f in F], ex.map(text, F)))      # "2016-02-22_2" = second file of that day
    return T, [(p, *e) for p, t in T.items() for e in parse(t)]


if __name__ == "__main__":
    T, E = load(); print(len(T), "releases,", len(E), "changes; empty text:", [p for p, t in T.items() if len(t) < 200])
    seen = {}
    for p, i, s, sym, eff, cl in E: seen.setdefault((p, eff, cl), {}).setdefault((i, s), []).append(sym)
    for k, v in seen.items(): print(*k, {f"{a} {b}": " ".join(x) for (a, b), x in v.items()})
    hit = {p for p, *_ in E}; print("\nreleases that name one of the two indices near an exclusion or inclusion but gave nothing:")
    for p, t in T.items():
        if p not in hit and re.search(r"(nifty 50|next 50|cnx nifty|junior)\s*(index)?\s*:?\s*$", t, re.I | re.M) and re.search(r"exclu|inclu|replac", t, re.I): print("  ", p, [l.strip()[:90] for l in t.split("\n") if re.search(r"(nifty 50|next 50|cnx nifty|junior)\s*(index)?\s*:?\s*$", l, re.I)][:3])
