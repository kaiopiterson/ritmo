// Requires the bundled @oai/artifact-tool runtime; no application credentials.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const root=process.cwd(),modules=process.env.RUNTIME_NODE_MODULES,skill=process.env.PRESENTATIONS_SKILL_DIR;
if(!modules||!skill)throw new Error('Defina RUNTIME_NODE_MODULES e PRESENTATIONS_SKILL_DIR com o runtime de apresentações.');
const require=createRequire(path.join(modules,'runtime.cjs'));
const {Presentation,PresentationFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const {finalizePresentation}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const data=JSON.parse(await fs.readFile(path.join(root,'docs/divulgacao/slides.json'),'utf8'));
const build=path.join(root,'test-results/presentation-build');await fs.mkdir(build,{recursive:true});
const output=path.join(root,'docs/divulgacao/ritmo-apresentacao.pptx');
const deck=Presentation.create({slideSize:{width:1280,height:720}});
const colors={paper:'#F5F7EF',green:'#244F40',ink:'#223E35',muted:'#536C5F',light:'#D9E5CA'};
function textbox(slide,text,x,y,w,h,size=28,color=colors.ink,bold=false){const shape=slide.shapes.add({geometry:'textbox',name:'texto',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});shape.text=text;shape.text.style={fontFamily:'Arial',fontSize:size,color,bold};return shape;}
for(let i=0;i<data.length;i++){
  const item=data[i],s=deck.slides.add();s.background.fill=item.type==='cover'?colors.green:colors.paper;s.speakerNotes.text=item.notes;
  if(item.type==='cover'){
    textbox(s,'ritmo.',72,48,500,100,76,colors.paper,true);
    textbox(s,item.title,72,216,1110,200,68,colors.paper,true);
    textbox(s,item.lead,76,462,1100,76,31,colors.light);
    textbox(s,'Produto, contextos e divulgação · novembro de 2026',76,624,1120,36,20,colors.light);
    continue;
  }
  textbox(s,item.title,72,48,1136,90,48,colors.green,true);
  textbox(s,item.lead,74,149,1130,84,31,colors.ink);
  if(item.type==='table'){
    const table=s.tables.add({rows:item.rows.length,columns:3,left:72,top:248,width:1136,height:376,columnWidths:[226,680,230],values:item.rows});
    for(let r=0;r<item.rows.length;r++)for(let c=0;c<3;c++){const cell=table.getCell(r,c);cell.fill=r===0?colors.green:colors.paper;cell.text.style={fontFamily:'Arial',fontSize:23,color:r===0?colors.paper:colors.ink,bold:r===0};}
  }else{
    const image=item.image?path.join(root,'docs/divulgacao/assets',item.image):null;
    const width=image?610:1110;
    let y=264;
    for(const paragraph of item.body){const height=image?102:84;textbox(s,paragraph,76,y,width,height,image?27:29,colors.ink);y+=height+8;}
    if(image){await fs.access(image);s.images.add({blob:new Uint8Array(await fs.readFile(image)),contentType:'image/png',alt:'Tela real do Ritmo com dados de demonstração',fit:'contain',position:{left:724,top:252,width:476,height:340}});textbox(s,'Tela real · dados de demonstração',726,610,474,30,18,colors.muted);}
  }
  textbox(s,String(i+1).padStart(2,'0'),1140,663,64,28,18,colors.muted);
}
await (await PresentationFile.exportPptx(deck)).save(path.join(build,'candidate.pptx'));
for(let i=0;i<data.length;i++){
  const image=await deck.export({format:'png',slide:deck.slides.getItem(i),scale:1});
  await fs.writeFile(path.join(build,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await image.arrayBuffer()));
}
await fs.writeFile(path.join(build,'layout.json'),JSON.stringify(deck.toProto()));
const receipt=await finalizePresentation({workspaceDir:root,candidatePath:path.join(build,'candidate.pptx'),finalPath:output,
  pythonExecutable:process.env.RUNTIME_PYTHON,integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit','--require-native-table-slide','11'],
  explicitTotalSlideCount:data.length,requiredNativeTableOwnerSlides:[11],fontPolicy:{basis:'design',families:['Arial']},
  verifyArtifactToolImport:true,receiptPath:path.join(build,'validation.json')});
console.log(JSON.stringify({output,slides:data.length,validation:receipt}));
