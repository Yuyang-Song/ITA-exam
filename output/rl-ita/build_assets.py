import json,math,xml.etree.ElementTree as E
from pathlib import Path
P=Path(__file__).parent
S=[]
def sh(g,x,y,w,h,fill='none',stroke='#282828',sw=2,text='',size=32,bold=False,align='center'):
 S.append(dict(g=g,x=x,y=y,w=w,h=h,fill=fill,stroke=stroke,sw=sw,text=text,size=size,bold=bold,align=align))
def txt(t,x,y,w,h,size=32,bold=False,align='center'):sh('textbox',x,y,w,h,stroke='none',sw=0,text=t,size=size,bold=bold,align=align)
def line(x,y,w,h=0,color='#282828',sw=2):
 length=math.hypot(w,h);sh('rect',x+w/2-length/2,y+h/2-sw/2,length,sw,fill=color,stroke='none',sw=0);S[-1]['rotation']=math.degrees(math.atan2(h,w))
def arrow(x,y,w=65):sh('rightArrow',x,y,w,22,fill='#282828',stroke='none',sw=0)
def person(x,y):
 sh('roundRect',x,y+43,76,50,'#C4D8E6');sh('ellipse',x+18,y,40,44,'#F3CDBD');sh('roundRect',x+16,y-3,44,16,'#282828')
def robot(x,y):
 sh('roundRect',x+6,y+12,72,57,'#C4D8E6');sh('rect',x,y+29,7,22,'#D6CFE3');sh('rect',x+78,y+29,7,22,'#D6CFE3');line(x+42,y,0,12);sh('ellipse',x+37,y-7,10,10,'#F2E4BE');sh('rect',x+18,y+28,18,10,'#282828');sh('rect',x+48,y+28,18,10,'#282828');sh('rect',x+29,y+50,26,7,'#FFFFFF');sh('roundRect',x+3,y+75,79,30,'#D6CFE3')
def paper(x,y,fill='#FFFCF4'):
 sh('roundRect',x,y,86,82,fill)
def weights(x,y):
 sh('roundRect',x,y,112,84,'#D6CFE3')
 for a,b,c,d in [(22,22,57,22),(22,22,57,62),(22,62,57,22),(22,62,57,62),(57,22,92,42),(57,62,92,42)]:line(x+a,y+b,c-a,d-b,sw=1.5)
 for a,b in [(22,22),(22,62),(57,22),(57,62),(92,42)]:sh('ellipse',x+a-6,y+b-6,12,12,'#F2E4BE')
# White canvas and typography.
sh('rect',0,0,1600,900,'#FFFFFF','none',0)
txt('Reinforcement learning: learning from feedback',55,32,1490,80,48,True,'left')
txt('A way to learn which actions earn higher rewards through trial and feedback.',55,120,1490,56,32,False,'left')
for i,(x,t,c) in enumerate([(330,'Try','#C4D8E6'),(760,'Get a reward','#F2E4BE'),(1190,'Adjust','#CDDDCF')]):
 sh('ellipse',x,208,49,49,c);txt(str(i+1),x,206,49,49,32,True);txt(t,x+63,206,300,53,32,True,'left')
