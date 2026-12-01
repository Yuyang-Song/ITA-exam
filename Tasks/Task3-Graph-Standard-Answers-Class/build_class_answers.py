#!/usr/bin/env python3
"""Build the complete non-deduplicated classroom collection from reviewed content."""
from pathlib import Path
import importlib.util, json, re, shutil, hashlib, html
from urllib.parse import quote
from PIL import Image
from docx.shared import Inches, Pt, RGBColor
from docx.oxml.ns import qn
from reportlab.platypus import Paragraph, Spacer, PageBreak, NextPageTemplate, Image as PDFImage
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from answer_content import CONTENT

ROOT=Path(__file__).resolve().parent
TASKS=ROOT.parent
CANVAS=TASKS/'Statista-Canvas'
spec=importlib.util.spec_from_file_location('existing_renderer',TASKS/'Task3-Graph-Standard-Answers/build_task3_answers.py')
render=importlib.util.module_from_spec(spec); spec.loader.exec_module(render)
pdf=render.pdf_base

OLD_PHRASES={
1:'in absolute terms｜按绝对量比较｜Amazon added the most revenue in absolute terms.',
2:'a pronounced disparity｜明显差异｜Germany shows a pronounced disparity between printed-book and e-book purchasing shares.',
3:'an age-specific pattern｜特定年龄组模式｜The platform comparison reveals an age-specific pattern.',
4:'policy coverage｜政策覆盖范围｜The map compares policy coverage rather than enforcement outcomes.',
5:'a net balance of opinion｜净意见差｜Net trust represents a net balance of opinion rather than the share expressing trust.',
6:'different adoption trajectories｜不同采用轨迹｜The platforms followed different adoption trajectories on their way to one billion users.',
7:'an uneven regional distribution｜不均的地区分布｜The vaccination percentages reveal an uneven regional distribution.',
8:'conditional comparability｜有条件的可比性｜Fee comparisons require conditional comparability across national systems.',
9:'item-specific price pressures｜特定商品价格压力｜The chart illustrates item-specific price pressures rather than the overall inflation rate.',
10:'variation across product categories｜商品类别间差异｜The pattern shows variation across product categories as well as countries.',
11:'stated willingness｜表达出的意愿｜The bars measure stated willingness rather than completed donations.',
12:'instructional time｜教学时间｜The chart compares instructional time rather than teachers’ entire workload.',
13:'broadly comparable｜大体接近｜Fuel efficiency and safety have broadly comparable selection rates.',
14:'a consistent direction of change｜一致的变化方向｜The countries share a consistent direction of change in weekly podcast listening.',
15:'cross-country variation｜跨国差异｜The chart reveals cross-country variation in coffee-to-go consumption.',
16:'projected market expansion｜预测市场扩张｜The infographic presents projected market expansion across wearable categories.',
17:'normalized by workforce size｜按劳动力规模标准化｜Robot density is normalized by workforce size rather than measured as a national total.',
18:'geographical variation in measured proficiency｜测得熟练度的地域差异｜The map highlights geographical variation in measured English proficiency.',
19:'complementary dimensions｜互补维度｜The two panels describe complementary dimensions of Thanksgiving celebrations.',
20:'stated preference rather than policy adoption｜表达偏好而非政策实施｜The survey describes stated preference rather than policy adoption.',
21:'limited methodological comparability｜方法可比性有限｜The two survey years have limited methodological comparability.',
22:'a heterogeneous modal mix｜多样的交通方式组合｜The countries display a heterogeneous modal mix in commuting.',
23:'a generational gradient｜代际梯度｜The diet percentages display a generational gradient.',
24:'the projected adoption path｜预测采用路径｜Observed growth must be distinguished from the projected adoption path.',
25:'overlapping motivations｜重叠动机｜The responses may reflect overlapping motivations rather than exclusive explanations.',
26:'preferences conditional on remote-work experience｜以远程经验为条件的偏好｜These preferences are conditional on remote-work experience.'}

