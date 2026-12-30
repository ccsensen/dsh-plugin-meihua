import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdir,mkdtemp,writeFile,readFile,rm,symlink,rename} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {digest,loadResult,readResult,saveResult} from '../src/pages/index.mjs'
import {localCall} from '../src/local-client.mjs'
import {callWithHistory} from '../src/host-history.mjs'

const system='meihua'
async function fixture(t) {
  const root=await mkdtemp(join(tmpdir(),'host-pages-'))
  const cwd=join(root,'local'), dir=join(root,'session')
  const url='http://127.0.0.1:45992'
  for(const [name,value] of Object.entries({HECRS_DSH_BRIEF_ROOT:root,HECRS_HUB_URL:url,MEIHUA_DATA_DIR:cwd})) {
    const previous=process.env[name]
    process.env[name]=value
    t.after(()=>{if(previous==null)delete process.env[name];else process.env[name]=previous})
  }
  t.after(()=>rm(root,{recursive:true,force:true}))
  await mkdir(cwd)
  const owner='session', profile='dsh/local'
  const base=join(dir,'.hecrs-results',digest(owner),system)
  await mkdir(base,{recursive:true})
  const call={agent:{session:{id:owner,header:{cwd:dir}}},callId:'unique',turn:[owner,1],
    profile,cwd,ownerSessionId:profile}
  const index={conversation_id:owner,request_id:'turn',session_access:{url,token:'test-only'}}
  const indexFile=join(dir,'index.json')
  await writeFile(indexFile,JSON.stringify(index))
  const value={ok:true,data:{name:'历史盘',sequence:4}}
  const hash=digest(value),id='rp_'+hash, file=join(base,id+'.json')
  const text=JSON.stringify({owner,system,value,sha256:hash})
  await writeFile(file,text)
  return {call,id,value,file,text,index,indexFile,dir}
}

test('DSH can read an immutable host page without importing it or altering either store',async t=>{
  const {call,id,value,file,text,indexFile}=await fixture(t)
  t.mock.method(globalThis,'fetch',()=>assert.fail('page reads must be offline'))
  const page=await readResult(call,system,{record_id:id,pointer:'/data/name'})
  assert.equal(page.value,'历史盘')
  assert.equal(await readFile(file,'utf8'),text)
  const child={...call,agent:{session:{id:'child',header:{...call.agent.session.header,origin:'subagent',parentSession:'session'}}}}
  assert.deepEqual(await loadResult(child,system,id),value)
  await writeFile(indexFile,'{}')
  await assert.rejects(loadResult(call,system,id),/RESULT_NOT_FOUND/)
  assert.equal(await saveResult(call,system,value),id)
  assert.deepEqual(await loadResult(call,system,id),value)
})

test('foreign sessions, invalid bindings, symlinks and corrupt receipts fail closed',async t=>{
  const {call,id,file,text,index,indexFile}=await fixture(t)
  const reject=()=>assert.rejects(loadResult(call,system,id),/RESULT_(NOT_FOUND|INVALID)/)
  for(const entry of [{conversation_id:'other'},{request_id:''},{session_access:{}},
    {session_access:{url:'http://127.0.0.1:9998',token:'test-only'}}]){
    await writeFile(indexFile,JSON.stringify({...index,...entry}))
    await reject()
  }
  await writeFile(indexFile,JSON.stringify(index))
  const data=JSON.parse(text)
  for(const edit of [{owner:'other'},{system:'other'},{sha256:'0'.repeat(64)},{value:{ok:false}}]){
    await writeFile(file,JSON.stringify({...data,...edit}))
    await reject()
  }
  await writeFile(file,text)
  await rename(file,file+'.link')
  await symlink(file+'.link',file)
  await reject()
})

test('a broken local page cannot be hidden by a correct host page',async t=>{
  const {call,id,value}=await fixture(t)
  await saveResult(call,system,value)
  await writeFile(join(call.cwd,'result-pages',digest(call.ownerSessionId),system,id+'.json'),'{')
  await assert.rejects(loadResult(call,system,id),/RESULT_NOT_FOUND/)
})

test('only an explicit local miss may use the matching Hub lease, with no retry on denial',async t=>{
  const {call,index,indexFile}=await fixture(t)
  const [op,args,code,reply]=['read',{message_id:'m',cast_id:'mh_one'},'CHART_NOT_FOUND',
    {ok:true,data:{results:[{message_id:'m',cast_id:'mh_one'}]}}]
  const missing=async()=>({ok:false,code})
  const run=local=>callWithHistory(local,op,args,call)
  let hits=0, payload, status=403
  t.mock.method(globalThis,'fetch',async(url,init)=>{
    hits++
    payload={url,auth:init.headers.authorization,redirect:init.redirect,...JSON.parse(init.body)}
    return Response.json(status===200?reply:{ok:false,code:'unauthorized'},{status})
  })
  const success={ok:true,local:true}
  assert.equal(await run(async()=>success),success)
  assert.equal((await run(async()=>({ok:false,code:'INVALID_INPUT'}))).code,'INVALID_INPUT')
  delete process.env.HECRS_HUB_URL
  assert.equal((await run(missing)).code,code)
  process.env.HECRS_HUB_URL=index.session_access.url
  await writeFile(indexFile,JSON.stringify({...index,conversation_id:'other'}))
  assert.equal((await run(missing)).code,code)
  assert.equal(hits,0)
  await writeFile(indexFile,JSON.stringify(index))
  assert.equal((await run(missing)).code,'unauthorized')
  assert.equal(hits,1)
  assert.deepEqual(payload,{url:index.session_access.url+'/plugins/invoke',auth:'Bearer test-only',
    redirect:'error',plugin:system,operation:op,payload:args,session_id:'session',request_id:'turn',call_id:'unique'})
  status=200
  assert.deepEqual(await run(missing),reply)
  assert.equal(hits,2)
  reply.data.results[0].cast_id='wrong'
  assert.equal((await run(missing)).code,'RESULT_INVALID')
})

