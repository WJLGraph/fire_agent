<script setup>
/**
 * ProductPreview — 门户旗舰「产品橱窗」
 *
 * 以真实应用外壳（侧栏导航 + 面包屑 + 状态栏）承载六个模块的界面示意，
 * 让访客在未登录时就把产品看一遍。大屏视图的底图与读数不是装饰：
 * 16 州市行政边界、历史火点分级、年度序列、查询结果行全部由仓库真实数据
 * （Yunnan_border.json / Yunnan_fire.json / predict_2025_2026_month.json）离线抽稀统计而来，
 * 见 yunnanGeo.js。
 *
 * 纪律：零 WebGL / 零图片 / 零新依赖；颜色只用既有 --fs-* 令牌；
 * 持续动效挂 .mo-loop 且默认静止，切换淡入仅在 data-motion-allowed=true 时启用。
 */
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '@/components/base/AppIcon.vue'
import { VIEW_BOX, DISTRICTS, FIRE_POINTS, FIRE_YEARS, PREDICT_2025_DRY, DALI_2025 } from './yunnanGeo.js'

const router = useRouter()

/* 六模块：key 与 navItems 对齐；meta 进面包屑右侧；caption 进状态栏 */
const MODULES = [
  { key: 'dash', icon: 'map', label: '作战大屏', sub: '态势总览', meta: 'EPSG:4326 · WGS84',
    caption: '火点上图与风险分级：历史 / 预测双模式，州市维度统计联动，二三维一体化。' },
  { key: 'query', icon: 'crosshair', label: '智能查询', sub: '自然语言问数', meta: 'NL → SQL · 成图成表',
    caption: '一句自然语言解析出时间 / 空间 / 度量意图，直接生成可核对的 SQL 与结果表。' },
  { key: 'kb', icon: 'layers', label: '知识库', sub: 'RAG 问答', meta: '向量检索 · 引用溯源',
    caption: '预案与制度文档向量化，答案逐条附来源片段与相似度，可点开原文核对。' },
  { key: 'agent', icon: 'nodes', label: 'Agent中心', sub: '协同流水线', meta: '6 智能体 · HITL',
    caption: '编排拆解任务，取数与检索并行、汇聚后空间分析接力成文，过程 SSE 流式可视。' },
  { key: 'report', icon: 'file', label: '报告中心', sub: '成文与归档', meta: '评审三态 · 人工定稿',
    caption: '报告生成后经质量评审（通过 / 退回重写 / 降级转人工），人工审批才归档发布。' },
  { key: 'admin', icon: 'sliders', label: '系统管理', sub: '集中管控', meta: '仅管理员可见',
    caption: '用户角色、模型接入、数据源、Agent 参数与运行日志集中管理。' },
]

const active = ref('dash')
const cur = computed(() => MODULES.find((m) => m.key === active.value) || MODULES[0])
const tabsRef = ref(null)
const pick = (k) => { active.value = k }
/* 键盘：上下/左右箭头漫游，Home/End 跳首尾（roving tabindex） */
const onTabKey = (e) => {
  const i = MODULES.findIndex((m) => m.key === active.value)
  let n = -1
  if (e.key === 'ArrowRight' || e.key === 'ArrowDown') n = (i + 1) % MODULES.length
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') n = (i - 1 + MODULES.length) % MODULES.length
  else if (e.key === 'Home') n = 0
  else if (e.key === 'End') n = MODULES.length - 1
  if (n < 0) return
  e.preventDefault()
  active.value = MODULES[n].key
  tabsRef.value?.querySelectorAll('[role="tab"]')[n]?.focus()
}
const goto = () => router.push('/login')

/* ==================== 作战大屏：真实分级 ==================== */
const dashMode = ref('hist')
const RISK_LABELS = ['正常', '注意', '警告', '高度', '极度']
/* 历史模式：2021—2025 累计落点数分五档（与预测模式共用 risk-1..5 色带） */
const HIST_BUCKETS = [
  { max: 49, label: '1—49 处' },
  { max: 109, label: '50—109 处' },
  { max: 259, label: '110—259 处' },
  { max: 659, label: '260—659 处' },
  { max: Infinity, label: '≥ 660 处' },
]
const PRED_BY_NAME = Object.fromEntries(PREDICT_2025_DRY.map((p) => [p.name, p]))
const mapDistricts = computed(() => DISTRICTS.map((d) => {
  const pred = PRED_BY_NAME[d.name]
  const lv = dashMode.value === 'hist'
    ? HIST_BUCKETS.findIndex((b) => d.fires <= b.max) + 1
    : (pred?.level || 1)
  return {
    ...d,
    lv,
    tip: dashMode.value === 'hist'
      ? `${d.name} · 历史火点 ${d.fires.toLocaleString()} 处（2021—2025）`
      : `${d.name} · 干季峰值 Risk_Score ${pred?.peak ?? '—'} → ${RISK_LABELS[lv - 1]}`,
  }
}))
const legend = computed(() => dashMode.value === 'hist'
  ? HIST_BUCKETS.map((b, i) => ({ lv: i + 1, label: b.label }))
  : RISK_LABELS.map((label, i) => ({ lv: i + 1, label })))
const FIRE_MAX = Math.max(...FIRE_POINTS.map((p) => p.frp))
const TOP5 = DISTRICTS.slice(0, 5)
const TOP_MAX = TOP5[0].fires
/* 年度序列折线：真实计数，viewBox 120×34 */
const trendPath = (() => {
  const max = Math.max(...FIRE_YEARS.map((y) => y.n))
  return FIRE_YEARS.map((y, i) => {
    const x = (i / (FIRE_YEARS.length - 1)) * 118 + 1
    const yy = 31 - (y.n / max) * 27
    return `${i ? 'L' : 'M'}${x.toFixed(1)} ${yy.toFixed(1)}`
  }).join('')
})()

