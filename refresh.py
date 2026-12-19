"""Refresh the profile from two public feeds. Preserve each last good result on failure."""
import html
import re
import sys
import itertools
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener


CHANNEL = 'https://www.youtube.com/feeds/videos.xml?channel_id=UC8M-2aXbknDT3tDcN1PMvuQ'
CALENDAR = 'https://github.com/users/JadeJung15/contributions'
MAX_BYTES = 2 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Unexpected feed redirect')


def read(url):
    if url not in (CHANNEL, CALENDAR):
        raise ValueError('Unexpected feed source')
    request = Request(url, headers={'User-Agent': 'JadeJung15-profile'})
    with build_opener(NoRedirect()).open(request, timeout=25) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError('Unexpected feed response')
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Oversized feed')
    return data.decode('utf8')


def videos():
    text = read(CHANNEL)
    if re.search(r'<!\s*(DOCTYPE|ENTITY)', text, re.I):
        raise ValueError('Unsupported XML declaration')
    feed = ET.fromstring(text)
    entries = sorted(feed.findall('{*}entry'), key=lambda e: e.findtext('{*}published'), reverse=True)
    cells = []
    for item in entries[:3]:
        vid = item.findtext('{*}videoId')
        if not re.fullmatch(r'[\w-]{11}', vid, re.ASCII):
            raise ValueError('Invalid video ID')
        raw_title = (item.findtext('{*}title') or '').strip()
        if not raw_title:
            raise ValueError('Missing video title')
        title = html.escape(raw_title.partition('｜')[0].strip() or raw_title)
        cells.append(f'<td width="33%" align="center" valign="top"><a href="https://www.youtube.com/watch?v={vid}"><img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" width="100%" alt=""><br>{title}</a></td>')
    if len(cells) != 3:
        raise ValueError('Incomplete feed')
    p = Path('README.md')
    before, sep, rest = p.read_text(encoding='utf8').partition('<!-- releases -->')
    _, end, after = rest.partition('<!-- /releases -->')
    if not sep or not end:
        raise ValueError('Missing release markers')
    p.write_text(before + sep + '\n<table><tr>\n' + '\n'.join(cells) + '\n</tr></table>\n' + end + after, encoding='utf8')


def activity():
    page = read(CALENDAR)
    counts = dict(re.findall(r'for="(contribution-day-component-[^"]+)"[^>]*>(No|[\d,]+) contributions? on', page))
    days = sorted(re.findall(r'data-date="([\d-]+)"[^>]*id="(contribution-day-component-(\d)-\d+)"[^>]*data-level="(\d)"', page))
    if len(days) < 350:
        raise ValueError('Incomplete calendar')
    values = [int(counts[key].replace('No','0').replace(',','')) for _,key,_,_ in days]
    runs = [len(list(group)) for active,group in itertools.groupby(values, bool) if active]
    recent = len(list(itertools.takewhile(bool, reversed(values if values[-1] else values[:-1]))))
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 244" font-family="Arial,sans-serif">',
           '<rect width="800" height="244" rx="14" fill="#201d38"/>']
    for i,(label,n) in enumerate([('Contributions',sum(values)),('Active days',sum(map(bool,values))),('Current streak',recent),('Best streak',max(runs, default=0))]):
        x = 109 + i*192
        svg.append(f'<text x="{x}" y="43" text-anchor="middle" fill="#ffd1df" font-size="29" font-weight="bold">{n:,}</text><text x="{x}" y="66" text-anchor="middle" font-size="15" fill="#e4daf7">{label}</text>')
    svg.append('<path transform="translate(-4 -24)" fill="#ffcf82" d="M631 49h14v3h4v6l-6 4-3 1v4h4v2h-12v-2h4v-4l-3-1-6-4v-6h4z"/>')
    palette = ['#383452','#765381','#ad6595','#ef8fae','#ffcfb4']
    route = []
    for i,(_,_,weekday,level) in enumerate(days):
        col = (i+int(days[0][2]))//7
        x,y = 30+14*col,88+14*int(weekday)
        svg.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="3" fill="{palette[int(level)]}"/>')
        if int(level):
            route.append(f'{x+5.5},{y+5.5}')
    if route:
        import math
        points = [(-10,150)] + [tuple(map(float, point.split(','))) for point in route] + [(815,150)]
        distances = [0.]
        for a,b in itertools.pairwise(points):
            distances.append(distances[-1]+math.dist(a,b))
        for point,d in zip(points[1:-1], distances[1:-1], strict=True):
            x,y = point
            t = d/distances[-1]
            svg.append(f'<rect x="{x-5.5}" y="{y-5.5}" width="11" height="11" rx="3" fill="#383452" opacity="0"><animate attributeName="opacity" values="0;1;0" keyTimes="0;{t};1" calcMode="discrete" dur="24s" begin="-1s" repeatCount="indefinite"/></rect>')
        path = 'M-10,150 L'+' '.join(route)+' 815,150'
        for i in range(6,-1,-1):
            svg.append(f'<g><animateMotion dur="24s" begin="-{1-i*.14}s" repeatCount="indefinite" path="{path}"/><circle r="{7-i*.48}" fill="{("#fff6de" if not i else "#ff6797")}"/>')
            if not i:
                svg.append('<path stroke="#321c38" stroke-width="2" d="M-2 -3v3M3 -3v3"/>')
            svg.append('</g>')
    svg.append(f'<text x="30" y="219" fill="#c8beda" font-size="14">GitHub contribution calendar  ·  {days[0][0]} — {days[-1][0]}</text></svg>')
    data = '\n'.join(svg)
    ET.fromstring(data)
    print(sum(values),len(route),recent,max(runs,default=0))
    Path('assets/activity.svg').write_text(data, encoding='utf8')


if __name__ == '__main__':
    failed = False
    for update in (videos, activity):
        try:
            update()
        except Exception as exc:
            print(update.__name__, exc)
            failed = True
    sys.exit(int(failed))
