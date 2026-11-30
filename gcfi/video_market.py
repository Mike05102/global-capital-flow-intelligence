"""A market-first animated edition of the ETF dashboard."""
from math import sqrt
import re

from PIL import ImageDraw

from gcfi.video_evidence import amount_ja
from gcfi.video_scene import (AMBER, CORAL, CYAN, MUTED, WHITE, backdrop, box, dim, ease, fit,
                              glow_path, hint)
from gcfi.video_story import Beat, Chapter, day_ja

SCENES = ('market', 'map', 'regions', 'sectors', 'themes', 'funds', 'history')
SHORT_SCENES = ('market', 'map', 'sectors', 'funds', 'follow')
SUBJECT = '米国上場ETF市場'
READINGS = {'SPY':'エス・ピー・ワイ','EFA':'イー・エフ・エー','QQQ':'キュー・キュー・キュー','SOXX':'ソックス',
            'SGOV':'エス・ガブ','TLT':'ティー・エル・ティー','IVV':'アイ・ブイ・ブイ','IHI':'アイ・エイチ・アイ'}


def display(value):
    return '欠測' if value is None else amount_ja(value, rounded=True, signed=True)


def spoken(value):
    if value is None:
        return '欠測'
    magnitude=abs(value)
    if magnitude>=500_000_000:
        money=f'{round(magnitude/100_000_000)}億ドル'
    else:
        money=amount_ja(value, rounded=True, spoken=True)

    def kanji(match):
        count = int(match[0])
        if not count:
            return 'ゼロ'
        if count >= 10000:
            return match[0]
        parts = []
        for power, unit in ((1000,'千'),(100,'百'),(10,'十'),(1,'')):
            digit,count=divmod(count,power)
            if digit:
                parts.append(('一二三四五六七八九'[digit-1] if digit>1 or power==1 else '')+unit)
        return ''.join(parts)

    return re.sub(r'\d+',kanji,money)


def movement(value):
    return '純流入' if value > 0 else '純流出' if value < 0 else '収支均衡'


def plain_direction(value):
    return '入りました' if value>0 else '出ました'


def change_spoken(value):
    return f'約{spoken(value)}'+('増加' if value>0 else '減少') if value else 'ゼロ'


