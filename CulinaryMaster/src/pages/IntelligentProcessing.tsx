import { useState } from 'react';
import { ArrowRight, FileCog } from 'lucide-react';
import type { PageKey, RecipeCaseName } from '../types/cooking';
import { Badge, Button, Card, EmptyState, PageHeader, SectionTitle } from '../components/UI';
import { loadRecipes } from '../services/recipeStore';

export function IntelligentProcessing({ go, caseName }: { go: (page: PageKey) => void; caseName: RecipeCaseName }) {
  const [recipes] = useState(loadRecipes);
  const recipe = recipes.find(item => item.sourceName === caseName);
  const steps = recipe?.refinedSteps.length ? recipe.refinedSteps : recipe?.steps ?? [];
  const [selectedIndex, setSelectedIndex] = useState(0);
  return <>
    <PageHeader eyebrow="INTELLIGENT PROCESSING" title="智能处理" description="查看精细化菜谱结果，准备工艺文件与设备任务。" action={<Badge tone="warning">本地样本 · 非 AI 推理</Badge>} />
    {!recipe ? <Card><EmptyState text="关联菜谱不存在，请返回首页重新进入菜谱流程。" /><Button onClick={() => go('recipes')}>返回菜谱流程</Button></Card> : <>
      <div className="processing-summary"><Card><span>当前菜谱</span><strong>{recipe.name}</strong><small>{recipe.category}</small></Card><Card><span>食材信息</span><strong>{recipe.ingredients.length} 种</strong><small>来自菜谱库</small></Card><Card><span>处理结果</span><strong>{steps.length} 个步骤</strong><small>{recipe.refinedSteps.length ? '已保存精细化菜谱' : '当前基础步骤'}</small></Card></div>
      <div className="processing-layout"><Card><SectionTitle title="烹饪步骤" hint="选择步骤查看操作说明" />{steps.length ? <div className="processing-step-list">{steps.map((step, index) => <button key={index} className={selectedIndex === index ? 'selected' : ''} onClick={() => setSelectedIndex(index)} aria-pressed={selectedIndex === index}><b>{String(index + 1).padStart(2, '0')}</b><span>{step}</span></button>)}</div> : <EmptyState text="暂无烹饪步骤，请返回菜谱流程补充。" />}</Card>
      <Card className="processing-result"><SectionTitle title="处理结果" hint="面向烹饪业务的步骤说明" /><span className="processing-step-number">步骤 {selectedIndex + 1}</span><h2>{steps[selectedIndex] ?? '暂无步骤'}</h2><p>当前结果来自已保存菜谱。请核对食材用量、时间与温度，再选择设备并加载或生成匹配工艺。</p><div className="processing-ingredients">{recipe.ingredients.map((item, index) => <span key={index}>{item.name} {item.amount}{item.unit}</span>)}</div><div className="processing-actions"><Button variant="secondary" icon={FileCog} onClick={() => go('processFiles')}>查看工艺文件库</Button><Button icon={ArrowRight} onClick={() => go('execution')}>准备工艺与执行任务</Button></div></Card></div>
    </>}
  </>;
}