EXCLUDED={'topic-16-08':'国家名称及国旗对照表：作为 topic-16-07 的读图辅助保留，不是独立统计图。',
          'topic-17-01':'口语对话问题卡：非 T3 数据图，保留为配套材料。',
          'topic-17-02':'对话卡产品封面：非 T3 数据图，保留为配套材料。'}

def load_old():
    text=(TASKS/'Task3-Graph-Standard-Answers/Task3-Graph-26-Model-Answers.master.md').read_text()
    result={}
    for section in re.split(r'(?m)(?=^# \d{2}\. )',text):
        h=re.search(r'^# (\d+)\. (.+)',section)
        if h: result[int(h[1])]=section.strip()
    split_markers={10:'Here,',11:'The survey included',12:'“Compulsory',13:'Because',14:'The horizontal axis',15:'“Coffee-to-go”',16:'Each device category',17:'“Robot density”',18:'Dark blue means'}
    for number, marker in split_markers.items():
        section=result[number]
        section=section.replace('### Steps 2–3 — Layout, units, and terms', '### Step 2 — Layout and organization')
        section=section.replace(marker, '### Step 3 — Units and definitions\n\n'+marker, 1)
        section=section.replace(' ### Step 3', '\n\n### Step 3')
        result[number]=section
    return result

def phrase_section(phrase):
    term,zh,example=phrase.split('｜')
    return ('## 本题学术表达与自然替换\n\n'
            f'- **{term}**：{zh}。\n- 可直接使用：**{example}**\n'
            '- 概括衔接：**Taken together, these figures suggest that ...** 后接本题的数据概括，不能借此添加未经验证的原因。\n'
            '- 比较边界：**This comparison should be interpreted in light of the stated definitions and scope.** 用于定义或范围确实影响结论时。\n'
            '- 练习方法：先用简单句讲清，再用上面的本题句替换一句；每次讲解挑两三个准确的表达即可。\n')

