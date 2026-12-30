import {dshSchema,publishSnapshot,readSnapshot} from './pages/adapter.mjs'
import {completeDayView} from './day-read.mjs'
import {callWithHistory} from './host-history.mjs'
import {localCall} from './local-client.mjs'
import {conversation} from './events.mjs'
import {initialView, pageSpec, readPage} from './result-read.mjs'

const id = {type:'string', minLength:1, maxLength:200}
const reference = {message_id:id, cast_id:id}
const evidence = {
  name:'meihua__evidence', operation:'evidence',
  description:'用原盘两个编号查取本地梅花易数规则原文和白话释义。时间起卦的依据不适用于报数起卦。',
  inputSchema:{type:'object', additionalProperties:false, required:['message_id','cast_id','rule'],
    properties:{...reference, rule:{type:'string',enum:['cast_method','moving_line','mutual','body_use','relation','season','evolution','timing']}}},
}
const review = {
  name:'meihua__check_reply', operation:'check_reply',
  description:'发送前按原盘校对拟回复的术语、应期和过度肯定措辞，返回修订文本。仅检查已支持的表达。',
  inputSchema:{type:'object', additionalProperties:false, required:['message_id','cast_id','text'],
    properties:{...reference,text:{type:'string', minLength:1, maxLength:20000}}},
}

export function specsFor(plugin) {
  return [...plugin.specs, pageSpec, evidence, review]
}

export async function executeTool(plugin, spec, args, context) {
  const native=context.profile.startsWith('dsh/')
  if(native && spec.name===pageSpec.name && args.record_id?.startsWith('rp_'))
    return readSnapshot(plugin,args,context)
  const mapped = plugin.mapRequest(args, spec, context)
  const raw = await callWithHistory(localCall,spec.operation, mapped, context)
  if (!raw.ok || ['evidence','check_reply'].includes(spec.operation)) return raw
  if(native && spec.name!==pageSpec.name) return publishSnapshot(plugin,spec,args,context,raw)
  const projected = plugin.project(raw)
  if (spec.operation === 'result_read') return readPage(projected, args, plugin.pagePolicy)
  const view = initialView(projected, plugin.inputBasis(mapped, spec, raw))
  return completeDayView(view, projected, mapped, context.source, plugin.pagePolicy)
}

export function installTools(ctx, plugin) {
  ctx.effect(() => ctx.skills.register({name:'meihua-method', source:'bundled',
    description:'梅花易数起卦、读盘、规则依据和应期取法。', content:plugin.method}))
  for (const spec of specsFor(plugin)) {
    ctx.effect(() => ctx.tools.register({
      name:spec.name, description:spec.description, parameters:dshSchema(spec),
      timeoutMs:100000, isConcurrencySafe:() => false,
      output:{schema:{type:'object',additionalProperties:true},
        render:(_args,value) => [{type:'text',text:JSON.stringify(value)}]},
      async execute(args, exec) {
        const result = await executeTool(plugin, spec, args, conversation(exec))
        if (!result.ok) throw new Error(JSON.stringify(result))
        return result
      },
    }))
  }
}