/* ==================== 智能查询：真实明细 ==================== */
const SQL_ROWS = [
  ['SELECT', 'acq_date, acq_time, longitude, latitude, frp, conf'],
  ['FROM', 'historical_fire_points'],
  ['WHERE', "city = '大理白族自治州' AND acq_date >= '2025-01-01'"],
  ['ORDER BY', 'frp DESC LIMIT 5'],
]
const queryRows = DALI_2025.rows

/* ==================== 知识库：检索链路 ==================== */
const KB_DOCS = ['云南省森林防火应急预案', '高火险期值守与报告制度', '扑火安全操作规程', '卫星火点监测与核验规范']
const KB_CHUNKS = [
  { src: '应急预案 · 4.2 信息报告', score: 0.86 },
  { src: '值守制度 · 第 3 条', score: 0.79 },
  { src: '监测规范 · 火点核验', score: 0.61 },
]

/* ==================== Agent 中心：真实节点与状态 ==================== */
const NODES = [
  { k: 'parse_task', s: '任务拆解', a: 'Orchestrator', st: 'done' },
  { k: 'query_data', s: '查询数据', a: 'DataAgent', st: 'done', par: true },
  { k: 'retrieve_knowledge', s: '检索知识', a: 'RagAgent', st: 'done', par: true },
  { k: 'analyze_gis', s: '空间分析', a: 'GisAgent', st: 'done', join: true },
  { k: 'generate_report', s: '生成报告', a: 'ReportAgent', st: 'run', think: true },
  { k: 'review_report', s: '质量评审', a: 'Reviewer', st: 'wait' },
  { k: 'approval_gate', s: '人工审批', a: 'HITL', st: 'wait', gate: true },
]
const ST_LABEL = { done: '完成', run: '执行中', wait: '待触发' }
const AGENT_LOG = [
  { t: 'parse', txt: '拆解为 取数 / 检索 / 空间分析 / 成文 / 评审 5 步' },
  { t: 'fanout', txt: 'query_data ∥ retrieve_knowledge 同 superstep 并行' },
  { t: 'join', txt: '并行分支汇聚后 → analyze_gis 热点统计与风险分区' },
  { t: 'llm', txt: 'qwen3-next · 思考 2 轮 · prompt 4,182 / completion 1,096' },
  { t: 'stream', txt: 'SSE 推送正文增量 · 已输出 1,096 tokens' },
]

/* ==================== 报告中心 ==================== */
const REPORT_LINES = [
  '一、火情总体态势：2025 年全省 MODIS 监测火点 1,029 处，较 2024 年下降 7.0%。',
  '二、空间分布：普洱（1,257）、文山（1,208）为 2021—2025 累计高值区。',
  '三、气象研判：干季 1—6 月普洱、西双版纳、昭通 Risk_Score 峰值达 1.0，维持极度。',
  '四、处置建议：高值州市加密巡护频次，预置扑火力量于重点乡镇。',
]

/* ==================== 系统管理 ==================== */
const ADMIN_TABS = ['系统总览', '用户管理', '模型接入', '数据源', 'Agent 参数', '运行日志']
const adminTab = ref('模型接入')
const PROVIDERS = ['阿里云', 'AMD', 'Ollama', 'LongCat', 'coarena']
const USERS = [
  { name: 'zhang_wei', role: '管理员', st: 'is-ok', t: '在线' },
  { name: 'li_min', role: '值班员', st: 'is-ok', t: '在线' },
  { name: 'wang_hua', role: '值班员', st: 'is-mid', t: '闲置' },
  { name: 'audit_ro', role: '只读', st: 'is-err', t: '已停用' },
]
</script>

