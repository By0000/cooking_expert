const rows = value => Array.isArray(value) ? value : Array.isArray(value?.raw) ? value.raw :
  typeof value === 'string' ? value.split(/\r?\n/).filter(Boolean) : []
export const ingredient = x => typeof x === 'string' ? x :
  [x?.name, typeof x?.amount==='object' ? x.amount?.value : x?.amount, x?.unit || x?.amount?.unit].filter(v=>v!=null).join(' ')
function normalize(d,layer) {
  if (!layer) return null
  const items=rows(layer.ingredients ?? layer.recipeIngredient).filter(Boolean)
  const grouped=layer.steps && !Array.isArray(layer.steps) && typeof layer.steps==='object' && !layer.steps.raw
  const steps=rows(grouped?Object.values(layer.steps).filter(Array.isArray).flat():layer.steps ?? layer.recipeInstructions ?? layer.raw ?? (Array.isArray(layer)||typeof layer==='string'?layer:null))
    .map(s=>typeof s==='string'?s:s?.text||s?.name||s?.description).filter(Boolean)
  if(!items.length&&!steps.length)return null
  return {name:layer.name||d.name,category:d.metadata?.category||layer.category||'',items,ingredients:items.map(ingredient),steps}
}
export function simpleRecipe(d){
  const raw=d?.layers?.raw, canonical=normalize(d,d?.layers?.canonical)
  const base=normalize(d,raw)
  if(!base)return canonical
  if(typeof raw==='string'){
    const section=raw.match(/(?:^|\n)\s*(?:烹饪步骤|步骤|做法)[:：]\s*([\s\S]+)/)
    const list=raw.match(/(?:^|\n)\s*食材[:：]([^\n]+)/)?.[1].split(/[、，,]/).map(x=>x.trim()).filter(Boolean)
    const items=list?.length?list.map(x=>{
      const found=canonical?.items.find(i=>i.name&&x.includes(i.name))
      return found?.category?{name:x,category:found.category}:x
    }):canonical?.items||[]
    return {...base,rawText:raw,steps:section?rows(section[1]).map(x=>x.replace(/^\s*\d+[.、．]\s*/,'')):canonical?.steps.length?canonical.steps:[],
      items,ingredients:items.map(ingredient)}
  }
  return base
}
export const refinedRecipe=d=>normalize(d,d?.layers?.refined)
export const base=id=>'/api/recipes/'+encodeURIComponent(id)
export const fileText=p=>p.execution?p.execution.calls.join('\n'):JSON.stringify({
  recipe_name:p.recipe_name,device_type:p.device_type,schema_version:p.schema_version,cooking_workflow:p.cooking_workflow
},null,2)
