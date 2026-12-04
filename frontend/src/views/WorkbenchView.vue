<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">登记{{ meta.entity }}</button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">导出{{ meta.name }}清单</button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <!-- 探方布局图 (trench_layout) -->
    <section v-if="meta.key === 'trench_layout' && trenchGrid" class="viz-section">
      <h3>探方布局平面图</h3>
      <div class="trench-grid">
        <div v-for="cell in trenchGrid" :key="cell.id" class="trench-cell" :class="'status-' + cell.status" :title="`${cell.code}: ${cell.coord} (${cell.size}) - ${cell.strata_count}层`">
          <span class="cell-code">{{ cell.code }}</span>
          <span class="cell-strata">{{ cell.strata_count }}层</span>
        </div>
        <div v-if="!trenchGrid.length" class="empty-state">暂无探方布设数据</div>
      </div>
    </section>

    <!-- 地层柱状图 (stratum_record) -->
    <section v-if="meta.key === 'stratum_record' && stratumProfile.length" class="viz-section">
      <h3>地层柱状图</h3>
      <div class="stratum-column">
        <div v-for="(layer, idx) in stratumProfile" :key="layer.id" class="stratum-layer" :style="{ height: layer.thickness ? layer.thickness.replace(/[^0-9.]/g,'') * 3 + 'px' : '60px', order: idx }" :title="`${layer.code}: ${layer.description}`">
          <div class="layer-header">
            <strong>{{ layer.code }}</strong>
            <span class="layer-thickness">{{ layer.thickness }}</span>
          </div>
          <div class="layer-detail">
            <span class="layer-soil">{{ layer.soil_color }}</span>
            <span class="layer-items">遗物{{ layer.artifact_count }} | 土样{{ layer.sample_count }}</span>
          </div>
          <div class="layer-status" :class="layer.status">{{ layer.status }}</div>
        </div>
      </div>
    </section>

    <!-- 文物修复进度 (restoration_record) -->
    <section v-if="meta.key === 'restoration_record' && restorationData" class="viz-section">
      <h3>文物修复进度看板</h3>
      <div class="restoration-dashboard">
        <div class="resto-stats">
          <div class="resto-stat"><span>待修复</span><strong>{{ restorationData.pending }}</strong></div>
          <div class="resto-stat"><span>修复中</span><strong class="in-progress">{{ restorationData.in_progress }}</strong></div>
          <div class="resto-stat"><span>已完成</span><strong class="completed">{{ restorationData.completed }}</strong></div>
          <div class="resto-stat"><span>需重做</span><strong class="redo">{{ restorationData.redo }}</strong></div>
          <div class="resto-stat"><span>环境异常</span><strong class="alert">{{ restorationData.env_issues }}</strong></div>
        </div>
        <div class="progress-bar-wrap">
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: restorationData.completion_rate + '%' }"></div>
          </div>
          <span class="progress-label">完成率 {{ restorationData.completion_rate }}%</span>
        </div>
        <div class="resto-list" v-if="restorationData.items">
          <div v-for="item in restorationData.items" :key="item.id" class="resto-item" :class="'s-' + item.status">
            <span class="ri-object">{{ item.object }}</span>
            <span class="ri-type" v-if="item.artifact_type">{{ item.artifact_type }}</span>
            <span class="ri-method">{{ item.method }}</span>
            <span class="ri-status">{{ item.status }}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 发掘日志：当日归档资格 (daily_journal) -->
    <section v-if="meta.key === 'daily_journal'" class="viz-section">
      <h3>当日日记归档资格</h3>
      <form class="followup-form" @submit.prevent="loadEligibility">
        <label class="create-field">
          <span>日志记录ID</span>
          <input v-model.number="eligibilityJournalId" data-testid="eligibility-journal-id" required placeholder="填写日志记录ID" />
        </label>
        <button class="btn primary" data-testid="check-eligibility" type="submit">查询归档资格</button>
        <button class="btn" data-testid="apply-archive" type="button" :disabled="archiving" @click="submitArchive">
          {{ archiving ? '归档中…' : '办理当日归档' }}
        </button>
      </form>
      <article v-if="eligibility" class="trace-panel" :class="{ 'trace-blocked': !eligibility.eligible }" data-testid="eligibility-panel">
        <h4>{{ eligibility.日志编号 || `日志#${eligibilityJournalId}` }}：{{ eligibility.eligible ? '具备归档资格' : '暂不具备归档资格' }}</h4>
        <p class="trace-line">{{ eligibility.message }}</p>
        <ul class="trace-list">
          <li>关联现场续查单：{{ eligibility.关联续查单 || '无' }}</li>
          <li>保护工作是否照常可办：{{ eligibility.保护工作可照常办理 ? '照常办理' : '暂停' }}</li>
          <li v-if="eligibility.archive_note">归档说明：{{ eligibility.archive_note }}</li>
        </ul>
        <p class="trace-line">仍未确认的层位：</p>
        <ul v-if="eligibility.unconfirmed_strata.length" class="trace-list">
          <li v-for="(item, idx) in eligibility.unconfirmed_strata" :key="idx">
            {{ item.所属探方 }}·{{ item.壁面 }} 暂号{{ item.暂号遗迹 }} 的{{ item.未确认项 }}
          </li>
        </ul>
        <p v-else class="trace-line">无待确认层位</p>
        <p class="trace-line">
          归档材料补齐责任方：{{ eligibility.材料补齐责任人.length ? eligibility.材料补齐责任人.join('、') : '无需补材料' }}
        </p>
      </article>
    </section>

    <!-- 未定位续查：补层与原交班号复查 (followup_check) -->
    <section v-if="meta.key === 'followup_check'" class="viz-section">
      <h3>补层与续查复查</h3>
      <form class="followup-form" @submit.prevent="submitSupplement">
        <label class="create-field">
          <span>续查单ID</span>
          <input v-model="supplementForm.ticketId" data-testid="supplement-ticket-id" required placeholder="填写续查单记录ID" />
        </label>
        <label class="create-field">
          <span>补登开口层位</span>
          <input v-model="supplementForm.openingStratum" data-testid="supplement-stratum" required placeholder="如：第2层下" />
        </label>
        <label class="create-field">
          <span>正式报告编号（核对纪录去向）</span>
          <input v-model="supplementForm.reportCode" data-testid="supplement-report" placeholder="如：RPT-732" />
        </label>
        <label class="create-field">
          <span>补层操作人</span>
          <input v-model="supplementForm.operator" data-testid="supplement-operator" placeholder="接班技师" />
        </label>
        <button class="btn primary" data-testid="submit-supplement" type="submit" :disabled="supplementLoading">
          {{ supplementLoading ? '提交中…' : '按原交班号补层' }}
        </button>
        <button class="btn" data-testid="load-trace" type="button" :disabled="supplementLoading" @click="loadTrace">凭原交班号复查</button>
      </form>
      <article v-if="traceResult" class="trace-panel" data-testid="trace-panel">
        <h4>原交班号 {{ traceResult.ticket.交班号 }} 复查结果</h4>
        <p class="trace-line">
          暂号 {{ traceResult.ticket.暂号遗迹 }}（{{ traceResult.ticket.所属探方 }}·{{ traceResult.ticket.壁面 }}），
          当前状态：{{ traceResult.ticket.status }}
        </p>
        <ul class="trace-list">
          <li>未定位起始日期：{{ traceResult.未定位期间凭据.未定位起始日期 || '—' }}</li>
          <li>补层日期：{{ traceResult.未定位期间凭据.补层日期 || '尚未补层' }}</li>
          <li>未定位期间原图：{{ traceResult.未定位期间凭据.未定位期间原图 || '—' }}</li>
          <li>当班填写人：{{ traceResult.未定位期间凭据.当班填写人 || '—' }}</li>
          <li>接班技师：{{ traceResult.未定位期间凭据.接班技师 || '—' }}</li>
          <li>保护对象：{{ traceResult.未定位期间凭据.保护对象 || '—' }}</li>
        </ul>
        <p class="trace-line">同暂号遗迹分探方壁面记录：</p>
        <ul class="trace-list">
          <li v-for="item in traceResult.同暂号遗迹分探方壁面记录" :key="String(item.id)">
            {{ item.所属探方 }}·{{ item.壁面 || '未标壁面' }} 开口层位：{{ item.开口层位 }}
            <em v-if="item.是否本续查单对象">（本续查单对象）</em>
            <em v-else>（邻方记录，不能替本壁面定层）</em>
          </li>
        </ul>
      </article>
    </section>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">{{ item.status }}：{{ item.count }}</span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button v-for="action in meta.actions" :key="action" class="link" type="button" :data-testid="`action-${row.id}-${action}`" @click="handleRowAction(action, row)">{{ action }}</button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">暂无{{ meta.name }}数据，可先登记{{ meta.entity }}</td>
        </tr>
      </tbody>
    </table></div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">{{ creating ? '提交中…' : '确认登记' }}</button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  applyJournalArchive,
  createEntry,
  downloadEntries,
  fetchArchiveEligibility,
  fetchFollowupTrace,
  fetchRestorationProgress,
  fetchStratumProfile,
  fetchTrenchGrid,
  listEntries,
  moduleMeta,
  runAction as applyAction,
  supplementStratum,
} from '@/api/backend-service'
import type { ArchiveEligibility } from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})

