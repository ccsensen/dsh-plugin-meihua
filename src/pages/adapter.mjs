// DSH uses owner-scoped immutable pages. Existing plugin IDs still use SQLite.
import {mkdir} from 'node:fs/promises'
import {homedir} from 'node:os'
import {join,resolve} from 'node:path'
import {publishResult,readResult,saveResult,READ_SCHEMA} from './index.mjs'
import {separateAnalysis,appendAnalysis,annotateRead} from './additional-analysis.mjs'
import {dayReadPlan} from './day-plan.mjs'
import {appendAutoRead} from './auto-read.mjs'
import {meihuaBaseResult,meihuaGuidance} from '../model.mjs'
import {timingPresentation} from '../calendar-presentation.mjs'

const system='meihua'
export function dshSchema(spec) {
  return spec.name===system+'__result_read' ? READ_SCHEMA : spec.inputSchema
}

async function owner(context) {
  const path=process.env.MEIHUA_DATA_DIR || join(homedir(),'.local','share','dsh-plugin-meihua')
  const cwd=resolve(path.startsWith('~/')?join(homedir(),path.slice(2)):path)
  await mkdir(cwd,{recursive:true,mode:0o700})
  return {...context,cwd,ownerSessionId:context.profile}
}

export async function readSnapshot(plugin,args,context) {
  const call=await owner(context)
  let source
  const view=value=>value
  const page=await readResult(call,system,args,{sourceView:raw=>source=view(raw)})
  return annotateRead(page,source,(value,options)=>plugin.pagePolicy(value,options,{...call,args}))
}

const MAX_BYTES=3500
const TOP_LEVEL_SYSTEMS=new Set(['liuyao'])
const NO_DATES='本盘无可列的应期日期。'
const bytes=value=>Buffer.byteLength(JSON.stringify(value))
const hasTable=table=>Array.isArray(table?.candidates)

// Old local snapshots can outlive an upgrade. Apply the stored chart's schedule
// before resolving a pointer, including pointers directly into a former candidate.
function officialTimingView(raw) {
  const timing=raw?.context?.timing
  if(timing?.schedule_type!=='official_release')return raw
  if(raw.tool==='liuyao_analyze_v2' && raw.timing_effects){
    const {timing_effects,...safe}=raw
    raw=safe
  }
  const notice={headline:'以官方公布为准',official_schedule:timing.official_schedule??null,candidates:[]}
  if(['qimen_analyze_v2','liuyao_analyze_v2'].includes(raw.tool)){
    const analyses=raw.result?.data?.analyses
    const prior=analyses?.timing_candidates
    if(!prior||(prior.headline===notice.headline&&prior.candidates?.length===0))return raw
    const {raw_hash,...receipt}=raw
    return {...receipt,result:{...raw.result,data:{...raw.result.data,analyses:{...analyses,timing_candidates:notice}}}}
  }
  // Pre-upgrade broker pages may contain only a fragment and its old hashes.
  // Use the owned provider record to page the corrected original.
  if(raw.tool==='xuanshu_read_result'&&!raw.answer_scope&&['qimen_analyze_v2','liuyao_analyze_v2'].includes(raw.source?.tool)){
    const path='/data/analyses/timing_candidates',pointer=raw.pointer??''
    if(path===pointer||path.startsWith(pointer+'/')||pointer.startsWith(path+'/'))
      return {ok:true,timing_candidates:notice,read_tool:'xuanshu_read_result',
        read_original:{record_id:raw.record_id,pointer:path,scope:raw.source.scope??'conversation'}}
  }
  return raw
}

function resultTiming(record) {
  if(!hasTable(record?.timing_candidates))return {raw:record}
  const {timing_candidates:table,...raw}=record
  return {raw,table}
}

