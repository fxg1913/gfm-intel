import hashlib, json, re, shutil
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urlencode, parse_qsl
from concurrent.futures import ThreadPoolExecutor
import requests, yaml, feedparser
from PIL import Image, ImageDraw

cfg=yaml.safe_load(Path('sources.yaml').read_text())
tz=timezone(timedelta(hours=8))
now=datetime.now(tz).replace(microsecond=0)
start=now-timedelta(days=7)
cache=Path('history.json')
items=json.loads(cache.read_text()) if cache.exists() else {}
urls={v['url']:k for k,v in items.items()}
rules={'厂商':'华为|科华|特斯拉|阳光电源|特变电工|远景|亿纬锂能|南瑞|宁德时代|huawei|tesla|sungrow|kehua|launches|发布',
'SST':'固态变压器|SST|solid.state transformer','AIDC':'AIDC|数据中心|data cent',
'微网/离网':'微电?网|离网|孤岛|microgrid|island|off.grid','黑启动':'黑启动|black.?start',
'认证':'认证|获证|证书|续证|certif|TÜV|TUV','标准':r'标准|VDE|FNN|IEC|\bUL\b|47968|48211|47655|grid code',
'论文/专利':'专利|patent','控制软件':'构网|跟网|控制|软件|GFM|GFL|grid.forming|control|firmware',
'状态机':'黑启动|切换|孤岛|island|transition|black.?start','保护':'保护|故障穿越|限流|短路|fault|ride.through|protection',
'认证限值':'阈值|限值|threshold|permissible'}
risks={'状态机':'复核启动、切换和超时回退条件','保护':'检查限流优先级与保护时序','控制软件':'复核弱网稳定性及控制模式','认证':'核验机型、证书编号和签发日期','标准':'核对适用版本及测试窗口','SST':'验证级间功率协调','AIDC':'复测负载阶跃与母线波动'}

def fetch(pair):
    name,url=pair
    try:
        r=requests.get(url,timeout=20,headers={'User-Agent':'GFM-Intel/1.0'})
        r.raise_for_status()
        if name in cfg['journals']:
            for x in r.json()['message']['items']:
                dates=[x[k]['date-parts'][0] for k in ('published-online','published-print','published') if k in x]
                d=min(dates,default=[])
                yield name,(x.get('title') or [''])[0],x['URL'],datetime(*d).isoformat() if len(d)==3 else '',x.get('abstract','')
        else:
            for e in feedparser.parse(r.content).entries:
                yield name,e.get('title',''),e.get('link',''),e.get('published',''),e.get('summary','')
    except Exception as ex:
        print(name,type(ex).__name__)

def parse(raw):
    try:
        try:
            d=datetime.fromisoformat(raw.replace('Z','+00:00'))
        except ValueError:
            d=parsedate_to_datetime(raw)
        return (d if d.tzinfo else d.replace(tzinfo=tz)).astimezone(tz).isoformat()
    except Exception:
        return ''

