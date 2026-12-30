import {execFile} from 'node:child_process'
import {createHash} from 'node:crypto'
import {existsSync} from 'node:fs'
import {fileURLToPath} from 'node:url'

const runtime = fileURLToPath(new URL('../runtime/', import.meta.url))
const bridge = fileURLToPath(new URL('../runtime/bridge.py', import.meta.url))
const venv = fileURLToPath(new URL(process.platform === 'win32'
  ? '../.venv/Scripts/python.exe' : '../.venv/bin/python', import.meta.url))

export async function localCall(operation, args, context, hostHistory) {
  const python = process.env.MEIHUA_PYTHON || (existsSync(venv) ? venv : 'python3')
  const message = 'msg_' + createHash('sha256').update(JSON.stringify(context.turn)).digest('hex').slice(0, 32)
  const request = {operation, args, message, profile: context.profile, source: context.source,
    call_id:context.callId}
  const payload = JSON.stringify(request)
  if (Buffer.byteLength(payload) > 256 * 1024) throw new Error('本轮请求过长，请缩短输入。')
  // Keep the request limit independent of verified, internal history metadata.
  const input = hostHistory ? JSON.stringify({...request, host_history:hostHistory}) : payload
  if (Buffer.byteLength(input) > 4 * 1024 * 1024) throw new Error('历史记录过多，请指定原盘编号。')
  const env = {MEIHUA_NODE: process.execPath}
  for (const key of ['MCP_DATA_ROOT','PATH','HOME','USERPROFILE','SYSTEMROOT','WINDIR','TMP','TEMP','TMPDIR','LANG','LC_ALL',
    'MEIHUA_DATA_DIR','MEIHUA_SEQ_FORMULA','MEIHUA_CALENDAR_POLICY',
    'HECRS_HORARY_TIMING_CANDIDATES','HECRS_MEIHUA_TIMING','MEIHUA_TIMING_CANDIDATES','MEIHUA_TIMING']) {
    if (process.env[key] || (key.startsWith('HECRS_') && process.env[key] === '')) env[key] = process.env[key]
  }
  return new Promise((resolve, reject) => {
    const child = execFile(python, ['-I','-B','-X','utf8',bridge], {
      env, cwd: runtime, timeout: 90000, maxBuffer: 16 * 1024 * 1024,
      signal: context.signal, windowsHide: true, encoding: 'utf8',
    }, (error, output) => {
      if (error) return reject(new Error('无法完成本地计算，请检查 MCP_DATA_ROOT、MEIHUA_PYTHON 和运行环境。'))
      try {
        resolve(JSON.parse(output))
      } catch {
        reject(new Error('本地计算未返回有效 JSON。'))
      }
    })
    child.stdin.on('error', () => reject(new Error('无法写入本地计算进程。')))
    child.stdin.end(input)
  })
}