def sections(edition, *, detailed):
    net = edition['net']
    opening = (f'米国の上場ファンドでは、差し引き約{spoken(net)}分のお金が{plain_direction(net)}。'
               if net else '米国の上場ファンドでは、出入りした資金が同額でした。')
    first = [Beat('headline',f'米国上場ETFの推定純流入は{display(net)}。',opening)]
    paths = [Beat('arrows','緑の粒子は流入、赤は流出。中心は仮想資金プールです。',
                  '緑の粒は、お金が入る動き。赤の粒は、お金が出る動きです。')]
    regions = edition['groups']['region_ja']
    sectors = edition['groups']['sector_ja']

    def compare(items, topic):
        if not items:
            return [Beat(topic,f'{topic}の分類を確認できたデータはありません。')]
        lead = items[0]
        name = lead['name']
        value=lead['net']
        sound=f'約{spoken(value)}分のお金が{plain_direction(value)}。' if value else '出入りしたお金が同額でした。'
        label='人工知能' if name=='AI' else name.replace('AI','エーアイ')
        items_text = [Beat(topic,f'{name}の推定純流入は{display(value)}。',f'{label}では、{sound}')]
        if detailed:
            items_text.append(Beat(topic,f'{name}の流入側は{display(lead["in"])}、流出側は{display(lead["out"])}です。',
                                   f'この分類の流入側は約{spoken(lead["in"])}。流出側は約{spoken(lead["out"])}でした。'))
            if len(items)>1:
                second = items[1]
                items_text.append(Beat(topic,f'{second["name"]}の推定純流入は{display(second["net"])}でした。'))
        return items_text

    focus = edition['focus']
    code = focus['ticker']
    flow=focus['flow']
    name=READINGS.get(code,'このファンド')
    sound=(f'{name}では、約{spoken(flow)}分のお金が{plain_direction(flow)}。'
           if flow else f'{name}では、出入りしたお金が同額でした。')
    funds = [Beat('rank',f'{focus["name"]}の推定純流入は{display(flow)}。',sound)]
    period=edition.get('period_example')
    if period:
        values=period['values']
        text='、'.join(f'{week}週間は{movement(values[week])}' for week in ('1','4','13'))
        sides={}
        for week,word in (('1','一週間'),('4','四週間'),('13','十三週間')):
            phrase=plain_direction(values[week]) if values[week] else '出入りが同額でした'
            sides.setdefault(phrase,[]).append(word)
        reading='。'.join('と'.join(words)+'では'+phrase for phrase,words in sides.items())+'。'
        history=[Beat('windows',f'{period["name"]}の累積。{text}です。',reading)]
    else:
        history=[Beat('trend','収録日の推定純流入を比較。対象ファンド数は日によって変わります。')]
    if detailed:
        first[0]=Beat('headline',first[0].caption,opening)
        first.extend((
            Beat('headline',f'{day_ja(edition["date"])}のデータは{edition["coverage"]:,}ファンドを集計しました。',
                 f'{day_ja(edition["date"])}、推定額のある{edition["coverage"]}ファンドを集計しました。'),
            Beat('headline',f'流入側は{display(edition["gross_in"])}、流出側は{display(edition["gross_out"])}です。',
                 f'流入側だけでは約{spoken(edition["gross_in"])}。流出側は約{spoken(edition["gross_out"])}でした。'),
        ))
        paths.extend((
            Beat('arrows','塗り円は起点純資産の概算。色付きの輪がフローを表します。'),
            Beat('arrows','ファンドどうしの直接の移動経路は確認できません。'),
        ))
        if focus['before'] is not None:
            funds.append(Beat('rank',f'{focus["name"]}の前回は{display(focus["before"])}でした。',
                              f'同じファンドの前回は、約{spoken(focus["before"])}の{movement(focus["before"])}でした。'))
            funds.append(Beat('rank',f'前回との差は{display(focus["change"])}です。',
                              f'同じファンドでは、前回から{change_spoken(focus["change"])}でした。'))
        if edition['change'] is not None:
            history.append(Beat('trend',f'両日に値がある{edition["change_n"]:,}本の合計差は{display(edition["change"])}です。',
                                f'前回と今回で比較できるファンドをそろえると、合計は{change_spoken(edition["change"])}でした。'))
        if period:
            history.extend(Beat('windows',f'{week}週間の累積は{display(values[week])}。',f'この期間は、約{spoken(values[week])}の{movement(values[week])}でした。')
                           for week in ('1','4','13'))
        history.append(Beat('trend','起点純資産の変化と、設定・解約によるフローを分けて確認します。'))
    return (Chapter('market','市場全体',tuple(first)),Chapter('map','資金の向き',tuple(paths)),
            Chapter('regions','投資対象地域',tuple(compare(regions,'地域'))),
            Chapter('sectors','産業セクター',tuple(compare(sectors,'産業'))),
            Chapter('themes','投資テーマ',tuple(compare(edition['groups']['segment_ja'],'テーマ'))),
            Chapter('funds','ファンド比較',tuple(funds)),Chapter('history','期間ごとの資金移動',tuple(history)))


def short_sections(edition):
    normal={section.key:section for section in sections(edition,detailed=False)}
    return tuple(normal[key] for key in SHORT_SCENES[:-1]) + (
        Chapter('follow','世界の資金フローを無料で確認',(Beat('follow','GCFIで検索 · プロフィールにURL掲載',
                                                              'ジーシーエフアイで検索。リンクはプロフィールにあります。'),)),)


