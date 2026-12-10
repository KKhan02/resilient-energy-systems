"""Deterministic SVG figure from WP4.6b.6 published summary.csv (standard library)."""
import csv
import sys
from pathlib import Path

src, out = map(Path, sys.argv[1:3])
with src.open(newline='', encoding='utf-8') as f:
    rows = {r['policy']: r for r in csv.DictReader(f)}
assert set(rows) == {'FULL_NEG','FULL_ZERO','FULL_POS','H01_LOST_NEG','H01_LOST_ZERO','H01_LOST_POS'}
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="470" viewBox="0 0 920 470" role="img" aria-labelledby="title desc">', '<title id="title">Voltage robustness under combined measurement uncertainty</title><desc id="desc">Six annual cases with total nighttime supervisory command loss. Panel A counts electrical violation hours. Panel B sums undervoltage deficit. Blue indicates all sensors; orange indicates H01 unavailable.</desc>', '<rect width="920" height="470" fill="white"/>', '<g font-family="Arial,sans-serif" fill="#172b3b" font-size="13">']
def text(x,y,s,extra=''):
    svg.append(f'<text x="{x}" y="{y}" {extra}>{s}</text>')
def line(x1,y1,x2,y2,stroke):
    svg.append(f'<path d="M{x1} {y1}H{x2}" stroke="{stroke}" fill="none"/>')
text(36,34,'WP4.6b.6 | Combined sensor loss and voltage bias','font-size="23" font-weight="bold"')
text(36,57,'Fixed M2, B6 R70 | 8,760 h per case | complete nighttime supervisory command loss')
for j,(key,label,ymax,ticks,fmt) in enumerate([
    ('strict_fail','A. Electrical violation hours',80,[0,20,40,60,80],'.0f'),
    ('cumulative_uv_deficit_pu_h','B. Undervoltage deficit (pu·h)',.32,[0,.08,.16,.24,.32],'.3f')]):
    x0=66+445*j; y0=349; h=230; w=360
    text(x0,98,label,'font-size="16" font-weight="bold"')
    for t in ticks:
        y=y0-h*t/ymax
        line(x0,round(y,2),x0+w,round(y,2),'#dbe3e9')
        text(x0-8,round(y+4,2),format(t,'.0f' if j==0 else '.2f'),'text-anchor="end" font-size="12"')
    for i,(suffix,bias) in enumerate([('NEG','−0.001'),('ZERO','0'),('POS','+0.001')]):
        cx=x0+60+120*i
        for k,(prefix,color) in enumerate([('FULL','#276782'),('H01_LOST','#b45a2b')]):
            v=float(rows[prefix+'_'+suffix][key]); x=cx-37+k*39; bh=h*v/ymax
            svg.append(f'<rect x="{x}" y="{y0-bh:.2f}" width="35" height="{bh:.2f}" fill="{color}"/>')
            text(x+17.5,round(y0-bh-6,2),format(v,fmt),'text-anchor="middle" font-size="12"')
        text(cx,369,bias,'text-anchor="middle"')
    text(x0+w/2,391,'Common measurement bias (pu)','text-anchor="middle" font-size="12"')
svg.append('<rect x="262" y="410" width="15" height="12" fill="#276782"/><rect x="449" y="410" width="15" height="12" fill="#b45a2b"/>')
text(284,421,'All sensors available');text(471,421,'H01 unavailable')
text(36,452,'Source: pipeline 3181186461, summary.csv. Physical limit 0.95 pu. Discrete scenarios, not failure probabilities.','font-size="11" fill="#495a66"')
svg.append('</g></svg>')
out.write_text('\n'.join(svg)+'\n', encoding='utf-8')
