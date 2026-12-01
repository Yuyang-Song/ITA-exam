"""Import the explicitly selected Canvas downloads and extract searchable content."""
from pathlib import Path
import hashlib, json, re, shutil, zipfile
import xml.etree.ElementTree as ET
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
DOWNLOADS = Path.home() / 'Downloads'
BASE = 'https://utexas.instructure.com/courses/1450260/modules/items/'
TOPICS = [
('16431176', 'Statista Infographics-AI.docx'),
('16397454', 'Statista Infographics Related to Age.docx'),
('16397466', 'Summarizing_Infographics_for_ITA_Screening.docx'),
('16397460', 'Statista- Overconsumption- How Many People Buy Clothes They Never Wear_.docx'),
('16397461', 'Statista- Clothes Top Second-Hand Purchases in the U.S..docx'),
('16397463', 'Dupes Infographic .docx'),
('16397464', 'Clothes-Durability Infographic.docx'),
('16397465', '28) Wearables.docx'),
('16475387', 'Statista Money Infographics .docx'),
('16483025', 'Statista Infographics Housing .docx'),
('16496207', 'Pets_Animals (Questions, Vocab, Grammar, Statista) (1).docx'),
('16503804', 'Weddings (Conversation, Vocab, Grammar, Statista) (1).docx'),
('16518189', 'Time_Management_Procrastination_GrammarVocabStatista_Handout.docx'),
('16527383', 'Streaming_Statista_ITA_Speaking_Handout.docx'),
('16397490', 'Social Media Infographics .docx'),
('16539910', 'Statista--Teachers and Education .docx'),
('16567116', 'Four Speaking Tasks - Practice #3 (Peer _s and AI Statista).docx'),
('16572863', 'Thanskgiving Infographic .docx'),
]
GRAPHS = '''1) Big Tech Keeps Getting Bigger .docx
3) E-books Still No Match For Printed Books .docx
4) How Loyal Are Smart Phone Users_.docx
6) Instagram-You just don't get it.docx
8) Ready For the Delivery Revolution_ .docx
10) The Countries Banning Plastic Bags .docx
11) The Most and Least Trusted People in the World.docx
15) The Road to One Billion Users.docx
16) The Uneven Covid-19 Rollout.docx
17) The World's Highest and Lowest Tuition Rates .docx
18) US Inflation Hits Cars, Meats, and Lodging .docx
19) What's In The Cloud_ .docx
21) Where Pasta Is Not Always on the Menu.docx
22) Where People Are Most Willing To Donate Blood .docx
23) Where Teacher's Spend the Most Time in the Classroom.docx
25) New Car Owners-Fuel Efficiency.docx
26) Podcasts Rising in Prominence .docx
27) The Countries that Love Coffee-to-go.docx
28) Wearables-1.docx
Countries-Highest Density of Robot Workers-Graph.docx
Family Matters-Graph.docx
Delivery Options_ .docx
English the Global Language .docx
Friendships- Less is more .docx
Four Day Work Week .docx
How the world commutes .docx
Meat and fish remain menus of choice.docx
The rapid rise of TikTok.docx
What can make or break a job posting_.docx
What do you want to be when you grow up_.docx
Why people are quitting their jobs .docx
Workers want to stay put in home office .docx
33) The US Consumption Footprint.docx
34) Electronics Industry Drives Robotics Revenu.docx
35) Thanksgiving in 2023 .docx
36) Gifts For Friends & Family Top Black Friday Lists.docx
37) Wardrobe Overload- Many People Buy Clothes They Never Wear.docx
38) Where Singles' Day Is Making Inroads.docx
39) The Countries Which Have a Sweet Tooth.docx
40) STEM College Degrees Still Male-Dominated.docx
41) How Americans Take Advantage of 'Buy Now, Pay Later'.docx
42) 2022 in demand jobs of next decade.png
43) 2024 work while sick.png
44) 2024 website cookies.png
45) 2024 popular wikepedia articles.png
46) 2024 nobel prize gender.png
47) 2024 common cold remedies.png
48) 2024 chinese tourism.png
49) 2023 world online.png
50) 2023 time spent eating drinking.png
51) 2023 soft drinks markets.png
52) 2023 healthcare.png
53) 2022 World Population.png
54) 2024 Wanted- Most In Demand Jobs Over the Next Decade.docx
55) 2024 What Americans Know About the Internet (1).docx'''.splitlines()

