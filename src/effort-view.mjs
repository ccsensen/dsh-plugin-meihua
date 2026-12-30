import {onToolObserved} from './events.mjs'
import {movingLineBasis, movingLinePage} from './moving-line.mjs'

// Keep the role and its own page address visible even on the clock-only landing page.
export function meihuaBasis(args, spec, raw) {
  const basis = movingLineBasis(args, spec, raw)
  if (!basis?.cast_id) return basis
  const history = raw.data.results
  const scene = (history ? history[0] : raw.data).chart?.sceneAnalysis
  if (!scene?.effortRole || !Array.isArray(scene.rows)) return basis
  const chartPointer = history ? '/data/results/0/chart' : '/data/chart'
  const pointer = chartPointer + '/sceneAnalysis'
  const rows = scene.rows.filter(row => row.effort).map(({stage, effort}) =>
    ({stage, type: effort.type, capacity: effort.capacity, source: effort.source}))
  return {...basis, effortView: {scene: scene.scene, role: scene.effortRole, rows, pointer, chartPointer},
    instruction: basis.instruction +
      ` 付出角色已确认，无需再调 meihua__read。翻页用本次 result_meta.source_record，整盘只读 ${chartPointer}，仅核对付出时读 ${pointer}。`}
}

export function effortPagePolicy(ctx) {
  // Only supersede single-cast snapshots from this turn. Stored records remain immutable.
  const sessions = new WeakMap()
  function state(session) {
    const events = session.snapshotEvents?.() ?? session.events ?? []
    const turn = events.findLast(event => event.type === 'turn/start')?.data?.turn
    if (!sessions.has(session) || sessions.get(session).turn !== turn)
      sessions.set(session, {turn, casts: new Map(), views: new Map()})
    return sessions.get(session)
  }

  onToolObserved(ctx, (call, outcome) => {
    if (!['meihua__cast', 'meihua__read'].includes(call.name) || outcome.status !== 'completed') return
    const meta = outcome.structured?.result_meta
    const basis = meta?.input_basis
    if (!basis?.cast_id || !meta.source_record || !call.agent?.session) return
    const {casts, views} = state(call.agent.session)
    casts.set(meta.source_record, basis.cast_id)
    if (call.name === 'meihua__read' && call.args.cast_id === basis.cast_id
        && call.args.effort_role && call.args.effort_role === basis.effortView?.role)
      views.set(basis.cast_id, {record: meta.source_record, pointer: basis.effortView.pointer})
  })

  // Warn about a newer role without denying the original read or redirecting
  // a caller to a different chart. The hint expires with this turn.
  return (raw,options,call) => {
    const policy = movingLinePage(raw,options)
    if (!call?.agent?.session) return policy
    const {casts, views} = state(call.agent.session)
    const id = call.args.record_id
    const view = views.get(casts.get(id))
    if (!view || view.record === id) return policy
    return {auditNote: {...policy.auditNote, current_effort_view: view}}
  }
}
