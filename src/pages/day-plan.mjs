const text=value=>typeof value==='string' && value.trim().length>0
const stages=['body','use','body_mutual','use_mutual','changed']
function validDay(day) {
  return day?.available===true && text(day.dayBranch) && text(day.dayElement) && text(day.monthBranch)
    && Array.isArray(day.rows) && stages.every(stage=>day.rows.some(row=>row?.stage===stage
      && text(row.name) && text(row.element) && text(row.monthState) && text(row.dayRelation)))
}

function currentQuestion(call,args) {
  if(call.source)return call.source
  const session=call.agent?.session
  const events=session?.snapshotEvents?.()??session?.events??[]
  const message=events.findLast(e=>e.type==='user/message' && e.data?.source?.kind==='user')
  return message?.data.content?.filter(part=>part.type==='text').map(part=>part.text).join(' ') || args.question || ''
}

// Resolve the index against the immutable result, never the filtered clock rows.
export function dayReadPlan({args,spec,call,raw,analysis,page}) {
  if(args.include_day_analysis===false)return
  const history=Array.isArray(raw.data?.results)
  const records=history?raw.data.results:[raw.data]
  const indexes=records.flatMap((row,i)=>args.cast_id===undefined || row?.cast_id===args.cast_id?[i]:[])
  if(indexes.length!==1)return
  const i=indexes[0],row=records[i]
  if(!text(row?.cast_id) || !row.chart)return
  const extra=history?analysis?.[i]:analysis
  const day=extra?.analysis?.dayAnalysis
  if(args.include_day_analysis!==true && !(spec.operation==='read' && (day || row.chart.dayAnalysis)))return

  const base=history?'/data/results/'+i+'/chart/':'/data/chart/'
  const fields=[]
  function need(key,valid=text) {
    const pointer=base+key
    const shown=page.landing.inlined?.find(item=>pointer===item.pointer || pointer.startsWith(item.pointer+'/'))
    if(shown){
      const path=pointer.slice(shown.pointer.length).split('/').slice(1)
      if(valid(path.reduce((value,part)=>value?.[part],shown.value)))return
    }
    fields.push({pointer,valid})
  }
  for(const key of ['mainHexagram','nuclearHexagram','changedHexagram'])need(key+'/name')
  const inline=history?page.additional_analysis_by_result?.[i]:page.additional_analysis
  if(!validDay(inline?.analysis?.dayAnalysis)){
    if(day && page.additional_analysis_ref){
      const root=history?'/additional_analysis_by_result/'+i:'/additional_analysis'
      fields.push({pointer:root+'/analysis/dayAnalysis',valid:validDay,supplement:true})
    }else need('dayAnalysis',validDay)
  }
  const question=currentQuestion(call,args)
  if(question.includes('互卦')){
    if(question.includes('卦辞'))need('nuclearHexagram/guaCi')
    if(question.includes('象辞'))need('nuclearHexagram/xiangCi')
  }
  return {scope:{cast_id:row.cast_id},fields}
}