def main():
    items = [(f'topic-{i:02}', mid, name) for i, (mid, name) in enumerate(TOPICS, 1)]
    items += [(f'graph-{i:02}', str(16397495+i), name) for i, name in enumerate(GRAPHS, 1)]
    assert len(items) == 73
    missing = [name for _, _, name in items if not (DOWNLOADS/name).is_file()]
    if missing:
        raise SystemExit(f'Missing downloads: {missing}')
    rows=[]
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    for ident, mid, name in items:
        folder=ROOT/'originals'/('graphs' if ident.startswith('graph') else 'topics')
        folder.mkdir(parents=True, exist_ok=True)
        src=DOWNLOADS/name
        dst=folder/name
        shutil.copy2(src,dst)
        digest=hashlib.sha256(src.read_bytes()).hexdigest()
        assert hashlib.sha256(dst.read_bytes()).hexdigest()==digest
        extracted=ROOT/'extracted'/ident
        extracted.mkdir(parents=True,exist_ok=True)
        paragraphs=[]; images=[]; urls=[]
        if dst.suffix=='.docx':
            with zipfile.ZipFile(dst) as z:
                assert z.testzip() is None
                xml=ET.fromstring(z.read('word/document.xml'))
                for p in xml.findall('.//w:p',ns):
                    line=''.join(t.text or '' for t in p.findall('.//w:t',ns))
                    if line.strip(): paragraphs.append(line)
                for part in z.namelist():
                    if part.startswith('word/media/') and not part.endswith('/'):
                        target=extracted/Path(part).name
                        target.write_bytes(z.read(part))
                        images.append(str(target.relative_to(ROOT)))
                    if part.endswith('.rels'):
                        for rel in ET.fromstring(z.read(part)):
                            if rel.get('TargetMode')=='External' and rel.get('Type','').endswith('/hyperlink'):
                                urls.append(rel.get('Target'))
        else:
            from PIL import Image
            with Image.open(dst) as im: im.verify()
            images.append(str(dst.relative_to(ROOT)))
        urls=sorted(set(urls+re.findall(r'https?://[^\s<>]+','\n'.join(paragraphs))))
        text='\n\n'.join(paragraphs)
        (extracted/'text.txt').write_text(text,encoding='utf-8')
        rows.append(dict(id=ident,source_url=BASE+mid,downloaded_filename=name,
                         original=str(dst.relative_to(ROOT)),text=str((extracted/'text.txt').relative_to(ROOT)),
                         images=images,hyperlinks=urls,bytes=dst.stat().st_size,sha256=digest))
    (ROOT/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# Canvas Statista 资料索引','',
           '来源：ESL 388T / Fall 2026，课程 1450260。收集日期：2026-11-30（America/Chicago）。','',
           '共 73 个模块条目：55 份 Graphs, graphs, graphs! 练习，以及 18 份 Statista、信息图及总结指导资料。原文件名和模块编号可能不同，以本索引的 graph 编号对应课程顺序。','',
           '| 课程顺序 | 原文件 | 提取文字 | 图片数量 | Canvas 来源 |','|---|---|---|---:|---|']
    for row in rows:
        lines.append(f"| {row['id']} | [{row['downloaded_filename']}]({quote(row['original'])}) | [text]({quote(row['text'])}) | {len(row['images'])} | [来源]({row['source_url']}) |")
    (ROOT/'INDEX.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'files':len(rows),'docx':sum(r['original'].endswith('.docx') for r in rows),
                      'png':sum(r['original'].endswith('.png') for r in rows),
                      'images':sum(len(r['images']) for r in rows),'bytes':sum(r['bytes'] for r in rows)},indent=2))

if __name__=='__main__': main()
