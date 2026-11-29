"""Animated projection of signed flow totals and ranked real observations."""
from functools import lru_cache
from math import cos, pi, sin
from random import Random

from PIL import Image, ImageDraw, ImageFont

from gcfi.video_story import display_amount

CYAN, CORAL = (61, 232, 217), (255, 115, 145)
MUTED, WHITE = '#acbfd6', '#eff6fe'


@lru_cache(maxsize=64)
def font(size, bold=False):
    weight = 'Bold' if bold else 'Regular'
    return ImageFont.truetype(f'/usr/share/fonts/opentype/noto/NotoSansCJK-{weight}.ttc', size)


def fit(draw, at, value, width, size, fill=WHITE, bold=False):
    selected = font(size, bold)
    if selected.getlength(value) > width:
        size = max(11, int(size*width/selected.getlength(value)))
        selected = font(size, bold)
    if selected.getlength(value) > width:
        original = value
        value = next((original[:i] + '…' for i in range(len(original)-1, 0, -1)
                      if selected.getlength(original[:i] + '…') <= width), '…')
    draw.text(at, value, font=selected, fill=fill)


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3.-2.*x)


def mix(a, b, factor):
    return tuple(x+(y-x)*factor for x, y in zip(a, b))


@lru_cache(maxsize=12)
def backdrop(width, height):
    plate = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(plate)
    for y in range(height):
        amount = sin(y/height*pi)
        draw.line((0,y,width,y), fill=(7+round(5*amount), 13+round(9*amount), 25+round(15*amount)))
    rng = Random(8071)
    for _ in range(330):
        x, y = rng.randrange(width), rng.randrange(height)
        op = rng.randrange(16, 42)
        draw.point((x,y), fill=(op//2, op, op+16))
    return plate


def signed_rows(frame, chapter, brief):
    if chapter.mode == 'equity':
        rows = [(row['name'], row['amount_usd']) for row in brief['equities']]
        return [sorted(((name, value) for name, value in rows if value*sign > 0),
                       key=lambda row: -abs(row[1]))[:4] for sign in (1, -1)]
    source = frame['groups']['fund' if chapter.mode == 'replay' else chapter.mode]
    rows = [source['in'][:4], source['out'][:4]]
    key = getattr(chapter, 'ticker', None)
    if key and (top := brief.get('topic', {}).get('value')):
        index = int(top < 0)
        rows[index] = [(key, top), *(pair for pair in rows[index] if pair[0] != key)][:4]
    return rows


def bezier(x, start, ctrl1, ctrl2, end):
    y = 1-x
    return tuple(y**3*p+3*x*y*y*q+3*x*x*y*r+x**3*s for p,q,r,s in zip(start, ctrl1, ctrl2, end))


def network(draw, area, rows, scale, stamp, progress, zoom, focus, local):
    left, top, width, height = area
    half = width/2
    pan = (zoom-.5)*.16
    yaw = sin(stamp*.31)*.16 + pan
    spacing = min(height*.17, width*.124)
    distance = min(half*.77, height*.92)
    depth = min(half*.33, height*.42)

    def project(x, y, z):
        turned = x*cos(yaw)-z*sin(yaw)
        z = x*sin(yaw)+z*cos(yaw)
        perspective = 1+z/max(width*.90, 1)
        magnification = 1.02+.14*sin(progress*pi)**2 + (.12*(1-ease(local/3)) if focus else 0)
        return (left+half+((turned-(zoom-.5)*width*.11)*magnification)/perspective,
                top+height*.48+((y-z*.19)*magnification)/perspective)

    for grid in range(-5, 6):
        draw.line((project(grid*width/13, height*.4, -depth), project(grid*width/13, height*.4, depth)),
                  fill='#182841', width=1)
        draw.line((project(-width*.47,height*.40,grid*depth/5),project(width*.47,height*.40,grid*depth/5)),
                  fill='#182841', width=1)
    for col, side in enumerate(rows):
        side_sign = -1 if col == 0 else 1
        color = CYAN if col == 0 else CORAL
        origin = project(side_sign*distance*.22, height*.06, depth*.33)
        for ring in (15, 11, 7):
            ox, oy = origin
            draw.ellipse((ox-ring,oy-ring/2,ox+ring,oy+ring/2), outline=tuple(int(ch*.42) for ch in color))
        for i, (ticker, value) in reversed(list(enumerate(side))):
            v = min(1, abs(value)/scale)
            location = ((i-(len(side)-1)/2)*spacing)
            dest = project(side_sign*distance*(.85+.05*i), location, (i-1.5)*depth*.46)
            control1 = project(side_sign*distance*.55, height*.03, -depth*.7)
            control2 = project(side_sign*distance*.65, location, (i-1.5)*depth*.47)
            path = (origin, control1, control2, dest)
            pts = [bezier(j/24, *path) for j in range(25)]
            line = max(1, round(11*v*min(1.,width/800)))
            for extra, strength in ((13,.11),(7,.19),(0,.76)):
                draw.line(pts, width=line+extra, fill=tuple(int(ch*strength) for ch in color))
            for particle in range(12+round(v*24)):
                f = (stamp*(.20+.42*v)+particle*.137+i*.17+col*.21) % 1.
                x, y = bezier(f if col == 0 else 1-f, *path)
                intensity = .62+.38*sin((f+.1)*pi)**2
                radius = 1+v*.6+(particle%3==0)*.55
                draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill=tuple(int(ch*intensity) for ch in color))
            x,y = dest
            draw.ellipse((x-5,y-5,x+5,y+5), outline=color, width=1)
            draw.ellipse((x-2,y-2,x+2,y+2), fill=color)
            if ticker == focus:
                for radius in (9, 14, 20):
                    draw.ellipse((x-radius,y-radius*.56,x+radius,y+radius*.56),
                                 outline=tuple(max(8, round(ch*(.65-radius*.018))) for ch in color))


def allocations(draw, area, equities, stamp):
    left, top, width, height = area
    records = [(name, edge) for row in equities[:3] if (name := row['name'])
               for edge in row.get('contributions', [])[:2] if edge['estimated']]
    if not records:
        draw.text((left+14,top+52),'ファンド別の寄与は欠測',font=font(16),fill=MUTED)
        return
    names = list(dict.fromkeys(name for name, _ in records))
    funds = list(dict.fromkeys(edge['ticker'] for _, edge in records))
    peak = max(abs(edge['estimated']) for _,edge in records)
    a, b = left+width*.22, left+width*.69
    draw.text((left+8,top+1),'ETF → 企業  推定寄与',font=font(14,True),fill=MUTED)
    for name, edge in records:
        y0 = top+height*(.22+.57*(funds.index(edge['ticker'])+.5)/len(funds))
        y1 = top+height*(.22+.57*(names.index(name)+.5)/len(names))
        value = abs(edge['estimated'])/peak
        color = CYAN if edge['estimated'] > 0 else CORAL
        curve = ((a,y0),(a+width*.19,y0-height*.09),(b-width*.14,y1+height*.08),(b,y1))
        dark = tuple(round(ch*.27) for ch in color)
        for point in range(0, 30, 2):
            segment = [bezier((point+delta)/30,*curve) for delta in (0.,.82)]
            draw.line(segment,fill=dark,width=4+round(6*value))
            draw.line(segment,fill=color,width=max(1,round(3*value)))
        for i in range(8+round(12*value)):
            x,y = bezier((stamp*(.22+.36*value)+i*.11)%1,*curve)
            draw.ellipse((x-1,y-1,x+1.5,y+1.5),fill=color)
        fit(draw,(left+6,y0-9),edge['ticker'],width*.20,13,fill=WHITE,bold=True)
        fit(draw,(b+8,y1-9),name,width*.28,13,fill=WHITE,bold=True)


def layout(width, height, chapter, brief, historic, at, peak, caption):
    im = backdrop(width,height).copy()
    draw = ImageDraw.Draw(im)
    is_vertical = height > width
    pad = 30 if is_vertical else 36
    draw.rectangle((pad, 31, pad+36, 33), fill=CYAN)
    draw.text((pad+46, 23), 'GCFI   /   CAPITAL FLOW RESEARCH', font=font(13,True), fill=CYAN)
    if not is_vertical:
        draw.text((width-pad,23), 'JP   ·   MARKET DOCUMENTARY', font=font(13), fill=MUTED, anchor='ra')
    fit(draw, (pad,52), chapter.title, width-2*pad, 26, bold=True)
    fit(draw, (pad,76), chapter.headline, width-2*pad, 47 if is_vertical else 54, bold=True)
    fit(draw, (pad,151 if not is_vertical else 147), chapter.fact, width-2*pad, 18, fill=MUTED)

    active = historic[at]
    rows = signed_rows(active, chapter, brief)
    region = (pad, 190, width-2*pad, 295) if is_vertical else (pad, 180, width*.59-pad, 225)
    if is_vertical:
        lefts = (pad, width//2+8)
        column_width = width//2-pad-12
        box_top = 492
    else:
        lefts = (int(width*.60), int(width*.60))
        column_width = width-lefts[0]-pad
        box_top = 173
    for col, side in enumerate(rows):
        color = CYAN if col == 0 else CORAL
        x = lefts[col]
        y = box_top + (0 if is_vertical else col*124)
        panel_h = 145 if is_vertical else 116
        draw.rounded_rectangle((x,y,x+column_width,y+panel_h), radius=7, fill='#0e1b30', outline='#263b55')
        title = ('推定流入', '推定流出')[col]
        if chapter.mode == 'equity':
            title = ('推定配分 ＋', '推定配分 −')[col]
        draw.text((x+10,y+5),title, font=font(15,True), fill=color)
        n = 4 if is_vertical else 3
        for i,(name,value) in enumerate(side[:n]):
            line_y = y+32+ (24 if is_vertical else 23)*i
            label = display_amount(value)
            label_width = round(font(12).getlength(label))
            fit(draw,(x+10,line_y),name,column_width-label_width-27,13,bold=True)
            draw.text((x+column_width-9,line_y),label,font=font(12),fill=WHITE,anchor='ra')
            line_width = max(1, round((column_width-20)*min(1,abs(value)/peak[chapter.mode])))
            draw.line((x+10,line_y+18,x+10+line_width,line_y+18),fill=tuple(round(c*.72) for c in color),width=2)
        if not side:
            draw.text((x+10,y+39),'該当データなし',font=font(13),fill=MUTED)

    y = 657 if is_vertical else 418
    draw.text((pad,y),f'{active["date"]}   ·   収録 {at+1:02d} / {len(historic):02d}',font=font(13,True),fill=CYAN)
    width_track = width-2*pad
    draw.line((pad,y+26,pad+width_track,y+26), fill='#2c405b',width=2)
    pos = pad+width_track*(at+1)/len(historic)
    draw.line((pad,y+26,pos,y+26),fill=CYAN,width=2)
    draw.ellipse((pos-3,y+23,pos+3,y+29),fill=CYAN)
    if is_vertical and caption:
        fit(draw,(pad,y+47),caption[0],width_track,17,fill=WHITE,bold=True)
        if len(caption)>1:
            fit(draw,(pad,y+72),caption[1],width_track,17,fill=WHITE,bold=True)
    elif caption:
        for i, line in enumerate(caption):
            fit(draw,(pad,y+33+i*20),line,width_track,17,fill=WHITE,bold=True)
    else:
        fit(draw,(pad,y+(47 if is_vertical else 36)),chapter.interpretation,width_track,16,fill=WHITE,bold=True)
    apply = '推定値／直接移動の確認なし'
    credit = chapter.credit.removeprefix('https://')
    footer = f'{apply}   ·   ETFIQ {brief["as_of"]}   ·   {credit}'
    fit(draw,(pad,height-46),footer,width_track,12,fill=MUTED)
    fit(draw,(pad,height-24),'音声 Kokoro-82M / hexgrad · Apache 2.0   ·   予備 Mei / MMDAgent · CC BY 3.0',
        width_track,11,fill=MUTED)
    return im, region, rows


def renderer(width, height, brief, historic, peak):
    @lru_cache(maxsize=24)
    def plate(chapter, at, caption):
        return layout(width, height, chapter, brief, historic, at, peak, caption)

    def render(chapter, stamp, progress, caption):
        at = min(len(historic)-1, int(progress*len(historic))) if chapter.mode == 'replay' else len(historic)-1
        base, region, rows = plate(chapter, at, caption)
        image = base.copy()
        draw = ImageDraw.Draw(image)
        if chapter.mode == 'equity':
            allocations(draw, region, brief['equities'], stamp)
        else:
            lean = (1 if brief['topic'].get('value',0) > 0 else -1) if chapter.ticker else 0
            local = stamp if chapter.ticker else 4.
            network(draw, region, rows, peak[chapter.mode], stamp, progress,
                    .5+.25*lean*(1-ease(local/4))+.14*sin(stamp*.21), chapter.ticker, local)
        return image

    return render
