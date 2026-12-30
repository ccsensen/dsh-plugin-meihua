import {readPage} from './result-read.mjs'

const text=value=>typeof value==='string' && value.trim().length>0
const stages=['body','use','body_mutual','use_mutual','changed']
function validDay(day) {
  return day?.available===true && text(day.dayBranch) && text(day.dayElement) && text(day.monthBranch)
    && Array.isArray(day.rows) && stages.every(stage=>day.rows.some(row=>row?.stage===stage
      && text(row.name) && text(row.element) && text(row.monthState) && text(row.dayRelation)))
}

// Only fill missing evidence from the exact projected snapshot used for this landing page.
export function completeDayView(view,snapshot,args,source,policy) {
  if(args.include_day_analysis===false)return view
  const history=Array.isArray(snapshot.data.results)
  const rows=history?snapshot.data.results:[snapshot.data]
  const indexes=rows.flatMap((r,i)=>!args.cast_id || r.cast_id===args.cast_id?[i]:[])
  if(indexes.length!==1)return view
  const i=indexes[0], row=rows[i]
  if(!row.cast_id || !(args.include_day_analysis || (history && row.chart?.dayAnalysis)))return view
  const path=history?'/data/results/'+i+'/chart/':'/data/chart/'
  const shown=history?view.data.results[i]:view.data
  const missing=[], values={}
  function need(key,valid=text) {
    const value=key.split('/').reduce((obj,k)=>obj?.[k],shown?.chart)
    if(valid(value))return
    const pointer=path+key
    try {
      const {pages}=readPage(snapshot,{record_id:snapshot.record_id,pointer},policy)
      if(pages[0].complete && valid(pages[0].value)) {
        values[pointer]=pages[0].value
        return
      }
    } catch { /* A legacy snapshot can lack a requested field. */ }
    missing.push(pointer)
  }
  for(const key of ['mainHexagram','nuclearHexagram','changedHexagram'])need(key+'/name')
  need('dayAnalysis',validDay)
  const question=source || args.question || ''
  if(question.includes('互卦')) {
    if(question.includes('卦辞'))need('nuclearHexagram/guaCi')
    if(question.includes('象辞'))need('nuclearHexagram/xiangCi')
  }
  return {...view,auto_read:{cast_id:row.cast_id,record_id:snapshot.record_id,
    complete:missing.length===0,values,missing}}
}