function splitTiming(system,value) {
  if(TOP_LEVEL_SYSTEMS.has(system)){
    const parts=resultTiming(value)
    const notice=value?.result?.data?.analyses?.timing_candidates
    if(!parts.table&&value?.context?.timing?.schedule_type==='official_release'&&notice?.headline&&hasTable(notice))
      parts.table=notice
    return parts
  }
  if(system!=='meihua'||!value?.data)return {raw:value}
  if(!Array.isArray(value.data.results)) {
    const {raw,table}=resultTiming(value.data)
    return {raw:{...value,data:raw},table,meihua:true}
  }
  const parts=value.data.results.map(resultTiming)
  return {raw:{...value,data:{...value.data,results:parts.map(part=>part.raw)}},
    tables:parts.map(part=>part.table),meihua:true}
}

function fitField(table,target,key,value,budget) {
  if(value===undefined)return
  target[key]=value
  if(bytes(table)<=budget)return
  delete target[key]
  if(typeof value!=='string')return
  const characters=Array.from(value)
  let low=0,high=characters.length-1
  while(low<high) {
    const mid=Math.ceil((low+high)/2)
    target[key]=characters.slice(0,mid).join('')+'…'
    if(bytes(table)<=budget)low=mid
    else high=mid-1
  }
  if(low>0)target[key]=characters.slice(0,low).join('')+'…'
  else delete target[key]
}

function ruleIds(row) {
  return [row.rule_id,...(row.stacked??[]).map(item=>item.rule_id)]
}

function trimTable(table,budget,reference) {
  const original={omitted:0,omitted_rules:[],...table,full_table:reference}
  delete original.additional_windows
  if(!original.candidates.length&&!original.headline&&!original.notes?.length)original.notes=[NO_DATES]
  if(bytes(original)<=budget)return original

  // Reserve every window and named rule before allocating space for explanations.
  const entries=table.candidates.map((raw,index)=>{
    const keys=['role','relation','entry_kind','rule_id','start','end','kind','scale','conflicts_with_stated_timeframe','after_stated_timeframe']
    const row=Object.fromEntries(keys.filter(key=>Object.hasOwn(raw,key)).map(key=>[key,raw[key]]))
    if(raw.stacked?.length)row.stacked=raw.stacked.map(item=>
      Object.fromEntries(['rule_id','role','relation'].filter(key=>Object.hasOwn(item,key)).map(key=>[key,item[key]])))
    if(row.rule_id==='stated_timeframe'&&raw.condition)row.condition=raw.condition
    return {raw,row,index}
  })
  const allRules=new Set([...(table.omitted_rules??[]),...table.candidates.flatMap(ruleIds)])
  const shown={...original,truncated:true}
  if(shown.facts)shown.facts=shown.facts.map(({relation,variants})=>({
    relation,variants:variants?.map(v=>({口径:v.口径,合计:v.合计,构成:v.构成})),
  }))
  function account() {
    shown.candidates=entries.map(entry=>entry.row)
    shown.omitted=(table.omitted??0)+table.candidates.length-entries.length
    const visible=new Set(shown.candidates.flatMap(ruleIds))
    shown.omitted_rules=[...allRules].filter(rule=>!visible.has(rule)).sort()
    if(Object.hasOwn(table,'primary')){
      const index=entries.findIndex(entry=>entry.index===table.primary)
      shown.primary=index<0?null:index
    }
  }
  account()
  for(const key of ['focus_options','horizon_days','dropped_beyond_horizon','focus_used','notes']){
    if(bytes(shown)<=budget)break
    if(key==='notes'&&!entries.length&&!shown.headline)continue
    delete shown[key]
  }
  // Preserve at least one occurrence of every peer rule before sacrificing a window.
  if(bytes(shown)>budget){
    const seen=new Set(entries.map(({row})=>row.rule_id))
    for(const {row} of entries){
      const unique=(row.stacked??[]).filter(({rule_id})=>{
        if(seen.has(rule_id))return false
        seen.add(rule_id)
        return true
      })
      if(unique.length)row.stacked=unique
      else delete row.stacked
    }
  }
  // With a crowded history, remove duplicate coverage before a unique rule.
  while(bytes(shown)>budget&&entries.length>1) {
    const counts=new Map()
    for(const {row} of entries)for(const rule of new Set(ruleIds(row)))counts.set(rule,(counts.get(rule)??0)+1)
    let best=-1,loss=Infinity
    for(let i=entries.length-1;i>=0;i--){
      const {row,index}=entries[i]
      if(index===table.primary||row.rule_id==='stated_timeframe')continue
      const cost=[...new Set(ruleIds(row))].filter(rule=>counts.get(rule)===1).length
      if(cost<loss){best=i;loss=cost}
    }
    if(best<0)break
    entries.splice(best,1)
    account()
  }
  if(bytes(shown)>budget)return null
  // Give the headline window first access to its conditions. Each retained rule
  // stays addressable in the complete table even when its prose is abbreviated.
  const byPriority=[...entries].sort((a,b)=>Number(b.index===table.primary)-Number(a.index===table.primary))
  for(const key of ['target','state','references','statement','condition','source','basis_level','basis','label']){
    for(const {raw,row} of byPriority)if(!Object.hasOwn(row,key))fitField(shown,row,key,raw[key],budget)
  }
  return shown
}

