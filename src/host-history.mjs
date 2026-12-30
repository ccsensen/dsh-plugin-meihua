// The DSH session, never model arguments or a local profile override, owns host files.
import {createHash} from 'node:crypto'
import {constants} from 'node:fs'
import {lstat,open,opendir} from 'node:fs/promises'
import {isAbsolute,join,resolve} from 'node:path'

const system='meihua'
// One file is decoded at a time. These are also the thresholds for
// renewing the session check during a long directory scan.
const maxPageBytes=64*1024*1024
const batchFiles=512
const digest=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex')
const missing=()=>Error('RESULT_NOT_FOUND')
const pageId=/^rp_[0-9a-f]{64}$/

async function readJson(path,limit) {
  const file=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
  try {
    const stat=await file.stat()
    if(!stat.isFile() || stat.size>limit)throw missing()
    return JSON.parse(await file.readFile('utf8'))
  } finally { await file.close() }
}

function internalOrigin(value) {
  if(typeof value!=='string')return
  const url=new URL(value)
  if(url.protocol!=='http:' || !url.port || url.pathname!=='/' || url.username ||
    url.password || url.search || url.hash)return
  const trusted=(process.env.HECRS_INTERNAL_HTTP_TRUSTED_HOSTS??'').toLowerCase().split(',').map(v=>v.trim())
  if(['127.0.0.1','localhost','[::1]'].includes(url.hostname) ||
    (process.env.HECRS_INTERNAL_HTTP_HOST_ISOLATED==='1' && trusted.includes(url.hostname)))return url.origin
}

async function hostSession(context) {
  const session=context.agent?.session
  const header=session?.header, cwd=header?.cwd
  const child=header?.origin==='subagent'
  const owner=child?header.parentSession:session?.id
  if(!context.profile?.startsWith('dsh/') || !session?.id || !owner || typeof owner!=='string' ||
    context.turn?.[0]!==owner || !isAbsolute(cwd??''))return
  try {
    const root=process.env.HECRS_DSH_BRIEF_ROOT
    if(root && (/[\\/]/.test(owner) || ['.','..'].includes(owner) || resolve(cwd)!==resolve(root,owner)))return
    if(!(await lstat(cwd)).isDirectory())return
    const index=await readJson(join(cwd,'index.json'),512000)
    const access=index.session_access, url=internalOrigin(access?.url)
    if(!url || index.conversation_id!==owner || typeof index.request_id!=='string' ||
      !index.request_id || (context.requestId && context.requestId!==index.request_id) ||
      (index._brief_index && index._brief_index.conversation_id!==owner) ||
      (process.env.HECRS_HUB_URL && internalOrigin(process.env.HECRS_HUB_URL)!==url) ||
      typeof access.token!=='string' || !/^[!-~]{1,256}$/.test(access.token))return
    return {cwd,owner,child,url,token:access.token,requestId:index.request_id}
  } catch { return undefined }
}

async function hostDirectory(host) {
  let dir=host.cwd
  for(const part of ['.hecrs-results',digest(host.owner),system]) {
    dir=join(dir,part)
    if(!(await lstat(dir)).isDirectory())throw missing()
  }
  return dir
}

async function verified(host,dir,id) {
  const data=await readJson(join(dir,id+'.json'),maxPageBytes)
  if(data?.owner!==host.owner || data.system!==system)throw missing()
  if(!Object.hasOwn(data,'value') || data.sha256!==digest(data.value) || id!=='rp_'+data.sha256)
    throw Error('RESULT_INVALID')
  return data.value
}

export async function readHostPage(context,kind,id) {
  if(kind!==system || typeof id!=='string' || !pageId.test(id))throw missing()
  const host=await hostSession(context)
  if(!host)throw missing()
  try {
    return await verified(host,await hostDirectory(host),id)
  } catch(error) {
    if(error.message==='RESULT_INVALID')throw error
    throw missing()
  }
}

// Only the operator's pinned Hub may receive business calls. A workspace file
// alone cannot opt an independent installation into network access.
async function broker(context) {
  if(!process.env.HECRS_HUB_URL || typeof context.callId!=='string' || !context.callId)return
  const host=await hostSession(context)
  if(!host)return
  return host
}

async function currentSession(context,host) {
  context.signal?.throwIfAborted()
  const active=await broker(context)
  return active && active.requestId===host.requestId && active.owner===host.owner &&
    active.token===host.token && active.url===host.url && active.child===host.child && active.cwd===host.cwd
}

