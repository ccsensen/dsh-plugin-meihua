// Meihua runtime; see LICENSE and provenance.json.

// src/hexagrams.js
var HEXAGRAMS = [
  { name: "\u4E7E\u4E3A\u5929", code: "111111", upperTrigram: "\u4E7E", lowerTrigram: "\u4E7E", element: "\u91D1", nature: "\u521A\u5065" },
  { name: "\u5764\u4E3A\u5730", code: "000000", upperTrigram: "\u5764", lowerTrigram: "\u5764", element: "\u571F", nature: "\u67D4\u987A" },
  { name: "\u6C34\u96F7\u5C6F", code: "100010", upperTrigram: "\u574E", lowerTrigram: "\u9707", element: "\u6C34", nature: "\u521D\u751F" },
  { name: "\u5C71\u6C34\u8499", code: "010001", upperTrigram: "\u826E", lowerTrigram: "\u574E", element: "\u571F", nature: "\u542F\u8499" },
  { name: "\u6C34\u5929\u9700", code: "111010", upperTrigram: "\u574E", lowerTrigram: "\u4E7E", element: "\u6C34", nature: "\u7B49\u5F85" },
  { name: "\u5929\u6C34\u8BBC", code: "010111", upperTrigram: "\u4E7E", lowerTrigram: "\u574E", element: "\u91D1", nature: "\u4E89\u8BBC" },
  { name: "\u5730\u6C34\u5E08", code: "010000", upperTrigram: "\u5764", lowerTrigram: "\u574E", element: "\u571F", nature: "\u7EDF\u5E05" },
  { name: "\u6C34\u5730\u6BD4", code: "000010", upperTrigram: "\u574E", lowerTrigram: "\u5764", element: "\u6C34", nature: "\u4EB2\u6BD4" },
  { name: "\u98CE\u5929\u5C0F\u755C", code: "111011", upperTrigram: "\u5DFD", lowerTrigram: "\u4E7E", element: "\u6728", nature: "\u84C4\u517B" },
  { name: "\u5929\u6CFD\u5C65", code: "110111", upperTrigram: "\u4E7E", lowerTrigram: "\u5151", element: "\u91D1", nature: "\u8DF5\u884C" },
  { name: "\u5730\u5929\u6CF0", code: "111000", upperTrigram: "\u5764", lowerTrigram: "\u4E7E", element: "\u571F", nature: "\u901A\u6CF0" },
  { name: "\u5929\u5730\u5426", code: "000111", upperTrigram: "\u4E7E", lowerTrigram: "\u5764", element: "\u91D1", nature: "\u95ED\u585E" },
  { name: "\u5929\u706B\u540C\u4EBA", code: "101111", upperTrigram: "\u4E7E", lowerTrigram: "\u79BB", element: "\u91D1", nature: "\u548C\u540C" },
  { name: "\u706B\u5929\u5927\u6709", code: "111101", upperTrigram: "\u79BB", lowerTrigram: "\u4E7E", element: "\u706B", nature: "\u5927\u6709" },
  { name: "\u5730\u5C71\u8C26", code: "001000", upperTrigram: "\u5764", lowerTrigram: "\u826E", element: "\u571F", nature: "\u8C26\u900A" },
  { name: "\u96F7\u5730\u8C6B", code: "000100", upperTrigram: "\u9707", lowerTrigram: "\u5764", element: "\u6728", nature: "\u6109\u60A6" },
  { name: "\u6CFD\u96F7\u968F", code: "100110", upperTrigram: "\u5151", lowerTrigram: "\u9707", element: "\u91D1", nature: "\u968F\u4ECE" },
  { name: "\u5C71\u98CE\u86CA", code: "011001", upperTrigram: "\u826E", lowerTrigram: "\u5DFD", element: "\u571F", nature: "\u6574\u6CBB" },
  { name: "\u5730\u6CFD\u4E34", code: "110000", upperTrigram: "\u5764", lowerTrigram: "\u5151", element: "\u571F", nature: "\u4E34\u8FD1" },
  { name: "\u98CE\u5730\u89C2", code: "000011", upperTrigram: "\u5DFD", lowerTrigram: "\u5764", element: "\u6728", nature: "\u89C2\u5BDF" },
  { name: "\u706B\u96F7\u566C\u55D1", code: "100101", upperTrigram: "\u79BB", lowerTrigram: "\u9707", element: "\u706B", nature: "\u51B3\u65AD" },
  { name: "\u5C71\u706B\u8D32", code: "101001", upperTrigram: "\u826E", lowerTrigram: "\u79BB", element: "\u571F", nature: "\u6587\u9970" },
  { name: "\u5C71\u5730\u5265", code: "000001", upperTrigram: "\u826E", lowerTrigram: "\u5764", element: "\u571F", nature: "\u5265\u843D" },
  { name: "\u5730\u96F7\u590D", code: "100000", upperTrigram: "\u5764", lowerTrigram: "\u9707", element: "\u571F", nature: "\u590D\u5F52" },
  { name: "\u5929\u96F7\u65E0\u5984", code: "100111", upperTrigram: "\u4E7E", lowerTrigram: "\u9707", element: "\u91D1", nature: "\u65E0\u5984" },
  { name: "\u5C71\u5929\u5927\u755C", code: "111001", upperTrigram: "\u826E", lowerTrigram: "\u4E7E", element: "\u571F", nature: "\u5927\u755C" },
  { name: "\u5C71\u96F7\u9890", code: "100001", upperTrigram: "\u826E", lowerTrigram: "\u9707", element: "\u571F", nature: "\u9890\u517B" },
  { name: "\u6CFD\u98CE\u5927\u8FC7", code: "011110", upperTrigram: "\u5151", lowerTrigram: "\u5DFD", element: "\u91D1", nature: "\u5927\u8FC7" },
  { name: "\u574E\u4E3A\u6C34", code: "010010", upperTrigram: "\u574E", lowerTrigram: "\u574E", element: "\u6C34", nature: "\u9669\u9677" },
  { name: "\u79BB\u4E3A\u706B", code: "101101", upperTrigram: "\u79BB", lowerTrigram: "\u79BB", element: "\u706B", nature: "\u9644\u4E3D" },
  { name: "\u6CFD\u5C71\u54B8", code: "001110", upperTrigram: "\u5151", lowerTrigram: "\u826E", element: "\u91D1", nature: "\u611F\u5E94" },
  { name: "\u96F7\u98CE\u6052", code: "011100", upperTrigram: "\u9707", lowerTrigram: "\u5DFD", element: "\u6728", nature: "\u6052\u4E45" },
  { name: "\u5929\u5C71\u906F", code: "001111", upperTrigram: "\u4E7E", lowerTrigram: "\u826E", element: "\u91D1", nature: "\u9000\u907F" },
  { name: "\u96F7\u5929\u5927\u58EE", code: "111100", upperTrigram: "\u9707", lowerTrigram: "\u4E7E", element: "\u6728", nature: "\u58EE\u5927" },
  { name: "\u706B\u5730\u664B", code: "000101", upperTrigram: "\u79BB", lowerTrigram: "\u5764", element: "\u706B", nature: "\u664B\u5347" },
  { name: "\u5730\u706B\u660E\u5937", code: "101000", upperTrigram: "\u5764", lowerTrigram: "\u79BB", element: "\u571F", nature: "\u6666\u6697" },
  { name: "\u98CE\u706B\u5BB6\u4EBA", code: "101011", upperTrigram: "\u5DFD", lowerTrigram: "\u79BB", element: "\u6728", nature: "\u5BB6\u4EBA" },
  { name: "\u706B\u6CFD\u777D", code: "110101", upperTrigram: "\u79BB", lowerTrigram: "\u5151", element: "\u706B", nature: "\u4E56\u79BB" },
  { name: "\u6C34\u5C71\u8E47", code: "001010", upperTrigram: "\u574E", lowerTrigram: "\u826E", element: "\u6C34", nature: "\u8E47\u96BE" },
  { name: "\u96F7\u6C34\u89E3", code: "010100", upperTrigram: "\u9707", lowerTrigram: "\u574E", element: "\u6728", nature: "\u89E3\u9664" },
  { name: "\u5C71\u6CFD\u635F", code: "110001", upperTrigram: "\u826E", lowerTrigram: "\u5151", element: "\u571F", nature: "\u51CF\u635F" },
  { name: "\u98CE\u96F7\u76CA", code: "100011", upperTrigram: "\u5DFD", lowerTrigram: "\u9707", element: "\u6728", nature: "\u589E\u76CA" },
  { name: "\u6CFD\u5929\u592C", code: "111110", upperTrigram: "\u5151", lowerTrigram: "\u4E7E", element: "\u91D1", nature: "\u51B3\u65AD" },
  { name: "\u5929\u98CE\u59E4", code: "011111", upperTrigram: "\u4E7E", lowerTrigram: "\u5DFD", element: "\u91D1", nature: "\u9047\u5408" },
  { name: "\u6CFD\u5730\u8403", code: "000110", upperTrigram: "\u5151", lowerTrigram: "\u5764", element: "\u91D1", nature: "\u805A\u96C6" },
  { name: "\u5730\u98CE\u5347", code: "011000", upperTrigram: "\u5764", lowerTrigram: "\u5DFD", element: "\u571F", nature: "\u4E0A\u5347" },
  { name: "\u6CFD\u6C34\u56F0", code: "010110", upperTrigram: "\u5151", lowerTrigram: "\u574E", element: "\u91D1", nature: "\u56F0\u987F" },
  { name: "\u6C34\u98CE\u4E95", code: "011010", upperTrigram: "\u574E", lowerTrigram: "\u5DFD", element: "\u6C34", nature: "\u4E95\u517B" },
  { name: "\u6CFD\u706B\u9769", code: "101110", upperTrigram: "\u5151", lowerTrigram: "\u79BB", element: "\u91D1", nature: "\u53D8\u9769" },
  { name: "\u706B\u98CE\u9F0E", code: "011101", upperTrigram: "\u79BB", lowerTrigram: "\u5DFD", element: "\u706B", nature: "\u9F0E\u65B0" },
  { name: "\u9707\u4E3A\u96F7", code: "100100", upperTrigram: "\u9707", lowerTrigram: "\u9707", element: "\u6728", nature: "\u9707\u52A8" },
  { name: "\u826E\u4E3A\u5C71", code: "001001", upperTrigram: "\u826E", lowerTrigram: "\u826E", element: "\u571F", nature: "\u6B62\u9759" },
  { name: "\u98CE\u5C71\u6E10", code: "001011", upperTrigram: "\u5DFD", lowerTrigram: "\u826E", element: "\u6728", nature: "\u6E10\u8FDB" },
  { name: "\u96F7\u6CFD\u5F52\u59B9", code: "110100", upperTrigram: "\u9707", lowerTrigram: "\u5151", element: "\u6728", nature: "\u5F52\u59B9" },
  { name: "\u96F7\u706B\u4E30", code: "101100", upperTrigram: "\u9707", lowerTrigram: "\u79BB", element: "\u6728", nature: "\u4E30\u76DB" },
  { name: "\u706B\u5C71\u65C5", code: "001101", upperTrigram: "\u79BB", lowerTrigram: "\u826E", element: "\u706B", nature: "\u65C5\u884C" },
  { name: "\u5DFD\u4E3A\u98CE", code: "011011", upperTrigram: "\u5DFD", lowerTrigram: "\u5DFD", element: "\u6728", nature: "\u987A\u5165" },
  { name: "\u5151\u4E3A\u6CFD", code: "110110", upperTrigram: "\u5151", lowerTrigram: "\u5151", element: "\u91D1", nature: "\u559C\u60A6" },
  { name: "\u98CE\u6C34\u6DA3", code: "010011", upperTrigram: "\u5DFD", lowerTrigram: "\u574E", element: "\u6728", nature: "\u6DA3\u6563" },
  { name: "\u6C34\u6CFD\u8282", code: "110010", upperTrigram: "\u574E", lowerTrigram: "\u5151", element: "\u6C34", nature: "\u8282\u5236" },
  { name: "\u98CE\u6CFD\u4E2D\u5B5A", code: "110011", upperTrigram: "\u5DFD", lowerTrigram: "\u5151", element: "\u6728", nature: "\u8BDA\u4FE1" },
  { name: "\u96F7\u5C71\u5C0F\u8FC7", code: "001100", upperTrigram: "\u9707", lowerTrigram: "\u826E", element: "\u6728", nature: "\u5C0F\u8FC7" },
  { name: "\u6C34\u706B\u65E2\u6D4E", code: "101010", upperTrigram: "\u574E", lowerTrigram: "\u79BB", element: "\u6C34", nature: "\u5B8C\u6210" },
  { name: "\u706B\u6C34\u672A\u6D4E", code: "010101", upperTrigram: "\u79BB", lowerTrigram: "\u574E", element: "\u706B", nature: "\u672A\u5B8C" }
];
import {dataText, readingText} from '../../src/private-data.mjs'
const references = JSON.parse(dataText('literature/hexagrams.json'))
if (HEXAGRAMS.length !== 64 || HEXAGRAMS.some(({name}) =>
  !references[name]?.guaCi || !references[name]?.xiangCi)) {
  throw new Error('Incomplete hexagram data')
}

