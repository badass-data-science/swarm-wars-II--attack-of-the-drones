#!/usr/bin/env bash
# build_pdf.sh: render white-paper.md and report.md to PDF (pandoc + XeLaTeX; DejaVu fonts for −, λ, τ, ≥).
# Usage: blog-posts/build_pdf.sh   (writes blog-posts/white-paper.pdf and blog-posts/report.pdf; the PDFs are git-ignored)
# The first "# " line becomes the document title, so it prints above the report's table of contents.
set -euo pipefail
cd "$(dirname "$0")"
for doc in white-paper report; do
  title=$(sed -n '1s/^# //p' "$doc.md")
  # implicit_figures off: the documents carry their own italic captions below each image
  tail -n +2 "$doc.md" | pandoc -f markdown-implicit_figures -o "$doc.pdf" --pdf-engine=xelatex --resource-path=. \
    -M title="$title" \
    -V mainfont="DejaVu Serif" -V sansfont="DejaVu Sans" -V monofont="DejaVu Sans Mono" \
    -V geometry:margin=1in -V fontsize=10pt -V linkcolor=blue -V urlcolor=blue \
    -V colorlinks=true --toc=$([ "$doc" = report ] && echo true || echo false) \
    -V header-includes='\usepackage{float}\floatplacement{figure}{H}'
  echo "wrote blog-posts/$doc.pdf"
done
