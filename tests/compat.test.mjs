import assert from 'node:assert/strict'
import test from 'node:test'
import {mkdtemp,rm} from 'node:fs/promises'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {fileURLToPath} from 'node:url'
import {Client} from '@modelcontextprotocol/sdk/client/index.js'
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js'
import {executeTool,specsFor} from '../src/tools.mjs'
import {plugin} from '../index.mjs'
import {conversation} from '../src/events.mjs'
import {localCall} from '../src/local-client.mjs'

const source='用梅花报数17和28看面试能否成功，请结合日辰辅助分析和互卦卦辞、象辞。'
const args={method:'number_pair',numbers:[17,28],matter_scope:'specific_matter',question:source,
  question_scene:'事业',include_day_analysis:true,timing:{pace:'far'}}
async function home(t) {
  const path=await mkdtemp(join(tmpdir(),'meihua-compat-'))
  t.after(()=>rm(path,{recursive:true,force:true}))
  return path
}

test('DSH cast retries are atomic and scoped to a message and host call',async t=>{
  const dir=await home(t)
  const old=process.env.MEIHUA_DATA_DIR
  process.env.MEIHUA_DATA_DIR=dir
  t.after(()=>{if(old===undefined)delete process.env.MEIHUA_DATA_DIR
    else process.env.MEIHUA_DATA_DIR=old})
  const question='请用梅花报数17和28看面试能否成功。'
  const input={method:'number_pair',matter_scope:'specific_matter',question,numbers:[17,28]}
  const ctx=(callId,seq=1)=>conversation({callId,agent:{session:{id:'s1',events:[
    {type:'user/message',seq,data:{source:{kind:'user'},content:question}}
  ]}}})
  const cast=(args,id,seq)=>localCall('cast',args,ctx(id,seq))
  const [a,b]=await Promise.all([cast(input,'call-a'),cast(input,'call-a')])
  assert.ok(a.ok && b.ok)
  assert.deepEqual(a,b)
  const reordered=Object.fromEntries(Object.entries(input).reverse())
  assert.deepEqual(await cast(reordered,'call-a'),a)
  const conflict=await cast({...input,numbers:[17,29]},'call-a')
  assert.equal(conflict.code,'CALL_CONFLICT')
  const {message_id,cast_id}=a.data
  const history=await localCall('read',{message_id},ctx('read'))
  assert.deepEqual(history.data.results.map(row=>row.cast_id),[cast_id])
  assert.deepEqual(await localCall('result_read',{record_id:a.record_id},ctx('page')),a)
  assert.doesNotMatch(JSON.stringify(a),/_cast_fingerprint/)
  const other=await cast(input,'call-b')
  assert.notEqual(other.data.cast_id,cast_id)
  assert.notEqual((await cast(input,'call-a',2)).data.cast_id,cast_id)
  assert.deepEqual(await cast(input,'call-a'),a)
})

test('DSH far timing keeps pool, pages day facts, and reads the same cast',async t=>{
  const dir=await home(t)
  const old=process.env.MEIHUA_DATA_DIR
  process.env.MEIHUA_DATA_DIR=dir
  t.after(()=>{if(old===undefined)delete process.env.MEIHUA_DATA_DIR
    else process.env.MEIHUA_DATA_DIR=old})
  const context={source,profile:'dsh/test',turn:['test',1]}
  const run=(operation,input)=>executeTool(plugin,specsFor(plugin).find(s=>s.operation===operation),input,context)
  const out=await run('cast',args)
  assert.equal(out.ok,true)
  const record_id=out.result_meta.source_record
  const read=async pointer=>(await run('result_read',{record_id,pointer})).value
  assert.equal(await read('/data/rule_version'),'hecrs-meihua.calendar-v2')
  const cast_id=await read('/data/cast_id'),message_id=await read('/data/message_id')
  assert.ok(cast_id && message_id)
  if(out.landing) {
    assert.equal(out.auto_read.cast_id,cast_id)
    assert.equal(out.auto_read.complete,true)
    assert.equal(out.auto_read.values['/data/chart/nuclearHexagram/name'],await read('/data/chart/nuclearHexagram/name'))
  }
  assert.ok((await run('result_read',{record_id,pointer:'/data/timing_candidate_pool'})).found)
  assert.equal(await read('/data/chart/dayAnalysis/available'),true)
  const original=await run('result_read',{record_id,pointer:'/data/chart/indirectAnalysis'})
  assert.equal(original.found,false)
  const extra=out.additional_analysis ?? (await run('result_read',out.additional_analysis_ref)).value
  assert.ok(extra.analysis.indirectAnalysis)
  assert.ok(extra.analysis.numberPairDetails)
  const next=await run('read',{cast_id,message_id,include_day_analysis:true})
  const stored=next.result_meta.source_record
  const version=await run('result_read',{record_id:stored,pointer:'/data/schema_version'})
  assert.equal(version.value,'hecrs-meihua-message-v1')
  const history=await run('result_read',{record_id:stored,pointer:'/data/results/0/cast_id'})
  assert.equal(history.value,cast_id)
  const reviewed=await run('check_reply',{cast_id,message_id,text:'建议核对用人单位的通知。'})
  assert.equal(reviewed.ok,true)
  context.profile='dsh/other'
  await assert.rejects(read('/data/cast_id'),/RESULT_NOT_FOUND/)
})