// src/common.js
var findHexagram = (code) => HEXAGRAMS.find((h) => h.code === code);
function calculateDerivedHexagrams(code) {
  const info = (c) => {
    const h = findHexagram(c);
    return { ...h };
  };
  return { oppositeHexagram: info([...code].map((c) => c === "1" ? "0" : "1").join("")), reversedHexagram: info([...code].reverse().join("")) };
}
function calculateGanZhiTime(facts) {
  const result = {};
  for (const key of ["year", "month", "day", "hour"]) {
    const [gan, zhi] = facts[key + "_pillar"];
    result[key] = { gan, zhi };
  }
  const branches = "\u5B50\u4E11\u5BC5\u536F\u8FB0\u5DF3\u5348\u672A\u7533\u9149\u620C\u4EA5";
  const head = branches.indexOf(result.day.zhi) - "\u7532\u4E59\u4E19\u4E01\u620A\u5DF1\u5E9A\u8F9B\u58EC\u7678".indexOf(result.day.gan);
  result.xun = "\u7532" + branches[(head + 12) % 12];
  return result;
}

// src/calculate.js
var TRIGRAMS = {
  \u4E7E: { name: "\u4E7E", code: "111", number: 1, element: "\u91D1" },
  \u5151: { name: "\u5151", code: "110", number: 2, element: "\u91D1" },
  \u79BB: { name: "\u79BB", code: "101", number: 3, element: "\u706B" },
  \u9707: { name: "\u9707", code: "100", number: 4, element: "\u6728" },
  \u5DFD: { name: "\u5DFD", code: "011", number: 5, element: "\u6728" },
  \u574E: { name: "\u574E", code: "010", number: 6, element: "\u6C34" },
  \u826E: { name: "\u826E", code: "001", number: 7, element: "\u571F" },
  \u5764: { name: "\u5764", code: "000", number: 8, element: "\u571F" }
};
var TRIGRAM_NUMBER_MAP = {
  1: "\u4E7E",
  2: "\u5151",
  3: "\u79BB",
  4: "\u9707",
  5: "\u5DFD",
  6: "\u574E",
  7: "\u826E",
  8: "\u5764"
};
var ALL_YANG_HEXAGRAM_CODE = "111111";
var ALL_YIN_HEXAGRAM_CODE = "000000";
var BRANCH_MONTH_STATE = {
  \u5BC5: { \u6728: "\u65FA", \u706B: "\u76F8", \u6C34: "\u4F11", \u91D1: "\u56DA", \u571F: "\u6B7B" },
  \u536F: { \u6728: "\u65FA", \u706B: "\u76F8", \u6C34: "\u4F11", \u91D1: "\u56DA", \u571F: "\u6B7B" },
  \u8FB0: { \u571F: "\u65FA", \u91D1: "\u76F8", \u706B: "\u4F11", \u6728: "\u56DA", \u6C34: "\u6B7B" },
  \u5DF3: { \u706B: "\u65FA", \u571F: "\u76F8", \u6728: "\u4F11", \u6C34: "\u56DA", \u91D1: "\u6B7B" },
  \u5348: { \u706B: "\u65FA", \u571F: "\u76F8", \u6728: "\u4F11", \u6C34: "\u56DA", \u91D1: "\u6B7B" },
  \u672A: { \u571F: "\u65FA", \u91D1: "\u76F8", \u706B: "\u4F11", \u6728: "\u56DA", \u6C34: "\u6B7B" },
  \u7533: { \u91D1: "\u65FA", \u6C34: "\u76F8", \u571F: "\u4F11", \u706B: "\u56DA", \u6728: "\u6B7B" },
  \u9149: { \u91D1: "\u65FA", \u6C34: "\u76F8", \u571F: "\u4F11", \u706B: "\u56DA", \u6728: "\u6B7B" },
  \u620C: { \u571F: "\u65FA", \u91D1: "\u76F8", \u706B: "\u4F11", \u6728: "\u56DA", \u6C34: "\u6B7B" },
  \u4EA5: { \u6C34: "\u65FA", \u6728: "\u76F8", \u91D1: "\u4F11", \u571F: "\u56DA", \u706B: "\u6B7B" },
  \u5B50: { \u6C34: "\u65FA", \u6728: "\u76F8", \u91D1: "\u4F11", \u571F: "\u56DA", \u706B: "\u6B7B" },
  \u4E11: { \u571F: "\u65FA", \u91D1: "\u76F8", \u706B: "\u4F11", \u6728: "\u56DA", \u6C34: "\u6B7B" }
};
var WUXING_SHENG = {
  \u6728: "\u706B",
  \u706B: "\u571F",
  \u571F: "\u91D1",
  \u91D1: "\u6C34",
  \u6C34: "\u6728"
};
var WUXING_KE = {
  \u6728: "\u571F",
  \u706B: "\u91D1",
  \u571F: "\u6C34",
  \u91D1: "\u6728",
  \u6C34: "\u706B"
};
var METHOD_LABELS = { time: "\u5E74\u6708\u65E5\u6642\u8D77\u5366", number_pair: "\u4E24\u6570\u62A5\u6570\u6CD5", number_triplet: "\u4E09\u6570\u62A5\u6570\u6CD5" };
function modToRange(value, base) {
  const result = value % base;
  return result === 0 ? base : result;
}
function getTrigramByNumber(value) {
  const normalized = modToRange(value, 8);
  return TRIGRAMS[TRIGRAM_NUMBER_MAP[normalized]];
}
function buildHexagramCode(upper, lower) {
  return `${lower.code}${upper.code}`;
}
function buildHexagramInfo(code) {
  const hexagram = findHexagram(code);
  if (!hexagram) {
    throw new Error(`\u672A\u627E\u5230\u5366\u8C61: ${code}`);
  }
  return {
    name: hexagram.name,
    code: hexagram.code,
    upperTrigram: TRIGRAMS[hexagram.upperTrigram],
    lowerTrigram: TRIGRAMS[hexagram.lowerTrigram],
    element: hexagram.element,
    guaCi: references[hexagram.name].guaCi,
    xiangCi: references[hexagram.name].xiangCi
  };
}
function buildChangedCode(code, movingLine) {
  const chars = code.split("");
  const index = movingLine - 1;
  chars[index] = chars[index] === "1" ? "0" : "1";
  return chars.join("");
}
function buildBasicNuclearCode(code) {
  return `${code.slice(1, 4)}${code.slice(2, 5)}`;
}
function buildNuclearCode(code, changedCode) {
  if (code === ALL_YANG_HEXAGRAM_CODE || code === ALL_YIN_HEXAGRAM_CODE) {
    return buildBasicNuclearCode(changedCode);
  }
  return buildBasicNuclearCode(code);
}
function getRelation(body, other, stageLabel) {
  if (body === other) {
    return { relation: "\u6BD4\u548C", favorable: true, summary: readingText('engine', 'harmony').replace('{stage}', () => stageLabel) };
  }
  if (WUXING_SHENG[other] === body) {
    return { relation: "\u7528\u751F\u4F53", favorable: true, summary: readingText('engine', 'support').replace('{stage}', () => stageLabel) };
  }
  if (WUXING_SHENG[body] === other) {
    return { relation: "\u4F53\u751F\u7528", favorable: false, summary: readingText('engine', 'drain').replace('{stage}', () => stageLabel) };
  }
  if (WUXING_KE[body] === other) {
    return { relation: "\u4F53\u514B\u7528", favorable: true, summary: readingText('engine', 'control').replace('{stage}', () => stageLabel) };
  }
  return { relation: "\u7528\u514B\u4F53", favorable: false, summary: readingText('engine', 'pressure').replace('{stage}', () => stageLabel) };
}
function buildInteraction(stage, stageLabel, body, other) {
  const relation = getRelation(body, other, stageLabel);
  return {
    stage,
    stageLabel,
    relation: relation.relation,
    favorable: relation.favorable,
    summary: relation.summary
  };
}
var INDIRECT_EFFECTS = {
  \u751F\u751F: ["\u751F\u52A9\u589E\u5F3A", readingText('engine', 'support_up')],
  \u514B\u751F: ["\u751F\u52A9\u51CF\u5F31", readingText('engine', 'support_down')],
  \u751F\u514B: ["\u514B\u5236\u589E\u5F3A", readingText('engine', 'pressure_up')],
  \u514B\u514B: ["\u514B\u5236\u51CF\u5F31", readingText('engine', 'pressure_down')]
};
function action(from, to) {
  if (WUXING_SHENG[from] === to) return "\u751F";
  if (WUXING_KE[from] === to) return "\u514B";
  return null;
}
function indirectAnalysis(body, roles, season, direct) {
  const strong = (state) => state === "\u65FA" || state === "\u76F8";
  const phases = ["main", "mutual", "changed"];
  const nodes = roles.map(([trigram, key, phase], i) => ({
    stage: direct[i].stage,
    label: direct[i].stageLabel,
    phase,
    name: trigram.name,
    element: trigram.element,
    season: season[key],
    direct: direct[i].relation
  }));
  const paths = [];
  const trends = [];
  for (const b of nodes) {
    const toBody = action(b.element, body.element);
    if (!toBody) continue;
    const effects = /* @__PURE__ */ new Set();
    for (const a of nodes) {
      if (a === b) continue;
      const toB = action(a.element, b.element);
      if (!toB) continue;
      const [type, meaning] = INDIRECT_EFFECTS[toB + toBody];
      const strength = strong(a.season) && strong(b.season) ? "\u8F83\u6709\u529B" : strong(a.season) || strong(b.season) ? "\u6709\u6761\u4EF6" : "\u8F83\u5F31";
      const phase = phases[Math.max(phases.indexOf(a.phase), phases.indexOf(b.phase))];
      paths.push({
        from: a.stage,
        via: b.stage,
        toB,
        toBody,
        type,
        meaning,
        strength,
        phase,
        basis: a.label + "\uFF08" + a.name + a.element + "\uFF09" + toB + b.label + "\uFF08" + b.name + b.element + "\uFF09\uFF0C" + b.label + toBody + "\u4F53\uFF08" + body.name + body.element + "\uFF09"
      });
      effects.add(type);
    }
    if (effects.size) trends.push({
      via: b.stage,
      direct: b.direct,
      effects: [...effects],
      mixed: effects.size > 1,
      summary: b.label + "\u76F4\u63A5" + toBody + "\u4F53\uFF0C" + (effects.size > 1 ? readingText('engine', 'mixed') : [...effects][0] + readingText('engine', 'season'))
    });
  }
  return {
    nodes,
    paths,
    trends,
    bodySeason: season.body,
    monthBranch: season.monthBranch,
    scope: readingText('engine', 'scope')
  };
}
function getSeasonState(monthBranch, element) {
  return BRANCH_MONTH_STATE[monthBranch][element];
}
function normalizeStringValue(value, label) {
  if (typeof value !== "string") {
    throw new Error(`${label} \u5FC5\u987B\u662F\u5B57\u7B26\u4E32`);
  }
  return value;
}
function normalizeNonEmptyString(value, label) {
  const trimmed = normalizeStringValue(value, label).trim();
  if (!trimmed) {
    throw new Error(`${label} \u4E0D\u80FD\u4E3A\u7A7A`);
  }
  return trimmed;
}
function parseWallClockDateTime(date) {
  const trimmed = normalizeNonEmptyString(date, "date");
  if (/[zZ]|[+-]\d{2}:\d{2}$/.test(trimmed)) {
    throw new Error("meihua.date \u4EC5\u652F\u6301\u5899\u4E0A\u65F6\u95F4\uFF0C\u4E0D\u652F\u6301\u65F6\u533A\u504F\u79FB\uFF1B\u8BF7\u4F20\u5165 YYYY-MM-DDTHH:MM[:SS]");
  }
  const match = /^(?<year>\d{4})-(?<month>\d{2})-(?<day>\d{2})[T ](?<hour>\d{2}):(?<minute>\d{2})(:(?<second>\d{2}))?(\.\d{1,3})?$/.exec(trimmed);
  if (!match?.groups) {
    throw new Error("date \u683C\u5F0F\u65E0\u6548\uFF0C\u5FC5\u987B\u5305\u542B\u65F6\u95F4\uFF0C\u8BF7\u4F7F\u7528 YYYY-MM-DDTHH:MM[:SS]");
  }
  const year = Number(match.groups.year);
  const month = Number(match.groups.month);
  const day = Number(match.groups.day);
  const hour = Number(match.groups.hour);
  const minute = Number(match.groups.minute);
  const second = Number(match.groups.second ?? "0");
  const utcDate = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
  const isValid = utcDate.getUTCFullYear() === year && utcDate.getUTCMonth() === month - 1 && utcDate.getUTCDate() === day && utcDate.getUTCHours() === hour && utcDate.getUTCMinutes() === minute && utcDate.getUTCSeconds() === second;
  if (!isValid) {
    throw new Error("date \u65E5\u671F\u65E0\u6548\uFF0C\u8BF7\u68C0\u67E5\u5E74\u6708\u65E5\u65F6\u5206\u662F\u5426\u5408\u7406");
  }
  return { year, month, day, hour, minute, second };
}
function formatWallClockDateTime(input) {
  return `${String(input.year).padStart(4, "0")}-${String(input.month).padStart(2, "0")}-${String(input.day).padStart(2, "0")}T${String(input.hour).padStart(2, "0")}:${String(input.minute).padStart(2, "0")}:${String(input.second).padStart(2, "0")}`;
}
function normalizePositiveInteger(value, label) {
  if (!Number.isSafeInteger(value) || value <= 0 || value > 1e12) {
    throw new Error(`${label} \u5FC5\u987B\u662F\u6B63\u6574\u6570`);
  }
  return value;
}
function movingCalculation(dividend) {
  return { dividend, divisor: 6, remainder: dividend % 6, zeroMeans: 6 };
}
function castByTime(facts, questionSeq = 1, seqFormula = "all", additionValue, strategy = "question_seq") {
  const yearNumber = "\u5B50\u4E11\u5BC5\u536F\u8FB0\u5DF3\u5348\u672A\u7533\u9149\u620C\u4EA5".indexOf(facts.lunar_year_branch) + 1;
  const { month: monthNumber, day: dayNumber } = facts.lunar;
  const hourNumber = facts.hour_number;
  if (seqFormula !== "lower_and_line" && seqFormula !== "all") {
    throw new Error("Invalid Meihua sequence formula");
  }
  const sequenceOffset = normalizePositiveInteger(questionSeq, "question_seq") - 1;
  const increment = additionValue === void 0 ? sequenceOffset : additionValue;
  if (!Number.isSafeInteger(increment) || increment < 0 || increment > Number.MAX_SAFE_INTEGER - 100)
    throw new Error("Invalid Meihua addition");
  const label = { question_seq: "\u5E8F\u53F7\u52A0\u6570", none: "\u65E0\u989D\u5916\u52A0\u6570", surname_strokes: "\u59D3\u6C0F\u7B14\u753B\u52A0\u6570", custom_number: "\u81EA\u5B9A\u4E49\u52A0\u6570" }[strategy];
  if (!label || strategy !== "question_seq" && additionValue === void 0)
    throw new Error("Missing Meihua addition");
  const dateSum = yearNumber + monthNumber + dayNumber;
  const adjustedDateSum = dateSum + increment;
  const upperSum = seqFormula === "all" ? adjustedDateSum : dateSum;
  const total = adjustedDateSum + hourNumber;
  const upper = getTrigramByNumber(upperSum);
  const lower = getTrigramByNumber(total);
  const calculation = movingCalculation(total);
  const movingLine = calculation.remainder || calculation.zeroMeans;
  return {
    upper,
    lower,
    movingLine,
    meta: {
      method: "time",
      methodFamily: "classical",
      methodLabel: METHOD_LABELS.time,
      resolvedMode: "time",
      inputSummary: [
        `\u5E74\u652F\u6570=${yearNumber}`,
        `\u519C\u5386\u6708=${monthNumber}`,
        `\u519C\u5386\u65E5=${dayNumber}`,
        `\u65F6\u8FB0\u6570=${hourNumber}`,
        `${label}=${increment}`
      ],
      resolvedNumbers: {
        upper: upper.number,
        lower: lower.number,
        moving: movingLine,
        movingCalculation: calculation,
        totalMeaning: `\u65E5\u671F\u52A0\u6570\u3001${label}\u4E0E\u65F6\u6570\u4E4B\u548C`,
        total,
        hour: hourNumber,
        sequenceAddend: increment
      },
      ...seqFormula === "all" && hourNumber % 8 === 0 ? { pureHexagramHour: true } : {}
    }
  };
}
function castByExtendedNumbers(input, method, date) {
  const numbers = Array.isArray(input.numbers) ? input.numbers.map((item, index) => normalizePositiveInteger(item, `numbers[${index}]`)) : [];
  const warnings = ["\u5F53\u524D\u8D77\u5366\u4F7F\u7528\u73B0\u4EE3\u62A5\u6570\u6269\u5C55\u6CD5\uFF0C\u4E0D\u5C5E\u4E8E\u300A\u6885\u82B1\u6613\u6570\u300B\u539F\u5178\u4E3B\u7EBF\u3002"];
  if (method === "number_pair") {
    if (numbers.length !== 2) {
      throw new Error("number_pair \u6A21\u5F0F\u5FC5\u987B\u63D0\u4F9B 2 \u4E2A\u6570\u5B57");
    }
    const upper2 = getTrigramByNumber(numbers[0]);
    const lower2 = getTrigramByNumber(numbers[1]);
    const pairSum = numbers[0] + numbers[1];
    const hour = input.include_hour ? input.calendar_facts?.hour_number : 0;
    if (input.include_hour && (!Number.isInteger(hour) || hour < 1 || hour > 12)) {
      throw new Error("\u4E24\u6570\u52A0\u65F6\u8FB0\u9700\u8981\u5386\u6CD5\u63D0\u4F9B\u6709\u6548\u7684\u65F6\u8FB0\u6570\uFF081 \u81F3 12\uFF09");
    }
    const hourBranch = input.include_hour ? "\u5B50\u4E11\u5BC5\u536F\u8FB0\u5DF3\u5348\u672A\u7533\u9149\u620C\u4EA5"[hour - 1] : null;
    const calculation2 = movingCalculation(pairSum + hour);
    const movingLine2 = calculation2.remainder || calculation2.zeroMeans;
    return {
      upper: upper2,
      lower: lower2,
      movingLine: movingLine2,
      warnings,
      meta: {
        method,
        methodFamily: "extended",
        methodLabel: METHOD_LABELS[method],
        resolvedMode: method,
        inputSummary: [
          `\u7B2C\u4E00\u6570=${numbers[0]}`,
          `\u7B2C\u4E8C\u6570=${numbers[1]}`,
          ...input.include_hour ? [`${hourBranch}\u65F6\u53D6\u6570=${hour}`, `\u52A8\u723B\u53D6\u6570=${numbers[0]}+${numbers[1]}+${hour}=${calculation2.dividend}`] : []
        ],
        inputSnapshot: {
          date: formatWallClockDateTime(date),
          numbers: [...numbers],
          ...input.include_hour ? { includeHour: true } : {}
        },
        resolvedNumbers: {
          upper: upper2.number,
          lower: lower2.number,
          moving: movingLine2,
          movingCalculation: calculation2,
          totalMeaning: input.include_hour ? "\u4E24\u6570\u4E0E\u65F6\u8FB0\u6570\u4E4B\u548C" : "\u4E24\u6570\u4E4B\u548C",
          total: calculation2.dividend,
          ...input.include_hour ? { pairSum, hour, hourBranch, hourSource: "calendar_facts.hour_number" } : {}
        }
      }
    };
  }
  if (numbers.length !== 3) {
    throw new Error("number_triplet \u6A21\u5F0F\u5FC5\u987B\u63D0\u4F9B 3 \u4E2A\u6570\u5B57");
  }
  const upper = getTrigramByNumber(numbers[0]);
  const lower = getTrigramByNumber(numbers[1]);
  const calculation = movingCalculation(numbers[2]);
  const movingLine = calculation.remainder || calculation.zeroMeans;
  return {
    upper,
    lower,
    movingLine,
    warnings,
    meta: {
      method,
      methodFamily: "extended",
      methodLabel: METHOD_LABELS[method],
      resolvedMode: method,
      inputSummary: [`\u7B2C\u4E00\u6570=${numbers[0]}`, `\u7B2C\u4E8C\u6570=${numbers[1]}`, `\u7B2C\u4E09\u6570=${numbers[2]}`],
      inputSnapshot: {
        date: formatWallClockDateTime(date),
        numbers: [...numbers]
      },
      resolvedNumbers: {
        upper: upper.number,
        lower: lower.number,
        moving: movingLine,
        movingCalculation: calculation,
        totalMeaning: "\u4E09\u6570\u4E4B\u548C",
        total: numbers[0] + numbers[1] + numbers[2]
      }
    }
  };
}
function resolveCast(input, date) {
  if (input.include_hour !== void 0 && (input.method !== "number_pair" || typeof input.include_hour !== "boolean")) {
    throw new Error("include_hour \u4EC5\u652F\u6301\u4E24\u6570\u8D77\u5366\u7684\u5E03\u5C14\u9009\u9879");
  }
  if (input.method === "time") return { ...castByTime(input.calendar_facts, input.question_seq, input.seq_formula, input.addition_value, input.addition_strategy), warnings: [] };
  if (["number_pair", "number_triplet"].includes(input.method)) return castByExtendedNumbers(input, input.method, date);
  throw new Error("\u4E0D\u652F\u6301\u7684\u6885\u82B1\u8D77\u5366\u65B9\u6CD5");
}
function calculateMeihua(input) {
  const question = typeof input.question === "string" ? input.question.trim() : "";
  if (!question) {
    throw new Error("\u8BF7\u5148\u660E\u786E\u95EE\u9898\u540E\u518D\u8D77\u6885\u82B1\u5366");
  }
  const calendarClock = parseWallClockDateTime(input.date);
  const wallClock = input.method === "time" && input.local_date !== void 0 ? parseWallClockDateTime(input.local_date) : calendarClock;
  const cast = resolveCast(input, wallClock);
  cast.meta.inputSnapshot = {
    date: formatWallClockDateTime(wallClock),
    ...cast.meta.inputSnapshot ?? {}
  };
  const mainCode = buildHexagramCode(cast.upper, cast.lower);
  const changedCode = buildChangedCode(mainCode, cast.movingLine);
  const nuclearCode = buildNuclearCode(mainCode, changedCode);
  const mainHexagram = buildHexagramInfo(mainCode);
  const changedHexagram = buildHexagramInfo(changedCode);
  const nuclearHexagramFull = buildHexagramInfo(nuclearCode);
  const { oppositeHexagram, reversedHexagram } = calculateDerivedHexagrams(mainCode);
  const ganZhiTime = calculateGanZhiTime(input.calendar_facts);
  const bodyIsUpper = cast.movingLine <= 3;
  const bodyTrigram = bodyIsUpper ? mainHexagram.upperTrigram : mainHexagram.lowerTrigram;
  const useTrigram = bodyIsUpper ? mainHexagram.lowerTrigram : mainHexagram.upperTrigram;
  const bodyMutualTrigram = bodyIsUpper ? nuclearHexagramFull.upperTrigram : nuclearHexagramFull.lowerTrigram;
  const useMutualTrigram = bodyIsUpper ? nuclearHexagramFull.lowerTrigram : nuclearHexagramFull.upperTrigram;
  const bodyUseRelation = getRelation(bodyTrigram.element, useTrigram.element, "\u7528\u5366");
  const interactionReadings = [
    buildInteraction("use", "\u7528\u5366", bodyTrigram.element, useTrigram.element),
    buildInteraction("body_mutual", "\u4F53\u4E92", bodyTrigram.element, bodyMutualTrigram.element),
    buildInteraction("use_mutual", "\u7528\u4E92", bodyTrigram.element, useMutualTrigram.element),
    buildInteraction("changed", "\u53D8\u7528\u5366", bodyTrigram.element, (bodyIsUpper ? changedHexagram.lowerTrigram : changedHexagram.upperTrigram).element)
  ];
  const changedUseTrigram = bodyIsUpper ? changedHexagram.lowerTrigram : changedHexagram.upperTrigram;
  const monthBranch = ganZhiTime.month.zhi;
  const seasonalState = {
    monthBranch,
    body: getSeasonState(monthBranch, bodyTrigram.element),
    use: getSeasonState(monthBranch, useTrigram.element),
    bodyMutual: getSeasonState(monthBranch, bodyMutualTrigram.element),
    useMutual: getSeasonState(monthBranch, useMutualTrigram.element),
    changed: getSeasonState(monthBranch, changedUseTrigram.element)
  };
  return {
    question,
    castMeta: cast.meta,
    ganZhiTime,
    mainHexagram,
    changedHexagram,
    nuclearHexagram: nuclearHexagramFull,
    oppositeHexagram,
    reversedHexagram,
    movingLine: cast.movingLine,
    bodyTrigram,
    useTrigram,
    bodyMutualTrigram,
    useMutualTrigram,
    bodyUseRelation,
    seasonalState,
    interactionReadings,
    indirectAnalysis: indirectAnalysis(bodyTrigram, [
      [useTrigram, "use", "main"],
      [bodyMutualTrigram, "bodyMutual", "mutual"],
      [useMutualTrigram, "useMutual", "mutual"],
      [changedUseTrigram, "changed", "changed"]
    ], seasonalState, interactionReadings),
    changedUseTrigram,
    timingHints: [],
    timingCoverage: { status: "not_implemented", canResolveByRecasting: false, note: "\u672A\u5B9E\u73B0\u5177\u4F53\u65E5\u671F\u5E94\u671F\uFF1B\u9636\u6BB5\u5173\u7CFB\u4E0D\u7B49\u4E8E\u65E5\u671F\u9884\u6D4B\uFF0C\u91CD\u65B0\u8D77\u5366\u4E5F\u4E0D\u80FD\u8865\u9F50\u65E5\u671F\u9884\u6D4B\u80FD\u529B" },
    warnings: cast.warnings
  };
}
export {
  calculateMeihua
};