<template>
  <div class="ppv pg-card">
    <!-- ==================== 应用侧栏 ==================== -->
    <aside class="ppv__side">
      <div class="ppv__brand">
        <i class="ppv__mark" aria-hidden="true"></i>
        <span class="ppv__brandTx">焰哨<em>FLAMESENTRY</em></span>
      </div>

      <div ref="tabsRef" class="ppv__nav" role="tablist" aria-label="产品模块预览" aria-orientation="vertical">
        <button
          v-for="(m, i) in MODULES"
          :id="`ppv-tab-${m.key}`"
          :key="m.key"
          type="button"
          role="tab"
          class="ppv__tab qt-focus"
          :class="{ 'is-on': active === m.key }"
          :aria-selected="active === m.key"
          :aria-controls="`ppv-view-${m.key}`"
          :tabindex="active === m.key ? 0 : -1"
          @click="pick(m.key)"
          @keydown="onTabKey"
        >
          <i class="ppv__bar" aria-hidden="true"></i>
          <span class="ppv__tabIco"><AppIcon :name="m.icon" :size="15" /></span>
          <span class="ppv__tabTx">
            <b>{{ m.label }}</b>
            <em class="pg-cap">{{ m.sub }}</em>
          </span>
          <span class="ppv__tabNo qt-num">{{ String(i + 1).padStart(2, '0') }}</span>
        </button>
      </div>

      <div class="ppv__who">
        <span class="qt-status is-ok"><i></i>li_min</span>
        <span class="pg-cap">值班员 · 15h 滑动会话</span>
      </div>
    </aside>

    <!-- ==================== 应用主区 ==================== -->
    <div class="ppv__body">
      <header class="ppv__chrome">
        <span class="ppv__crumb">{{ cur.label }}<em>/</em>{{ cur.sub }}</span>
        <span class="ppv__chromeMeta qt-eyebrow">{{ cur.meta }}</span>
      </header>

      <div class="ppv__stage">
        <!-- ============ 01 作战大屏 ============ -->
        <div v-show="active === 'dash'" :id="`ppv-view-dash`" role="tabpanel" class="ppv__view" aria-labelledby="ppv-tab-dash">
          <div class="dv dv--dash">
            <div class="dash__map qt-corner">
              <div class="dash__canvas">
                <svg :viewBox="VIEW_BOX" preserveAspectRatio="xMidYMid meet" role="img" aria-label="云南 16 州市分级示意底图，行政边界与读数取自仓库真实数据">
                  <path
                    v-for="d in mapDistricts"
                    :key="d.name"
                    :d="d.d"
                    :fill="`var(--fs-risk-${d.lv})`"
                    class="dash__poly"
                    :class="{ 'is-hot': d.lv >= 4 }"
                  ><title>{{ d.tip }}</title></path>
                  <g v-if="dashMode === 'hist'" class="dash__fires">
                    <circle
                      v-for="(p, i) in FIRE_POINTS"
                      :key="i"
                      :cx="p.x"
                      :cy="p.y"
                      :r="1.2 + (p.frp / FIRE_MAX) * 2.4"
                      class="dash__fire"
                    ><title>FRP {{ p.frp }} MW</title></circle>
                  </g>
                  <g v-else class="dash__labels">
                    <text v-for="d in mapDistricts.filter((x) => x.lv >= 4)" :key="d.name" :x="d.cx" :y="d.cy">{{ d.name }}</text>
                  </g>
                </svg>
                <div class="dash__under">
                  <div class="dash__seg" role="group" aria-label="数据模式">
                    <button type="button" :class="{ 'is-on': dashMode === 'hist' }" @click="dashMode = 'hist'">历史火点</button>
                    <button type="button" :class="{ 'is-on': dashMode === 'pred' }" @click="dashMode = 'pred'">预测火险</button>
                  </div>
                  <span class="dash__tag qt-eyebrow">{{ dashMode === 'hist' ? '16 州市 · 2021—2025 累计落点' : '16 州市 · 2025 干季 1—6 月峰值' }}</span>
                </div>
                <div class="dash__legend">
                  <span v-for="g in legend" :key="g.lv" class="qt-status" :class="`is-r${g.lv}`"><i></i>{{ g.label }}</span>
                </div>
              </div>

              <aside class="dash__side">
                <div class="dash__kpi">
                  <div><b class="qt-num">16</b><span class="pg-cap">州市覆盖</span></div>
                  <div><b class="qt-num">5,411</b><span class="pg-cap">历史火点</span></div>
                </div>
                <div class="dash__rank">
                  <p class="qt-eyebrow">累计火点 TOP 5</p>
                  <div v-for="d in TOP5" :key="d.name" class="dash__rankRow">
                    <span>{{ d.name }}</span>
                    <i><b :style="{ width: (d.fires / TOP_MAX) * 100 + '%' }"></b></i>
                    <em class="qt-num">{{ d.fires.toLocaleString() }}</em>
                  </div>
                </div>
                <div class="dash__trend">
                  <p class="qt-eyebrow">年度火点 2021—2025</p>
                  <svg viewBox="0 0 120 34" preserveAspectRatio="none" aria-hidden="true">
                    <path :d="trendPath" fill="none" stroke="var(--fs-accent)" stroke-width="1.4" />
                  </svg>
                  <div class="dash__trendYears"><span v-for="y in FIRE_YEARS" :key="y.y">{{ y.y.slice(2) }}</span></div>
                </div>
                <!-- data-dense 纪律：读数口径就地标注来源，异常时降级为本地兜底 -->
                <p class="dash__src">SOURCE · 作战大屏 SUMMARY 接口 · 接口异常时降级为本地口径兜底</p>
              </aside>
            </div>
          </div>
        </div>

        <!-- ============ 02 智能查询 ============ -->
        <div v-show="active === 'query'" :id="`ppv-view-query`" role="tabpanel" class="ppv__view" aria-labelledby="ppv-tab-query">
          <div class="dv dv--query">
            <div class="qry__bar">
              <AppIcon name="search" :size="15" />
              <span class="qry__q">2025 年大理州过火辐射功率最高的 5 个火点，列出日期和坐标</span>
              <button type="button" class="qry__go"><AppIcon name="play" :size="12" />解析</button>
            </div>
            <div class="qry__intents">
              <span class="qry__chip"><em>意图</em>明细列举</span>
              <span class="qry__chip"><em>空间</em>大理白族自治州</span>
              <span class="qry__chip"><em>时间</em>2025-01-01 起</span>
              <span class="qry__chip"><em>排序</em>frp 降序 · LIMIT 5</span>
            </div>
            <div class="qry__sql">
              <div v-for="(r, i) in SQL_ROWS" :key="i" class="qry__sqlRow">
                <em>{{ r[0] }}</em><span>{{ r[1] }}</span>
              </div>
            </div>
            <div class="qry__split">
              <div class="qry__res">
                <b class="qt-num">{{ DALI_2025.total }}</b>
                <span class="pg-cap">大理州 2025 年火点总数（处）</span>
                <p class="qt-eyebrow">SOURCE · historical_fire_points</p>
              </div>
              <table class="qry__tbl">
                <thead><tr><th>采集日期</th><th>时间</th><th>经度</th><th>纬度</th><th>FRP</th><th>置信</th></tr></thead>
                <tbody>
                  <tr v-for="r in queryRows" :key="r.date + r.lon">
                    <td>{{ r.date }}</td><td>{{ r.time }}</td><td>{{ r.lon.toFixed(3) }}</td><td>{{ r.lat.toFixed(3) }}</td><td>{{ r.frp }}</td><td>{{ r.conf }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- ============ 03 知识库 ============ -->
        <div v-show="active === 'kb'" :id="`ppv-view-kb`" role="tabpanel" class="ppv__view" aria-labelledby="ppv-tab-kb">
          <div class="dv dv--kb">
            <aside class="kb__docs">
              <p class="qt-eyebrow">文档库 · kb_documents</p>
              <div v-for="(d, i) in KB_DOCS" :key="d" class="kb__doc" :class="{ 'is-on': i === 0 }">
                <AppIcon name="file" :size="14" /><span>{{ d }}</span>
              </div>
            </aside>
            <div class="kb__qa">
              <div class="kb__ask">高火险期值班员应如何上报火情？</div>
              <div class="kb__ans">
                值班员核实坐标与火险等级后，<mark>10 分钟内</mark>向指挥中心和属地林草部门双报告，并在系统登记火点台账。<span class="kb__cite">1</span><span class="kb__cite">2</span>
              </div>
              <div class="kb__src">
                <p class="qt-eyebrow">命中片段 · 向量检索 + Rerank</p>
                <div v-for="c in KB_CHUNKS" :key="c.src" class="kb__chunk">
                  <span>{{ c.src }}</span>
                  <i><b :style="{ width: c.score * 100 + '%' }"></b></i>
                  <em class="qt-num">{{ c.score.toFixed(2) }}</em>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- ============ 04 Agent 中心 ============ -->
        <div v-show="active === 'agent'" :id="`ppv-view-agent`" role="tabpanel" class="ppv__view" aria-labelledby="ppv-tab-agent">
          <div class="dv dv--agent">
            <div class="ag__flow">
              <div class="ag__lane">
                <span class="ag__node is-done"><b>{{ NODES[0].s }}</b><em>{{ NODES[0].a }}</em><i class="ag__st">{{ ST_LABEL.done }}</i></span>
                <span class="ag__arw" aria-hidden="true">→</span>
                <span class="ag__fork">
                  <span v-for="n in NODES.filter((x) => x.par)" :key="n.k" class="ag__node is-done">
                    <b>{{ n.s }}</b><em>{{ n.a }}</em><i class="ag__st">{{ ST_LABEL[n.st] }}</i>
                  </span>
                  <span class="ag__par qt-num" aria-hidden="true">∥</span>
                </span>
                <span class="ag__arw" aria-hidden="true">→</span>
                <span class="ag__node is-done ag__node--join"><b>{{ NODES[3].s }}</b><em>{{ NODES[3].a }}</em><i class="ag__st">并行汇聚后</i></span>
                <span class="ag__arw" aria-hidden="true">→</span>
                <span class="ag__node is-run"><b>{{ NODES[4].s }}</b><em>{{ NODES[4].a }}</em><i class="ag__st">深度思考中</i></span>
                <span class="ag__arw" aria-hidden="true">→</span>
                <span class="ag__node is-wait"><b>{{ NODES[5].s }}</b><em>{{ NODES[5].a }}</em><i class="ag__st">{{ ST_LABEL.wait }}</i></span>
                <span class="ag__arw" aria-hidden="true">→</span>
                <span class="ag__node is-wait ag__node--gate"><b>{{ NODES[6].s }}</b><em>{{ NODES[6].a }}</em><i class="ag__st">人工闸口</i></span>
              </div>
            </div>
            <div class="ag__term" aria-hidden="true">
              <div v-for="l in AGENT_LOG" :key="l.t" class="ag__line"><em class="ag__tag">{{ l.t }}</em>{{ l.txt }}</div>
              <div class="ag__line ag__line--cursor"><em class="ag__tag">out</em><i class="ag__caret"></i></div>
            </div>
          </div>
        </div>

        <!-- ============ 05 报告中心 ============ -->
        <div v-show="active === 'report'" :id="`ppv-view-report`" role="tabpanel" class="ppv__view" aria-labelledby="ppv-tab-report">
          <div class="dv dv--report">
            <article class="rp__doc">
              <h4>云南省森林火险值班日报</h4>
              <p class="qt-eyebrow">generate_report · 草稿 · 待评审</p>
              <ul>
                <li v-for="ln in REPORT_LINES" :key="ln">{{ ln }}</li>
              </ul>
            </article>
            <aside class="rp__side">
              <p class="qt-eyebrow">review_report · 三态</p>
              <div class="rp__tri">
                <span class="rp__t is-ok"><AppIcon name="check" :size="12" />通过 · 0 问题</span>
                <span class="rp__t">退回重写 · ≤ 2 轮</span>
                <span class="rp__t">降级转人工</span>
              </div>
              <div class="rp__hitl">
                <AppIcon name="user" :size="14" />
                <span>approval_gate</span>
                <em class="rp__btns"><i>通过</i><i>编辑</i><i>驳回</i></em>
              </div>
              <span class="rp__flow qt-eyebrow">评审通过 → 人工通过 → 归档发布</span>
            </aside>
          </div>
        </div>

        <!-- ============ 06 系统管理 ============ -->
        <div v-show="active === 'admin'" :id="`ppv-view-admin`" role="tabpanel" class="ppv__view" aria-labelledby="ppv-tab-admin">
          <div class="dv dv--admin">
            <div class="am__tabs">
              <button v-for="t in ADMIN_TABS" :key="t" type="button" :class="{ 'is-on': adminTab === t }" @click="adminTab = t">{{ t }}</button>
            </div>
            <div class="am__split">
              <div class="am__prov">
                <p class="qt-eyebrow">模型接入 · 提供商</p>
                <div class="am__chips">
                  <span v-for="p in PROVIDERS" :key="p" class="am__chip" :class="{ 'is-on': p === 'AMD' }">{{ p }}</span>
                </div>
                <p class="am__note pg-cap">当前激活 AMD；密钥仅存服务端 .env，前端不接触。</p>
              </div>
              <div class="am__tbl">
                <p class="qt-eyebrow">用户与权限</p>
                <div class="am__hd"><span>用户名</span><span>角色</span><span>状态</span></div>
                <div v-for="u in USERS" :key="u.name" class="am__row">
                  <span class="am__mono">{{ u.name }}</span>
                  <span>{{ u.role }}</span>
                  <span class="qt-status" :class="u.st"><i></i>{{ u.t }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- ==================== 状态栏 ==================== -->
      <footer class="ppv__foot">
        <p class="pg-cap ppv__cap">{{ cur.caption }}</p>
        <span class="ppv__hint qt-eyebrow">界面示意 · 读数以登录后真实接口为准</span>
        <button type="button" class="ppv__enter qt-focus" @click="goto">
          进入{{ cur.label }}
          <AppIcon name="chevron-right" :size="14" />
        </button>
      </footer>
    </div>
  </div>
</template>

<style scoped>
/* ==================== 应用外壳 ==================== */
.ppv {
  display: grid;
  grid-template-columns: 196px 1fr;
  padding: 0;
  overflow: hidden;
}
/* 外框内所有控件继承正文字体，避免 UA 默认字体在中文下跳字重 */
.ppv button { font-family: inherit; }
.ppv__side {
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--fs-hairline);
  background: var(--fs-bg-sunken);
}
.ppv__brand {
  display: flex;
  align-items: center;
  gap: 9px;
  height: 46px;
  padding: 0 14px;
  border-bottom: 1px solid var(--fs-hairline);
}
.ppv__mark { width: 9px; height: 9px; border-radius: 2px; background: var(--fs-accent); flex: none; }
.ppv__brandTx { font-size: 14px; font-weight: 600; letter-spacing: 0.04em; color: var(--fs-ink-900); }
.ppv__brandTx em { display: block; font-style: normal; font-family: var(--fs-font-mono); font-size: 8px; letter-spacing: 0.16em; color: var(--fs-ink-400); }

.ppv__nav { display: flex; flex-direction: column; gap: 2px; padding: 8px; flex: 1; }
.ppv__tab {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 9px 10px;
  text-align: left;
  color: var(--fs-ink-500);
  background: transparent;
  border: none;
  border-radius: var(--fs-r-sm);
  cursor: pointer;
  transition: background-color var(--fs-dur-micro) var(--fs-ease), color var(--fs-dur-micro) var(--fs-ease);
}
.ppv__tab:hover { background: rgba(var(--fs-ink-900-rgb), 0.04); color: var(--fs-ink-900); }
.ppv__tab.is-on { background: var(--fs-bg-canvas); color: var(--fs-ink-900); box-shadow: var(--fs-e1); }
.ppv__bar {
  position: absolute;
  left: 0; top: 50%;
  width: 2px; height: 0;
  transform: translateY(-50%);
  background: var(--fs-accent);
  transition: height 0.24s var(--fs-ease);
}
.ppv__tab.is-on .ppv__bar { height: 18px; }
.ppv__tabIco { display: inline-flex; flex: none; color: var(--fs-ink-500); }
.ppv__tab.is-on .ppv__tabIco { color: var(--fs-accent); }
.ppv__tabTx { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.ppv__tabTx b { font-size: 12.5px; font-weight: 600; letter-spacing: 0.01em; white-space: nowrap; }
.ppv__tabTx em { font-style: normal; font-size: 10px; white-space: nowrap; }
.ppv__tabNo { margin-left: auto; font-size: 9px; letter-spacing: 0.08em; color: var(--fs-ink-400); opacity: 0; transition: opacity var(--fs-dur-micro) var(--fs-ease); }
.ppv__tab.is-on .ppv__tabNo, .ppv__tab:hover .ppv__tabNo { opacity: 1; }

.ppv__who { display: flex; flex-direction: column; gap: 3px; padding: 12px 14px; border-top: 1px solid var(--fs-hairline); }

.ppv__body { display: flex; flex-direction: column; min-width: 0; }
.ppv__chrome {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 46px;
  padding: 0 18px;
  border-bottom: 1px solid var(--fs-hairline);
  background: var(--fs-bg-surface);
}
.ppv__crumb { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; color: var(--fs-ink-900); }
.ppv__crumb em { font-style: normal; color: var(--fs-ink-400); font-weight: 400; }
.ppv__chromeMeta { margin-left: auto; color: var(--fs-ink-400); }

.ppv__stage { position: relative; min-height: 320px; background: var(--fs-bg-canvas); }
.ppv__view { padding: 20px; }

.ppv__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  padding: 11px 18px;
  border-top: 1px solid var(--fs-hairline);
  background: var(--fs-bg-surface);
}
/* flex-basis 给足 260px：中文长句在窄栏里只会被挤成换行，不会退化成一字一列 */
.ppv__cap { margin: 0; flex: 1 1 260px; min-width: 0; }
.ppv__hint { flex: none; color: var(--fs-ink-400); }
.ppv__enter {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 30px;
  padding: 0 13px;
  font-size: 12px;
  font-weight: 600;
  color: var(--fs-on-accent);
  background: var(--fs-accent);
  border: none;
  border-radius: var(--fs-r-sm);
  cursor: pointer;
  white-space: nowrap;
  transition: background var(--fs-dur-micro) var(--fs-ease);
}
.ppv__enter:hover { background: var(--fs-accent-hover); }
.ppv__enter svg { transition: transform var(--fs-dur-micro) var(--fs-ease); }
.ppv__enter:hover svg { transform: translateX(2px); }

/* 切模块淡入（默认静止，仅动效允许时） */
html[data-motion-allowed="true"] .ppv__view { animation: ppv-in 0.32s var(--fs-ease) both; }
@keyframes ppv-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }

