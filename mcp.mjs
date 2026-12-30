#!/usr/bin/env node
import {randomUUID} from 'node:crypto'
import Ajv from 'ajv'
import {Server} from '@modelcontextprotocol/sdk/server/index.js'
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js'
import {ListToolsRequestSchema, CallToolRequestSchema} from '@modelcontextprotocol/sdk/types.js'
import {plugin} from './index.mjs'
import {executeTool, specsFor} from './src/tools.mjs'

// MCP tools do not have access to the client's conversation. Ask for a verbatim copy.
const ajv = new Ajv({strict:false, ownProperties:true})
const specs = new Map()
const tools = specsFor(plugin).map(spec => {
  const inputSchema = structuredClone(spec.inputSchema)
  if (['cast','read','check_reply'].includes(spec.operation)) {
    inputSchema.properties.user_text = {type:'string', minLength:1, maxLength:20000,
      description:'请逐字提供用户本轮原话，供核对报数、加数、场景和应期。'}
    if (spec.operation === 'cast') {
      inputSchema.properties.turn_id = {type:'string',minLength:1,maxLength:200,
        description:'同一轮重试时复用，换轮更换。未传时每次调用视为新轮次。'}
    }
  }
  specs.set(spec.name,{spec,validate:ajv.compile(inputSchema)})
  return {name:spec.name, description:spec.description, inputSchema}
})
const server = new Server({name:'dsh-plugin-meihua',version:'0.1.0-preview.1'},
  {capabilities:{tools:{}},instructions:plugin.method})
server.setRequestHandler(ListToolsRequestSchema, async () => ({tools}))
server.setRequestHandler(CallToolRequestSchema, async (request, extra) => {
  const entry = specs.get(request.params.name)
  const input = request.params.arguments ?? {}
  try {
    if (!entry || !entry.validate(input)) throw new Error('请按工具参数定义填写。' +
      (entry ? ajv.errorsText(entry.validate.errors) : '未知工具'))
    const {user_text,turn_id,...args} = input
    const source = user_text ?? (args.matter_scope==='specific_matter' ? args.question : '') ?? ''
    if (args.timing && !source.trim()) throw new Error('追问应期需要 user_text。')
    const profile = 'mcp/' + (process.env.MEIHUA_PROFILE || 'local')
    const result = await executeTool(plugin, entry.spec, args, {
      profile, source, turn:[profile, turn_id ?? randomUUID()], signal:extra.signal,
    })
    return {content:[{type:'text',text:JSON.stringify(result)}], isError:!result.ok}
  } catch (error) {
    return {content:[{type:'text',text:error.message}], isError:true}
  }
})
await server.connect(new StdioServerTransport())
