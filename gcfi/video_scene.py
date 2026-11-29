"""One focus per spoken beat, with a labelled financial graphic for each scene."""
from functools import lru_cache
from math import cos, pi, sin
from random import Random

from PIL import Image, ImageDraw, ImageFont

from gcfi.video_evidence import amount_ja, direction
from gcfi.video_story import day_ja, rate_ja, study_history

CYAN = (66, 235, 213)
CORAL = (255, 126, 148)
AMBER = (250, 205, 132)
MUTED, WHITE = '#a9bdd7', '#f0f6ff'
BORDER, PANEL = '#243954', '#0f1c30'


@lru_cache(maxsize=64)
def font(size, bold=False):
    weight = 'Bold' if bold else 'Regular'
    return ImageFont.truetype(f'/usr/share/fonts/opentype/noto/NotoSansCJK-{weight}.ttc', size)


def fit(draw, at, value, width, size, fill=WHITE, bold=False):
    selected = font(size, bold)
    measured = selected.getlength(value)
    if measured > width:
        size = max(11, int(size*width/measured))
        selected = font(size, bold)
    if selected.getlength(value) > width:
        value = next((value[:i]+'…' for i in range(len(value)-1, 0, -1)
                      if selected.getlength(value[:i]+'…') <= width), '…')
    draw.text(at, value, font=selected, fill=fill)


def dim(color, fraction):
    return tuple(round(x*fraction) for x in color)


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3.-2.*x)