/* ==================== 作战大屏 ==================== */
/* 面板内分两栏：左栏底图按 viewBox 真实比例（200×186）出图，控制与图例排在图下；
   右栏读数区自适应剩余宽度，地图不会被缩成中间一小块，也不会被浮层压住 */
.dv--dash { display: block; }
.dash__map {
  display: flex;
  align-items: stretch;
  gap: 14px;
  padding: 14px;
  border: 1px solid var(--fs-hairline);
  border-radius: var(--fs-r-md);
  background: var(--fs-bg-sunken);
}
.dash__canvas { position: relative; flex: none; display: flex; flex-direction: column; gap: 8px; }
/* 底图按 viewBox 真实比例出图，高度随视口放大（360—470），不再出现图小框大的空白带 */
.dash__canvas > svg { display: block; width: auto; height: clamp(360px, 26vw, 440px); aspect-ratio: 200 / 186; }
.dash__under { display: flex; align-items: center; gap: 10px; }
.dash__poly { fill-opacity: 0.34; stroke: var(--fs-bg-canvas); stroke-width: 0.7; transition: fill-opacity 0.2s var(--fs-ease); }
.dash__poly:hover { fill-opacity: 0.62; }
.dash__poly.is-hot { fill-opacity: 0.5; }
.dash__fire { fill: var(--fs-ink-900); fill-opacity: 0.5; }
.dash__labels text { font-family: var(--fs-font-mono); font-size: 5px; fill: var(--fs-ink-900); text-anchor: middle; }
html[data-motion-allowed="false"] .ag__caret { display: none; }
@media (prefers-reduced-motion: reduce) {
  html:not([data-motion="on"]) .ag__caret { display: none; }
}
.dash__seg {
  flex: none;
  display: flex;
  padding: 2px;
  gap: 2px;
  border: 1px solid var(--fs-hairline);
  border-radius: var(--fs-r-sm);
  background: var(--fs-bg-canvas);
}
.dash__seg button {
  padding: 3px 9px;
  font-size: 11px;
  color: var(--fs-ink-500);
  background: transparent;
  border: none;
  border-radius: 3px;
  cursor: pointer;
  transition: background-color var(--fs-dur-micro) var(--fs-ease), color var(--fs-dur-micro) var(--fs-ease);
}
.dash__seg button.is-on { background: var(--fs-accent-soft); color: var(--fs-accent); font-weight: 600; }
.dash__tag { color: var(--fs-ink-400); }
.dash__legend { display: flex; flex-wrap: wrap; gap: 3px 10px; }
.dash__legend .qt-status { font-size: 9px; letter-spacing: 0.04em; }
.dash__side {
  flex: 1;
  min-width: 0;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px;
  align-content: center;
  padding-left: 14px;
  border-left: 1px solid var(--fs-hairline);
}
.dash__kpi { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.dash__kpi > div { padding: 10px; border: 1px solid var(--fs-hairline); border-radius: var(--fs-r-sm); background: var(--fs-bg-surface); }
.dash__kpi b { display: block; font-size: 21px; font-weight: 600; color: var(--fs-ink-900); line-height: 1.1; }
.dash__rank { display: flex; flex-direction: column; gap: 7px; }
.dash__rank > p { margin: 0 0 2px; }
.dash__rankRow { display: grid; grid-template-columns: 42px 1fr 42px; align-items: center; gap: 7px; font-size: 11px; color: var(--fs-ink-700); }
.dash__rankRow i { height: 4px; background: var(--fs-hairline); border-radius: 2px; overflow: hidden; }
.dash__rankRow i b { display: block; height: 100%; background: var(--fs-accent); opacity: 0.75; }
.dash__rankRow em { font-style: normal; font-size: 10px; text-align: right; color: var(--fs-ink-500); }
.dash__trend { min-width: 0; }
.dash__trend > p { margin: 0; }
.dash__trend svg { display: block; width: 100%; height: 38px; margin-top: 4px; }
.dash__trendYears { display: flex; justify-content: space-between; font-family: var(--fs-font-mono); font-size: 9px; color: var(--fs-ink-400); }
.dash__src {
  grid-column: 1 / -1;
  margin: 2px 0 0;
  padding-top: 9px;
  border-top: 1px solid var(--fs-hairline);
  font-family: var(--fs-font-mono);
  font-size: 10px;
  line-height: 1.5;
  letter-spacing: 0.06em;
  color: var(--fs-ink-400);
}

/* ==================== 智能查询 ==================== */
.dv--query { display: flex; flex-direction: column; gap: 14px; }
.qry__bar {
  display: flex; align-items: center; gap: 10px;
  padding: 11px 14px;
  color: var(--fs-ink-500);
  border: 1px solid var(--fs-hairline-strong);
  border-radius: var(--fs-r-md);
  background: var(--fs-bg-surface);
}
.qry__q { flex: 1; font-size: 13.5px; color: var(--fs-ink-900); }
.qry__go {
  display: inline-flex; align-items: center; gap: 5px;
  height: 27px; padding: 0 12px;
  font-size: 12px; font-weight: 600;
  color: var(--fs-on-accent); background: var(--fs-accent);
  border: none; border-radius: var(--fs-r-sm); cursor: pointer;
}
.qry__intents { display: flex; flex-wrap: wrap; gap: 7px; }
.qry__chip {
  display: inline-flex; align-items: center; gap: 6px;
  height: 25px; padding: 0 10px;
  font-size: 11.5px; color: var(--fs-ink-700);
  border: 1px solid var(--fs-hairline); border-radius: 999px; background: var(--fs-bg-sunken);
}
.qry__chip em { font-style: normal; font-family: var(--fs-font-mono); font-size: 9px; letter-spacing: 0.08em; color: var(--fs-accent); }
.qry__sql {
  display: flex; flex-direction: column; gap: 3px;
  padding: 12px 14px;
  font-family: var(--fs-font-mono); font-size: 11px; line-height: 1.8;
  background: var(--fs-bg-sunken);
  border: 1px solid var(--fs-hairline);
  border-radius: var(--fs-r-md);
}
.qry__sqlRow { display: grid; grid-template-columns: 72px 1fr; gap: 10px; }
.qry__sqlRow em { font-style: normal; color: var(--fs-accent); letter-spacing: 0.06em; }
.qry__sqlRow span { color: var(--fs-ink-700); }
.qry__split { display: grid; grid-template-columns: 168px 1fr; gap: 18px; align-items: start; padding-top: 14px; border-top: 1px solid var(--fs-hairline); }
.qry__res b { font-size: 42px; font-weight: 600; color: var(--fs-accent); line-height: 1; }
.qry__res span { display: block; margin-top: 6px; }
.qry__res p { margin: 10px 0 0; color: var(--fs-ink-400); }
.qry__tbl { width: 100%; border-collapse: collapse; font-family: var(--fs-font-mono); font-size: 10.5px; }
.qry__tbl th { padding: 6px 8px; text-align: left; font-weight: 500; color: var(--fs-ink-400); border-bottom: 1px solid var(--fs-hairline-strong); }
.qry__tbl td { padding: 6px 8px; color: var(--fs-ink-700); border-bottom: 1px solid var(--fs-hairline); }
.qry__tbl tr:last-child td { border-bottom: none; }

/* ==================== 知识库 ==================== */
.dv--kb { display: grid; grid-template-columns: 186px 1fr; gap: 16px; }
.kb__docs { display: flex; flex-direction: column; gap: 6px; padding-right: 14px; border-right: 1px solid var(--fs-hairline); }
.kb__docs > p { margin: 0 0 4px; }
.kb__doc {
  display: flex; align-items: center; gap: 7px;
  padding: 8px 9px; font-size: 11.5px; color: var(--fs-ink-700);
  border: 1px solid transparent; border-radius: var(--fs-r-sm);
}
.kb__doc span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kb__doc svg { flex: none; color: var(--fs-ink-400); }
.kb__doc.is-on { color: var(--fs-ink-900); background: var(--fs-accent-soft); border-color: rgba(var(--fs-accent-rgb), 0.26); }
.kb__doc.is-on svg { color: var(--fs-accent); }
.kb__qa { display: flex; flex-direction: column; gap: 11px; min-width: 0; }
.kb__ask { align-self: flex-end; max-width: 78%; padding: 9px 13px; font-size: 12.5px; color: var(--fs-on-accent); background: var(--fs-accent); border-radius: 12px 12px 3px 12px; }
.kb__ans { padding: 12px 14px; font-size: 12.5px; line-height: 1.9; color: var(--fs-ink-700); border: 1px solid var(--fs-hairline); border-radius: 3px 12px 12px 12px; background: var(--fs-bg-surface); }
.kb__ans mark { padding: 0 3px; color: var(--fs-ink-900); background: rgba(var(--fs-accent-rgb), 0.14); border-radius: 2px; }
.kb__cite {
  display: inline-block; margin-left: 3px; padding: 0 5px;
  font-family: var(--fs-font-mono); font-size: 9px; color: var(--fs-accent);
  border: 1px solid rgba(var(--fs-accent-rgb), 0.4); border-radius: 999px; vertical-align: 1px;
}
.kb__src { padding-top: 10px; border-top: 1px dashed var(--fs-hairline); }
.kb__src > p { margin: 0 0 7px; }
.kb__chunk { display: grid; grid-template-columns: 1fr 72px 34px; align-items: center; gap: 9px; margin-bottom: 5px; font-size: 11px; color: var(--fs-ink-500); }
.kb__chunk i { height: 3px; background: var(--fs-hairline); border-radius: 2px; overflow: hidden; }
.kb__chunk i b { display: block; height: 100%; background: var(--fs-risk-3); }
.kb__chunk em { font-style: normal; font-family: var(--fs-font-mono); font-size: 10px; text-align: right; color: var(--fs-ink-700); }

/* ==================== Agent 中心 ==================== */
.dv--agent { display: flex; flex-direction: column; gap: 16px; }
.ag__flow { overflow-x: auto; padding-bottom: 4px; }
.ag__lane { display: flex; align-items: center; gap: 7px; min-width: max-content; }
.ag__node {
  position: relative;
  display: flex; flex-direction: column; gap: 1px;
  padding: 9px 11px; flex: none;
  border: 1px solid var(--fs-hairline); border-left: 3px solid var(--fs-ink-400);
  border-radius: var(--fs-r-md); background: var(--fs-bg-surface);
}
.ag__node b { font-size: 11.5px; font-weight: 600; color: var(--fs-ink-900); white-space: nowrap; }
.ag__node em { font-style: normal; font-family: var(--fs-font-mono); font-size: 8.5px; letter-spacing: 0.04em; color: var(--fs-ink-400); }
.ag__st { font-style: normal; font-size: 9px; letter-spacing: 0.04em; color: var(--fs-ink-400); }
.ag__node.is-done { border-left-color: var(--fs-risk-1); }
.ag__node.is-done .ag__st { color: var(--fs-success); }
.ag__node.is-run { border-left-color: var(--fs-risk-4); }
.ag__node.is-run .ag__st { color: var(--fs-accent); }
.ag__node.is-wait { border-left-color: var(--fs-hairline-strong); opacity: 0.66; }
.ag__node--join { border-style: solid; }
.ag__node--gate { border-style: dashed; }
.ag__arw { flex: none; font-size: 12px; color: var(--fs-ink-400); }
.ag__fork { display: flex; flex-direction: column; align-items: center; gap: 4px; flex: none; }
.ag__par { font-size: 10px; letter-spacing: 0.06em; color: var(--fs-accent); }
.ag__term {
  display: flex; flex-direction: column; gap: 5px;
  padding: 13px 15px;
  font-family: var(--fs-font-mono); font-size: 11px; line-height: 1.7; color: var(--fs-ink-700);
  background: var(--fs-bg-sunken); border: 1px solid var(--fs-hairline); border-radius: var(--fs-r-md);
}
.ag__line { display: flex; align-items: baseline; gap: 8px; }
.ag__tag { flex: none; min-width: 50px; font-style: normal; font-size: 9px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--fs-accent); }
.ag__line--cursor { color: var(--fs-ink-400); }
.ag__caret { display: inline-block; width: 6px; height: 12px; background: var(--fs-accent); animation: ppv-caret 1.1s steps(1) infinite; }
@keyframes ppv-caret { 50% { opacity: 0; } }

