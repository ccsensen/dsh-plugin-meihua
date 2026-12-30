import {MULTI_READ_BUDGET} from './index.mjs'

const bytes=value=>Buffer.byteLength(JSON.stringify(value))
const complete=node=>node?.found===true && node.ok!==false && node.coverage?.exhaustive===true
  && node.next_cursor==null && Object.hasOwn(node,'value')

// A batch may return a directory or a preview. Only retry a known leaf,
// never the whole chart. Single reads count Unicode codepoints, not bytes.
async function readLeaf(read,record_id,pointer) {
  let cursor=0,text=''
  for(let i=0;i<2;i++){
    const row=await read({record_id,pointer,cursor})
    if(row.source_record!==record_id || row.pointer!==pointer || !row.found || !row.ok)return
    if(!cursor && complete(row))return row.value
    if(typeof row.value!=='string' || row.source_start!==cursor ||
      row.source_end!==cursor+Array.from(row.value).length)return
    text+=row.value
    if(bytes(text)>MULTI_READ_BUDGET)return
    if(row.reached_source_end && row.source_end===row.total_codepoints)return text
    if(row.next_cursor!==row.source_end || row.next_cursor<=cursor)return
    cursor=row.next_cursor
  }
}

// Opt-in, response-only. Plans come from the specialist, never tool arguments.
// Read only the two snapshots issued for this call and retain the legacy page.
export async function appendAutoRead(page,plan,read) {
  try {
    const id=page.result_meta?.source_record
    if(!id || id!==page.source_record || Object.hasOwn(page,'auto_read'))return page
    const request=plan()
    if(!request?.fields.length || request.fields.length>6)return page
    const groups=new Map(),pending=new Set()
    for(const {pointer,valid,supplement} of request.fields){
      if(pending.has(pointer))continue
      pending.add(pointer)
      const ref=page.additional_analysis_ref
      if(supplement && (!ref?.record_id || !pointer.startsWith(ref.pointer+'/')))continue
      const record=supplement?ref.record_id:id
      if(!groups.has(record))groups.set(record,new Map())
      groups.get(record).set(pointer,valid)
    }
    const values={}
    const result=()=>({...page,auto_read:{...request.scope,complete:!pending.size,values,missing:[...pending]}})
    if(bytes(result())>MULTI_READ_BUDGET)return page
    let retried=false
    for(const [record_id,fields] of groups){
      // One failed supplemental read must not discard verified chart fields.
      const batch=await read({record_id,pointers:[...fields.keys()]}).catch(()=>null)
      if(!batch?.ok || batch.source_record!==record_id || !Array.isArray(batch.results))continue
      for(const [pointer,valid] of fields){
        const node=batch.results.find(row=>row.pointer===pointer)
        if(!node?.found || node.ok===false)continue
        let value
        if(complete(node))value=node.value
        else if(!retried){
          retried=true
          value=await readLeaf(read,record_id,pointer).catch(()=>undefined)
        }
        if(value===undefined || !valid(value))continue
        values[pointer]=value
        pending.delete(pointer)
        if(bytes(result())>MULTI_READ_BUDGET){
          delete values[pointer]
          pending.add(pointer)
        }
      }
    }
    return result()
  } catch {
    // A missing or unreadable snapshot cannot invalidate a successful cast.
    return page
  }
}