// Visualization state
const trenchGrid = ref<any[]>([])
const stratumProfile = ref<any[]>([])
const restorationData = ref<any>()

// 未定位续查 / 当日归档专用状态
const eligibilityJournalId = ref<number | null>(null)
const eligibility = ref<ArchiveEligibility | null>(null)
const archiving = ref(false)
const supplementLoading = ref(false)
const supplementForm = ref({ ticketId: null as number | null, openingStratum: '', reportCode: '', operator: '' })
const traceResult = ref<Record<string, any> | null>(null)

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  { label: meta.metrics[2], value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({ status, count: rows.value.filter((row) => String(row.status) === status).length })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try { await downloadEntries(meta.key, filters.value) }
  catch (error) { errorMessage.value = error instanceof Error ? error.message : '导出失败' }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
    loadVizData()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally { creating.value = false }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
    loadVizData()
  } catch (error) { errorMessage.value = error instanceof Error ? error.message : '操作失败' }
}

// 行内动作路由：日志归档走资格接口，其余走通用动作接口
async function handleRowAction(action: string, row: EntryRow) {
  if (meta.key === 'daily_journal' && action === '申请归档') {
    eligibilityJournalId.value = Number(row.id)
    await loadEligibility()
    if (eligibility.value?.eligible) {
      await submitArchive()
    }
    return
  }
  await runAction(action, row)
}

