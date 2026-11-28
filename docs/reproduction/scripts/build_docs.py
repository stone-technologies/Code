"""Render the model documents as static HTML, PDFs, and a portable archive."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs"
OUTPUT = ROOT / "dist" / "docs"
SITE_URL = "https://stone-technologies.github.io/maritime_shock/"
REPOSITORY_URL = "https://github.com/stone-technologies/maritime_shock/tree/energy-flow-observatory/energy-flow-observatory"

STYLE = """
:root{color-scheme:light;--paper:#f6f3eb;--ink:#242b29;--green:#2c625a;--line:#d4d3c7}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.65 Georgia,'Times New Roman',serif}
header,main,footer{max-width:960px;margin:auto;padding:24px 40px}header{font:13px/1.5 system-ui,sans-serif;display:flex;justify-content:space-between;gap:18px;border-bottom:1px solid var(--line)}
header a{text-decoration:none}a{color:var(--green);text-underline-offset:3px}main{background:#fffdf8;padding-top:40px;padding-bottom:60px}h1{font-size:36px;line-height:1.15;font-weight:500;margin:0 0 28px}h2{font-size:26px;line-height:1.25;font-weight:500;margin:44px 0 18px;border-top:1px solid var(--line);padding-top:22px}h3{font-size:20px;line-height:1.3;margin-top:30px}p{margin:16px 0}li{margin:6px 0}strong{font-weight:700}
code,pre{font:13px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace}code{overflow-wrap:anywhere}pre{background:#eeeee5;padding:18px;overflow:auto;border-left:3px solid var(--green)}pre code{overflow-wrap:normal}table{display:block;width:100%;border-collapse:collapse;overflow-x:auto;margin:24px 0;font-size:14px;line-height:1.5}th{text-align:left;border-bottom:2px solid #697970}td,th{padding:11px 12px;border-bottom:1px solid var(--line);vertical-align:top}th:first-child,td:first-child{padding-left:0}math[display=block]{display:block;overflow-x:auto;padding:12px 0;font-size:1.05em}blockquote{border-left:3px solid var(--line);padding-left:20px;margin-left:0}
nav#TOC{font:14px/1.6 system-ui,sans-serif;border:1px solid var(--line);padding:18px 22px;margin:24px 0 36px}nav#TOC ul{padding-left:20px;margin:4px 0}nav#TOC>ul{padding-left:0;list-style:none}footer{font:12px/1.6 system-ui,sans-serif;border-top:1px solid var(--line)}.eyebrow{font:11px/1.5 system-ui,sans-serif;letter-spacing:1.7px;text-transform:uppercase;color:var(--green)}.document-list{list-style:none;padding:0}.document-list li{border-top:1px solid var(--line);padding:20px 0;margin:0}.document-list h2{border:0;margin:0 0 8px;padding:0;font-size:23px}.document-list p{font-size:16px;margin:8px 0}.links{font:13px/1.7 system-ui,sans-serif}.download{display:inline-block;padding:10px 14px;border:1px solid var(--green);margin:4px 8px 12px 0;text-decoration:none;font:14px/1.4 system-ui,sans-serif}
@media(max-width:650px){header,main,footer{padding:20px}header{flex-wrap:wrap}h1{font-size:30px}h2{font-size:24px}body{font-size:16px}th,td{min-width:90px;padding:8px}math[display=block]{font-size:.94em}}
@media print{body{background:white;font-size:11pt}header,nav#TOC,footer{display:none}main{max-width:none;padding:0}h1{font-size:24pt}h2{break-after:avoid}table{display:table;font-size:9pt}pre{white-space:pre-wrap}a{color:inherit}}
"""

TEMPLATE = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>$pagetitle$ | Energy Flow Observatory</title><link rel="stylesheet" href="documents.css"><link rel="icon" href="../favicon.svg" type="image/svg+xml"></head>
<body><header><a href="../index.html">Energy Flow Observatory</a><div><a href="index.html">Model documents</a> &nbsp; / &nbsp; <a href="$pdfname$">Download PDF</a></div></header><main>$body$</main><footer><a href="{REPOSITORY_URL}">Source on GitHub</a> · Saved snapshot: 24 November 2026</footer></body></html>
"""

TEX_HEADER = r"""
\usepackage{microtype}
\usepackage{xcolor}
\usepackage{etoolbox}
\usepackage{fvextra}
\definecolor{observatorygreen}{HTML}{2C625A}
\AtBeginDocument{\hypersetup{colorlinks=true,linkcolor=observatorygreen,urlcolor=observatorygreen}}
\AtBeginEnvironment{longtable}{\small}
\DefineVerbatimEnvironment{Highlighting}{Verbatim}{breaklines,breakanywhere,commandchars=\\\{\}}
\setlength{\emergencystretch}{3em}
\pagestyle{plain}
"""

SUMMARIES = {
    "01": "The network, notation, constraints, three ordered objectives, flow algorithms, and allocation ranges.",
    "02": "Commodities, units, reporting scope, country identifiers, known and unknown quantities, and snapshot coverage.",
    "03": "Shock metrics, severity curves, minimum cuts, route comparisons, graph interpretation, and sensitivity limits.",
    "04": "Independent numerical comparisons, error measures, historical evaluation, model adjustment, and interpretation.",
    "05": "A small network checked by hand, four country scenarios, and an end-to-end walkthrough of the website.",
    "06": "The software structure, numerical interface, local use, reproduction commands, document builds, and deployment.",
}


def run(*args: str) -> None:
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"Command failed: {args[0]}\n{result.stderr[-8000:]}")
    if result.stderr.strip():
        print(result.stderr.strip())


def links_for_output(text: str, suffix: str) -> str:
    def replace(match: re.Match) -> str:
        label, target = match.groups()
        if re.match(r"\d\d-[^/]+\.md(?:#.*)?$", target):
            target = target.replace(".md", suffix, 1)
        elif target.startswith("../dist/"):
            target = "../" + target[len("../dist/"):]
        elif target.startswith("../scripts/") or target.startswith("../review/"):
            target = "reproduction/" + target[3:]
        elif target == "../requirements-validation.txt":
            target = "reproduction/requirements-validation.txt"
        if suffix == ".pdf" and not re.match(r"https?://|#", target):
            target = SITE_URL + "docs/" + target
        return f"[{label}]({target})"
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", replace, text)


def main() -> None:
    if not shutil.which("pandoc"):
        raise SystemExit("Install Pandoc to rebuild the documents.")
    engine = os.environ.get("ENERGY_DOCS_PDF_ENGINE") or ("tectonic" if shutil.which("tectonic") else "xelatex")
    if engine not in ("tectonic", "xelatex"):
        raise SystemExit("ENERGY_DOCS_PDF_ENGINE must be tectonic or xelatex.")
    if not shutil.which(engine):
        raise SystemExit("Install Tectonic or XeLaTeX to rebuild the documents.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    docs = sorted(SOURCE.glob("[0-9][0-9]-*.md"))
    if len(docs) != 6:
        raise SystemExit(f"Expected six model documents, found {len(docs)}.")
    (OUTPUT / "documents.css").write_text(STYLE)
    items = []
    with tempfile.TemporaryDirectory(prefix="energy-docs-") as directory:
        temporary = Path(directory)
        template = temporary / "document.html"
        template.write_text(TEMPLATE)
        header = temporary / "header.tex"
        header.write_text(TEX_HEADER)
        pdf_args = [f"--pdf-engine={engine}", "-V", "documentclass=article", "-V", "fontsize=10pt", "-V", "geometry:margin=0.85in", "-V", "mainfont=Latin Modern Roman", "-V", "monofont=Latin Modern Mono", "--include-in-header", str(header), "--resource-path", str(ROOT)]
        combined = ["# Energy Flow Observatory\n\nModel documents\n\nSaved analytical snapshot: 24 November 2026.\n\nThis manual describes the released capacity model, its data, numerical implementation, and interpretation.\n\n\\newpage\n\\tableofcontents\n\\newpage\n"]
        for doc in docs:
            text = doc.read_text()
            title = text.splitlines()[0].removeprefix("# ")
            items.append((doc.stem, title, SUMMARIES[doc.name[:2]]))
            source = temporary / doc.name
            source.write_text(links_for_output(text, ".html"))
            run("pandoc", str(source), "--from=markdown", "--to=html5", "--mathml", "--standalone", "--template", str(template), "--metadata", f"pagetitle={title}", "--metadata", f"pdfname={doc.stem}.pdf", "--output", str(OUTPUT / f"{doc.stem}.html"))
            source.write_text(links_for_output(text, ".pdf"))
            run("pandoc", str(source), *pdf_args, "--output", str(OUTPUT / f"{doc.stem}.pdf"))
            combined.append(links_for_output(text, ".pdf") + "\n\n\\newpage\n")
            shutil.copy2(doc, OUTPUT / doc.name)
        manual = temporary / "manual.md"
        manual.write_text("\n".join(combined))
        combined_name = "Energy_Flow_Observatory_Model_Manual"
        run("pandoc", str(manual), *pdf_args, "--output", str(OUTPUT / f"{combined_name}.pdf"))
        run("pandoc", str(manual), "--standalone", "--to=latex", *pdf_args[1:], "--output", str(OUTPUT / f"{combined_name}.tex"))
    contents = "".join(f'<li><h2><a href="{stem}.html">{title}</a></h2><p>{description}</p><div class="links"><a href="{stem}.html">Read online</a> · <a href="{stem}.pdf">PDF</a> · <a href="{stem}.md">Editable source</a></div></li>' for stem,title,description in items)
    index = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Model documents | Energy Flow Observatory</title><link rel="stylesheet" href="documents.css"><link rel="icon" href="../favicon.svg" type="image/svg+xml"></head><body><header><a href="../index.html">Energy Flow Observatory</a><a href="../index.html?page=method">Model &amp; data</a></header><main><p class="eyebrow">Model documents</p><h1>How the network model works</h1><p>The equations, data, algorithms, interpretation, and practical use of the demo. Start with the model specification or work through a small example before exploring the country scenarios.</p><a class="download" href="Energy_Flow_Observatory_Model_Manual.pdf">Complete manual · PDF</a><a class="download" href="Energy_Flow_Observatory_Model_Documents.zip">All documents · ZIP</a><ul class="document-list">{contents}</ul><h2>Reproduce the results</h2><p>The numerical review compares the browser implementation with independently constructed linear programs in Python. The saved analytical snapshot and numerical model are sufficient to reproduce the released scenarios.</p><p class="links"><a href="reproduction/review/validation-results.json">Numerical comparison</a> · <a href="reproduction/review/worked-examples.json">Worked-example results</a> · <a href="Energy_Flow_Observatory_Guide.pdf">Original user guide</a></p></main><footer>Saved analytical snapshot: 24 November 2026 · Annual observations: 2021–2025</footer></body></html>'''
    (OUTPUT / "index.html").write_text(index)
    reproduction = OUTPUT / "reproduction"
    for directory in ("scripts", "review"):
        target = reproduction / directory
        target.mkdir(parents=True, exist_ok=True)
        for source in (ROOT / directory).iterdir():
            if source.is_file() and source.suffix in (".py", ".mjs", ".json"):
                shutil.copy2(source, target / source.name)
    shutil.copy2(ROOT / "requirements-validation.txt", reproduction / "requirements-validation.txt")
    archive = OUTPUT / "Energy_Flow_Observatory_Model_Documents.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for doc in docs:
            bundle.write(doc, f"source/{doc.name}")
            bundle.write(OUTPUT / f"{doc.stem}.pdf", f"pdf/{doc.stem}.pdf")
        for name in ("Energy_Flow_Observatory_Model_Manual.pdf", "Energy_Flow_Observatory_Model_Manual.tex"):
            bundle.write(OUTPUT / name, name)
        bundle.writestr("README.txt", "Energy Flow Observatory model documents\n\nThe pdf folder contains the six individual documents. The source folder contains their editable Markdown files. The complete manual is supplied as PDF and standalone LaTeX. Compile the LaTeX with XeLaTeX. Numerical reproduction and application source are provided with the repository.\n")
    manifest = {"snapshot": "2026-11-24T05:33:17.644301+00:00", "documents": [{"file":doc.name,"sha256":hashlib.sha256(doc.read_bytes()).hexdigest()} for doc in docs]}
    (OUTPUT / "document-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"documents":len(docs),"directory":str(OUTPUT),"manual":str(OUTPUT/'Energy_Flow_Observatory_Model_Manual.pdf')}))


if __name__ == "__main__":
    main()
