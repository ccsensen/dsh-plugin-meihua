import {calculateMeihua} from './engine.mjs'

// The adapter sends the selected host calendar projection.
let input = ''
try {
  for await (const chunk of process.stdin) {
    input += chunk
    if (input.length > 32768) throw new Error('Input too large')
  }
  const params = JSON.parse(input)
  const result = calculateMeihua(params)
  result.calendarBasis = {
    timeZone: params.time_basis.calendar_timezone,
    geographicTimeZone: params.time_basis.geographic_timezone,
    clock: params.time_basis.statement,
    cast: params.time_basis.statement,
    ganzhi: '节气定年月，当地标准时子初换干支日',
    lineOrder: 'code 从初爻到上爻；余0取8或6',
    mutual: '纯乾/纯坤从变卦取互，其余从本卦取互',
  }
  process.stdout.write(JSON.stringify({ok:true,data:result}))
} catch (error) {
  process.stdout.write(JSON.stringify({ok:false,error:String(error.message)}))
  process.exitCode = 1
}
