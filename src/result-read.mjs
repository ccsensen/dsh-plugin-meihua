import {readPage as selectPage, READ_SCHEMA} from './pages/index.mjs'
const pointerSchema = {type:'string', maxLength:8192, pattern:'^(?:/.*)?$'}
const bytes = value => Buffer.byteLength(JSON.stringify(value))
const budget = 24 * 1024

export const pageSpec = {
  name: 'meihua__result_read', operation: 'result_read',
  description: '应期表的 full_table 可原样传入本工具读取完整条件与依据。成员未内联时，用一次本工具的pointers读取1–6个节点（合计24KB），过大节点返回landing；也可继续用单pointer。只读本体系已保存的工具快照，不重新计算。pointer定位值；cursor按Unicode码点续读字符串或按目录成员续读，limit仅限制目录条数，不限制字符串字数。selection可按零基右开码点range、严格literal（重复时指定零基occurrence）或显式delimiter字符政策选末个已终止段；精确选段超预算须缩小，不截断冒称完整。哈希与coverage仅指保存的值或选段，不证明原书页、语义句读或OCR已核验。',
  inputSchema: {type:'object', additionalProperties:false, required:['record_id'], properties:{
    record_id:{type:'string', pattern:'^mr_[0-9a-f]{32}$'}, pointer:pointerSchema,
    pointers:{type:'array', items:pointerSchema, minItems:1, maxItems:6},
    cursor:{type:'integer', minimum:0}, limit:{type:'integer', minimum:1, maximum:100},
    selection:READ_SCHEMA.properties.selection,
  }},
}

function atPointer(root, pointer) {
  if (pointer === '') return root
  if (!pointer.startsWith('/') || /~(?![01])/.test(pointer)) throw new Error('JSON Pointer 格式错误')
  for (const item of pointer.slice(1).split('/')) {
    const key = item.replaceAll('~1','/').replaceAll('~0','~')
    if (root === null || typeof root !== 'object' || !Object.hasOwn(root,key) ||
        (Array.isArray(root) && !/^(0|[1-9]\d*)$/.test(key))) throw new Error('快照中不存在该路径')
    root = root[key]
  }
  return root
}

export function readPage(snapshot, args, policy) {
  // Keep the original local response shape for pre-upgrade record IDs.
  if (Object.hasOwn(args,'selection')) {
    const {record_id,...options}=args
    const page=selectPage(snapshot,options)
    return {ok:true,record_id,pages:[{...policy(snapshot,options),...page}]}
  }
  if (args.pointers && (args.pointer !== undefined || args.cursor !== undefined))
    throw new Error('请用单一路径续读，或单独填写 pointers。')
  const nodes = args.pointers ?? [args.pointer ?? '']
  const allowance = Math.floor(budget / nodes.length)
  const offset = args.cursor ?? 0
  const pages = nodes.map(pointer => {
    const value = atPointer(snapshot, pointer)
    const page = {pointer, ...policy(snapshot, {pointer})}
    if (!offset && bytes(value) <= allowance) return {...page, value, complete:true}
    const text = typeof value === 'string'
    if (!text && (!value || typeof value !== 'object')) throw new Error('标量无法续读')
    const values = text ? Array.from(value) : Object.keys(value)
    if (offset >= values.length) throw new Error('续读位置超出范围')
    const part = values.slice(offset, offset + (text ? Math.floor(allowance / 6) : args.limit ?? 50))
    const end = offset + part.length
    return {...page, cursor:offset, total:values.length, complete:false,
      ...(text ? {text:part.join('')} : {members:part}),
      ...(end < values.length ? {next_cursor:end} : {})}
  })
  return {ok:true, record_id:args.record_id, pages}
}

function preview(row, path, record_id) {
  const {timing_candidates:table, timing_candidate_pool:pool, chart, additional_analysis, ...base} = row
  const link = key => ({record_id, pointer:path + '/' + key})
  const result = {...base, chart, chart_ref:link('chart')}
  if (table) {
    const {additional_windows, candidates, ...summary} = table
    result.timing_candidates = {...summary, full_table:link('timing_candidates'),
      count:candidates.length, additional_count:additional_windows?.length ?? 0,
      ...(bytes(candidates) < 5000 ? {candidates} : {})}
  }
  if (pool) result.timing_candidate_pool = link('timing_candidate_pool')
  if (bytes(result) > budget) {
    result.chart = Object.fromEntries(['mainHexagram','changedHexagram','movingLineFact','bodyUseRows',
      'sceneGuidance','readingScope','availableScope','wholeNumberBasis'].map(k => [k,chart[k]]))
    result.more = '请用 chart_ref 读取完整盘面。'
  }
  if (additional_analysis) result.additional_analysis_ref = link('additional_analysis')
  return result
}

export function initialView(snapshot, basis) {
  const {data, record_id} = snapshot
  const result_meta = {source_record:record_id, input_basis:basis}
  if (!data.results) {
    const row=preview(data,'/data',record_id)
    if(data.additional_analysis && bytes([row,data.additional_analysis])<=budget)
      row.additional_analysis=data.additional_analysis
    return {ok:true,result_meta,data:row}
  }
  let results = data.results.map((row,i) => preview(row,'/data/results/'+i,record_id))
  if (bytes(results) > budget) results = results.map(({message_id,cast_id,chart_ref},i) => ({
    message_id, cast_id, chart_ref, record_ref:{record_id,pointer:'/data/results/'+i},
  }))
  return {ok:true, result_meta, data:{results}}
}