test('stdio legacy number inputs stay intact, optional evidence lives beside the chart',async t=>{
  const client=new Client({name:'meihua-test',version:'1.0.0'})
  const env={MEIHUA_DATA_DIR:await home(t),PATH:process.env.PATH}
  if (process.env.MCP_DATA_ROOT) env.MCP_DATA_ROOT = process.env.MCP_DATA_ROOT
  if(process.env.MEIHUA_PYTHON)env.MEIHUA_PYTHON=process.env.MEIHUA_PYTHON
  await client.connect(new StdioClientTransport({command:process.execPath,
    args:[fileURLToPath(new URL('../mcp.mjs',import.meta.url))],env}))
  t.after(()=>client.close())
  async function call(name,input) {
    const response=await client.callTool({name,arguments:input})
    assert.ok(!response.isError,response.content[0].text.slice(0,180))
    return JSON.parse(response.content[0].text)
  }
  const out=await call('meihua__cast',{matter_scope:'specific_matter',method:'number_pair',
    numbers:[17,28],question:'面试能成功吗？',timing:{whole_number:null}})
  const record_id=out.result_meta.source_record
  const {pages}=await call('meihua__result_read',{record_id,
    pointers:['/data/input/numbers','/data/additional_analysis/applied_rules','/data/rule_version','/data/message_id']})
  assert.equal(pages[2].value,'hecrs-meihua.calendar-v2')
  const history=await call('meihua__read',{message_id:pages[3].value})
  const stored=await call('meihua__result_read',{record_id:history.result_meta.source_record,
    pointers:['/data/schema_version','/data/results/0/rule_version']})
  assert.equal(stored.pages[0].value,'hecrs-meihua-message-v1')
  assert.equal(stored.pages[1].value,'hecrs-meihua.calendar-v2')
  assert.deepEqual(pages[0].value,[17,28])
  assert.ok(pages[1].value.includes('MH5'))
  const alias=await call('meihua__result_read',{record_id,pointers:[
    '/data/chart/indirectAnalysis','/data/additional_analysis/analysis/indirectAnalysis']})
  assert.ok(alias.pages[0].value)
  assert.deepEqual(alias.pages[0].value,alias.pages[1].value)
  const part=await call('meihua__result_read',{record_id,pointer:'/data/cast_id',
    selection:{kind:'range',start:0,end:3}})
  assert.equal(part.pages[0].value,'mh_')
  const retryArgs={matter_scope:'specific_matter',method:'number_pair',
    numbers:[17,28],question:'面试能成功吗？',turn_id:'retry'}
  const first=await call('meihua__cast',retryArgs)
  const again=await call('meihua__cast',retryArgs)
  assert.equal(first.result_meta.source_record,again.result_meta.source_record)
  assert.notEqual(first.result_meta.source_record,out.result_meta.source_record)
  const changed=await call('meihua__cast',{...retryArgs,numbers:[17,29]})
  assert.notEqual(first.result_meta.source_record,changed.result_meta.source_record)
  const general=await call('meihua__cast',{matter_scope:'specific_matter',question:'这个计划如何？',method:'time'})
  const table=await call('meihua__result_read',{record_id:general.result_meta.source_record,
    pointer:'/data/additional_analysis/applied_rules'})
  assert.ok(table.pages[0].value.includes('MH1'))
})

test('MH6 removes exported references without deleting quotes, links or inline code',async t=>{
  const old=process.env.MEIHUA_DATA_DIR
  process.env.MEIHUA_DATA_DIR=await home(t)
  t.after(()=>{if(old===undefined)delete process.env.MEIHUA_DATA_DIR
    else process.env.MEIHUA_DATA_DIR=old})
  const question='客户已经验收，拖欠的尾款能否到账？'
  const ctx={turn:['mh6',1],profile:'dsh/mh6',source:question,callId:'cast'}
  const cast=await localCall('cast',{date:'2026-12-30T15:39:25',method:'number_triplet',numbers:[1,4,1],
    question_scene:'求财',matter_scope:'specific_matter',question},ctx)
  assert.equal(cast.ok,true)
  const {cast_id,message_id}=cast.data
  const text='“原文”[e:ecccf20d8521f8]【p:ecccf20d8521f8】［e:ecccf20d8521f8:s2］（o:meihua:财运）[x:总论]。'
  const keep='`[e:ecccf20d8521f8]` [e:ecccf20d8521f8](#note) [普通说明] [e:1234] （o:meihua:求财）'
  const checked=await localCall('check_reply',{cast_id,message_id,text:text+keep},{...ctx,callId:'reply'})
  assert.ok(checked.data.text.includes('“原文”。'+keep),checked.data.text)
})

test('MH9 forwards both host and local timing flags to cast and history calls',async t=>{
  const keys=['HECRS_HORARY_TIMING_CANDIDATES','HECRS_MEIHUA_TIMING','MEIHUA_TIMING_CANDIDATES','MEIHUA_TIMING']
  const saved=[...keys,'MEIHUA_DATA_DIR'].map(k=>[k,process.env[k]])
  t.after(()=>{for(const [k,v] of saved){if(v===undefined)delete process.env[k];else process.env[k]=v}})
  process.env.MEIHUA_DATA_DIR=await home(t)
  for(const [index,key] of [...keys,null].entries()){
    for(const name of keys)delete process.env[name]
    if(key)process.env[key]='0'
    const ctx={turn:['flags',index],source,profile:'dsh/mh9',callId:'cast'}
    const cast=await localCall('cast',args,ctx)
    assert.ok(cast.ok)
    const {cast_id,message_id}=cast.data
    const history=await localCall('read',{cast_id,message_id},{...ctx,callId:'history'})
    assert.ok(history.ok)
    for(const row of [cast.data,history.data.results[0]]){
      assert.equal(Object.hasOwn(row,'timing_candidate_pool'),!key,key??'default')
    }
  }
})