async function loadEligibility() {
  errorMessage.value = ''
  eligibility.value = null
  if (!eligibilityJournalId.value) {
    errorMessage.value = '请填写日志记录ID'
    return
  }
  try {
    eligibility.value = await fetchArchiveEligibility(eligibilityJournalId.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '归档资格查询失败'
  }
}

async function submitArchive() {
  errorMessage.value = ''
  if (!eligibilityJournalId.value) {
    errorMessage.value = '请先查询归档资格'
    return
  }
  archiving.value = true
  try {
    const result = await applyJournalArchive(eligibilityJournalId.value)
    if (!result.ok) throw new Error(result.message)
    eligibility.value = result as ArchiveEligibility
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '当日归档失败'
  } finally {
    archiving.value = false
  }
}

async function submitSupplement() {
  errorMessage.value = ''
  traceResult.value = null
  if (!supplementForm.value.ticketId || !supplementForm.value.openingStratum) {
    errorMessage.value = '请填写续查单ID和补登开口层位'
    return
  }
  supplementLoading.value = true
  try {
    const result = await supplementStratum(Number(supplementForm.value.ticketId), {
      opening_stratum: supplementForm.value.openingStratum,
      report_code: supplementForm.value.reportCode,
      operator: supplementForm.value.operator,
    })
    if (!result.ok) throw new Error(result.message)
    await reload()
    await loadTrace()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '补层失败'
  } finally {
    supplementLoading.value = false
  }
}

async function loadTrace() {
  errorMessage.value = ''
  traceResult.value = null
  if (!supplementForm.value.ticketId) {
    errorMessage.value = '请填写续查单ID'
    return
  }
  try {
    traceResult.value = await fetchFollowupTrace(Number(supplementForm.value.ticketId))
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '续查复查失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

async function loadVizData() {
  try {
    if (meta.key === 'trench_layout') {
      const d = await fetchTrenchGrid()
      trenchGrid.value = d.grid || []
    }
    if (meta.key === 'stratum_record') {
      const d = await fetchStratumProfile()
      stratumProfile.value = d.profile || []
    }
    if (meta.key === 'restoration_record') {
      restorationData.value = await fetchRestorationProgress()
    }
  } catch { /* silently ignore viz load failures */ }
}

watch(() => props.moduleKey, () => {
  trenchGrid.value = []
  stratumProfile.value = []
  restorationData.value = undefined
  eligibility.value = null
  traceResult.value = null
  eligibilityJournalId.value = null
  supplementForm.value = { ticketId: null, openingStratum: '', reportCode: '', operator: '' }
  void reload()
  void loadVizData()
})

onMounted(() => {
  void reload()
  void loadVizData()
})
</script>

<style scoped>
.viz-section { margin: 16px 0; padding: 16px; background: #f8f9fa; border-radius: 8px; border: 1px solid #e0e0e0; }
.viz-section h3 { margin: 0 0 12px; font-size: 15px; color: #333; }

/* Trench Grid */
.trench-grid { display: flex; flex-wrap: wrap; gap: 8px; min-height: 60px; }
.trench-cell { width: 100px; height: 80px; border-radius: 6px; display: flex; flex-direction: column; align-items: center; justify-content: center; font-size: 11px; cursor: default; transition: transform 0.15s; border: 2px solid transparent; }
.trench-cell:hover { transform: scale(1.05); }
.cell-code { font-weight: 700; font-size: 12px; }
.cell-strata { font-size: 10px; margin-top: 4px; color: #666; }
.status-待布设 { background: #fce4ec; border-color: #f48fb1; }
.status-已布设 { background: #e8f5e9; border-color: #a5d6a7; }
.status-发掘中 { background: #fff3e0; border-color: #ffcc80; }
.status-已发掘 { background: #e3f2fd; border-color: #90caf9; }

/* Stratum Column */
.stratum-column { display: flex; flex-direction: column-reverse; gap: 2px; min-width: 300px; }
.stratum-layer { padding: 6px 10px; border-radius: 4px; border-left: 4px solid #8d6e63; background: linear-gradient(to right, #efebe9, #fff); min-height: 50px; display: flex; flex-direction: column; gap: 2px; }
.stratum-layer:nth-child(odd) { background: linear-gradient(to right, #d7ccc8, #fff); }
.layer-header { display: flex; justify-content: space-between; align-items: center; }
.layer-header strong { font-size: 13px; color: #4e342e; }
.layer-thickness { font-size: 11px; color: #8d6e63; }
.layer-detail { display: flex; gap: 12px; font-size: 10px; color: #666; }
.layer-status { font-size: 10px; color: #1976d2; }
.已记录 { color: #388e3c !important; }
.已复核 { color: #1565c0 !important; }
.需补充 { color: #e65100 !important; }

/* Restoration Dashboard */
.restoration-dashboard { display: flex; flex-direction: column; gap: 12px; }
.resto-stats { display: flex; gap: 12px; flex-wrap: wrap; }
.resto-stat { padding: 8px 14px; background: #fff; border-radius: 6px; border: 1px solid #ddd; display: flex; flex-direction: column; align-items: center; min-width: 80px; }
.resto-stat span { font-size: 11px; color: #888; }
.resto-stat strong { font-size: 20px; color: #333; margin-top: 2px; }
.resto-stat strong.in-progress { color: #ff9800; }
.resto-stat strong.completed { color: #4caf50; }
.resto-stat strong.redo { color: #f44336; }
.resto-stat strong.alert { color: #e91e63; }
.progress-bar-wrap { display: flex; align-items: center; gap: 10px; }
.progress-bar { flex: 1; background: #e0e0e0; border-radius: 10px; height: 16px; overflow: hidden; }
.progress-fill { height: 100%; background: linear-gradient(90deg, #66bb6a, #43a047); border-radius: 10px; transition: width 0.4s ease; }
.progress-label { font-size: 12px; color: #666; white-space: nowrap; }
.resto-list { display: flex; flex-direction: column; gap: 4px; max-height: 200px; overflow-y: auto; }
.resto-item { display: flex; gap: 10px; padding: 4px 8px; font-size: 12px; border-radius: 4px; align-items: center; }
.s-修复中 { background: #fff8e1; }
.s-已修复 { background: #e8f5e9; }
.s-待修复 { background: #fafafa; }
.s-需重做 { background: #fce4ec; }
.ri-object { font-weight: 600; min-width: 100px; }
.ri-type { color: #888; min-width: 60px; }
.ri-method { color: #555; flex: 1; }
.ri-status { font-size: 11px; color: #1976d2; }

/* 未定位续查 / 归档资格面板 */
.followup-form { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; }
.followup-form .create-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: #555; }
.followup-form .create-field input { padding: 6px 8px; border: 1px solid #cfd8dc; border-radius: 6px; min-width: 160px; }
.trace-panel { margin-top: 14px; padding: 14px 16px; background: #fff; border: 1px solid #d7dee3; border-left: 4px solid #1976d2; border-radius: 8px; }
.trace-panel.trace-blocked { border-left-color: #e65100; background: #fff8f2; }
.trace-panel h4 { margin: 0 0 8px; font-size: 14px; color: #263238; }
.trace-line { margin: 6px 0; font-size: 13px; color: #37474f; }
.trace-list { margin: 4px 0 10px; padding-left: 20px; font-size: 12.5px; color: #455a64; line-height: 1.8; }
.trace-list em { color: #78909c; font-style: normal; }
</style>