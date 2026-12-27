"""Render the GitHub calendar as a rotating orthographic 3D projection."""
import json
import math
import os
import subprocess
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

QUERY = """query($login:String!){
 user(login:$login){contributionsCollection{
  contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}
 }}
}"""
OUT = Path(__file__).resolve().parents[1] / 'assets'
COLORS = ['#21384e', '#217f99', '#28c8cb', '#64f1d8', '#968bff', '#e5acff']
LABELS = ['0', '1', '2–3', '4–7', '8–15', '16+']


def calendar():
    raw = subprocess.check_output([
        'gh', 'api', 'graphql', '-f', 'query=' + QUERY, '-f',
        'login=' + os.getenv('GH_USERNAME', 'Arbaz-hai')])
    data = json.loads(raw)['data']['user']['contributionsCollection']['contributionCalendar']
    rows = [(date.fromisoformat(d['date']), w, d['weekday'], d['contributionCount'])
            for w, week in enumerate(data['weeks']) for d in week['contributionDays']]
    if not 360 <= len(rows) <= 372 or sum(r[3] for r in rows) != data['totalContributions']:
        raise ValueError('Incomplete GitHub contribution calendar')
    if any(r[0] != rows[0][0] + timedelta(days=i) or r[3] < 0 for i, r in enumerate(rows)):
        raise ValueError('Invalid day sequence or count')
    return rows


def shade(hex_color, factor):
    return '#' + ''.join(f'{int(int(hex_color[i:i+2],16)*factor):02x}' for i in (1,3,5))


def render(rows, moving):
    total = sum(r[3] for r in rows)
    active = sum(r[3] > 0 for r in rows)
    peak = max(r[3] for r in rows)
    weeks = rows[-1][1] + 1
    counts = Counter(r[3] for r in rows)
    angles = [.402 + .082 * math.sin(i * math.pi / 8) for i in range(17)]
    if not moving:
        angles = angles[:1]

    def project(x, y, t):
        return (20.5*(x*math.cos(t)+y*math.sin(t)),
                11.6*(y*math.cos(t)-x*math.sin(t)))

    def point(x,y):
        return f'{x:.2f},{y:.2f}'

    def animate(attr, values, transform=False):
        if not moving:
            return ''
        tag = 'animateTransform type="translate"' if transform else 'animate'
        return (f'<{tag} attributeName="{attr}" dur="16s" repeatCount="indefinite" '
                f'values="{";".join(values)}"/>')

    def group(x,y):
        pos = [point(*project(x,y,t)) for t in angles]
        return f'<g transform="translate({pos[0]})">'+animate('transform',pos,True)

    def face(vertices, color, stroke='none'):
        ds = []
        for t in angles:
            pts = []
            for x,y,z in vertices:
                u,v = project(x,y,t)
                pts.append(point(u,v-z))
            ds.append('M'+' '.join(pts)+'Z')
        return (f'<path fill="{color}" stroke="{stroke}" stroke-width=".6" d="{ds[0]}">'
                +animate('d',ds)+'</path>')

    first,last = rows[0][0],rows[-1][0]
    period = f'{first:%d %b %Y} – {last:%d %b %Y}'
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1200" height="640" viewBox="0 0 1200 640" role="img">
<title>{total:,} contributions on {active} days · {period}</title>
<desc>One tower per day. Height follows the square root of contributions. The highest day has {peak} contributions.</desc>
<defs>
<linearGradient id="sky" x2=".8" y2="1"><stop stop-color="#101e33"/><stop offset=".6" stop-color="#070f1d"/><stop offset="1" stop-color="#10182c"/></linearGradient>
<radialGradient id="halo"><stop stop-color="#285987" stop-opacity=".44"/><stop offset="1" stop-color="#14283a" stop-opacity="0"/></radialGradient>
<pattern id="stars" width="32" height="32" patternUnits="userSpaceOnUse"><circle cx="16" cy="16" r="1" fill="#7094c0" opacity=".21"/></pattern>
<clipPath id="frame"><rect x="1" y="1" width="1198" height="638" rx="24"/></clipPath>''']
    for n in sorted(counts):
        color = COLORS[min(n.bit_length(),5)]
        h = 3 + (124 * math.sqrt(n / peak) if peak else 0)
        a,b = -.436,.436
        out.append(f'<g id="v{n}">')
        out.append(face([(a,a,0),(a,b,0),(a,b,h),(a,a,h)],shade(color,.47)))
        out.append(face([(a,b,0),(b,b,0),(b,b,h),(a,b,h)],shade(color,.73)))
        out.append(face([(a,a,h),(b,a,h),(b,b,h),(a,b,h)],color,
                        '#defbff' if n else '#385571'))
        if n>=4:
            out.append(face([(a,b,h-3),(b,b,h-3),(b,b,h),(a,b,h)],color))
        out.append('</g>')
    out.append('''</defs><g clip-path="url(#frame)" font-family="Segoe UI, DejaVu Sans, sans-serif">
