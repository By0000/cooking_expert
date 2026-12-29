import React,{useState} from 'react'
import {Modal} from './components.jsx'
import {Outcome,RecipeImportPanel} from './recipes.jsx'
import {runJob} from './api.js'
import {simpleRecipe} from './user-data.js'
import {recipeCompileStep,recipeCompileSteps} from './presentation.js'
const split=text=>text.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)
export function RecipeEntryPanel({children,selectRecipe,refresh,openReview}){
 const [dialog,show]=useState(''),[form,set]=useState({name:'',category:'',ingredients:'',steps:''})
 const [error,fail]=useState(''),[result,done]=useState(),[stage,progress]=useState('')
 function choose(id){show('');refresh();selectRecipe(id)}
 async function read(file){
   if(!file)return
   fail('')
   try{
    if(file.size>2097152||!/\.(txt|json)$/i.test(file.name))throw Error('请上传两兆以内的 JSON 或 TXT 文件')
    const text=await file.text()
    if(/\.json$/i.test(file.name)){
      const raw=JSON.parse(text), data=simpleRecipe({layers:{raw}})
      if(!data)throw Error('未找到食材或步骤')
      set({name:raw.name||'',category:raw.category||'',ingredients:data.ingredients.join('\n'),steps:data.steps.join('\n')})
    }else{
      const [head,ingredients='',steps='']=text.split(/(?:^|\n)\s*(?:食材(?:清单)?|(?:烹饪)?步骤)\s*[:：]?\s*/m)
      set({name:head.replace(/^菜名[:：]/,'').trim(),category:'',ingredients:ingredients.trim(),steps:steps.trim()})
    }
   }catch(e){fail(e instanceof SyntaxError?'文件内容不是有效 JSON':e.message)}
 }
 async function submit(){
   const raw_content={...form,name:form.name.trim(),ingredients:split(form.ingredients),steps:split(form.steps)}
   if(!raw_content.name||!raw_content.ingredients.length||!raw_content.steps.length)return fail('请填写菜谱名称、食材和步骤')
   progress('提交中');fail('');done(null)
   try{
    const r=await runJob({raw_content,input_type:'structured_json'},{onProgress:e=>progress(recipeCompileStep(e.stage||e.event))})
    if(['HIT','MISS','ok'].includes(r.status))choose(r.recipe_id)
    else done(r)
   }catch(e){fail(e.message)}finally{progress('')}
 }
 const close=()=>{if(!stage)show('')}
 return <>{children({openCreate:()=>show('create'),batchImportButton:<button className="btn secondary batch-import-button" onClick={()=>show('batch')}>批量导入</button>})}
 {dialog==='batch'&&<Modal title="批量导入" onClose={close}><RecipeImportPanel onChanged={refresh} onSelect={choose} onReview={openReview}/></Modal>}
 {dialog==='create'&&<Modal title="上传 / 新建菜谱" onClose={close}><div className="recipe-editor-form">
 <p>{recipeCompileSteps}</p>{stage&&<p role="status">当前步骤：{stage}</p>}
 <div className="recipe-import-panel"><div><strong>从文件导入菜谱</strong><span>支持 JSON 或 TXT（最大 2 MB）；TXT 按“菜名、食材、步骤”分段。</span></div>
 <label className="recipe-import-button">选择文件<input type="file" accept=".json,.txt" onChange={e=>read(e.target.files[0])}/></label></div>
 {Object.entries({name:'菜谱名称',category:'分类',ingredients:'食材清单（每行一项）',steps:'烹饪步骤（每行一步）'}).map(([key,title])=><label key={key}>{title}{React.createElement(['name','category'].includes(key)?'input':'textarea',{value:form[key],onChange:e=>set({...form,[key]:e.target.value})})}</label>)}
 {error&&<p role="alert">{error}</p>}<Outcome result={result} onSelect={choose} onReview={openReview}/>
 <button className="btn primary" disabled={!!stage} onClick={submit}>{stage||'保存菜谱'}</button></div></Modal>}</>
}
