"""Write a small flat SVG badge: python badge.py LABEL VALUE COLOR OUTFILE"""
import sys

label, value, color, out = sys.argv[1:5]
width_l, width_v = 7 * len(label) + 12, 7 * len(value) + 12
total = width_l + width_v
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" aria-label="{label}: {value}">
<rect width="{width_l}" height="20" fill="#555"/><rect x="{width_l}" width="{width_v}" height="20" fill="{color}"/>
<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" text-anchor="middle">
<text x="{width_l / 2}" y="14">{label}</text><text x="{width_l + width_v / 2}" y="14">{value}</text></g></svg>
"""
open(out, "w").write(svg)
