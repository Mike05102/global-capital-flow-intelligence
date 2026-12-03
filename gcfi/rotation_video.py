"""Render the same three source-backed scenes as a portable bilingual MP4."""
import argparse
from hashlib import sha256
import json

from pathlib import Path
from subprocess import Popen, run, CalledProcessError

from PIL import Image, ImageDraw, ImageFont

from gcfi.data import download
from gcfi.distribution import PUBLIC, write_json
from gcfi.rotation import FILE
from gcfi.rotation_site import NAMES, money

WIDTH, HEIGHT, FPS = 1920, 1080, 30
HOLD = 8
FORMAT = 'gcfi-rotation-motion-v1'
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
MANIFEST = 'media/flow-overview.json'


def select(board):
    assets=next((row for row in board['assets'] if row['key']=='etf-week'),None)
    assets=assets or next(row for row in board['assets'] if row['key']=='etf-day')
    region=next((row for row in board['regional'] if row['key']=='jp-region'),None)
    region=region or next(row for row in board['regional'] if row['view']=='routes')
    keys=('key','day','start','currency','source')
    a={key:assets.get(key) for key in keys}
    a['rows']=[{key:row[key] for key in ('ja','en','value')} for row in assets['rows'][:6]]
    r={key:region.get(key) for key in keys}
    r['rows']=[{key:row[key] for key in ('from','to','value')} for row in region['rows'] if row['value']][:4]
    leaders=[row[:3]+[row[5]] for row in board['leaders']]
    return a,r,[row for row in leaders if row[2]>0][:3]+[row for row in leaders if row[2]<0][:3],board['etf_date']


def render(lang, selected, path):
    ja=lang=='ja'
    t=lambda j,e:j if ja else e
    i=0 if ja else 1
    assets,region,funds,fund_day=selected
    fonts={size:ImageFont.truetype(FONT,size,index=0) for size in (37,46,54,67,78)}
    background=Image.new('RGB',(WIDTH,HEIGHT),'#0b1828')
    base=ImageDraw.Draw(background)
    for x in range(110,WIDTH-100,114):
        base.line((x,215,x,990),fill='#172c40',width=2)
    for y in range(215,991,112):
        base.line((110,y,1810,y),fill='#172c40',width=2)
    base.text((119,69),'GCFI',font=fonts[46],fill='#8be9c4')
    descriptions=[
        (t('どの資産にお金が集まった？','Where did money flow?'),
         (assets['start']+' – ' if assets['start']!=assets['day'] else '')+assets['day']+' · '+t('米国上場ETFの推定','U.S.-listed ETF estimates'),
         t('同期間の増減を比較 · 資産間の移動経路は未確認','Flows compared over the same period. Transfers between assets are unverified.')),
        (t('相手先が分かる証券取引','Securities flows with reported partners'),
         region['day']+' · '+region['source'],
         t('純売りは反転して表示 · 公表上の相手先と純額','Net selling reverses the arrow. Figures reflect reported geography.')),
        (t('お金が集まった・離れたファンド','The leading fund inflows and outflows'),
         fund_day+' · '+t('米国上場ETFの推定','U.S.-listed ETF estimates'),
         t('ETFIQ · 発行済み口数の変化などから推定','ETFIQ · Estimates based on changes in outstanding shares and other inputs.')),
    ]
    def text(draw, xy, value, size, fill='#edf6ff', anchor=None):
        draw.text(xy,str(value),font=fonts[size],fill=fill,anchor=anchor)

    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{WIDTH}x{HEIGHT}',
          '-framerate',str(FPS),'-i','-','-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-preset','veryfast',
          '-crf','26','-movflags','+faststart',str(path)]
    with Popen(args,stdin=-1) as encoder:
        for scene,(heading,stamp,footer) in enumerate(descriptions):
            backdrop=background.copy()
            fixed=ImageDraw.Draw(backdrop)
            text(fixed,(115,131),heading,67)
            text(fixed,(119,229),stamp,37,'#aec7d8')
            text(fixed,(119,1001),footer,37,'#b5cfe0')
            for frame in range(HOLD*FPS):
                image=backdrop.copy()
                draw=ImageDraw.Draw(image)
                elapsed=frame/FPS
                entrance=min(1,elapsed/.65)
                if scene==1:
                    rows=region['rows']
                    scale=max((abs(r['value']) for r in rows),default=1) or 1
                    for j,row in enumerate(rows):
                        y=355+144*j
                        amount=abs(row['value'])
                        strength=amount/scale
                        color='#80e6b3' if row['value']>0 else '#ff98a8'
                        labels=[NAMES.get(row[key],(row[key],row[key]))[i] for key in ('from','to')]
                        text(draw,(121,y-29),labels[0],46)
                        text(draw,(1380,y-29),labels[1],46)
                        text(draw,(1790,y+26),money(amount,region['currency'],ja),37,color,'ra')
                        draw.line((440,y,1340,y),fill=color,width=int(3+12*strength))
                        draw.line((1317,y-15,1341,y,1317,y+15),fill=color,width=5)
                        for k in range(7):
                            x=444+887*((elapsed*(.24+.38*strength)+k/7)%1)
                            rad=4+4*strength
                            draw.ellipse((x-rad,y-rad,x+rad,y+rad),fill='#e0ffef' if row['value']>0 else '#ffe2e8')
                else:
                    if scene==0:
                        marks=[(r['ja'] if ja else r['en'],r['value']) for r in assets['rows']]
                    else:
                        marks=[(f'{r[0]} · {r[3] or r[0]}' if ja else f'{r[0]} · {r[1]}',r[2]) for r in funds]
                    scale=max(abs(v) for _,v in marks) or 1
                    for j,(name,value) in enumerate(marks):
                        y=318+108*j
                        color='#80e6b3' if value>0 else '#ff98a8'
                        while fonts[37].getlength(name)>840:
                            name=name[:-2]+'…'
                        text(draw,(125,y),name,37)
                        text(draw,(1790,y),('+' if value>0 else '−')+money(value,'USD',ja),37,color,'ra')
                        x=960+750*entrance*value/scale
                        draw.rounded_rectangle((min(x,960),y+46,max(x,960),y+65),8,fill=color)
                        draw.line((960,y+40,960,y+72),fill='#c0d2df',width=2)
                draw.rectangle((120,963,120+1680*(scene*HOLD+elapsed)/(3*HOLD),968),fill='#75d8ca')
                encoder.stdin.write(image.tobytes())
        encoder.stdin.close()
        if (status:=encoder.wait()):
            raise CalledProcessError(status,args)