def new_section(key,v,source,image):
    labels=['Title and purpose','Layout and organization','Units and definitions','Specific evidence','Overall pattern and interpretation','Summary']
    fields=['context','layout','terms','evidence','interpretation','closing']
    model='\n\n'.join(f'### Step {i} — {label}\n\n{v[field]}' for i,(label,field) in enumerate(zip(labels,fields),1))
    count=len(re.findall(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)*\b|\b\d+(?:[.,]\d+)*%?\b",' '.join(v[k] for k in fields)))
    return f'''# {key} {v['title']}

> 课堂来源：`{source['downloaded_filename']}`  
> Canvas 条目：{source['source_url']}  
> 原图按课堂条目保留；重复图也有独立答案。示范为非官方学习材料。

![原图]({image})

## 图表事实卡

- 图中主题：{v['title']}
- 范围与来源：{v['context']}
- 图型与图例：{v['layout']}
- 单位和口径：{v['terms']}
- 核心数值及含义：{v['zh']}

## English Model Answer

{model}

**English word count: {count}**

## 中文理解

{v['zh']}

讲解顺序：先交代对象和范围，再解释图型、单位和口径；选两到四个关键数值支持总体规律，最后用一句话概括。英文示范中的解释不能超出本题数据边界。

## 发音与数字提示

- 数字后保留单位；百分比之差用 **percentage points**，人数和金额的差不用百分点。
- 对比句停顿：**The figure for A / is ... / compared with ... for B.** 重读比较对象和数字。
- 原图没有精确标签时沿用示范中的 **about / roughly / approximately**，不要增加虚假的小数精度。
- 本题总结句可分成两个意群练习：{v['closing']}

## 数据边界与核验

- 已目视核对课堂原图的标题、图例及示范中使用的数值；未对每项统计进行外部真实性审计。
- 口径：{v['terms']}
- 解释边界：{v['interpretation']}

{phrase_section(v['phrase'])}
'''

_original_run_font=render.set_run_font
def set_run_font(run,**kwargs):
    _original_run_font(run,**kwargs)
    run.font.name='Arial'
    run._element.rPr.rFonts.set(qn('w:eastAsia'),'STHeiti')
render.set_run_font=set_run_font

# Preserve the existing layout while using installed fonts and a black document title.
_original_config=render.configure_document
def configure(doc,title):
    _original_config(doc,title)
    for name in ['Normal','Title','Heading 1','Heading 2','Heading 3']:
        s=doc.styles[name];s.font.name='Arial'
        s._element.rPr.rFonts.set(qn('w:eastAsia'),'STHeiti')
    doc.styles['Title'].font.color.rgb=RGBColor(0,0,0)
    doc.styles['Title'].font.size=Pt(19)
render.configure_document=configure

# Use deliberate sections for readable Word pages, rather than allowing a chart to fill a page plus a sliver.
def docx_from_parts(md,path,destination,title):
    from docx import Document
    doc=Document();configure(doc,title)
    for line in md.splitlines():
        line=line.strip()
        if not line or line=='---':continue
        im=render.IMAGE_LINE.match(line)
        if im:
            from io import BytesIO
            with Image.open((path.parent/im[2]).resolve()) as raw:
                buf=BytesIO();raw.convert('RGB').save(buf,format='PNG');buf.seek(0)
                scale=min(6.4/raw.width,6.3/raw.height)
                doc.add_picture(buf,width=Inches(raw.width*scale))
            continue
        h=re.match(r'^(#{1,3}) (.+)',line)
        if h:
            level=len(h[1]);label=h[2]
            if label in ['图表事实卡','English Model Answer','中文理解']:
                doc.add_page_break()
            p=doc.add_paragraph(style='Title' if level==1 else f'Heading {level-1}')
            render.add_inline_markdown(p,label)
        elif line.startswith('>'):
            p=doc.add_paragraph(style='Quote');render.add_inline_markdown(p,line[1:].strip())
        elif line.startswith('- '):
            p=doc.add_paragraph(style='List Bullet');render.add_inline_markdown(p,line[2:])
        else:
            p=doc.add_paragraph();render.add_inline_markdown(p,line)
    doc.save(destination)

def make_pdf(items,destination,title):
    story=[Spacer(1,30*mm),Paragraph(title,pdf.STYLES['cover_title']),Spacer(1,8*mm),
           Paragraph('课堂顺序保留重复条目 · 原图 · 六步英文示范 · 中文理解 · 学术表达',pdf.STYLES['cover_subtitle']),
           Spacer(1,12*mm),Paragraph('非官方练习资料。新增示范约 190–240 词；已有示范约 240–340 词。自然语速因人而异，请按课堂时长要求练习。优先清晰、准确，再使用专业表达。',pdf.STYLES['quote']),
           NextPageTemplate('Body'),PageBreak()]
    story.extend(pdf.toc_story())
    for pos,(title,path) in enumerate(items):
        if pos:story.append(PageBreak())
        text=path.read_text()
        # A deliberate page break before each major stage gives consistent, reviewable output.
        segments=re.split(r'(?m)(?=^## (?:图表事实卡|English Model Answer|中文理解)$)',text)
        for i,seg in enumerate(segments):
            if i:story.append(PageBreak())
            flow=render.markdown_pdf_flowables(seg,path)
            # Images need space for the title and provenance block above.
            for f in flow:
                if isinstance(f,PDFImage) and f.drawHeight>160*mm:
                    factor=160*mm/f.drawHeight;f.drawHeight*=factor;f.drawWidth*=factor
            story.extend(flow)
    doc=pdf.GuideDocTemplate(str(destination),guide_title=title,guide_subtitle='Classroom graph practice',
        pagesize=A4,leftMargin=pdf.LEFT,rightMargin=pdf.RIGHT,topMargin=pdf.TOP,bottomMargin=pdf.BOTTOM,title=title,author='ITA practice collection')
    doc.multiBuild(story)

def main():
    source=json.loads((CANVAS/'manifest.json').read_text())
    coverage={r['canvas_id']:r['existing_answer'] for r in json.loads((TASKS/'Task3-Graph-Standard-Answers/Canvas-Graph-Coverage.json').read_text())}
    old=load_old(); outputs={'graphs':[],'topics':[]}; manifest=[];support=[]
    for folder in ['assets','individual','combined','originals','supporting']:(ROOT/folder).mkdir(exist_ok=True)
    for src in source:
        original=CANVAS/src['original']; dest=ROOT/'originals'/src['id']/original.name;dest.parent.mkdir(exist_ok=True);shutil.copy2(original,dest)
        for img in sorted(src['images'],key=lambda p:int(re.search(r'image(\d+)',p)[1]) if re.search(r'image(\d+)',p) else 0):
            key=src['id'] if src['id'].startswith('graph') else src['id']+'-'+f"{int(re.search(r'image(\d+)',img)[1]):02}"
            image_src=CANVAS/img
            if key in EXCLUDED:
                target=ROOT/'supporting'/f'{key}{image_src.suffix}';shutil.copy2(image_src,target)
                support.append(dict(id=key,path=str(target.relative_to(ROOT)),reason=EXCLUDED[key]));continue
            asset=ROOT/'assets'/f'{key}{image_src.suffix}';shutil.copy2(image_src,asset)
            rel=f'../assets/{asset.name}'; oldnum=None
            if key=='topic-08-01':oldnum=16
            elif coverage.get(key):oldnum=coverage[key]['number']
            if oldnum:
                section=old[oldnum];title=re.search(r'^# \d+\. (.+)',section)[1]
                section=re.sub(r'^# \d+\. .+',f'# {key} {title}',section)
                section=section.replace('{{IMAGE}}',f'![原图]({rel})')
                count=render.english_word_count(section);section=section.replace('{{WORD_COUNT}}',str(count))
                section=section.replace('> 原始文件：',f'> Canvas 条目：{src["source_url"]}  \n> 课堂文件：`{src["downloaded_filename"]}`  \n> 已有对应原始文件：')
                section+='\n\n'+phrase_section(OLD_PHRASES[oldnum])
            else:
                v=CONTENT[key];title=v['title'];section=new_section(key,v,src,rel)
                count=int(re.search(r'English word count: (\d+)',section)[1])
            md=ROOT/'individual'/f'{key}.md';md.write_text(section+'\n')
            docx=md.with_suffix('.docx');docx_from_parts(section,md,docx,title)
            group='graphs' if key.startswith('graph') else 'topics';outputs[group].append((title,md))
            manifest.append(dict(id=key,title=title,source_url=src['source_url'],original=str(dest.relative_to(ROOT)),asset=str(asset.relative_to(ROOT)),
                markdown=str(md.relative_to(ROOT)),docx=str(docx.relative_to(ROOT)),english_words=count,adapted_from_existing_answer=oldnum,
                image_sha256=hashlib.sha256(asset.read_bytes()).hexdigest()))
    assert len(outputs['graphs'])==55 and len(outputs['topics'])==48 and len(support)==3
    (ROOT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    (ROOT/'supporting/manifest.json').write_text(json.dumps(support,ensure_ascii=False,indent=2)+'\n')
    for group,items in outputs.items():
        title=f"T3 课堂{'55题主册' if group=='graphs' else '48题主题补充册'}"
        master='\n\n---\n\n'.join(p.read_text().strip() for _,p in items)+'\n'
        (ROOT/f'Task3-Class-{group}.master.md').write_text(master)
        combined=ROOT/'combined'/f'Task3-Class-{group}.zh.md';combined.write_text('# '+title+'\n\n'+master)
        make_pdf(items,combined.with_suffix('.pdf'),title)
    index=['# T3 课堂图表答案索引','','55 道编号题与 48 道主题图表均有独立答案；重复条目保留。另有 3 张非统计图辅助材料及 1 份无图总结指导保留在原件中。','','| 课堂编号 | 题目 | Markdown | Word |','|---|---|---|---|']
    for r in manifest:index.append(f"| {r['id']} | {r['title']} | [答案]({r['markdown']}) | [Word]({r['docx']}) |")
    (ROOT/'INDEX.md').write_text('\n'.join(index)+'\n')
    print('Generated',len(manifest),'answers; main=55, supplement=48; supporting=3')
    print('Word counts',min(r['english_words'] for r in manifest),max(r['english_words'] for r in manifest))
if __name__=='__main__':main()