/* ==================== 报告中心 ==================== */
.dv--report { display: grid; grid-template-columns: 1fr 196px; gap: 16px; }
.rp__doc { padding-right: 16px; border-right: 1px solid var(--fs-hairline); }
.rp__doc h4 { margin: 0; font-family: var(--fs-font-serif); font-size: 15px; font-weight: 600; color: var(--fs-ink-900); }
.rp__doc > p { margin: 5px 0 11px; }
.rp__doc ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 9px; }
.rp__doc li { font-family: var(--fs-font-serif); font-size: 12.5px; line-height: 1.85; color: var(--fs-ink-700); }
.rp__side { display: flex; flex-direction: column; gap: 10px; }
.rp__side > p { margin: 0; }
.rp__tri { display: flex; flex-direction: column; gap: 6px; }
.rp__t {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 7px 9px; font-size: 11px; color: var(--fs-ink-500);
  border: 1px solid var(--fs-hairline); border-radius: var(--fs-r-sm); background: var(--fs-bg-surface);
}
.rp__t.is-ok { color: var(--fs-ink-900); background: var(--fs-accent-soft); border-color: rgba(var(--fs-accent-rgb), 0.3); }
.rp__hitl { display: flex; align-items: center; gap: 7px; margin-top: auto; padding: 10px; font-family: var(--fs-font-mono); font-size: 10.5px; color: var(--fs-ink-700); border: 1px solid var(--fs-hairline); border-radius: var(--fs-r-sm); }
.rp__hitl svg { flex: none; color: var(--fs-accent); }
.rp__btns { display: flex; gap: 3px; margin-left: auto; font-style: normal; }
.rp__btns i { padding: 1px 6px; font-size: 10px; color: var(--fs-ink-500); border: 1px solid var(--fs-hairline); border-radius: 999px; }
.rp__btns i:first-child { color: var(--fs-accent); border-color: rgba(var(--fs-accent-rgb), 0.4); }
.rp__flow { text-align: right; color: var(--fs-ink-400); }