async function addTiming(call,system,output,{table,tables,meihua}) {
  if(!table&&!tables?.some(Boolean))return output
  table=timingPresentation(table)
  tables=tables?.map(timingPresentation)
  // A separate immutable snapshot preserves chart-page locators and gives reads
  // the exact derived table from this invocation, including transient overrides.
  const record_id=await saveResult(call,system,table??tables)
  if(table) {
    const reference={record_id,pointer:''}
    // A single Meihua cast must also fit the history budget as a one-element array.
    const shown=trimTable(table,meihua?MAX_BYTES-2:MAX_BYTES,reference)
    if(!shown)return {...output,timing_full_table:reference}
    if(meihua&&output.data)return {...output,data:{...output.data,timing_candidates:shown}}
    return {...output,timing_candidates:shown}
  }
  let left=tables.filter(Boolean).length
  let budget=MAX_BYTES-bytes(tables.map(()=>null))+4*left
  const shown=tables.map((item,index)=>{
    if(!item)return null
    const share=Math.floor(budget/left)
    let trimmed=trimTable(item,share,{record_id,pointer:'/'+index})
    // A very long history may only have room for an empty marker or a
    // reference to the indexed table. Never describe a deferred table as empty.
    if(!trimmed&&!item.candidates.length&&!item.headline&&!item.notes?.length&&bytes({candidates:[],none:true})<=share)
      trimmed={candidates:[],none:true}
    budget-=bytes(trimmed)
    left--
    return trimmed
  })
  const history={...output,timing_full_tables:{record_id,pointer:''}}
  if(!Array.isArray(output.data?.results))return {...history,timing_candidates_by_result:shown}
  return {...history,data:{...output.data,results:output.data.results.map((record,index)=>
    shown[index]?{...record,timing_candidates:shown[index]}:record)}}
}

export async function publishSnapshot(plugin,spec,args,context,response) {
  const call=await owner(context)
  const {original,analysis}=separateAnalysis(system,response)
  const timing=splitTiming(system,original)
  const {raw}=timing
  const value=splitTiming(system,meihuaBaseResult(original)).raw
  const basis=()=>plugin.inputBasis?.(args,spec,response)
  let output=await publishResult(call,system,raw,{modelValue:value})
  output=await appendAnalysis(call,system,output,analysis,{basis,source:original,decorate:meihuaGuidance})
  if(output.landing)output=await appendAutoRead(output,
    ()=>dayReadPlan({args,spec,call,raw,analysis,page:output}),
    request=>readResult(call,system,request))
  return addTiming(call,system,output,timing)
}
