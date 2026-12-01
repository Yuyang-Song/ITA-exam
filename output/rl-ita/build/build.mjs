import fs from 'node:fs/promises';
import {Presentation,PresentationFile} from '@oai/artifact-tool';
import {finalizePresentation} from '/Users/yuyang/.codex/plugins/cache/openai-primary-runtime/presentations/26.1111.10934/skills/presentations/container_tools/artifact_tool_utils.mjs';
const base='/Users/yuyang/Desktop/ITA-exam/output/rl-ita';
const specs=JSON.parse(await fs.readFile(base+'/shapes.json','utf8'));
const presentation=Presentation.create({slideSize:{width:1600,height:900}});
const slide=presentation.slides.add();
for(const a of specs){const s=slide.shapes.add({geometry:a.g,name:'rl-'+specs.indexOf(a),position:{left:a.x,top:a.y,width:a.w,height:a.h,rotation:a.rotation||0},fill:a.fill,line:{fill:a.stroke,width:a.sw,style:'solid'}});if(a.text){s.text=a.text;s.text.style={typeface:'Comic Sans MS',fontSize:a.size,bold:a.bold,color:'#282828',alignment:a.align,verticalAlignment:'middle'};s.text.insets=0;}}
slide.speakerNotes.text=await fs.readFile(base+'/speech-v2.txt','utf8')+'\nSources: https://arxiv.org/abs/2203.02155 ; https://arxiv.org/abs/2501.12948\nStyle: https://github.com/Yuyang-Song/Arc-Skill/blob/main/skills/cybertron-paper-figures/SKILL.md';
await fs.writeFile(base+'/slide-preview-v2.png',new Uint8Array(await (await presentation.export({slide,format:'png',scale:1})).arrayBuffer()));
await (await PresentationFile.exportPptx(presentation)).save(base+'/build/candidate.pptx');
const skill='/Users/yuyang/.codex/plugins/cache/openai-primary-runtime/presentations/26.1111.10934/skills/presentations';
console.log(await finalizePresentation({workspaceDir:'/Users/yuyang/Desktop/ITA-exam',candidatePath:base+'/build/candidate.pptx',finalPath:base+'/delivery/RL-ITA-with-hints.pptx',pythonExecutable:'/Users/yuyang/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3',integrityValidatorPath:skill+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:skill+'/container_tools/inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu','15240000,8572500','--validate-bullet-geometry','--validate-heading-fit'],explicitTotalSlideCount:1,fontPolicy:{basis:'user_request',families:['Comic Sans MS']},verifyArtifactToolImport:true,receiptPath:base+'/build/validation-hints.json'}));
