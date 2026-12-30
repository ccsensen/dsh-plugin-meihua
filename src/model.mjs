import {readingText} from './private-data.mjs'
import {meihuaTimeFacts,timingPresentation} from './calendar-presentation.mjs'
import {movingLineFact} from './moving-line.mjs'
// A legacy chart may only contain part of a derived row. DSH requires JSON,
// so omit unknown attributes without inventing values or rewriting the chart.
const known = fields => Object.fromEntries(Object.entries(fields).filter(([,value])=>value!==undefined))
const trigram = value => value && known({name:value.name, element:value.element})
function readingRecord(record,extended,analysis) {
  if (!record?.chart) return record
  if(extended)analysis??=record.additional_analysis?.analysis
  const chart=structuredClone(record.chart)
  // The standalone MCP historically exposed this pointer. Rebuild the alias
  // only on the local view, without changing stored charts or DSH receipts.
  if(extended && record.additional_analysis && !Object.hasOwn(chart,'indirectAnalysis')
      && analysis?.indirectAnalysis)chart.indirectAnalysis=structuredClone(analysis.indirectAnalysis)
  const line=extended && movingLineFact(chart)
  if(line)chart.movingLineFact=line
  else if(extended)delete chart.movingLineFact
  // The shared compact timing table keeps the totals but may omit their scale.
  const whole=analysis?.wholeNumberBasis ? {scale_basis:analysis.wholeNumberBasis} : extended && record.timing_candidates?.facts?.find(f=>f.relation==='全卦数' && f.scale_basis)
  if(whole && !chart.wholeNumberBasis)chart.wholeNumberBasis=whole.scale_basis
  const official=analysis?.timingRestriction==='official_release' || record.timing_candidates?.headline==='以官方公布为准' || record.timing_restriction==='official_release'
  const marriage=analysis?.timingRestriction==='marriage' || record.timing_candidates?.focus_used?.includes('婚姻') || record.timing_restriction==='marriage'
  if(extended && record.sceneAnalysis && !chart.sceneAnalysis){
    const {sceneAnalysis,...rest}=record
    chart.sceneAnalysis=sceneAnalysis
    record=rest
  }
  const facts=meihuaTimeFacts(record.input)
  if(facts){
    const {calendar_facts,time_basis,clock_basis,hour_candidates,hour_bucket,reuse_segment,date,local_date,...input}=record.input
    const {clock_basis:recordClock,...rest}=record
    record={...rest,cast_at:facts.当地钟面,input:{...input,time_facts:facts}}
    if(chart.calendarBasis)delete chart.calendarBasis.timeBasis
  }
  for (const key of ['mainHexagram','nuclearHexagram','changedHexagram','oppositeHexagram','reversedHexagram']) {
    if (!chart[key] || !Object.hasOwn(chart[key],'element')) continue
    chart[key].upperTrigramElement=chart[key].element
    delete chart[key].element
  }
  const stages=[['use',chart.useTrigram,'use'],['body_mutual',chart.bodyMutualTrigram,'bodyMutual'],
    ['use_mutual',chart.useMutualTrigram,'useMutual'],['changed',chart.changedUseTrigram,'changed']]
  const rows=stages.map(([stage,other,season])=>{
    const reading=chart.interactionReadings?.find(row=>row.stage===stage)
    return known({stage:reading?.stageLabel ?? stage, body:trigram(chart.bodyTrigram), other:trigram(other),
      relation:reading?.relation, otherSeasonAtCast:chart.seasonalState?.[season]})
  })
  // The upstream default favourable flag / one-line judgement is a generic
  // interpretation, not a calculated forecast for this user's matter.
  delete chart.bodyUseRelation
  delete chart.interactionReadings
  delete chart.timingHints
  delete chart.timingCoverage
  chart.seasonalStateAtCast={...chart.seasonalState,
    scope:record.timing_candidates
      ? '只描述起卦时刻的月令旺衰。应期另见 timing_candidates。'
      : '只描述起卦时刻的月令旺衰。'}
  delete chart.seasonalState
  const current=(analysis?.sceneAnalysis??chart.sceneAnalysis)?.rows?.find(row=>row.stage==='use')?.relation ?? rows[0].relation
  const guidance={
    '体克用':readingText('hints', 'control'),
    '比和':readingText('hints', 'harmony'),
    '用克体':readingText('hints', 'pressure'),
  }[current]
  return {...record,...(record.timing_candidates?{timing_candidates:timingPresentation(record.timing_candidates)}:{}), chart:{
    ...(extended && guidance ? {sceneGuidance:guidance+readingText('hints', 'caution')} : {}),
    readingScope:readingText('hints', 'body_use'),
    bodyUseRows:rows,
    ...(extended && chart.castMeta?.method==='number_pair' ? {numberPairScope:analysis?.numberPairDetails?.calculationText || chart.castMeta.resolvedNumbers?.calculationText
      ? '说明起卦过程时原样引用 calculationText 一次。若分步列式，只拆分原文，不再附原式或另算商。originalNumbers 是原始报数，upper、lower 是卦数，不得把卦数相加取动爻。upperCalculation、lowerCalculation、movingCalculation 中 remainder 是数学余数，resolvedNumber 是取数。整除时说余0取8或余0取6，后文也不得将取数说成余数。'
      : '原始报数或算式依据不足，不反推报数，不编写算式。'} : {}),
    ...(extended && (analysis?.indirectAnalysis || chart.indirectAnalysis) ? {indirectScope:readingText('hints', 'indirect')} : {}),
    ...(extended && (official || marriage || whole) ? {timingGuidance:official
      ? '以官方公布为准。只可复述已给的公告，不能用任何卦数推算公布日期、时长、最早最晚或观察窗口，即使用户要求按天算。'
      :marriage
      ? readingText('hints', 'marriage')
      :whole?.scale_basis.status==='insufficient'
      ? readingText('hints', 'no_scale')
      :whole?.scale_basis.status==='reference' && whole.scale_basis.reference
      ? readingText('hints', 'relative_time')
      :readingText('hints', 'scope')} : {}),
    availableScope:record.timing_candidates
      ? '应期按 timing_candidates 中的现实日程、facts 的全卦数、各条目的角色和出处 解读。外应只取用户实际提供的见闻。'
      : '本盘无应期候选。外应只取用户实际提供的见闻。',
    ...chart,
  }}
}