async function invoke(host,context,operation,payload) {
  if(host.child && !(system==='meihua' && operation==='read' && !payload.timing))return {ok:false,code:'CHILD_READ_ONLY'}
  if(!(await currentSession(context,host)))return {ok:false,code:'RESULT_ACCESS_DENIED'}
  const body=JSON.stringify({plugin:system,operation,payload,call_id:context.callId,
    session_id:host.owner,request_id:host.requestId})
  if(Buffer.byteLength(body)>512000)return {ok:false,code:'INVALID_INPUT'}
  const timeout=AbortSignal.timeout(90000)
  try {
    const response=await fetch(host.url+'/plugins/invoke',{method:'POST',redirect:'error',body,
      headers:{'content-type':'application/json',authorization:'Bearer '+host.token},
      signal:context.signal?AbortSignal.any([timeout,context.signal]):timeout})
    const result=await response.json()
    if(!response.ok || result?.ok!==true)
      return {ok:false,code:result?.code||'PROVIDER_UNAVAILABLE',...(result?.issues?{issues:result.issues}:{})}
    if(!matches(result,payload,operation,host.owner))return {ok:false,code:'RESULT_INVALID'}
    return result
  } catch {
    context.signal?.throwIfAborted()
    return {ok:false,code:'PROVIDER_UNAVAILABLE'}
  }
}

// Hints only. Never infer access or return business records from these files.
// The Hub makes the authoritative reuse, expiry and ownership decisions.
async function previousSession(context) {
  const host=await broker(context)
  if(!host)return
  try { return {host,dir:await hostDirectory(host)} }
  catch(error) {
    if(error.code==='ENOENT')return
    throw missing()
  }
}

// Keep the directory cursor open across batches. Do not choose a cast
// until every page has been verified, including pages after a checkpoint.
async function* receipts(context,host,dir) {
  let bytes=0, count=0
  for await(const entry of await opendir(dir)) {
    context.signal?.throwIfAborted()
    if(!/^rp_[0-9a-f]{64}\.json$/.test(entry.name))continue
    if(!entry.isFile())throw Error('RESULT_STORAGE_UNSAFE')
    const {size}=await lstat(join(dir,entry.name))
    if(size>maxPageBytes)throw Error('RESULT_TOO_LARGE')
    if(count===batchFiles || bytes+size>maxPageBytes) {
      if(!(await currentSession(context,host)))throw Error('RESULT_ACCESS_DENIED')
      count=0
      bytes=0
    }
    count++
    bytes+=size
    yield await verified(host,dir,entry.name.slice(0,-5))
  }
  if(!(await currentSession(context,host)))throw Error('RESULT_ACCESS_DENIED')
}

async function historyHints(context,{host,dir},windows) {
  const hints=new Map()
  for await(const value of receipts(context,host,dir))collect(hints,value,windows)
  return [...hints.values()]
}

function collect(hints,value,requested) {
  const data=value?.data
  for(const item of Array.isArray(data?.results)?data.results:[data]) {
    const input=item?.input, id=item?.cast_id
    if(typeof id!=='string' || !id || input?.method!=='time' || hints.has(id))continue
    const facts=input.calendar_facts, windows=[]
    for(const pair of facts?.hour_window?.utc_intervals??[]) {
      if(!Array.isArray(pair) || pair.length!==2 || !pair.every(Number.isSafeInteger))continue
      if(facts.utc_us!=null && !(pair[0]<=facts.utc_us && facts.utc_us<pair[1]))continue
      const window=pair.join('/')
      if(requested.includes(window))windows.push(window)
    }
    if(!windows.length)continue
    const {question,question_seq,local_date,addition_strategy,recast_of}=input
    hints.set(id,{cast_id:id,windows,question,question_seq,local_date,addition_strategy,recast_of,
      place:input.time_basis?.place,policy:input.time_basis?.policy,
      jie:facts.absolute?.jie?.utc_us,lunar_base:facts.lunar_base})
  }
}

function matches(result,args,operation) {
  if(operation==='cast')return !!result.data?.cast_id && !!result.data.chart
  const rows=result.data?.results
  return Array.isArray(rows) && rows.length>0 && rows.every(row=>row?.message_id===args.message_id &&
    (!args.cast_id || row.cast_id===args.cast_id))
}

export async function callWithHistory(local,operation,args,context) {
  const history=operation==='cast' && (args.method??'time')==='time'?await previousSession(context):null
  const raw=await local(operation,args,context,!!history)
  if(operation==='read' && raw?.code==='CHART_NOT_FOUND') {
    const host=await broker(context)
    if(host)return invoke(host,context,operation,args)
  }
  if(history && raw?.code==='CHECK_HOST_HOUR') {
    const hints=await historyHints(context,history,raw.details?.windows??[])
    if(!hints.length)return local(operation,args,context)
    if(raw.details.local) {
      const chosen=await local(operation,args,context,hints)
      if(chosen?.code!=='USE_HOST_CAST')return chosen
    }
    return invoke(history.host,context,operation,args)
  }
  return raw
}
