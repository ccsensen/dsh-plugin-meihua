const lines = {
  0: ['初六', '六二', '六三', '六四', '六五', '上六'],
  1: ['初九', '九二', '九三', '九四', '九五', '上九'],
}
const instruction = '说明动爻时原样引用本盘 movingLineFact.description 一次。爻名和变化方向以该句为准，不自行推算。缺少该字段时不推断阴阳或引用爻辞。'

function validHexagram(hexagram) {
  return typeof hexagram?.code === 'string' && /^[01]{6}$/.test(hexagram.code)
    && typeof hexagram.name === 'string' && /^[\p{Script=Han}]{1,8}$/u.test(hexagram.name)
}

export function movingLineFact(chart) {
  const {mainHexagram: main, changedHexagram: next, movingLine: position} = chart
  const resolved = chart.castMeta?.resolvedNumbers?.moving
  if (!Number.isInteger(position) || position < 1 || position > 6
      || (resolved !== undefined && resolved !== position)
      || !validHexagram(main) || !validHexagram(next)) return

  // The engine stores the bottom line first. Only the recorded moving bit may differ.
  const index = position - 1
  for (let i = 0; i < 6; i++) {
    if ((main.code[i] !== next.code[i]) !== (i === index)) return
  }
  const lineName = lines[main.code[index]][index]
  const original = main.code[index] === '1' ? '阳' : '阴'
  const changed = next.code[index] === '1' ? '阳' : '阴'
  const direction = original + '变' + changed
  return {position, lineName, original, changed, direction,
    description: `${main.name}${lineName}发动，由${direction}，变卦为${next.name}。`}
}

function recordFact(record) {
  const fact = record?.chart && movingLineFact(record.chart)
  return {
    ...(record?.cast_id != null ? {cast_id: record.cast_id} : {}),
    ...(record?.message_id ? {message_id: record.message_id} : {}),
    ...(fact ? {movingLineFact: fact} : {}),
  }
}

// The clock-only landing page retains input_basis even when it omits the chart.
export function movingLineBasis(_args, _spec, {data}) {
  const records = Array.isArray(data?.results) ? data.results : [data]
  if (!records.some(row => row?.chart)) return
  return records.length === 1
    ? {...recordFact(records[0]), instruction}
    : {records: records.map(recordFact), instruction: '按 cast_id 区分各盘。' + instruction}
}

// Annotate reads separately from the archived value and its original record ID.
export function movingLinePage({data}, {pointer}) {
  const match = /^\/data(?:\/results\/(0|[1-9]\d*))?\/chart(?:\/movingLine)?$/.exec(pointer)
  if (!match) return {}
  const record = match[1] === undefined ? data : data?.results?.[match[1]]
  if (!record?.chart) return {}
  return {auditNote: {...recordFact(record), instruction}}
}