/* ==================== 系统管理 ==================== */
.dv--admin { display: flex; flex-direction: column; gap: 14px; }
.am__tabs { display: flex; flex-wrap: wrap; gap: 3px; padding-bottom: 10px; border-bottom: 1px solid var(--fs-hairline); }
.am__tabs button {
  padding: 5px 11px; font-size: 11.5px; color: var(--fs-ink-500);
  background: transparent; border: none; border-radius: 999px; cursor: pointer;
  transition: background-color var(--fs-dur-micro) var(--fs-ease), color var(--fs-dur-micro) var(--fs-ease);
}
.am__tabs button:hover { color: var(--fs-ink-900); background: var(--fs-bg-sunken); }
.am__tabs button.is-on { color: var(--fs-accent); background: var(--fs-accent-soft); font-weight: 600; }
.am__split { display: grid; grid-template-columns: 210px 1fr; gap: 18px; align-items: start; }
.am__prov > p { margin: 0 0 8px; }
.am__chips { display: flex; flex-wrap: wrap; gap: 6px; }
.am__chip { padding: 4px 10px; font-family: var(--fs-font-mono); font-size: 10.5px; color: var(--fs-ink-500); border: 1px solid var(--fs-hairline); border-radius: 999px; }
.am__chip.is-on { color: var(--fs-on-accent); background: var(--fs-accent); border-color: var(--fs-accent); }
.am__note { margin: 10px 0 0; }
.am__tbl { border: 1px solid var(--fs-hairline); border-radius: var(--fs-r-md); overflow: hidden; }
.am__tbl > p { margin: 0; padding: 9px 14px 0; }
.am__hd, .am__row { display: grid; grid-template-columns: 1.5fr 1fr 1fr; gap: 10px; align-items: center; padding: 9px 14px; font-size: 12px; }
.am__hd { color: var(--fs-ink-400); font-family: var(--fs-font-mono); font-size: 9.5px; letter-spacing: 0.08em; }
.am__row { border-top: 1px solid var(--fs-hairline); color: var(--fs-ink-700); }
.am__mono { font-family: var(--fs-font-mono); font-size: 11px; }