# Human lane.
person(88,292);txt('Human learner',40,397,200,80,30,True)
sh('ellipse',440,298,82,82,'#F3CDBD');line(440,339,82);sh('ellipse',456,298,50,82,stroke='#282828')
txt('Take a shot',310,396,340,50)
arrow(670,333)
sh('ellipse',830,299,78,78,'#F3CDBD');txt('0',830,306,78,60,36,True)
sh('ellipse',944,299,78,78,'#CDDDCF');txt('1',944,306,78,60,36,True)
txt('Miss or score',750,396,350,50)
arrow(1100,333)
sh('ellipse',1300,298,85,85,'#CDDDCF');sh('ellipse',1317,315,51,51,'#FFFFFF');sh('ellipse',1334,332,17,17,'#F3CDBD')
txt('Adjust your aim',1180,396,370,50)
# Divider.
line(55,495,1490,color='#D8D4CE',sw=1.5)
# LLM lane.
robot(85,540);txt('Language model',30,657,220,50,30,True)
paper(330,535,'#F3F7FA');txt('2 + 3?',333,550,80,48,23,True)
txt('“4” or “5”',432,548,200,58,32)
txt('Generate answers',300,657,360,50)
arrow(670,572)
sh('roundRect',780,535,270,93,'#FFFCF4');txt('“4”: 0     “5”: 1',787,555,256,50,30,True)
txt('Check correctness',745,657,360,50)
arrow(1100,572)
weights(1200,540);sh('upArrow',1375,551,42,66,'#CDDDCF')
txt('Update model weights',1160,657,400,50)
# Compact the diagram to leave room for formulas and speaking cues.
for a in S:
 if a['y']>=200:
  a['y']=180+(a['y']-200)*0.78
  a['h']*=0.85
line(1350,590,0,30,sw=3);line(470,620,880,sw=3);sh('upArrow',459,590,22,30,'#282828','none',0)
txt('Repeat across many prompts',670,624,570,38,26)
# Three short mathematical anchors, with every symbol explained.
txt('y ~ pθ(· | x)',300,677,360,45,32,True)
txt('x: prompt   y: answer',300,721,360,36,25)
txt('r = 1 if correct; 0 otherwise',695,677,460,45,29,True)
txt('r: reward score',745,721,360,36,25)
txt('maximize E[r]',1180,677,370,45,32,True)
txt('Adjust θ to raise average reward',1155,721,410,36,24)
line(55,777,1490,color='#D8D4CE',sw=1.5)
txt('Feedback sources',55,792,430,34,27,True,'left')
txt('Answer checker / human preferences',55,833,480,38,25,False,'left')
txt('Training, not just scoring',570,792,465,34,27,True,'left')
txt('θ = weights; small updates; repeat',570,833,480,38,25,False,'left')
txt('Does the reward match the goal?',1090,792,470,34,26,True,'left')
txt('Longer ≠ better. Try → score → adjust.',1090,833,470,38,24,False,'left')
(P/'shapes.json').write_text(json.dumps(S))
# Seed is a blank document. Final diagram is applied through draw.io MCP.
(P/'blank-seed.drawio').write_text('<mxfile><diagram id="rl" name="RL learning"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel></diagram></mxfile>')
r=E.Element('mxGraphModel',page='1',pageWidth='1600',pageHeight='900',background='#ffffff');rt=E.SubElement(r,'root');E.SubElement(rt,'mxCell',id='0');E.SubElement(rt,'mxCell',id='1',parent='0')
for i,s in enumerate(S):
 geom={'textbox':'text','roundRect':'rectangle','rect':'rectangle','rightArrow':'singleArrow','upArrow':'singleArrow','line':'line','arc':'arc'}.get(s['g'],s['g'])
 st=f"shape={geom};html=1;whiteSpace=wrap;fillColor={s['fill']};strokeColor={s['stroke']};strokeWidth={s['sw']};fontFamily=Comic Sans MS;fontSize={s['size']};fontStyle={int(s['bold'])};fontColor=#282828;align={s['align']};verticalAlign=middle;labelBackgroundColor=none;labelBorderColor=none;"
 st+=f"rotation={s.get('rotation',0)};"
 if s['g']=='roundRect':st+='rounded=1;arcSize=12;'
 if s['g']=='upArrow':st+='direction=north;'
 c=E.SubElement(rt,'mxCell',id=f's{i}',parent='1',vertex='1',value=s['text'].replace('\n','<br>'),style=st);E.SubElement(c,'mxGeometry',x=str(s['x']),y=str(s['y']),width=str(s['w']),height=str(s['h']),attrib={'as':'geometry'})
(P/'diagram-input.xml').write_text(E.tostring(r,encoding='unicode'))
