r"""Rebuild diagrams and the three PDFs from Markdown sources.
    .\.venv\Scripts\python.exe -m pip install -r docs_src\requirements-docs.txt
    .\.venv\Scripts\python.exe docs_src\build_docs.py
Outputs: docs\pdf\ShopUNow_Project_Report.pdf, ShopUNow_Viva_Guide.pdf, ShopUNow_Demo_Runbook.pdf
(The PowerPoint deck is built separately by docs_src\build_deck.js with Node + pptxgenjs.)
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from md2pdf import build  # noqa: E402

subprocess.run([sys.executable, str(HERE / "diagrams.py")], check=True)
out = ROOT / "docs" / "pdf"
out.mkdir(parents=True, exist_ok=True)
for src, name, title in [("report.md", "ShopUNow_Project_Report.pdf", "ShopUNow Project Report"),
                         ("viva_guide.md", "ShopUNow_Viva_Guide.pdf", "ShopUNow Viva Guide"),
                         ("demo_runbook.md", "ShopUNow_Demo_Runbook.pdf", "ShopUNow Demo Runbook")]:
    build(HERE / src, out / name, title)
    print("built", out / name)
