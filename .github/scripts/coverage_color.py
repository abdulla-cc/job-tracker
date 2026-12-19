"""Print a badge colour for a coverage percentage: python coverage_color.py 87.3"""
import sys

pct = float(sys.argv[1])
print("#4c1" if pct >= 90 else "#97ca00" if pct >= 75 else "#dfb317" if pct >= 50 else "#fe7d37")