def nodes_for(edition, area, narrow):
    x,y,w,h=area
    columns=(.12,.31,.69,.88) if narrow else (.09,.27,.73,.91)
    sides=edition['cohort']['out'],edition['cohort']['in']
    return [(ticker,x+w*left,y+h*(i+.57)/5.1) for col,left in enumerate(columns)
            for i,ticker in enumerate(sides[col//2][(col%2)*5:(col%2+1)*5])]


def asset_circle(draw,x,y,radius,outline,fill=None,width=1):
    draw.ellipse((x-radius,y-radius,x+radius,y+radius),outline=outline,fill=fill,width=width)


def renderer(width,height,edition,story):
    narrow=height>width
    pad=25 if narrow else 33
    available=width-pad*2
    map_area=(pad,177 if narrow else 125,available,375 if narrow else 250)
    net_nodes=nodes_for(edition,map_area,narrow)
    tape=edition['tape']
    flow_scale=max(1,*(abs(entry['flow'] or 0) for slot in tape for entry in slot['funds'].values()))
    asset_scale=max(1,*(entry['aum'][0] for slot in tape for entry in slot['funds'].values() if entry['aum']))
    captions_at=height-(134 if narrow else 78)
    short=len(story[0].beats)==1

    def network(draw,at,elapsed,play):
        if play and len(tape)>1:
            position=min(len(tape)-1,elapsed*(1.28 if short else .52))
            i=min(int(position),len(tape)-1)
            previous,today=tape[max(0,i-1)],tape[i]
            step=ease((position-i)*2.6)
        else:
            previous,today=tape[-2] if len(tape)>1 else tape[-1],tape[-1]
            step=ease(elapsed*.9)
        x,y,w,h=map_area
        pool=(x+w/2,y+h*.54)
        for line in range(8):
            yy=y+h*line/7
            draw.line((x,yy,x+w,yy),fill='#152840',width=1)
        labels = []
        for j,(ticker,px,py) in enumerate(net_nodes):
            now=today['funds'][ticker]
            old=previous['funds'][ticker]
            fund=now['flow']
            color=CYAN if (fund or 0)>0 else CORAL if (fund or 0)<0 else MUTED
            strength=abs(fund or 0)/flow_scale
            if fund:
                edge=(px,py)
                start,end=(pool,edge) if fund>0 else (edge,pool)
                bend=(px+pool[0])/2
                glow_path(draw,(start,(bend,start[1]),(bend,end[1]),end),color,at+j*.137,
                          weight=.15+strength*2.4,dashed=True)
            if now['aum']:
                base=now['aum'][0]
                if old['aum']:
                    base=old['aum'][0]+(base-old['aum'][0])*step
                limit=20 if narrow else 26
                r=limit*sqrt(base/asset_scale)
                outer=r
                asset_circle(draw,px,py,max(.6,r),'#7291aa','#112b40')
                if fund:
                    q=limit*sqrt(max(0,base+fund*step)/asset_scale)
                    outer=max(r,q+4)
                    for bump in (4,2):
                        asset_circle(draw,px,py,max(.6,q+bump),dim(color,.30),width=1)
                    asset_circle(draw,px,py,max(.6,q),color,width=2)
            else:
                asset_circle(draw,px,py,2,color,color)
                outer=2
            if not narrow or j%5 in {0,2,4}:
                font_size=11 if narrow else 12
                label_width=77 if narrow else 138
                labels.append((px-label_width/2,py+max(10,outer+2),label_width,font_size,edition['names'][ticker]))
        for tx,ty,label_width,font_size,label in labels:
            draw.rounded_rectangle((tx-3,ty+1,tx+label_width,ty+font_size+6),radius=4,fill='#0c192a')
            fit(draw,(tx,ty),label,label_width-3,font_size,fill=WHITE,bold=True)
        box(draw,(pool[0]-49,pool[1]-11,pool[0]+49,pool[1]+14),True)
        hint(draw,pool[0]-41,pool[1]-8,85,'仮想資金プール')
        hint(draw,x,y+h+12,w,f'{today["date"]} · 推定純流入 {display(today["net"])} · 色輪は流出入の演出')

    def group_table(draw,dimension,y,width_span):
        rows=edition['groups'][dimension]
        if not rows:
            hint(draw,pad,y,width_span,'分類確認済みの公表値は欠測')
            return
        max_value=max(1,*(abs(row['net']) for row in rows))
        left=width_span*.43
        hint(draw,pad,y,width_span,'推定純流入 · 流入側 / 流出側はファンド別に集計')
        for i,row in enumerate(rows[:4]):
            yy=y+30+i*(65 if narrow else 60)
            box(draw,(pad,yy,pad+width_span,yy+(56 if narrow else 52)),i==0)
            fit(draw,(pad+11,yy+6),row['name'],left,19 if narrow else 22,fill=WHITE,bold=True)
            value=row['net']
            color=CORAL if value<0 else CYAN
            fit(draw,(pad+left+9,yy+6),display(value),width_span-left-20,21,fill=color,bold=True)
            hint(draw,pad+11,yy+(34 if narrow else 30),width_span-20,
                 f'流入 {display(row["in"])}  ／  流出 {display(row["out"])}')
            bar_width=(width_span-22)*abs(value)/max_value
            draw.line((pad+11,yy+(54 if narrow else 50),pad+11+bar_width,yy+(54 if narrow else 50)),
                      fill=dim(color,.65),width=2)

    def spotlight(draw,dimension,at,elapsed):
        groups=edition['groups'][dimension]
        if not groups:
            return
        group=groups[0]['name']
        items=tape[-1]['funds']
        active=[ticker for ticker in items if edition['classification'].get(ticker,{}).get(dimension)==group
                and items[ticker]['flow']]
        active.sort(key=lambda ticker:-abs(items[ticker]['flow']))
        active=active[:5]
        if not active:
            return
        x,y,w,h=(pad,436,available,190) if narrow else (pad+available*.62,118,available*.38,275)
        box(draw,(x,y,x+w,y+h),True)
        fit(draw,(x+12,y+8),f'{group} · 代表ファンド',w-24,18,bold=True)
        cx=x+w*.22
        cy=y+h*.56
        for i,ticker in enumerate(active):
            row=items[ticker]
            value=row['flow']
            color=CYAN if value>0 else CORAL
            ny=y+35+(i+.52)*(h-42)/len(active)
            nx=x+w*(.57+.08*ease(elapsed*.8))
            start,stop=((cx,cy),(nx,ny)) if value>0 else ((nx,ny),(cx,cy))
            midpoint=(cx+nx)/2
            glow_path(draw,(start,(midpoint,start[1]),(midpoint,stop[1]),stop),color,at+i*.18,
                      weight=.15+1.6*abs(value)/flow_scale,dashed=True)
            r=13*sqrt(row['aum'][0]/asset_scale) if row['aum'] else 1.6
            asset_circle(draw,nx,ny,max(.5,r),color,'#183a4f')
            fit(draw,(nx+10,ny-8),edition['names'][ticker],x+w-nx-16,13,fill=WHITE,bold=True)
        hint(draw,x+6,cy-8,w*.37,'仮想プール')

    def funds_table(draw,y):
        rises=edition['leaders']['in']
        falls=edition['leaders']['out']
        rows=sorted((rises[:2]+falls[:2]), key=lambda data:abs(data['flow']),reverse=True)
        for i,row in enumerate(rows):
            yy=y+i*(86 if narrow else 63)
            box(draw,(pad,yy,pad+available,yy+(75 if narrow else 57)),i==0)
            color=CORAL if row['flow']<0 else CYAN
            fit(draw,(pad+12,yy+5),row['name'],available*.57,18 if narrow else 21,bold=True)
            fit(draw,(pad+available*.63,yy+8),display(row['flow']),available*.34,19,fill=color,bold=True)
            hint(draw,pad+12,yy+(36 if narrow else 31),available-24,
                 f'前回 {display(row["before"])}　変化 {display(row["change"])}')
            base=abs(rows[0]['flow'])
            span=(available-25)*abs(row['flow'])/base if base else 0
            draw.line((pad+12,yy+(68 if narrow else 53),pad+12+span,yy+(68 if narrow else 53)),fill=color,width=3)

    def history_chart(draw,y):
        values=[item['net'] for item in tape]
        bounds=[abs(v) for v in values if v is not None]
        bound=max(1,*bounds)
        span=220 if narrow else 147
        zero=y+span/2
        box(draw,(pad,y,pad+available,y+span))
        draw.line((pad+7,zero,pad+available-7,zero),fill='#547089',width=1)
        spacing=available/max(1,len(values))
        for j,value in enumerate(values):
            if value is None:
                continue
            xx=pad+spacing*(j+.5)
            h=abs(value)/bound*(span*.36)
            color=CYAN if value>0 else CORAL
            if not value:
                color=MUTED
            extent=zero-h if value>=0 else zero+h
            draw.rectangle((xx-spacing*.22,min(zero,extent),xx+spacing*.22,max(zero,extent)),fill=color)
            hint(draw,xx-19,y+span-21,40,tape[j]['date'][5:])
        hint(draw,pad,y+span+14,available,'日別の純流入（ETFIQ推定） · 観測対象数は日によって変動')
        if edition['change'] is not None:
            hint(draw,pad,y+span+45,available,
                 f'比較可能 {edition["change_n"]:,} 本 · 前回との差 {display(edition["change"])}')

    def period_bars(draw,y):
        example=edition['period_example']
        box(draw,(pad,y,pad+available,y+221),True)
        fit(draw,(pad+12,y+9),example['name'],available-24,22,bold=True)
        scale=max(1,*map(abs,example['values'].values()))
        origin=pad+available*.51
        for i,key in enumerate(('1','4','13')):
            value=example['values'][key]
            dy=y+44+i*54
            color=CYAN if value>=0 else CORAL
            fit(draw,(pad+12,dy),f'{key}週間',available*.21,18)
            fit(draw,(pad+available*.77,dy),display(value),available*.21,16,fill=color)
            draw.line((origin,dy+23,origin,dy+45), fill=MUTED,width=1)
            right=origin+available*.31*value/scale
            draw.line((origin,dy+33,right,dy+33),fill=color,width=6)

    def render(chapter,at,focus,caption,elapsed):
        image=backdrop(width,height).copy()
        draw=ImageDraw.Draw(image)
        draw.line((pad,22,width-pad,22),fill='#3d778f',width=2)
        fit(draw,(pad,31),'GCFI  /  ETF CAPITAL FLOWS',available,13,fill=CYAN,bold=True)
        fit(draw,(pad,59),chapter.title,available,29 if narrow else 31,bold=True)
        if chapter.key=='market':
            fit(draw,(pad,105 if narrow else 87),f'推定純流入  {display(edition["net"])}',
                available,35 if narrow else 30,fill=CYAN if edition['net']>=0 else CORAL,bold=True)
            network(draw,at,elapsed,False)
            fit(draw,(pad,620 if narrow else 404),f'流入 {display(edition["gross_in"])}  ／  流出 {display(edition["gross_out"])}',
                available,24,fill=WHITE)
        elif chapter.key=='map':
            network(draw,at,elapsed,True)
            fit(draw,(pad,610 if narrow else 400),'塗り円は起点純資産の概算 · 破線は経路の模式図',available,20,fill=AMBER)
        elif chapter.key in {'regions','sectors','themes'}:
            dimension={'regions':'region_ja','sectors':'sector_ja','themes':'segment_ja'}[chapter.key]
            group_table(draw,dimension,130 if narrow else 118,available if narrow else available*.60)
            spotlight(draw,dimension,at,elapsed)
        elif chapter.key=='funds':
            funds_table(draw,132 if narrow else 118)
        elif chapter.key=='follow':
            network(draw,at,elapsed,False)
            box(draw,(pad,400 if narrow else 238,width-pad,526 if narrow else 319),True)
            fit(draw,(pad+16,421 if narrow else 249),'GCFIで検索',available-32,46 if narrow else 39,fill=CYAN,bold=True)
            fit(draw,(pad+16,484 if narrow else 293),'プロフィールにURL掲載',available-32,23 if narrow else 17,fill=WHITE)
        elif focus=='windows' and edition.get('period_example'):
            period_bars(draw,142 if narrow else 129)
        else:
            history_chart(draw,142 if narrow else 129)
        rail=height-(164 if narrow else 94)
        draw.line((pad,rail,width-pad,rail),fill='#38526e',width=2)
        for i,part in enumerate(story):
            key=part.key
            px=pad+available*i/(len(story)-1)
            asset_circle(draw,px,rail,4 if chapter.key==key else 2,CYAN if chapter.key==key else MUTED,
                         CYAN if chapter.key==key else MUTED)
        if caption:
            box(draw,(pad,captions_at,width-pad,captions_at+(83 if narrow else 49)))
            for i,line in enumerate(caption):
                fit(draw,(pad+10,captions_at+6+i*(31 if narrow else 20)),line,
                    available-20,22 if narrow else 18,bold=True)
        hint(draw,pad,height-28,available,f'{edition["date"]} · ETFIQ推定 · etfiq.com/flows/ · 音声 Kokoro-82M Kumo / hexgrad')
        return image

    return render