test('time casts ask the original authority only for an overlapping historic slot',async t=>{
  const {call,file}=await fixture(t)
  const value={ok:true,data:{cast_id:'old',chart:{},input:{method:'time',
    calendar_facts:{hour_window:{utc_intervals:[[20,40]]}}}}}
  const sha256=digest(value)
  await writeFile(join(file,'..','rp_'+sha256+'.json'),JSON.stringify({owner:'session',system,sha256,value}))
  const request=async slot=>callWithHistory(async (op,args,ctx,probe)=>probe?
    {ok:false,code:'CHECK_HOST_HOUR',details:{windows:[slot]}}:{ok:true,local:true},'cast',{method:'time'},call)
  const post=t.mock.method(globalThis,'fetch',async()=>Response.json(value))
  assert.deepEqual(await request('40/60'),{ok:true,local:true})
  assert.equal(post.mock.callCount(),0)
  assert.deepEqual(await request('20/40'),value)
  assert.equal(post.mock.callCount(),1)
})

test('a missing or untrusted host never changes normal independent operation',async t=>{
  const {call,id,index,indexFile}=await fixture(t)
  t.mock.method(globalThis,'fetch',()=>assert.fail('unexpected HTTP call'))
  const mcp={...call,profile:'mcp/standalone'}
  await assert.rejects(loadResult(mcp,system,id),/RESULT_NOT_FOUND/)
  const other={...call,agent:{session:{...call.agent.session,id:'foreign'}},turn:['foreign',1]}
  await assert.rejects(loadResult(other,system,id),/RESULT_NOT_FOUND/)
  const [op,args,code]=['read',{message_id:'m',cast_id:'mh_one'},'CHART_NOT_FOUND',
    {ok:true,data:{results:[{message_id:'m',cast_id:'mh_one'}]}}]
  const fail=async()=>({ok:false,code})
  assert.equal((await callWithHistory(fail,op,args,mcp)).code,code)
  await writeFile(indexFile,JSON.stringify({...index,session_access:{url:'http://127.0.0.1:8080',token:'test-only'}}))
  assert.equal((await callWithHistory(fail,op,args,call)).code,code)
})

test('DSH reuses the matching time chart when another matter is stored locally',async t=>{
  const {call,file}=await fixture(t)
  const params={method:'time',date:'2026-10-06T14:30:00+08:00',matter_scope:'specific_matter'}
  let seq=0
  const run=(question,args={})=>callWithHistory(localCall,'cast',{...params,question,...args},
    {...call,source:question,turn:['session',++seq],callId:String(seq)})
  const first='项目进度如何？', second='周末出行顺利吗？'
  const local=await run(second)
  assert.ok(local.data?.cast_id)
  const data=structuredClone(local.data)
  data.cast_id='mh_'+'a'.repeat(32)
  data.input.question=first
  const value={ok:true,data}, sha256=digest(value)
  await writeFile(join(file,'..','rp_'+sha256+'.json'),JSON.stringify({owner:'session',system,sha256,value}))
  const post=t.mock.method(globalThis,'fetch',async()=>Response.json(value))
  assert.equal((await run(second)).data.cast_id,local.data.cast_id)
  assert.equal((await run('新事项怎么样？')).code,'QUESTION_SEQ_REQUIRED')
  assert.equal(post.mock.callCount(),0)
  assert.equal((await run(first)).data.cast_id,data.cast_id)
  assert.equal((await run(first,{question_seq:1})).data.cast_id,data.cast_id)
  assert.equal(post.mock.callCount(),2)
})

test('a time cast sees matching charts from every batch before selecting one',async t=>{
  const {call,file}=await fixture(t)
  const expected=new Set()
  for(let i=0;i<515;i++) {
    const id='mh_'+String(i).padStart(32,'0')
    const relevant=i%3!==0
    if(relevant)expected.add(id)
    const value={ok:true,data:{cast_id:id,input:{method:'time',question:'事项'+i,
      calendar_facts:{hour_window:{utc_intervals:[relevant?[20,40]:[40,60]]}}}}}
    const sha256=digest(value)
    await writeFile(join(file,'..','rp_'+sha256+'.json'),JSON.stringify({owner:'session',system,sha256,value}))
  }
  t.mock.method(globalThis,'fetch',()=>assert.fail('unexpected Hub call'))
  const probe=async(op,args,ctx,history)=>history===true?
    {ok:false,code:'CHECK_HOST_HOUR',details:{windows:['20/40'],local:true}}:history
  const rows=await callWithHistory(probe,'cast',{method:'time'},call)
  assert.equal(rows.length,expected.size)
  assert.deepEqual(new Set(rows.map(row=>row.cast_id)),expected)
})

test('a changed lease stops the lookup before local selection or a Hub call',async t=>{
  const {call,index,indexFile}=await fixture(t)
  t.mock.method(globalThis,'fetch',()=>assert.fail('unexpected Hub call'))
  const probe=async(op,args,ctx,history)=>{
    assert.equal(history,true)
    await writeFile(indexFile,JSON.stringify({...index,request_id:'different'}))
    return {ok:false,code:'CHECK_HOST_HOUR',details:{windows:['20/40'],local:true}}
  }
  await assert.rejects(callWithHistory(probe,'cast',{method:'time'},call),/RESULT_ACCESS_DENIED/)
})