function projectRecords(result,extended) {
  if (result?.ok!==true || !result.data) return result
  const data=Array.isArray(result.data.results)
    ? {...result.data,results:result.data.results.map(row=>readingRecord(row,extended))} : readingRecord(result.data,extended)
  return {...result,data}
}

export const meihuaModelResult=result=>projectRecords(result,true)
export const meihuaBaseResult=result=>projectRecords(result,false)

// Only append the small verified chart notes on an inline page. All rule
// evidence, including new formulas, stays in the supplemental object.
export function meihuaGuidance(page,source,extra) {
  if(page.landing || !page.data)return page
  const append=(row,record,block)=>{
    if(!row?.chart)return row
    const view=readingRecord(record,true,block?.analysis)
    const chart={...row.chart}
    for(const key of ['movingLineFact','wholeNumberBasis','sceneGuidance','numberPairScope','indirectScope','timingGuidance']){
      if(!Object.hasOwn(chart,key) && Object.hasOwn(view.chart,key))chart[key]=view.chart[key]
    }
    return {...row,chart}
  }
  const data=Array.isArray(page.data.results)
    ? {...page.data,results:page.data.results.map((row,i)=>append(row,source.data.results[i],extra?.[i]))}
    : append(page.data,source.data,extra)
  return {...page,data}
}

export const TIMING_SCHEMA = {type:'object',additionalProperties:false,description:'有应期需要时填写。日程、时间框取自用户原话或已知发布安排。',properties:{
  schedule_type:{type:'string',enum:['none','official_release','counterparty_decision']},
  official_schedule:{type:'string',minLength:1,maxLength:120,description:'已公布的官方日程原话。未知时省略。'},
  stated_timeframe:{type:['object','null'],additionalProperties:false,required:['quote','start','end'],properties:{
    quote:{type:'string',minLength:2,maxLength:120,description:'逐字摘录本轮用户原话或同一事项已核验的时间原话，至少两个字。起止时刻必须就是这句原话所指的时间。'},
    start:{type:'string',description:'含 UTC 偏移的 ISO 日期时间。'},
    end:{type:'string',description:'含 UTC 偏移的 ISO 日期时间，须不早于 start。'},
  }},
  pace:{type:'string',enum:['near','far','unknown'],description:'全卦数的一般事项没有通常周期或明确远近时选 unknown。购房手续不按住宅寿命取远期，指定单位不等于远近。'},
  whole_number:{type:['object','null'],additionalProperties:false,required:['matter_type','quote'],
    description:'明确要求全卦数取期时填写。依据事项独立判断远近，远事配 far，近事配 near，不明用 unknown。指定单位仅供核对，不能据此判断远近；依据不足或冲突时只列两组卦数，不给时长。追问取消此取法传 null。',
    properties:{
      matter_type:{type:'string',enum:['屋宅寿期','器物寿期','一般事项'],
        description:'按所问对象和事件分类。问耗材、电池或器具本身能用几天、几个月、多久，首次起卦和读盘均选器物寿期。屋宅本身耐久选屋宅寿期。到货、维修耗时、付款、办手续等选一般事项。指定单位不决定事项类型。'},
      quote:{type:'string',minLength:2,maxLength:120,description:'逐字摘录本轮完整事项和取法，保留否定、条件和单位。不得自行添加年、月、日。'},
    }},
  focus:{type:'array',minItems:1,maxItems:4,items:{type:'string',minLength:1},
    description:'取用标记为婚姻。婚姻事项不推婚期。'},
}}

