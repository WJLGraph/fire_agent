<script setup>
/**
 * 系统管理 · 模型接入 · coarena 区块（官方实时目录，仅 LLM）
 *
 * 官方目录所有模型 pricing 均为 0，标价≠免费额度可用——真实免费名单按账号动态下发。
 * 已配置 Key 时后端用 1-token 最小调用实测（402 文案带完整免费名单），行标
 * 「每日免费 / 付费」；未配置 Key 只能展示「标价免费（未实测）」。
 * 配置 Key 后附 GET /limits 当日用量概况。
 * 展示层走 AdminModel.vue 注入的共享 amk kit（v0 卡片 / 发丝输入 / sunken 注脚）。
 */
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { updateConfig, fetchLlmModels } from '@/api/admin'

const props = defineProps({
  configForm: { type: Object, required: true },
  saving: { type: Boolean, default: false },
})
const emit = defineEmits(['refresh-status', 'save'])

// ====== coarena 模型列表（官方实时目录，仅 LLM） ======
const modelList = ref(null) // { fetch_ok, available_count, current_model, models, key_info }
const loadingModels = ref(false)
// 正在切换的模型 id：行按钮请求期间禁用并显示「切换中」，避免连点与无反馈窗口
const applying = ref(null)

const freeCount = computed(() => modelList.value?.key_info?.free_count ?? 0)
const freeVerified = computed(() => Boolean(modelList.value?.key_info?.free_verified))
// 实测时刻与免费名单（官方 402 文案解析；像阿里额度快照那样带时间戳展示）
const freeVerifiedAt = computed(() => modelList.value?.key_info?.free_verified_at ?? '')
const freeNames = computed(() => modelList.value?.key_info?.free_names ?? [])

const quotaText = (row) => {
  if (row.free_state === 'free') return '每日免费'
  if (row.free_state === 'paid') return '付费'
  return '未实测'
}
const quotaCls = (row) => {
  if (row.free_state === 'free') return 'amk-bdg--ok'
  if (row.free_state === 'paid') return 'amk-bdg--danger'
  return ''
}
const quotaTip = (row) => {
  if (row.free_state === 'free') return '已用 1-token 实测：今日免费额度可用（00:00 UTC 重置）'
  if (row.free_state === 'paid') return '已实测：不在本账号的免费名单内（402），调用会要求加钱'
  return 'coarena 免费名单按账号动态下发（官方 402 报错文案为准），目录标价全 0 无参考价值；保存 API Key 后点「获取模型列表」即自动实测并标注'
}

// /limits 当日额度概况：后端透传官方 JSON，结构可能随官方调整，
// 这里只取标量字段防御性渲染（含 today/usage/limits 嵌套层），未知键原样展示
const LIMIT_LABELS = {
  usd_per_day: '每日额度 $',
  used_usd: '今日已用 $',
  remaining_usd: '今日剩余 $',
  requests_per_minute: '请求/分钟',
  requests_per_day: '每日请求上限',
  requests_today: '今日请求数',
  concurrent_requests: '并发上限',
  free_usd_per_day: '免费额度 $/日',
}
const limitChips = computed(() => {
  const l = modelList.value?.key_info?.limits
  if (!l || typeof l !== 'object') return []
  const src = { ...l, ...(l.today || {}), ...(l.usage || {}), ...(l.limits || {}) }
  return Object.entries(src)
    .filter(([, v]) => ['number', 'string', 'boolean'].includes(typeof v))
    .slice(0, 8)
    .map(([k, v]) => ({
      k: LIMIT_LABELS[k] || k,
      v: typeof v === 'boolean' ? (v ? '是' : '否') : String(v),
    }))
})

