export type RecipeCase = { category: string; video: string; duration: string; rough: string[]; refined: string[] };

export const recipeCases: Record<string, RecipeCase> = {
  宫保鸡丁: { category: '川菜 · 咸鲜微辣', video: 'kung-pao-chicken.mp4', duration: '05:25', rough: ['鸡丁加入淀粉、料酒，拌匀，腌制10分钟。', '黄瓜切丁，葱切段。', '热锅，加入30ml油，加热至180℃。', '放入鸡丁，翻炒40s至变色。', '放入葱段，翻炒15s。', '放入黄瓜丁，翻炒45s。', '加入酱油15ml、醋15ml、盐3g，翻炒均匀55s。', '放入熟花生米，翻炒25s。', '关火，盛出装盘。'], refined: ['鸡丁加入淀粉、料酒，拌匀，腌制10分钟。', '黄瓜切丁，葱切段。', '热锅，加入30ml油，加热至180℃。', '放入鸡丁，翻炒40s至变色。', '放入葱段，翻炒15s。', '放入黄瓜丁，翻炒45s。', '加入酱油15ml、醋15ml、盐3g，翻炒均匀55秒。', '放入熟花生米，翻炒25s。', '关火，盛出装盘。'] },
  西红柿炒鸡蛋: { category: '家常菜', video: 'tomato-eggs.mp4', duration: '03:40', rough: ['西红柿洗净切块。', '鸡蛋打散搅匀。', '热锅倒油，倒入鸡蛋液翻炒至凝固，盛出备用。', '锅中留底油，倒入西红柿块翻炒出汁。', '加入炒好的鸡蛋一起翻炒均匀。', '加入盐和糖调味，翻炒均匀。', '出锅前撒上葱花。', '装盘。'], refined: ['西红柿洗净切成块状。', '鸡蛋打散搅匀。', '热锅倒油，在180°C下倒入鸡蛋液翻炒至凝固，盛出备用。', '锅中留底油，加热至170°C，倒入西红柿块翻炒出汁。', '加入炒好的鸡蛋一起翻炒均匀。', '加入盐3克和糖5克调味，翻炒均匀。', '出锅前撒上葱花。', '装盘。'] },
  酸辣土豆肉丝: { category: '家常菜 · 酸辣', video: '酸辣土豆肉丝.mp4', duration: '—', rough: ['土豆切丝，泡水5分钟。', '猪肉切丝，青椒切丝，洋葱切丝，蒜切末，姜切片，干辣椒切段。', '热锅，加入30ml食用油，加热至180℃。', '放入蒜末、姜片、干辣椒段，爆香30s。', '放入猪肉丝，翻炒60s。', '放入青椒丝、洋葱丝，翻炒60s。', '放入土豆丝，翻炒30s。', '加入盐5g、味精5g、白砂糖30g、白醋30ml、生抽10ml、水30ml，翻炒均匀30s。', '继续翻炒至土豆丝熟透，约120s。', '盛出装盘。'], refined: ['土豆切丝，泡水5分钟。', '猪肉切丝，青椒切丝，洋葱切丝，蒜切末，姜切片，干辣椒切段。', '热锅，加入30ml食用油，加热至180℃。', '放入蒜末、姜片、干辣椒段，大火爆香30秒。', '放入猪肉丝，翻炒60s。', '放入青椒丝、洋葱丝，翻炒60s。', '放入土豆丝，大火翻炒至边缘微微透明，约30秒。', '加入盐5g、味精5g、白砂糖30g、白醋30ml、生抽10ml、水30ml，以中高火翻炒均匀30秒。', '继续翻炒至土豆丝熟透，约120s。', '盛出装盘。'] },
  青椒炒肉丝: { category: '家常菜', video: '青椒炒肉丝.mp4', duration: '—', rough: ['生姜切丝，蒜切片。', '青椒切丝，红椒切丝。', '猪肉切丝，加入盐、淀粉、料酒，拌匀。', '加热至160℃，倒入10ml食用油，放入姜蒜爆香。', '倒入肉丝，加入酱油，翻炒60s。', '放入青椒丝、红椒丝，翻炒30s，出锅。'], refined: ['生姜切丝，蒜切片。', '青椒切丝，红椒切丝。', '猪肉切丝，加入盐、淀粉、料酒，拌匀。', '加热至160℃，倒入10ml食用油，放入姜蒜爆香。', '倒入肉丝，加入酱油，大火翻炒60秒。', '放入青椒丝、红椒丝，大火翻炒30秒至断生，立即出锅。'] }
};

export const knowledgePhases = [
  { id: 'phase-1', name: '备料阶段', abstract: '食材完成切配、腌制与状态准备', steps: ['鸡丁腌制', '黄瓜切丁', '葱切段'] },
  { id: 'phase-2', name: '烹饪阶段', abstract: '按依赖关系完成加热、翻炒和调味', steps: ['油温建立', '鸡丁翻炒', '葱与黄瓜翻炒', '调味融合'] },
  { id: 'phase-3', name: '出锅阶段', abstract: '加入熟花生米并完成装盘', steps: ['花生米翻炒', '关火装盘'] }
];

export const structuredSteps = [
  { step_id: 'step_01', name: '鸡丁腌制', actions: ['deliver_ingredient(鸡丁)', 'deliver_seasoning(淀粉、料酒)', 'mix'], times: ['600s'], depends_on: [], input_state: '鸡胸肉切丁', output_state: '腌制鸡丁' },
  { step_id: 'step_02', name: '建立油温', actions: ['deliver_ingredient(食用油)', 'cooking(set_power=180)'], times: [], depends_on: ['step_01'], input_state: '冷锅', output_state: '180℃热锅' },
  { step_id: 'step_03', name: '鸡丁翻炒', actions: ['deliver_ingredient(鸡丁)', 'cooking(set_power=180, is_rotate=true)'], times: ['40s'], depends_on: ['step_02'], input_state: '腌制鸡丁', output_state: '鸡丁变色' },
  { step_id: 'step_04', name: '辅料与调味融合', actions: ['deliver_ingredient(葱、黄瓜、熟花生米)', 'deliver_seasoning(酱油、醋、盐)', 'cooking(set_power=160, is_rotate=true)'], times: ['15s', '45s', '55s', '25s'], depends_on: ['step_03'], input_state: '鸡丁变色', output_state: '宫保鸡丁成品' },
  { step_id: 'step_05', name: '装盘清洁', actions: ['sleep(duration_ms=500)', 'plating()', 'cleaning()'], times: [], depends_on: ['step_04'], input_state: '宫保鸡丁成品', output_state: '已装盘并完成清洁' }
];

export const deviceFile = ['device.deliver_ingredient("鸡丁")', 'device.deliver_seasoning("淀粉、料酒")', 'device.cooking(set_power=180)', 'device.cooking(set_power=180, is_rotate=True)', 'device.sleep(duration_ms=500)', 'device.plating()', 'device.cleaning()'].join('\n');