<rect width="1200" height="640" fill="url(#sky)"/><rect width="1200" height="640" fill="url(#stars)"/>
<ellipse cx="620" cy="320" rx="640" ry="325" fill="url(#halo)"/>''')
    out.append(f'''<text x="50" y="56" fill="#73e9db" font-size="18" letter-spacing="4" font-weight="700">GITHUB ACTIVITY</text>
<text x="46" y="118" font-size="52" font-weight="700" fill="#ecf5ff">{total:,} contributions</text>
<text x="50" y="158" font-size="22" fill="#aec5df">{period}</text>
<text x="50" y="203" font-size="21" fill="#c7dcf3">{active} active days  ·  {peak} on the busiest day</text>
<g transform="translate(600 342)">''')
    a,b = -weeks/2-.32,weeks/2+.32
    out.append(face([(a,-3.8,-18),(b,-3.8,-18),(b,3.8,-18),(a,3.8,-18)],'#050b14'))
    out.append(face([(a,-3.8,-1),(a,3.8,-1),(a,3.8,-12),(a,-3.8,-12)],'#182c46'))
    out.append(face([(a,3.8,-1),(b,3.8,-1),(b,3.8,-12),(a,3.8,-12)],'#20435d'))
    out.append(face([(a,-3.8,-1),(b,-3.8,-1),(b,3.8,-1),(a,3.8,-1)],'#0b1729','#5394ab'))
    for w in reversed(range(weeks)):
        out.append(group(w-(weeks-1)/2,0))
        for day,week,d,n in rows:
            if week!=w:
                continue
            out.append(group(0,d-3)+f'<title>{day} · {n}</title><use xlink:href="#v{n}"/>')
            if n:
                h = 3 + 124*math.sqrt(n/peak)
                if moving:
                    delay = (w*0.18+d*.04)%12
                    out.append(f'<circle cy="{-h:.2f}" r="4" fill="white" opacity="0"><animate attributeName="opacity" values="0;.95;0;0" keyTimes="0;.03;.075;1" begin="-{12-delay:.2f}s" dur="12s" repeatCount="indefinite"/></circle>')
            out.append('</g>')
        out.append('</g>')
    for day,w,d,n in rows:
        if day.day==1:
            out.append(group(w-(weeks-1)/2,4.9)+f'<text y="22" text-anchor="middle" font-size="17" fill="#b7cbe2">{day:%b}</text></g>')
    out.append('</g><path d="M48 564H1152" stroke="#30445e"/>')
    out.append('<text x="50" y="610" fill="#a4bedb" font-size="19">Contributions per day</text>')
    for j,(color,label) in enumerate(zip(COLORS,LABELS)):
        x=390+j*133
        out.append(f'<rect x="{x}" y="592" width="20" height="20" rx="4" fill="{color}"/><text x="{x+32}" y="609" font-size="18" fill="#dfedff">{label}</text>')
    out.append('</g><rect x="1" y="1" width="1198" height="638" rx="24" fill="none" stroke="#2b435e" stroke-width="2"/></svg>')
    svg='\n'.join(out)
    ET.fromstring(svg)
    assert svg.count('<use ') == len(rows)
    return svg


if __name__ == '__main__':
    days = calendar()
    for motion,name in [(True,'activity-orbit'),(False,'activity-still')]:
        (OUT/(name+'.svg')).write_text(render(days,motion),encoding='utf8')
