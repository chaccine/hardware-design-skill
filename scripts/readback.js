// For official eda.js run --pcb on a disposable folder only. No save, no repour.
const docs = await pcbsOf()
if (docs.length !== 1 || docs[0].uuid !== __args.expected) throw Error("Unexpected PCB identity")
const result = {pcb:docs[0].uuid, counts:{}}
for (const type of ['Component','Pad','Line','Via','Pour','Polyline','String']) {
  try {result.counts[type]=(await eda['pcb_Primitive'+type].getAll()).length}
  catch(e) {result.counts[type]=String(e)}
}
if (!result.counts.Component || typeof result.counts.Component!=='number') throw Error('Empty or unreadable PCB')
result.passed = await eda.pcb_Drc.check(true,false,false)
if (!result.passed) result.violations=await eda.pcb_Drc.checkDetailed()
result.lines=(await eda.pcb_PrimitiveLine.getAll()).map(t=>[t.getState_PrimitiveId(),t.getState_Net(),t.getState_Layer(),t.getState_StartX(),t.getState_StartY(),t.getState_EndX(),t.getState_EndY(),t.getState_LineWidth()])
if (__args.exportGerber===true){
 const f=await eda.pcb_ManufactureData.getGerberFile('ReviewCopy',false,'mm',{integerNumber:4,decimalNumber:5})
 if(!f || !f.size) throw Error('No Gerber returned')
 const a=new Uint8Array(await f.arrayBuffer())
 let b=''
 for(let i=0;i<a.length;i+=4096)b+=String.fromCharCode(...a.subarray(i,i+4096))
 result.zip=btoa(b)
}
return result

