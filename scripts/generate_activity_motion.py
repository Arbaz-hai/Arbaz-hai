"""Render monthly GitHub activity and a continuous snake on the daily grid."""
from datetime import datetime, timezone, date, timedelta
import json
import math
import os
import subprocess
from xml.etree import ElementTree as ET

from generate_landscape import COLORS, OUT, calendar

METRICS = ['PullRequest', 'PullRequestReview', 'Issue', 'Repository']
NAMES = ['Pull requests', 'PR reviews', 'Issues', 'Repos created']
INK = ['#67dffe', '#bc9aff', '#59edbd', '#ffbf78']


def monthly(now):
    idx = now.year*12 + now.month-1
    months = [date(i//12, i%12+1, 1) for i in range(idx-11, idx+1)]
    keys = ['total'+name+'Contributions' for name in METRICS]
    fields = ' '.join(keys)
    queries = []
    for i, month in enumerate(months):
        end = (months[i+1]-timedelta(days=1)).isoformat()+'T23:59:59Z' if i<11 else now.strftime('%Y-%m-%dT%H:%M:%SZ')
        queries.append(f'm{i}: contributionsCollection(from:"{month}T00:00:00Z",to:"{end}"){{{fields}}}')
    q = 'query($login:String!){user(login:$login){'+' '.join(queries)+'}}'
    result = json.loads(subprocess.check_output([
        'gh','api','graphql','-f','query='+q,'-f',
        'login='+os.getenv('GH_USERNAME','Arbaz-hai')]))
    user = result['data']['user']
    values = [[user[f'm{i}'][key] for i in range(12)] for key in keys]
    if any(not isinstance(v,int) or v<0 for row in values for v in row):
        raise ValueError('Invalid monthly contribution count')
    return months, values


def card(height, title):
    return [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img">
<title>{title}</title>
<defs><linearGradient id="bg" x2=".8" y2="1"><stop stop-color="#112338"/><stop offset="1" stop-color="#080f1d"/></linearGradient></defs>
<rect x="1" y="1" width="1198" height="{height-2}" rx="24" fill="url(#bg)" stroke="#324a61" stroke-width="2"/>
<g font-family="Segoe UI, DejaVu Sans, sans-serif">''']


def label(x,y,s,size=18,color='#abc5df',anchor='start'):
    return f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{anchor}" font-weight="600" font-size="{size}">{s}</text>'


def save(out, name, motion):
    svg = '\n'.join(out+['</g></svg>'])
    ET.fromstring(svg)
    suffix = 'motion' if motion else 'still'
    (OUT / f'{name}-{suffix}.svg').write_text(svg+'\n',encoding='utf8')


def chart(months, values, motion):
    out = card(520,'Monthly contributions · '+', '.join(f'{sum(v)} {n}' for n,v in zip(NAMES,values)))
    out.append(label(40,48,'ACTIVITY BY MONTH',21,'#e8f5ff'))
    out.append(label(1148,44,f'{months[0]:%b %Y} – {months[-1]:%b %Y}',19,anchor='end'))
    maxval = max(1,max(map(max,values)))
    for j,month in enumerate(months):
        x=252+74*j
        out.append(f'<path d="M{x} {148}l78 273" stroke="#304963" stroke-dasharray="3 5"/>')
        out.append(label(x+84,478,month.strftime('%b'),17,anchor='middle'))
    for i,(row,color,name) in enumerate(zip(values,INK,NAMES)):
        y=148+91*i
        x=252+26*i
        out.extend([label(40,y-28,name,20,color),label(40,y+9,f'{sum(row):,}',32,'#f3f8ff')])
        points=[(x+j*74,round(y-56*v/maxval,2)) for j,v in enumerate(row)]
        out.append(f'<path d="M{x-5} {y-7}l814 0 9 15 -814 0Z" fill="{color}" opacity=".09"/>')
        line='M'+' '.join(f'{px},{py}' for px,py in points)
        out.append(f'<path d="{line} L{x+814},{y} {x},{y}Z" fill="{color}" opacity=".19"/>')
        for offset,stroke,width in [(4,'#020711',7),(2,color,4),(0,color,3)]:
            opacity=.4 if offset==2 else 1
            out.append(f'<path d="{line}" transform="translate(0 {offset})" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" fill="none" opacity="{opacity}"/>')
        for j,(px,py) in enumerate(points):
            out.append(f'<circle cx="{px}" cy="{py}" r="4.8" fill="#101e30" stroke="{color}" stroke-width="2.5"><title>{months[j]:%b %Y} · {row[j]} {name}</title></circle>')
            if row[j]:
                out.append(label(px,py-13,row[j],15,color,'middle'))
        if motion:
            coords=[f'{px} {py}' for px,py in points]
            path=';'.join(coords+coords[-2::-1])
            out.append(f'<g><animateTransform attributeName="transform" type="translate" values="{path}" dur="18s" repeatCount="indefinite"/><circle r="15" fill="{color}" opacity=".2"/><circle r="8" fill="{color}" opacity=".48"/><circle r="4.5" fill="white"/></g>')
    save(out,'activity-lines',motion)


def snake(rows,motion):
    out=card(284,'Contribution snake · one tile per day')
    out.append(label(40,43,'CONTRIBUTION SNAKE',20,'#e8f5ff'))
    out.append(label(1158,43,'52 WEEKS + CURRENT WEEK' if rows[-1][1]==52 else 'DAILY ACTIVITY',16,anchor='end'))
    out.append('''<defs>
<radialGradient id="scale" cx=".38" cy=".23" r=".78"><stop stop-color="#c3fca3"/><stop offset=".45" stop-color="#5bc882"/><stop offset=".85" stop-color="#137159"/><stop offset="1" stop-color="#092d34"/></radialGradient>
<linearGradient id="face" x2="0" y2="1"><stop stop-color="#286b55"/><stop offset=".32" stop-color="#baf3a0"/><stop offset=".7" stop-color="#5ac37c"/><stop offset="1" stop-color="#145647"/></linearGradient></defs>''')
    step=20
    width=step*rows[-1][1]
    start=600-width//2
    travel=58
    # Round turns keep the head tangent to the body across rows.
    path=f'M{start} 94'
    for d in range(7):
        sign=1 if d%2==0 else -1
        stride = width / 13 * sign
        for _ in range(13):
            path+=f'c{stride/3:.3f} -9 {2*stride/3:.3f} 9 {stride:.3f} 0'
        if d<6:
            path+=f'a10 10 0 0 {int(sign>0)} 0 20'
    path+=f'h24a20 20 0 0 0 20 -20V94a24 24 0 0 0 -24 -24H{start}a12 12 0 0 0 0 24Z'
    # Measure the same cubic arc used for each step so tiles fade behind the head.
    def wave(u):
        return 27*u*(1-u)*(2*u-1)
    arc = sum(math.hypot(width/1300, wave(i/100)-wave((i-1)/100)) for i in range(1,101))*13
    length=7*arc+width+6*math.pi*10+48+100+28*math.pi
    for day,w,d,n in rows:
        x,y=start+w*step,94+step*d
        c=COLORS[min(n.bit_length(),5)]
        out.append(f'<rect x="{x-8}" y="{y-8}" rx="4" width="16" height="16" fill="{c}"><title>{day} · {n}</title>')
        if motion and n:
            at=(d*(arc+10*math.pi)+(width-w*step if d%2 else w*step)*arc/width)/length
            out.append(f'<animate attributeName="opacity" values="1;.14;.14;.9;1" keyTimes="0;.003;.045;.12;1" begin="-{travel*(1+.066-at):.3f}s" dur="{travel}s" repeatCount="indefinite" calcMode="linear"/>')
        out.append('</rect>')
    for idx in range(38,-1,-1):
        r=round(2+8*min(1,(39-idx)/27),2)
        x=605-5*idx
        out.append(f'<g transform="translate({x} 154)">' if not motion else '<g>')
        if motion:
            # Negative start times distribute each segment along the same closed path.
            offset=travel*(.066-idx*5/length)
            out.append(f'<animateMotion path="{path}" dur="{travel}s" begin="-{offset:.5f}s" repeatCount="indefinite" rotate="auto"/>')
        if idx:
            out.append(f'<circle cy="3" r="{r}" fill="#040d14" opacity=".55"/><circle r="{r}" fill="url(#scale)"/>')
            if idx%3==0:
                out.append(f'<path d="M-5 {-r*.78:.1f}L-1 0 -5 {r*.78:.1f} -8 0Z" fill="#195846" opacity=".9"/>')
        else:
            out.append('<path d="M10 0H27L34 -4M27 0L34 4" stroke="#ff7485" stroke-width="2" stroke-linecap="round" fill="none">')
            if motion:
                out.append('<animateTransform attributeName="transform" type="scale" values=".3 1;.3 1;1 1;.65 1;1 1;.3 1" keyTimes="0;.6;.72;.8;.9;1" dur="2.4s" repeatCount="indefinite"/>')
            out.append('</path><path d="M-12 0Q-13 -14 0 -13Q21 -12 21 0Q21 12 0 13Q-13 14 -12 0Z" fill="url(#face)" stroke="#153d32" stroke-width="1.5"/>')
            for sign in (-1,1):
                out.append(f'<g transform="translate(6 {sign*7})"><circle r="4.4" fill="#ffcc56"/><ellipse rx="1.4" ry="3.9" fill="#071722"/><circle cx="1" cy="-1.7" r=".9" fill="white"/></g><circle cx="16" cy="{sign*3}" r="1.1" fill="#104131"/>')
        out.append('</g>')
    out.append(label(42,261,rows[0][0].strftime('%d %b %Y'),16))
    out.append(label(1158,261,rows[-1][0].strftime('%d %b %Y'),16,anchor='end'))
    save(out,'calendar-snake',motion)


if __name__=='__main__':
    months, values = monthly(datetime.now(timezone.utc))
    print(dict(zip(NAMES, values)))
    days=calendar()
    for motion in (True,False):
        chart(months,values,motion)
        snake(days,motion)