/* ==================== 响应式 ==================== */
@media (max-width: 1024px) {
  .ppv { grid-template-columns: 1fr; }
  .ppv__side { flex-direction: row; align-items: center; gap: 8px; border-right: none; border-bottom: 1px solid var(--fs-hairline); }
  .ppv__brand { flex: none; height: 44px; border-bottom: none; border-right: 1px solid var(--fs-hairline); }
  /* 窄屏改为两行自适应铺开，不用横向滚动条藏住后面的模块 */
  .ppv__nav { flex-direction: row; flex-wrap: wrap; flex: none; padding: 6px; }
  .ppv__tab { width: auto; flex: none; }
  .ppv__tabTx em, .ppv__tabNo, .ppv__bar, .ppv__who { display: none; }
  .dv--dash, .dv--kb, .dv--report, .am__split { grid-template-columns: 1fr; }
  /* 窄屏退回上下堆叠：底图按真实比例居中，读数区接在面板下方 */
  .dash__map { flex-direction: column; padding: 12px; }
  .dash__canvas { width: 100%; }
  .dash__canvas > svg { width: min(100%, 430px); height: auto; margin-inline: auto; }
  .dash__side { padding: 14px 0 0; border-left: none; border-top: 1px solid var(--fs-hairline); grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); align-content: start; }
  .kb__docs, .rp__doc { border-right: none; padding-right: 0; }
}
@media (max-width: 700px) {
  .qry__split { grid-template-columns: 1fr; }
  .dash__side { grid-template-columns: 1fr 1fr; }
}
</style>