const fetchModels = async () => {
  if (loadingModels.value) return
  loadingModels.value = true
  // 点击瞬间先给进行中提示窗：请求要拉官方目录（+已配 Key 时实测名单），慢网络下不能让用户干等
  const pending = ElMessage({ message: '正在获取 coarena 目录并校验免费名单…', type: 'info', duration: 0 })
  try {
    const json = await fetchLlmModels('coarena')
    pending.close()
    if (json.code === 200) {
      modelList.value = json.data
      if (!json.data.fetch_ok) {
        ElMessage.warning('coarena 官方目录拉取失败（请检查网络），列表仅供展示')
      } else if (json.data.key_info?.free_verified) {
        ElMessage.success(`已获取 ${json.data.available_count} 个模型，实测 ${json.data.key_info?.free_count ?? 0} 个今日免费可用（${json.data.key_info?.free_verified_at || '刚刚'}）`)
      } else {
        ElMessage.success(`已获取 ${json.data.available_count} 个模型（未配置 Key：仅展示标价，免费名单需实测）`)
      }
    } else {
      ElMessage.error('获取 coarena 模型列表失败')
    }
  } catch {
    pending.close()
    ElMessage.error('获取 coarena 模型列表失败')
  } finally {
    loadingModels.value = false
  }
}

// 一键切换 coarena 模型（仅 Chat 槽位）：写 .env 热生效
const applyModel = async (mid) => {
  if (applying.value) return
  applying.value = mid
  try {
    const json = await updateConfig({ active_provider: 'coarena', coarena_model: mid })
    if (json.code === 200) {
      props.configForm.coarena_model = mid
      if (modelList.value) {
        modelList.value.models = modelList.value.models.map(m => ({
          ...m, is_current: m.id === mid,
        }))
        if (modelList.value.key_info) modelList.value.key_info.current_model = mid
      }
      ElMessage.success(`已切换 Chat 模型：${mid}（已写入 .env 并热生效）`)
      emit('refresh-status')
    } else {
      ElMessage.error('切换失败')
    }
  } catch {
    ElMessage.error('切换失败')
  } finally {
    applying.value = null
  }
}

// 当前行高亮
const rowCls = ({ row }) => (row.is_current ? 'is-cur' : '')
const ctxText = (row) => (row.context ? `${Math.round(row.context / 1000)}K` : '—')
</script>