def add(name,title,url,raw,body):
    if name in cfg['news']:
        title,_,media=title.rpartition(' - ') if ' - ' in title else (title,'','')
        if name=='专利' and '专利' not in title:
            return
        if name=='规范' and not re.search(rules['认证']+'|'+rules['标准'],title,re.I):
            return
        name='新闻线索 · '+(media or name)
        body=''
    body=' '.join(re.sub('<[^>]+>',' ',body).split())
    title=' '.join(title.split())
    text=title+' '+body
    if not title or not re.search(cfg['include'],text,re.I) or re.search(cfg['exclude'],title,re.I):
        return
    p=urlsplit(url)
    if p.scheme not in ('https','http') or not p.hostname or p.username:
        return
    q=sorted((k,v) for k,v in parse_qsl(p.query) if not k.lower().startswith(('utm_','gclid','fbclid')))
    url=urlunsplit((p.scheme,p.netloc.lower(),p.path.rstrip('/'),urlencode(q),''))
    key=urls.get(url,hashlib.sha256(re.sub(r'\W','',title.casefold()).encode()).hexdigest())
    pub=parse(raw)
    if key in items and (not pub or (items[key]['date'] and items[key]['date']<=pub)):
        return
    tags=[k for k,v in rules.items() if re.search(v,text,re.I)]
    if name in cfg['journals'] or name=='arXiv':
        tags=list(dict.fromkeys(['论文/专利']+tags))
    cert=''
    if '认证' in tags:
        cert='legacy'
        if pub[:4]==str(now.year) and not any(int(y)<now.year for y in re.findall(r'(?<!\d)20\d\d(?!\d)',text)):
            if re.search('续证|换证|再认证|renewed|recertified',text,re.I):
                cert='renewal'
            elif re.search('获证|获.{0,35}(认证|证书)|通过.{0,30}认证|receives?.{0,35}certif|has been certified',text,re.I):
                cert='new_cert'
    impact='、'.join(v for k,v in risks.items() if k in tags) or '待核实对 PCS 控制的直接影响'
    items[key]=dict(id=key,title=title,url=url,date=pub,source=name,tags=tags,cert=cert,
        summary=re.split(r'(?<=[。！？])|(?<=\.)\s',body)[0][:220] or title,impact=impact)
    urls[url]=key

sources=dict(cfg['rss'])
for name,q in cfg['news'].items():
    sources[name]='https://news.google.com/rss/search?'+urlencode(dict(q=q+' when:7d',hl='zh-CN',gl='CN',ceid='CN:zh-Hans'))
for name,issn in cfg['journals'].items():
    sources[name]=f'https://api.crossref.org/journals/{issn}/works?filter=from-pub-date:{start.date()},until-pub-date:{now.date()}&rows=100'
with ThreadPoolExecutor(4) as pool:
    for batch in pool.map(lambda p:list(fetch(p)),sources.items()):
        for row in batch:
            add(*row)
if not items:
    raise SystemExit('No data')
for x in items.values():
    if x['cert'] and x['date'][:4]!=str(now.year):
        x['cert']='legacy'
    x['legacy']=not start.isoformat()<=x['date']<=now.isoformat() or x['cert']=='legacy'
cache.write_text(json.dumps(items,ensure_ascii=False))
out=Path('public')
out.mkdir(exist_ok=True)
rows=sorted(items.values(),key=lambda x:x['date'],reverse=True)
fresh=[x for x in rows if not x['legacy']]
report='GFM_控制软件技术情报周报_Gemni_'+str(now.date())+'.md'
lines=['# 构网控制软件技术情报周报','## 总述',f'近七天 {len(fresh)} 条。新闻时间取自订阅源，证书状态待核。']
for title,group in [('厂商与认证核验',[x for x in fresh if x['cert'] or '厂商' in x['tags']]),('论文与专利',[x for x in fresh if '论文/专利' in x['tags']]),('工程化风险与软件影响点（推断）',fresh)]:
    lines+=['','## '+title,'','|日期|原文|状态或工程建议|','|---|---|---|']
    for x in group:
        label=re.sub(r'[<>\[\]|]',' ',x['title'])
        note=x['impact'] if title.startswith('工程') else x['cert'] or x['source']
        lines.append(f"|{x['date'][:10]}|[{label}](<{x['url']}>)|{note}|")
lines+=['',chr(96)*3+'mermaid','flowchart TD',' A[原文核验] --> B[软件影响分析] --> C[CHIL 回归]',chr(96)*3]
(out/report).write_text('\n'.join(lines))
(out/'feed.json').write_text(json.dumps(dict(time=now.isoformat(),report=report,items=rows[:3000]),ensure_ascii=False))
for f in ['index.html','manifest.webmanifest','sw.js']:
    shutil.copy(f,out/f)
for n in (192,512):
    im=Image.new('RGB',(n,n),'#103638')
    ImageDraw.Draw(im).line([(int(a*n/100),int(b*n/100)) for a,b in [(12,54),(30,54),(41,25),(57,75),(68,46),(88,46)]],fill='#7fdfbe',width=n//16)
    im.save(out/f'{n}.png')
print(len(fresh),'fresh')
