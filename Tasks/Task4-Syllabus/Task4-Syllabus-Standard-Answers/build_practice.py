"""Build six fictional syllabus exercises and editable answer documents."""
from pathlib import Path
import json,re
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml.ns import qn
R=Path(__file__).resolve().parent
D=json.loads((R/'practice-data.json').read_text())
LABELS=['Welcome and introduction','Course content and schedule','Contact and office hours','Materials','Grading and important dates','Closing and questions']
INTRO='虚拟 syllabus 练习；课程代码、教材、地点和日程均为编写的练习设定，不是 UT 实际课程安排。姓名和邮箱请替换成自己的信息。'
def newdoc():
 d=Document()
 for border in list(d.styles.element.iter(qn('w:pBdr'))):
  border.getparent().remove(border)
 s=d.sections[0];s.page_width=Inches(8.5);s.page_height=Inches(11)
 s.top_margin=s.bottom_margin=Inches(.55);s.left_margin=s.right_margin=Inches(.65)
 for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','List Bullet']:
  st=d.styles[name];st.font.name='Arial';st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'STHeiti');st.font.color.rgb=RGBColor(0,0,0)
 d.styles['Normal'].font.size=Pt(10.5);d.styles['Normal'].paragraph_format.space_after=Pt(3)
 d.styles['Normal'].paragraph_format.line_spacing=1.0
 for name,size in [('Title',16),('Heading 1',12),('Heading 2',11),('Heading 3',11)]:
  d.styles[name].font.size=Pt(size)
  d.styles[name].paragraph_format.space_before=Pt(5);d.styles[name].paragraph_format.space_after=Pt(3)
 return d

def blocks(x):
 title=x['id']+' '+x['title']
 q=['# '+title,'## 题目 Syllabus',INTRO,'任务：模拟第一堂课，向学生介绍这份大纲。先独立讲 2½–3 分钟，再看参考答案。']+['- '+v for v in x['facts']]+['## 你的准备区','身份 → 内容及上课 → 联系及答疑 → 教材 → 评分日期 → 收尾。','关键词：________________________________________________','易混信息：______________________________________________']
 wc=len(re.findall(r"\b\w+(?:[’'-]\w+)*\b",' '.join(x['parts'])))
 a=['# '+title,'## 六步英文参考答案',f'英文约 {wc} 词。步骤标题不朗读；六步仅是练习组织方式，不是官方分项评分标准。']
 for i,(label,p) in enumerate(zip(LABELS,x['parts']),1):a+=['### Step '+str(i)+' '+label,p]
 n=['# '+title,'## 中文要点与注意事项','练习重点：'+x['focus']]+['- '+v for v in x['notes']]+['## 本题高频句型']+['- '+v for v in x['phrases']]+['## 学生追问与参考应答']
 for question,answer in x['qa']:n+=['Q: '+question,'A: '+answer]
 n+=['## 录音后自查','课程和地点是否正确？比例是否分清 each / together？日期和时间是否准确？有没有添加题目未给的政策？能否只看关键词复述？']
 return [q,a,n],wc

def append(d,lines):
 for line in lines:
  if line.startswith('# '):d.add_paragraph(line[2:],style='Title')
  elif line.startswith('### '):d.add_paragraph(line[4:],style='Heading 2')
  elif line.startswith('## '):d.add_paragraph(line[3:],style='Heading 1')
  elif line.startswith('- '):d.add_paragraph(line[2:],style='List Bullet')
  else:d.add_paragraph(line)
all_doc=newdoc();qdoc=newdoc();notesdoc=newdoc();allmd=[];qmd=[];notesmd=[];manifest=[]
for j,x in enumerate(D):
 pages,wc=blocks(x);doc=newdoc()
 compact=['# '+x['id']+' '+x['title'],
          '虚拟课程练习 · 先讲 2½–3 分钟，再对照答案 · 姓名和邮箱自行替换',
          '## 题目 Syllabus']+x['facts']+['## 参考答案']+x['parts']
 append(doc,compact)
 if j:
  all_doc.add_page_break();qdoc.add_page_break();notesdoc.add_page_break()
 append(all_doc,compact);append(qdoc,pages[0]);append(notesdoc,pages[2])
 qmd.append('\n\n'.join(pages[0]));notesmd.append('\n\n'.join(pages[2]))
 md='\n\n'.join(compact)+'\n'
 (R/'individual'/f"{x['id']}.md").write_text(md);doc.save(R/'individual'/f"{x['id']}.docx")
 allmd.append(md);manifest.append({'id':x['id'],'title':x['title'],'words':wc,'grading_total':100,'fictional':True,'layout':'one question and complete answer per page'})
all_doc.save(R/'combined/T4-Practice-With-Answers.docx');qdoc.save(R/'combined/T4-Practice-Questions-Only.docx');notesdoc.save(R/'combined/T4-Practice-Notes.docx')
(R/'combined/T4-Practice-With-Answers.md').write_text('\n\n'.join(allmd))
(R/'combined/T4-Practice-Questions-Only.md').write_text('\n\n'.join(qmd))
(R/'combined/T4-Practice-Notes.md').write_text('\n\n'.join(notesmd))
(R/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
index=['# Task 4 新题练习与参考答案','',INTRO,'','每题一页，上方为 syllabus 题目，下方为完整英文答案，共 6 页。中文要点、高频表达和追问应答另收录在练习提示册。保留原有三门课堂课程，新题独立放在本目录。','','## 合并练习册','','- [纯题目 PDF](combined/T4-Practice-Questions-Only.pdf) · [Word](combined/T4-Practice-Questions-Only.docx) · [Markdown](combined/T4-Practice-Questions-Only.md)','- [题目与答案 PDF](combined/T4-Practice-With-Answers.pdf) · [Word](combined/T4-Practice-With-Answers.docx) · [Markdown](combined/T4-Practice-With-Answers.md)','- [练习提示册 PDF](combined/T4-Practice-Notes.pdf) · [Word](combined/T4-Practice-Notes.docx) · [Markdown](combined/T4-Practice-Notes.md)','','## 逐题练习','']
for x in D:index.append(f"- **{x['id']} {x['title']}**：{x['focus']}。[答案和题目](individual/{x['id']}.md) · [Word](individual/{x['id']}.docx)")
index+=['','## 如何练','','1. 先不看答案，圈出时间、地点、评分和特殊要求。','2. 用七行关键词准备：身份、内容、上课、答疑、教材、评分日期、收尾。','3. 按课堂讲义的 2½–3 分钟目标录音；示范词数约 260–320，实际时长依语速和停顿而定。','4. 对照事实而不是逐字比较。相同事实可以有多种自然说法。','5. 第二遍加入一个学生追问，练回答后回到 syllabus。','','姓名、称呼和邮箱占位符须自行替换；不补虚构个人背景。题目特意包括权重未注明、无 final exam、线上 office hours 等不同场景，不能每题机械套同一句。','','更多表达见 [T4 高频表达库](../T4-Phrase-Bank.zh.md)；原课程示范见 [三门课示范](../T4-Model-Examples.zh.md)。','','## 维护','','`practice-data.json` 保存题目与答案，`build_practice.py` 生成 Markdown 和 Word；PDF 从 Word 导出。修改后须重新导出检查。']
(R/'README.md').write_text('\n'.join(index)+'\n')
print([(v['id'],v['words']) for v in manifest])