export const CAST_SCHEMA = {type:'object', additionalProperties:false, required:['matter_scope'], properties:{
  matter_scope:{type:'string',enum:['specific_matter','life_general'],description:'具体事项用 specific_matter。泛问不主动起盘。只有用户在本轮点名并明确要求用梅花来看，才用 life_general 起一张此刻关注盘。只答当下最挂心的一件事，不作人生领域或年度证据。'},
  user_request_quote:{type:'string',minLength:1,maxLength:300,description:'同题换法重起时逐字摘录本轮明确要求重起的原话。life_general 时逐字摘录本轮用户原话中明确要求用梅花来看的句子。'},
  method:{type:'string',enum:['time','number_pair','number_triplet'],description:'时间或用户明确提供的两数、三数起卦；不从背景拼造数字。'},
  include_hour:{type:'boolean',description:'仅 number_pair。默认不加时辰。用户明确要求或指定取法要求加时辰时传 true，动爻按两数加起卦时辰数除六取余，上下卦不变。'},
  numbers:{type:'array',items:{type:'integer',minimum:1,maximum:1000000000000},minItems:2,maxItems:3,
    description:'仅报数起卦使用，数字必须由用户提供。'},
  date:{type:'string',description:'用户明确指定的完整起卦时刻。date 要带问卦人所在地的 UTC 偏移，以核对当地钟面；有 IANA 时区时同时提供 timezone，按当地标准时取数。date 无偏移时可用 utc_offset，时区与偏移均缺时按上海处理。省略 date 时由服务记录当前时间。'},
  timezone:{type:'string',description:'确认的起课地 IANA 时区，用于当地标准时及夏令时。'},
  fold:{type:'integer',enum:[0,1],description:'重复钟点的实例选择。'},
  utc_offset:{type:'string',pattern:'^[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]$',
    description:'date 未带偏移或省略时，可提供已知的问卦人当地 UTC 偏移，如 +01:00 或 -05:00。不猜偏移；缺省按北京时间。'},
  effort_role:{type:'string',enum:['自主安排','必要承担','被动承受'],
    description:'用户明确付出动因时首次起卦就与 question_scene 同传。' + readingText('hints', 'effort_examples') + '动因不明或混合时省略。不传 subject_label，重试须保留有效的 effort_role。'},
  question_scene:{type:'string',enum:['求财','事业','感情','学业','出行','失物','求谋'],
    description:'明确目标首次起卦必填，分类只填在 question_scene。' + readingText('hints', 'scene_examples') + '无法确定则省略。读盘时指定场景须同时填 cast_id。'},
  question:{type:'string',minLength:1,maxLength:5000,description:'可省略，默认使用用户原话。填写时保留具体问事内容' + readingText('hints', 'question_example') + '。不得只写“事业”等分类名，分类另填 question_scene。'},
  include_day_analysis:{type:'boolean',description:'用户要求结合日辰、日支辅助分析旺衰时传 true。默认新盘仅看月令，读原盘时省略沿用原设置。'},
  addition_strategy:{type:'string',enum:['question_seq','none','surname_strokes','custom_number'],
    description:'仅时间起卦。省略时按序号减一。其他策略分别为不加数、姓氏笔画、指定加数，不叠加。'},
  surname:{type:'string',minLength:1,maxLength:8,description:'按姓氏笔画时用户提供的姓氏，未报笔画时查本地简体字典。'},
  surname_strokes:{type:'integer',minimum:1,maximum:1000,description:'用户明确提供的姓氏总笔画，优先于字典，不猜。'},
  custom_number:{type:'integer',minimum:1,maximum:1000000000000,description:'用户明确指定的时间起卦附加数，必须是正整数，不能用报数代替。'},
  question_seq:{type:'integer',minimum:1,
    description:'同一账户在同一当地时辰问不同事项时使用。当地标准时 23:00 至次日 00:59 共用一个序号序列。首卦可省略，换题须填下一序号，最多八问。原题追问可省略序号、用原序号，或调用 meihua__read。'},
  timing:TIMING_SCHEMA,
}}