<template>
  <!-- 配置卡片 -->
  <div class="amk-card">
    <div class="amk-hd">
      <span class="amk-hd__t">coarena 配置</span>
      <span class="amk-bdg amk-bdg--accent">仅 LLM · 每日免费额度</span>
      <span class="amk-sp"></span>
      <button class="amk-btn" title="保存本卡配置到后端 .env 并热生效" :disabled="saving" @click="$emit('save')">{{ saving ? '保存中…' : '保存配置' }}</button>
      <span class="amk-hd__d">Embedding 始终走阿里百炼，不受切换影响</span>
    </div>
    <div class="amk-bd">
      <div class="amk-fgrid">
        <div class="amk-fi">
          <label>coarena API Key</label>
          <el-input v-model="configForm.coarena_api_key" type="password" show-password placeholder="在 coarena.ai 账号页创建" />
        </div>
        <div class="amk-fi">
          <label>API Base URL（OpenAI 兼容）</label>
          <el-input v-model="configForm.coarena_api_base" placeholder="https://coarena.ai/api/v1" />
        </div>
        <div class="amk-fi">
          <label>Chat 模型</label>
          <el-input v-model="configForm.coarena_model" placeholder="gemini-3-8-flash" />
        </div>
        <div class="amk-fi">
          <label>Anthropic 兼容地址（Claude Code 等客户端用）</label>
          <el-input model-value="https://coarena.ai/api" readonly />
        </div>
      </div>
    </div>
  </div>

  <!-- coarena 模型列表（官方实时目录，免费名单动态跟随） -->
  <div class="amk-card">
    <div class="amk-hd">
      <span class="amk-hd__t">coarena 模型列表</span>
      <span v-if="modelList" class="amk-bdg" :class="freeVerified ? 'amk-bdg--ok' : 'amk-bdg--warn'">
        {{ freeVerified ? `${freeCount} 个今日免费 · 实测于 ${freeVerifiedAt}` : '免费名单未实测' }}
      </span>
      <span class="amk-sp"></span>
      <button class="amk-btn" :disabled="loadingModels" @click="fetchModels">
        <el-icon :class="{ 'is-loading': loadingModels }"><Refresh /></el-icon>
        {{ loadingModels ? '获取中…' : '获取模型列表' }}
      </button>
    </div>
    <div class="amk-bd">
      <div class="amk-note">
        目录实时拉取自 coarena 官方 <code>GET /api/v1/models</code>（<b>无需 Key</b>），但官方目录<b>所有模型标价均为 0，标价 ≠ 免费额度可用</b>；
        真实免费名单由官方<b>按账号动态下发</b>（会随时间变动）。配置 Key 后点「获取模型列表」，后端会用
        <b>1-token 最小调用实测</b>并在行上标注「每日免费 / 付费」；额度每日 <b>00:00 UTC</b> 重置，
        限流 30 请求/分钟、2 并发（用尽返回 429，系统自动降级兜底）。
        点击「使用」立即切换并热生效，无需重启。文档：<a href="https://coarena.ai/docs" target="_blank">coarena.ai/docs</a>
      </div>

      <div v-if="modelList && !modelList.fetch_ok" class="amk-note amk-note--warn">
        <b>coarena 官方目录拉取失败</b>（请检查网络），列表仅供展示
      </div>

      <div v-if="modelList && !modelList.key_info?.api_key_configured" class="amk-note amk-note--warn">
        <b>尚未配置 API Key</b>：目录可免 Key 浏览，但切换为底座后调用会失败，请先在上方填写 Key 并保存
      </div>

      <!-- 实测免费名单（官方 402 文案 + 1-token 实测，带时间戳，像阿里额度快照） -->
      <div v-if="freeVerified && freeNames.length" class="amk-note">
        <b>实测免费名单</b>（{{ freeVerifiedAt }} 拉取，官方 402 文案原文，每日 <b>00:00 UTC</b> 重置）
        <div class="amk-map">
          <span v-for="n in freeNames" :key="n" class="amk-map__i">
            <span class="amk-map__v">{{ n }}</span>
          </span>
        </div>
      </div>

      <!-- 当日额度概况（配置 Key 后由 /limits 实时返回） -->
      <div v-if="limitChips.length" class="amk-note">
        <b>今日额度概况</b>（<code>GET /limits</code> 实时）
        <div class="amk-map">
          <span v-for="c in limitChips" :key="c.k" class="amk-map__i">
            <span class="amk-map__k">{{ c.k }}</span><span class="amk-map__v amk-mono">{{ c.v }}</span>
          </span>
        </div>
      </div>

      <template v-if="modelList">
        <div class="amk-tbl">
          <el-table :data="modelList.models" size="small" max-height="380" :row-class-name="rowCls">
            <el-table-column prop="id" label="模型 ID" min-width="190">
              <template #default="{ row }">
                <span v-if="row.is_current" class="amk-bdg amk-bdg--accent" style="margin-right: 6px">当前</span>
                <span class="amk-mono" style="font-size: 11.5px">{{ row.id }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="名称" min-width="130" show-overflow-tooltip />
            <el-table-column label="额度" width="92" align="center">
              <template #default="{ row }">
                <el-tooltip :content="quotaTip(row)" placement="top">
                  <span class="amk-bdg" :class="quotaCls(row)">{{ quotaText(row) }}</span>
                </el-tooltip>
              </template>
            </el-table-column>
            <el-table-column label="上下文" width="76" align="center">
              <template #default="{ row }">
                <span class="amk-mono" style="font-size: 11px">{{ ctxText(row) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="视觉" width="64" align="center">
              <template #default="{ row }">
                <span class="amk-bdg" :class="{ 'amk-bdg--ok': row.vision }">{{ row.vision ? '支持' : '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="90" fixed="right" align="center">
              <template #default="{ row }">
                <button
                  class="amk-btn amk-btn--primary"
                  :disabled="row.is_current || applying === row.id"
                  @click="applyModel(row.id)"
                >
                  {{ applying === row.id ? '切换中…' : (row.is_current ? '使用中' : '使用') }}
                </button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </template>

      <div v-else class="amk-empty">
        <span class="amk-empty__t">尚未获取模型列表 · 点击右上角按钮拉取官方实时目录（无需 Key）</span>
        <button class="amk-btn" :disabled="loadingModels" @click="fetchModels">立即获取</button>
      </div>
    </div>
  </div>
</template>