@lru_cache(maxsize=8)
def backdrop(width, height):
    plate = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(plate)
    for y in range(height):
        glow = sin(y/height*pi)
        draw.line((0,y,width,y), fill=(7+round(5*glow), 13+round(9*glow), 25+round(15*glow)))
    rng = Random(8071)
    for _ in range(230):
        x,y = rng.randrange(width),rng.randrange(height)
        light = rng.randrange(14,31)
        draw.point((x,y), fill=(light//2,light,light+14))
    return plate


def bezier(t, start, ctrl1, ctrl2, end):
    s = 1-t
    return tuple(s**3*a+3*t*s*s*b+3*t*t*s*c+t**3*d for a,b,c,d in zip(start,ctrl1,ctrl2,end))


def glow_path(draw, curve, color, at, *, weight=1., active=True, dashed=False):
    intensity = 1. if active else .34
    for i in range(24):
        if dashed and i % 2:
            continue
        pts = [bezier(i/24, *curve), bezier((i+1)/24, *curve)]
        for bump, alpha in ((7,.12),(3,.30),(0,.85)):
            draw.line(pts, width=1+round(weight*3)+bump, fill=dim(color,alpha*intensity))
    if not active:
        return
    for i in range(7+round(15*weight)):
        p = (at*(.30+.25*weight)+i*.139)%1
        x,y = bezier(p,*curve)
        radius = 1.+weight*.6
        draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill=dim(color,.46+.54*sin(pi*p)))


def floor(draw, x, y, w, h, at):
    horizon = y+h*.43
    vanishing = x+w*(.50+.023*sin(at*.9))
    for i in range(-6,7):
        draw.line((vanishing+i*9,horizon,x+w*.5+i*w*.085,y+h), fill='#192a43')
    for level in (.53,.62,.73,.86,.98):
        yy=y+level*h
        use=(yy-horizon)/(y+h-horizon)
        draw.line((x+w*.5-use*w*.5,yy,x+w*.5+use*w*.5,yy), fill='#182840')


def box(draw, area, active=False, color=CYAN):
    draw.rounded_rectangle(area, radius=12, fill=PANEL, outline=dim(color,.59) if active else BORDER,
                           width=2 if active else 1)


def label_value(draw, area, label, value, *, color=CYAN, active=False, size=31):
    x,y,w,h=area
    box(draw,(x,y,x+w,y+h),active,color)
    fit(draw,(x+14,y+10),label,w-28,15,fill=MUTED)
    fit(draw,(x+14,y+32),value,w-28,size,fill=color if active else WHITE,bold=True)


def hint(draw, x, y, w, content):
    fit(draw,(x,y),content,w,15,fill=MUTED)


def flow_graph(draw, area, data, focus, at, *, peer):
    x,y,w,h=area
    amount = data['amount']
    color = CORAL if amount < 0 else CYAN
    floor(draw,x,y,w,h*.93,at)
    cw=round(w*.35)
    flow_fund = ('流出元' if amount<0 else '流入先' if amount>0 else '対象')
    unverified = '移動先' if amount<0 else '流出元' if amount>0 else '相手先'
    split_y=y+min(36,round(h*.12))
    xfund=x if amount<=0 else x+w-cw
    xunknown=x+w-cw if amount<=0 else x
    label_value(draw,(xfund,split_y,cw,82),flow_fund,data.get('display',data['fund']),
                active=focus in {'fund','boundary'},color=color)
    label_value(draw,(xunknown,split_y,cw,82),unverified,'未確認',active=focus=='boundary',color=AMBER,size=26)
    yy=split_y+46
    ahead=1 if amount<0 else -1
    if amount:
        f_x=xfund+cw+6 if ahead>0 else xfund-6
        edge=x+w*.526 if ahead>0 else x+w*.474
        start,stop=((f_x,yy),(edge,yy-6)) if amount<0 else ((edge,yy-6),(f_x,yy))
        curve=(start,(start[0]+ahead*w*.04,yy+17),(stop[0]-ahead*w*.04,yy-20),stop)
        glow_path(draw,curve,color,at,active=focus in {'fund','boundary'})
        for i in range(0,55,5):
            draw.line((edge+ahead*7, yy-29+i, edge+ahead*7, yy-27+i), fill='#8293aa')
    if peer and data['peer']:
        comparison=data['peer']
        suffix=(direction(comparison['amount'])+' '+amount_ja(comparison['amount'],rounded=True)
                if comparison['amount'] else '推定純設定ゼロ')
        label_value(draw,(x,y+h-82,w,76),f'別枠で比較  {comparison.get("display",comparison["fund"])}',
                    suffix,active=focus=='peer',size=24)
    else:
        hint(draw,x,y+h-40,w,'推定純設定額  ·  資金を受け取った主体は確認できない' if amount<0
             else '推定純設定額  ·  資金を出した主体は確認できない')


def baseline_graph(draw, area, data, focus, at):
    x,y,w,h=area
    baseline=data['baseline']
    box(draw,(x,y,x+w,y+h))
    if not baseline:
        fit(draw,(x+18,y+34),'過去の日次フローは欠測',w-36,29,bold=True)
        return
    current=abs(data['amount'])
    typical=baseline['typical_absolute']
    peak=max(typical,current,1.)
    for i,(key,name,value) in enumerate((('usual','普段  ·  直前20収録日の中央値',typical),
                                          ('today','対象日  ·  流入・流出額の大きさ',current))):
        xx,y0=x+18,y+13+i*(h*.36)
        color=CORAL if i and data['amount']<0 else CYAN
        active=focus==key
        fit(draw,(xx,y0),name,w-36,15,fill=MUTED)
        fit(draw,(xx,y0+25),amount_ja(value,rounded=True),w-36,27,
            fill=color if active else WHITE,bold=True)
        bar_y=y0+65
        draw.rounded_rectangle((xx,bar_y,x+w-18,bar_y+7),radius=3,fill='#253954')
        end=xx+max(2,(w-36)*value/peak)
        draw.rounded_rectangle((xx,bar_y,end,bar_y+7),radius=3,fill=dim(color,.83 if active else .34))
        if active and end>xx+6:
            pos=xx+(end-xx)*(.15+.80*((at*.75)%1))
            draw.ellipse((pos-3,bar_y-.5,pos+3,bar_y+7.5),fill=color)
    note='同じ尺度で金額の大きさを比較'
    if baseline['ratio'] is not None:
        note=f'普段の約{baseline["ratio"]:.1f}倍  ·  金額の大きさを比較'
    fit(draw,(x+18,y+h-37),note,w-36,18,fill=CYAN if focus=='today' else MUTED,bold=True)


def price_comparison(draw, area, data):
    x,y,w,h=area
    info=data.get('structure',{})
    values=info.get('returns',{})
    ordered=[(ticker,values[ticker]['pp']) for ticker in dict.fromkeys(
        (data['fund'],(data['peer'] or {}).get('fund'),'SPY')) if ticker in values]
    if not ordered:
        return
    vertical=h>w*.65
    box(draw,(x,y,x+w,y+h),True)
    hint(draw,x+17,y+10,w-34,'前収録日からの総収益  ·  分配金込み')
    for i,(ticker,value) in enumerate(ordered):
        color=CORAL if value<0 else CYAN
        label=values[ticker].get("display",ticker)
        if vertical:
            wx,wy,ww=x+15,y+43+i*82,w-30
        else:
            ww=(w-35)/len(ordered)-9
            wx,wy=x+18+i*(ww+9),y+60
        label_value(draw,(wx,wy,ww,73 if vertical else 110),label,rate_ja(value),
                    color=color,active=ticker==data['fund'],size=31)
    hint(draw,x+17,y+h-29,w-34,'価格反応の比較  ·  ファンド間の直接移動は未確認')


def company_graph(draw, area, data, chapter, focus, at):
    x,y,w,h=area
    holdings=data['companies'][:2 if any(beat.focus=='company:1' for beat in chapter.beats) else 1]
    floor(draw,x,y,w,h,at)
    if not holdings:
        fit(draw,(x+12,y+35),'組入企業の明細が不足',w-24,30,bold=True)
        return
    source_x=x+12
    source_y=y+h*.47
    left_w=w*.25
    right_x=x+w*.48
    label_value(draw,(source_x,source_y-45,left_w,86),'推定配分元',data.get('display',data['fund']),active=False,size=27)
    peak=max(abs(row['estimated']) for row in holdings)
    for i,row in enumerate(holdings):
        active=focus==f'company:{i}'
        y0=y+h*.18+i*h*.36 if len(holdings)>1 else y+h*.32
        color=CORAL if row['estimated']<0 else CYAN
        start=(source_x+left_w+3,source_y)
        end=(right_x-5,y0+43)
        curve=(start,(start[0]+w*.09,source_y-20),(end[0]-w*.07,end[1]+14),end)
        glow_path(draw,curve,color,at,weight=abs(row['estimated'])/peak,dashed=True,active=active)
        rw=x+w-right_x
        box(draw,(right_x,y0,right_x+rw,y0+100),active,color)
        name=f'{row["symbol"]}（{row["name"]}）' if row.get('symbol') else row['name']
        fit(draw,(right_x+10,y0+9),name,rw-20,21,bold=True)
        fit(draw,(right_x+10,y0+38),amount_ja(row['estimated'],rounded=True,signed=True),rw-20,25,
            fill=color if active else WHITE,bold=True)
        hint(draw,right_x+10,y0+72,rw-20,f'保有明細の比率  {row["weight"]:.1f}％')
    c=data.get('structure',{}).get('concentration')
    if c and focus=='holdings':
        fit(draw,(x,y+h-30),f'対象 {c["count"]}社の推定配分のうち上位2社  {c["top_two_share"]:.1%}',
            w,18,fill=AMBER,bold=True)
    else:
        hint(draw,x,y+h-27,w,'保有比率による推定配分  ·  個別企業の実際の売買額は未確認')


def history_graph(draw, area, data, focus, at):
    x,y,w,h=area
    history,refined=study_history(data)
    case=history['most_recent']
    box(draw,(x,y,x+w,y+h),focus=='price',CYAN)
    if not case:
        fit(draw,(x+18,y+34),'比較できる過去事例なし',w-36,28,bold=True)
        return
    points=[value for _,value in case['prices']]
    actual=points[-1]
    chart_color=CYAN if actual>=0 else CORAL
    fit(draw,(x+14,y+7),f'直近例 {case["date"]}  ·  当日の推定{direction(case["flow"])} {amount_ja(case["flow"],rounded=True)}',
        w-28,15,fill=AMBER if focus=='example' else MUTED)
    fit(draw,(x+14,y+31),f'5営業日後  {rate_ja(actual)}',w-28,29,fill=chart_color if focus=='price' else WHITE,bold=True)
    left=(x+32)
    right=x+w-29
    top=y+91
    bottom=y+h-57
    margin=max(.08,(max(points)-min(points))*.16)
    low,high=min(points)-margin,max(points)+margin

    def plot(a,b):
        return left+(right-left)*a/(len(points)-1),bottom-(bottom-top)*(b-low)/(high-low)

    zero=plot(0,0)[1]
    draw.line((left,zero,right,zero),fill='#344960',width=1)
    for j in range(len(points)):
        px,_=plot(j,0)
        draw.line((px,top,px,bottom),fill='#23364e',width=1)
    coords=[plot(j,k) for j,k in enumerate(points)]
    draw.line(coords,fill=dim(chart_color,.25),width=7,joint='curve')
    draw.line(coords,fill=chart_color if focus=='price' else dim(chart_color,.6),width=2,joint='curve')
    for n,(a,b) in enumerate(coords):
        rr=4 if n==len(coords)-1 else 2
        draw.ellipse((a-rr,b-rr,a+rr,b+rr),fill=chart_color)
    if focus=='price':
        t=min(len(points)-1.0001,(at%3)*len(points)/2.8)
        i=int(t)
        if i<len(coords)-1:
            px=coords[i][0]+(coords[i+1][0]-coords[i][0])*(t-i)
            py=coords[i][1]+(coords[i+1][1]-coords[i][1])*(t-i)
            draw.ellipse((px-5,py-5,px+5,py+5),outline=WHITE,width=2)
    hint(draw,x+14,bottom+5,w-28,'当日を0％として比較  ·  分配金込みの総収益指数')
    label='市場・価格反応も一致' if refined else '同方向のフロー'
    fit(draw,(x+14,y+h-28),f'{label} {history["count"]}件   上昇 {history["positive"]}・下落 {history["negative"]}',
        w-28,15,fill=AMBER if focus=='sample' else MUTED)


def watch_graph(draw, area, data, focus):
    x,y,w,h=area
    verb='流出' if data['amount']<0 else '流入' if data['amount']>0 else '資金移動'
    label_value(draw,(x,y,w,min(round(h*.42),108)), 'フロー', f'{data.get("display",data["fund"])}の{verb}は続くか',
                active=focus=='watch_flow',size=27)
    label_value(draw,(x,y+h*.49,w,min(round(h*.42),108)), '価格','同じ方向に動くか',
                active=focus=='watch_price',color=AMBER,size=27)


def renderer(width, height, edition, story):
    av=height>width
    pad=31 if av else 36
    active_width=width-2*pad
    area_x,area_y=pad,287 if av else 158
    area_h=343 if av else 243
    area=(area_x,area_y,active_width,area_h)
    steps={chapter.key:i for i, chapter in enumerate(story)}
    color=CORAL if edition['amount']<0 else CYAN

    @lru_cache(maxsize=24)
    def plate(chapter):
        im=backdrop(width,height).copy()
        draw=ImageDraw.Draw(im)
        draw.rectangle((pad,30,pad+36,32),fill=CYAN)
        fit(draw,(pad+47,20),'GCFI  /  CAPITAL FLOW RESEARCH',active_width-47,14,fill=CYAN,bold=True)
        fit(draw,(pad,55),chapter.title,active_width,23,fill=MUTED,bold=True)
        if chapter.key=='finding':
            action=direction(edition['amount'])
            key_line=f'{edition["name"]}で推定{action}' if edition['amount'] else f'{edition["name"]}の推定純設定'
            signal=edition.get('structure',{}).get('divergence')
            if signal=='outflow_resilience':
                key_line=f'{edition.get("display",edition["fund"])}で流出、価格は下がらず'
            elif signal=='inflow_resistance':
                key_line=f'{edition.get("display",edition["fund"])}で流入、価格は上がらず'
            fit(draw,(pad,91),key_line,active_width,44,bold=True)
            amount=amount_ja(edition['amount'],rounded=True)
            if av:
                fit(draw,(pad,150),f'約{amount}',active_width,42,fill=color,bold=True)
                x1,y1=pad,222
            else:
                sw=active_width*.47
                fit(draw,(pad,149),f'約{amount}',sw,37,fill=color,bold=True)
                x1,y1=pad,216
            fx=edition['yen']
            if fx:
                rounded=int(abs(fx['value'])/1e8+.5)
                hint(draw,x1,y1,active_width if av else sw,f'約{rounded:,}億円  ·  {day_ja(fx["date"])}の参考為替')
            if av and (base:=edition['baseline']) and base['ratio'] is not None:
                summary=f'普段の約{base["ratio"]:.0f}倍'
                now=edition.get('structure',{}).get('returns',{}).get(edition['fund'])
                if now:
                    summary+=f'  ·  同日総収益 {rate_ja(now["pp"])}'
                fit(draw,(pad,253),summary,active_width,20,fill=AMBER,bold=True)
        else:
            fit(draw,(pad,91),edition.get("display",f'{edition["fund"]}（{edition["name"]}）'),active_width,42,bold=True)

        stepY=661 if av else 416
        draw.line((pad,stepY,pad+active_width,stepY),fill='#2c405b',width=2)
        for i in range(len(story)):
            px=pad+active_width*i/(len(story)-1)
            selected=i==steps[chapter.key]
            r=4 if selected else 2
            draw.ellipse((px-r,stepY-r,px+r,stepY+r),fill=CYAN if selected else '#527088')
        foot_y=height-65 if av else 493
        credit='ETFIQ推定'
        if chapter.key=='companies':
            credit='関連企業  N-PORT保有明細'
        elif chapter.key=='history':
            credit='価格推移  ETFIQの総収益指数'
        fit(draw,(pad,foot_y),f'{edition["date"]}  ·  {credit}  ·  etfiq.com/funds/{edition["fund"].lower()}',
            active_width,13,fill=MUTED)
        fit(draw,(pad,foot_y+23),'音声 Kokoro-82M / hexgrad · Apache 2.0  ·  予備 Mei / MMDAgent · CC BY 3.0',
            active_width,10,fill=MUTED)
        return im

    def render(chapter, stamp, focus, caption):
        im=plate(chapter).copy()
        draw=ImageDraw.Draw(im)
        if chapter.key=='finding':
            pos=(area_x,area_y,active_width,area_h) if av else (width*.52,163,width*.44,211)
            flow_graph(draw,pos,edition,focus,stamp,peer=False)
            if not av:
                base=edition['baseline']
                now=edition.get('structure',{}).get('returns',{}).get(edition['fund'])
                if now:
                    label_value(draw,(pad,259,width*.43,95),'同日の総収益  ·  分配金込み',
                                rate_ja(now['pp']),color=CYAN if now['pp']>0 else CORAL,active=True,size=36)
                elif base and base['ratio'] is not None:
                    label_value(draw,(pad,259,width*.43,95),'普段の資金変動額と比較',
                                f'約{base["ratio"]:.0f}倍',color=color,active=True,size=36)
                else:
                    label_value(draw,(pad,259,width*.43,95),'ファンド資産に対する割合',
                                rate_ja(edition['rate']),color=color,active=True,size=36)
        elif chapter.key=='flow':
            flow_graph(draw,area,edition,focus,stamp,peer=any(beat.focus=='peer' for beat in chapter.beats))
        elif chapter.key=='baseline':
            if focus=='price_now':
                price_comparison(draw,area,edition)
            else:
                baseline_graph(draw,area,edition,focus,stamp)
        elif chapter.key=='companies':
            company_graph(draw,area,edition,chapter,focus,stamp)
        elif chapter.key=='history':
            history_graph(draw,area,edition,focus,stamp)
        else:
            watch_graph(draw,area,edition,focus)
            hint(draw,pad,(641 if av else 388),active_width,'次の観測で確認する項目  ·  売買条件は研究中')

        if caption:
            y=691 if av else 432
            h=65 if av else 56
            draw.rounded_rectangle((pad,y,pad+active_width,y+h),radius=7,fill='#0a1425',outline='#2b4260')
            for index,line in enumerate(caption):
                fit(draw,(pad+11,y+3+(27 if av else 24)*index),line,active_width-22,19 if av else 19,
                    bold=True)
        return im

    return render
