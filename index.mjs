import {dataText, expandMethod, readingText} from './src/private-data.mjs'
import {readFileSync} from 'node:fs'
import {installTools} from './src/tools.mjs'
import {meihuaModelResult,CAST_SCHEMA,TIMING_SCHEMA} from './src/model.mjs'
import {meihuaBasis,effortPagePolicy} from './src/effort-view.mjs'
import {movingLinePage} from './src/moving-line.mjs'
export const name='professional-meihua'
export const inject=['tools','skills']
const {scale_order} = JSON.parse(dataText('annotations/timing.json'))
if (!scale_order) throw new Error('Missing method reference')
const method=expandMethod(readFileSync(new URL('./skills/method.md',import.meta.url),'utf8'))
  .replace('{{scale_order}}', () => scale_order)

// Require both the object and its lifetime in the verified quote. The backend
// alone decides whether there is evidence for a day, month or year scale.
const deviceLife=/(?:耗材|电池|滤芯|墨盒|硒鼓|灯泡|设备|器具|器物|机器|零件|配件)(?:的|还|大概|大约|通常|一般|预计|正常)*?(?:(?:使用)?寿命|寿期|使用年限|(?:能|可|可以)(?:使)?用(?:多久|多长|几天|几日|几个月|几年))/u
const excluded=/不问|不是|并非|不想|不需要|不按|不用|不要|不能|不必|不看|不考虑|不使用|不算|无需|无须|别按|别用|别算|忽略|取消|举例|例如|还是|或者|不确定|维修|修理|修好|更换|换货|到货|发货|交货|送达|交付|配送|付款|结清|支付|保修|保质期|采购|购买|项目|房屋|屋宅|住宅|民宅|买房|官方|公布|婚姻|婚期|结婚/u

function mapRequest(args,spec,call) {
  const timing=args.timing
  const whole=timing?.whole_number
  if(!['cast','read'].includes(spec.operation) || whole?.matter_type!=='一般事项'
    || typeof whole.quote!=='string' || args.matter_scope==='life_general'
    || timing.stated_timeframe || timing.official_schedule || timing.focus?.length
    || (timing.schedule_type && timing.schedule_type!=='none'))return args

  const text=call.source
  const quote=whole.quote.trim()
  if(!text?.includes(quote) || !/(?:用|按|以|取|算|看|参考|结合)全卦数|全卦数(?:取期|参考|推算|算)/u.test(text) || !deviceLife.test(quote)
    || excluded.test(text) || excluded.test(args.question??''))return args

  // A model may omit a conflicting unit from its quote. Check the whole turn
  // without using the requested unit to set pace or invent a duration.
  const units=new Set()
  for(const m of text.matchAll(/(?:几|数|按|以|用|或|通常为?)(?:个)?([日天月年])|([日天月年])为单位/gu)){
    const unit=m[1]??m[2]
    units.add(unit==='天'?'日':unit)
  }
  if(units.size>1 || (timing.pace==='far' && (units.has('日')||units.has('月')))
    || (timing.pace==='near' && units.has('年')))return args
  return {...args,timing:{...timing,whole_number:{...whole,matter_type:'器物寿期'}}}
}

export const plugin = {system:'meihua',method,mapRequest,
    project:meihuaModelResult,
    inputBasis:meihuaBasis,
    pagePolicy:movingLinePage,
    specs:[
      {name:'meihua__cast',operation:'cast',
        description:'具体事项用 specific_matter。question_scene 和 effort_role 均可选。用户明确付出动因和事项时首轮一并传入，不传 subject_label，重试保留合法参数。首次起卦目标明确时填写 question_scene' + readingText('hints', 'cast_example') + '。question 可省略，填写时只写具体事项，不填分类名。泛问不主动起盘。只有用户在本轮点名并明确要求用梅花来看，才用 life_general 起此刻关注盘，每轮最多一张。只答当下最挂心的一件事，不作人生领域或年度证据。时间起卦按当地钟面取数，同一账户同一时辰换题须填下一 question_seq，最多八问。序号法是平台约定，未见出处，不得称为古法。同题追问读原盘。时间起卦按 addition_strategy 选加数，默认序号减一。用户明确换策略重起时传原事项、下一序号和 user_request_quote。有本课号时直接按原号查证，尚未起课且需要本课依据时先起课。调用 knowledge__collect_evidence，system 填 meihua，chart_ref 填原 message_id、cast_id 和起课事项原文 matter。同一时辰换事项须用对应课号。未绑定本课只作方法材料；书中相反说法并列，注明出处和各自条件。报数起卦只使用用户亲口报的数字。仅两数法可选 include_hour，默认不加时辰，明确要求加时辰取动爻时传 true。有应期需要时填写 timing。' + readingText('method', 'timing_scope') + '机构统一发布的日期以官方公布为准。候选表里的规则名、依据层级和「平台约定」供你核对，写给用户时用自然的话，不照搬这些词。',
        inputSchema:CAST_SCHEMA},
      {name:'meihua__read',operation:'read',description:'按历史 message_id/cast_id 读取本人的原盘。补充付出角色后按本次 result_meta.source_record 和 effortView.pointer 续读。追问应期时指定 cast_id 并传入本次 timing，省略时沿用已存的 timing。候选表里的规则名、依据层级和「平台约定」供你核对，写给用户时用自然的话，不照搬这些词。',
        inputSchema:{type:'object',additionalProperties:false,properties:{message_id:{type:'string'},cast_id:{type:'string'},question_scene:CAST_SCHEMA.properties.question_scene,effort_role:CAST_SCHEMA.properties.effort_role,include_day_analysis:CAST_SCHEMA.properties.include_day_analysis,timing:TIMING_SCHEMA},required:['message_id']}},
    ],
}

export function apply(ctx) {
  installTools(ctx, {...plugin,pagePolicy:effortPagePolicy(ctx)})
}
