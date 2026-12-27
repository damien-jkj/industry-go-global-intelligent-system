export const modeNames = {standard:'标准模式', strict:'严格模式', explore:'探索模式'}
export function curationLabel(record) {
  return { manual: '人工整理', ai: 'AI 整理', rule: '规则采集' }[record.curation] || '整理方式未记录'
}

export function reviewLabel(record) {
  if (record.admission === 'rule') return '统计值通过规则校验 · 未经人工复核'
  if (record.reviewStatus === 'AI审核通过') return 'AI 审核通过 · 未经人工复核'
  if (record.reviewStatus !== '已人工复核') return record.reviewStatus || '未记录'
  return '已人工复核' + (record.reviewedAt ? ' · ' + record.reviewedAt.slice(0, 10) : '')
}

export function policyLabel(row) {
  if (row.kind !== '政策公告') return ''
  if (['历史窗口已结束','尚未生效','历史或失效','草案'].includes(row.status)) return row.status
  return row.policyState === '现行' ? '复核时现行' : row.policyState || '有效性待核'
}