def build(output):
    payload=json.loads((output/FILE).read_bytes())
    selection=select(payload)
    fingerprint=sha256(json.dumps([FORMAT,selection],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    cached={}
    try:
        data,_=download(PUBLIC+MANIFEST,timeout=8,max_attempts=1)
        archive=json.loads(data)
        if archive.get('fingerprint')==fingerprint:
            for lang in ('ja','en'):
                file=f'media/flow-overview-{lang}.mp4'
                content,_=download(PUBLIC+file,timeout=10,max_attempts=1)
                if archive['files'][lang]['sha256']==sha256(content).hexdigest() and b'ftyp' in content[:64]:
                    cached[lang]=content
    except (OSError,ValueError,KeyError) as error:
        print(f'Overview video is being generated: {error}',flush=True)
    (output/'media').mkdir(exist_ok=True)
    files={}
    for lang in ('ja','en'):
        file=f'media/flow-overview-{lang}.mp4'
        path=output/file
        if lang in cached:
            path.write_bytes(cached[lang])
        else:
            render(lang,selection,path)
        data=path.read_bytes()
        files[lang]={'path':file,'bytes':len(data),'sha256':sha256(data).hexdigest()}
    write_json(output/MANIFEST,{'fingerprint':fingerprint,'format':FORMAT,'duration':3*HOLD,'fps':FPS,
                                'width':WIDTH,'height':HEIGHT,'files':files})


def retain(output):
    raw, _ = download(PUBLIC + MANIFEST, timeout=10, max_attempts=2)
    manifest = json.loads(raw)
    for lang in ('ja', 'en'):
        path = f'media/flow-overview-{lang}.mp4'
        record = manifest['files'][lang]
        body, _ = download(PUBLIC + path, timeout=15, max_attempts=2)
        if (path != record['path'] or len(body) != record['bytes']
                or sha256(body).hexdigest() != record['sha256'] or b'ftyp' not in body[:64]):
            raise ValueError(f'Published overview media failed validation: {lang}')
        (output/path).write_bytes(body)
    (output/MANIFEST).write_bytes(raw)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--published', action='store_true')
    args = parser.parse_args()
    (retain if args.published else build)(args.output)
