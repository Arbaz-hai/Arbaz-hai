"""Build self-contained animated research illustrations with Python 3."""
import re
from math import sin, cos, pi, exp
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "assets" / "research"
ROOT.mkdir(parents=True, exist_ok=True)
FRAMES = 24


def scene(kind, accent, label, index):
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="720" height="322" viewBox="0 0 720 322" role="img">
<title>{label}</title>
<defs>
<radialGradient id="bg"><stop stop-color="{accent}" stop-opacity=".16"/><stop offset="1" stop-color="#08131f" stop-opacity="0"/></radialGradient>
<radialGradient id="bead" cx=".3" cy=".25" r=".75"><stop stop-color="white"/><stop offset=".45" stop-color="{accent}"/><stop offset="1" stop-color="#224460"/></radialGradient>
<linearGradient id="ink"><stop stop-color="{accent}" stop-opacity=".25"/><stop offset=".5" stop-color="{accent}"/><stop offset="1" stop-color="#e6f6ff" stop-opacity=".6"/></linearGradient>
<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><circle cx="14" cy="14" r="1" fill="#6098c4" opacity=".28"/></pattern>
<clipPath id="clip"><rect width="720" height="322" rx="22"/></clipPath>
</defs>
<style>@media(prefers-reduced-motion:reduce){{.motion{{display:none}}}}@media(prefers-reduced-motion:no-preference){{.still{{display:none}}}}</style>
<g clip-path="url(#clip)">
<rect width="720" height="322" fill="#08131f"/><rect width="720" height="322" fill="url(#grid)"/><ellipse cx="360" cy="140" rx="330" ry="190" fill="url(#bg)"/>
<path d="M26 46V26H46 M674 26H694V46" fill="none" stroke="{accent}" stroke-width="2"/>
<text x="663" y="50" text-anchor="end" font-family="monospace" font-size="19" fill="{accent}">0{index}</text>
<path d="M42 260H678" stroke="#274057"/>
<text x="360" y="298" text-anchor="middle" font-size="24" letter-spacing="3" font-family="DejaVu Sans, sans-serif" font-weight="700" fill="{accent}">{label}</text>''']
    phases = [2*pi*i/FRAMES for i in range(FRAMES+1)]

    def project(p, t):
        x,y,z = p
        a = t if kind == "graph" else .28*sin(t)
        x,z = x*cos(a)+z*sin(a), z*cos(a)-x*sin(a)
        y,z = y*.94-z*.34, z*.94+y*.34
        k = 760/(760-z)
        return 360+x*k, 135+y*k, k

    def shape(tag, attrs, tracks):
        initial = ' '.join(f'{key}="{vals[0]}"' for key,vals in tracks.items())
        start = f'<{tag} {attrs} {initial}'
        out.append(start+' class="still"/>')
        out.append(start+' class="motion">')
        for key, vals in tracks.items():
            out.append(f'<animate attributeName="{key}" dur="12s" repeatCount="indefinite" values="{";".join(vals)}"/>')
        out.append(f'</{tag}>')

    def lines(fn, width=2, opacity=.8, color="url(#ink)"):
        def point(p,t):
            x,y,_ = project(p,t)
            return f'{x:.1f},{y:.1f}'
        ds=[''.join('M'+' '.join(point(p,t) for p in row) for row in fn(t)) for t in phases]
        shape('path',f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity}"',{'d':ds})

    def dot(fn, size):
        pts=[project(fn(t),t) for t in phases]
        shape('circle','fill="url(#bead)"',dict(cx=[f'{x:.1f}' for x,y,k in pts],
              cy=[f'{y:.1f}' for x,y,k in pts],r=[f'{size*k*k:.1f}' for x,y,k in pts]))

    if kind == 'graph':
        nodes=[(110*cos(i*2.4)*(1-y*y)**.5,98*y,110*sin(i*2.4)*(1-y*y)**.5)
               for i in range(26) for y in [(i-12.5)/13]]
        edges=[[a,b] for i,a in enumerate(nodes) for b in nodes[:i]
               if sum((x-y)**2 for x,y in zip(a,b)) < 8100]
        lines(lambda t:edges,1.7,.55,accent)
        for i,p in enumerate(nodes):
            dot(lambda t:p, 8 if i%4==0 else 5)
    elif kind == 'health':
        def helix(i,t,j):
            a=i*.22+t+j*pi
            return ((i-23)*10, 66*sin(a), 66*cos(a))
        lines(lambda t:[[helix(i,t,0),helix(i,t,1)] for i in range(0,47,2)],2,.42,accent)
        for j in range(2):
            lines(lambda t:[[helix(i,t,j) for i in range(47)]],4,.9,accent if j else '#ddf6ff')
            for i in range(0,47,4):
                dot(lambda t:helix(i,t,j),5)
    elif kind == 'guard':
        for i in range(5):
            def shield(t):
                z=(i-2)*(29+6*sin(t))
                return [(x+(i-2)*48,y,z) for x,y in [(0,-81),(74,-56),(70,4),(52,43),(0,85),(-52,43),(-70,4),(-74,-56),(0,-81)]]
            lines(lambda t:[shield(t)],3,.3+.15*i,accent)
            if i==4:
                lines(lambda t:[[(x+96,y,58+12*sin(t)) for x,y in [(-32,-6),(-9,18),(34,-26)]]],8,1,'white')
            for j in (1,4,7):
                dot(lambda t:shield(t)[j],5)
    else:
        def dune(i,j,t):
            x,z=i*13,j*13
            y=21+24*sin(i*.33+j*.18+.4*sin(t))-48*exp(-((i+6+j*.42)/5)**2)
            return x,y,z
        lines(lambda t:[[dune(i,j,t) for i in range(-17,18)] for j in range(-9,10)],2,.88)
        lines(lambda t:[[dune(i,j,t) for j in range(-9,10)] for i in range(-17,18,2)],1,.33,accent)
        def route(j,t):
            x,y,z=dune(4+2*sin(j*.33),j,t)
            return x,y-4,z
        lines(lambda t:[[route(j,t) for j in range(-9,10)]],4,1,'#b1f7ff')
        dot(lambda t:route(8*cos(t),t),7)
    out.append('</g></svg>')
    svg='\n'.join(out)
    ET.fromstring(svg)
    (ROOT / (kind + '.svg')).write_text(svg, encoding='utf-8')
    static = re.sub(r'<(circle|path) [^>]*class="motion">.*?</\1>', '', svg, flags=re.S)
    static = re.sub(r'<style>.*?</style>', '', static)
    assert '<animate' not in static and 'class="still"' in static
    ET.fromstring(static)
    (ROOT / (kind + '-still.svg')).write_text(static, encoding='utf-8')


if __name__ == '__main__':
    for n,args in enumerate([('graph','#bb9cff','GRAPH LEARNING'),('health','#62edc3','HEALTH INFORMATICS'),
                             ('guard','#71d7ff','AGENT SECURITY'),('terrain','#ffbb72','TERRAIN PERCEPTION')],1):
        scene(*args,n)
