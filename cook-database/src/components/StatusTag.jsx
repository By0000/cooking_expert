import React from 'react';
import { Tag } from 'antd';
const names = { valid: '有效版本', legacy: '历史来源', known: '来源已记录', unknown: '来源未知', stale: '来源已过期', pending: '待同步', imported: '登记已导入', failed: '同步失败', current: '当前', unverified: '实例未核验', missing: '缺失', available: '可用' };
Object.assign(names, { pending: '等待处理', running: '正在精细化', succeeded: '已完成精细化', failed: '处理失败', stale: '来源已更新', cancelled: '已取消', missing: '尚未精细化', needs_review: '来源待核验', manual: '人工修订', automatic: '自动生成', recovered_snapshot: '恢复已有快照', recovered_embedded: '恢复已有内容', recovered_unverified: '历史候选待核验', candidate: '候选修订' });
export default function StatusTag({ value }) { return <Tag color={['valid', 'imported', 'succeeded'].includes(value) ? 'cyan' : ['stale', 'failed'].includes(value) ? 'orange' : 'default'}>{names[value] || value || '未记录'}</Tag>; }
