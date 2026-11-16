import { useEffect, useMemo, useRef, useState } from 'react';
import { Bot, Check, Database, FileCode2, GitBranch, Send, Sparkles } from 'lucide-react';
import type { RecipeCaseName } from '../types/cooking';
import { graphStepRows, pipelineRecipes } from '../mock/pipeline';
import { Badge, Button, Card, PageHeader, SectionTitle } from '../components/UI';

type ChatMessage = { from: 'user' | 'bot'; text: string };

function welcomeMessage(caseName: RecipeCaseName): ChatMessage {
  return { from: 'bot', text: `你好，我是烹饪知识助手。当前已载入「${caseName}」的菜谱和烹饪步骤。你可以询问食材、步骤、温度、时间或设备执行方式。` };
}

export function CookingQA({ caseName }: { caseName: RecipeCaseName }) {
  // Keep the assistant available even if a case is temporarily missing while
  // the recipe selector is switching between datasets.
  const data = pipelineRecipes[caseName] ?? pipelineRecipes['宫保鸡丁'];
  const graph = data?.graph ?? { dish: { dish_id: 'dish_unknown' }, ingredients: [], tags: [], phases: [], abstracts: {}, steps: {} };
  const rows = useMemo(() => graphStepRows(graph), [graph]);
  const [messages, setMessages] = useState<ChatMessage[]>([welcomeMessage(caseName)]);
  const [input, setInput] = useState('');
  const [thinking, setThinking] = useState(false);
  const messageEndRef = useRef<HTMLDivElement>(null);
  const ingredients = (Array.isArray(graph.ingredients) ? graph.ingredients : []).map((item: any) => item?.name).filter(Boolean);
  const tags = (Array.isArray(graph.tags) ? graph.tags : []).map((tag: any) => `${tag?.dimension ?? ''} · ${tag?.value ?? ''}`).filter(Boolean);
  const phases = (Array.isArray(graph.phases) ? graph.phases : []).map((phase: any) => phase?.name).filter(Boolean);

  useEffect(() => {
    setMessages([welcomeMessage(caseName)]);
    setInput('');
    setThinking(false);
  }, [caseName]);

  useEffect(() => {
    // Older embedded browsers may not implement scrollIntoView options.
    messageEndRef.current?.scrollIntoView?.({ behavior: 'smooth' });
  }, [messages, thinking]);

  const answerQuestion = (question: string) => {
    const temperatureStep = rows.find((row: any) => /℃|温度|加热/.test(row.name));
    const timeSteps = rows.filter((row: any) => row.times?.length);
    if (/食材|原料|配料/.test(question)) return `${caseName}当前记录的主要食材有：${ingredients.join('、')}。这些食材会按照备菜、烹调和美化阶段依次进入标准工艺流程。`;
    if (/温度|火候|加热/.test(question)) return temperatureStep ? `流程中与温度最相关的步骤是“${temperatureStep.name}”。执行时应先达到步骤要求的温度，再投入对应食材，以减少温度波动。` : `${caseName}的当前数据没有单独标注温度步骤，建议结合具体设备和食材状态控制火候。`;
    if (/时间|多久|几秒|几分钟/.test(question)) return timeSteps.length ? `已标注时间的步骤包括：${timeSteps.map((row: any) => `${row.name}（${row.times.join('、')}）`).join('；')}。` : `${caseName}的当前步骤中没有独立的时间字段。`;
    if (/步骤|流程|怎么做|做法/.test(question)) return `${caseName}共包含 ${rows.length} 个具体步骤，按“${phases.join(' → ')}”推进。主要步骤为：${rows.map((row: any, index: number) => `${index + 1}. ${row.name}`).join(' ')}`;
    if (/设备|机械臂|蒸烤/.test(question)) return `请在设备库登记设备能力，并在执行中心选择匹配工艺。当前支持任务进度查看，不支持真实设备下发，也不代表所有设备均可执行这份工艺。`;
    return `根据「${caseName}」的菜谱记录，这个问题关联到 ${rows.length} 个具体步骤和 ${phases.length} 个阶段。建议结合当前步骤的操作说明与时间要求判断；你也可以继续追问具体食材、温度或某一个步骤。`;
  };

  const ask = (preset?: string) => {
    const question = (preset ?? input).trim();
    if (!question || thinking) return;
    setMessages(current => [...current, { from: 'user', text: question }]);
    setInput('');
    setThinking(true);
    window.setTimeout(() => {
      setMessages(current => [...current, { from: 'bot', text: answerQuestion(question) }]);
      setThinking(false);
    }, 650);
  };

  const suggestions = [`${caseName}需要哪些食材？`, `${caseName}的完整步骤是什么？`, '烹饪温度和时间如何控制？'];

  return <>
    <PageHeader eyebrow="COOKING AI / 04" title="烹饪问答" description="围绕当前菜谱的食材、步骤与时间进行本地规则问答。" action={<Badge tone="warning">本地规则 · 非 AI 服务</Badge>}/>
    <div className="cooking-qa-layout">
      <Card className="cooking-chat-card">
        <div className="cooking-chat-head"><div className="qa-assistant-mark"><Bot size={18}/></div><div><h2>烹饪知识助手</h2><span><i/>当前知识域：{caseName}</span></div><Badge tone="blue">本地问答</Badge></div>
        <div className="cooking-chat-messages">
          {messages.map((message, index) => <div className={`cooking-message ${message.from}`} key={`${message.from}-${index}`}><div className="cooking-message-avatar">{message.from === 'bot' ? <Sparkles size={15}/> : 'E'}</div><div className="cooking-message-content">{message.text.split('\n').map((line, lineIndex) => <p key={lineIndex}>{line}</p>)}</div></div>)}
          {thinking && <div className="cooking-message bot"><div className="cooking-message-avatar"><Sparkles size={15}/></div><div className="qa-thinking"><i/><i/><i/></div></div>}
          <div ref={messageEndRef}/>
        </div>
        <div className="cooking-suggestions">{suggestions.map(suggestion => <button key={suggestion} onClick={() => ask(suggestion)}>{suggestion}</button>)}</div>
        <div className="cooking-composer"><div><input value={input} onChange={event => setInput(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') ask(); }} placeholder={`询问有关${caseName}的问题...`}/><span>Enter 发送</span></div><Button icon={Send} onClick={() => ask()} disabled={!input.trim() || thinking}>发送</Button></div>
      </Card>
      <aside className="cooking-qa-side">
        <Card className="qa-context-card"><SectionTitle title="当前菜谱" hint="已载入预置菜谱样本"/><div className="qa-dish-context"><span>{caseName.slice(0, 1)}</span><div><strong>{caseName}</strong><small>{tags.slice(0, 3).join(' · ')}</small></div></div><div className="qa-context-stats"><div><span>流程阶段</span><strong>{phases.length}</strong></div><div><span>具体步骤</span><strong>{rows.length}</strong></div><div><span>食材数量</span><strong>{ingredients.length}</strong></div></div></Card>
        <Card className="qa-source-card"><SectionTitle title="知识来源" hint="回答依据"/><div className="qa-source-row"><Database size={15}/><div><span>菜谱数据</span><strong>{caseName} · 菜谱样本</strong></div><Check size={14}/></div><div className="qa-source-row"><GitBranch size={15}/><div><span>烹饪步骤</span><strong>备菜、烹调与装盘</strong></div><Check size={14}/></div><div className="qa-source-row"><FileCode2 size={15}/><div><span>标准工艺文件</span><strong>{caseName} · 工艺样本</strong></div><Check size={14}/></div></Card>
        <Card className="qa-scope-card"><SectionTitle title="可提问范围"/><div className="qa-scope-tags">{['食材用量','备菜方法','烹饪步骤','温度时间','状态变化','设备执行'].map(item => <span key={item}>{item}</span>)}</div></Card>
      </aside>
    </div>
  </>;
}
