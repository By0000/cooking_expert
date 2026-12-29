const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 const p=await browser.newPage({viewport:{width:1560,height:1000}});
 p.setDefaultTimeout(10000);
 p.on('pageerror',e=>console.log(e.message));
 const shot=async name=>{
   const t=await p.locator('body').innerText();
   assert.doesNotMatch(t,/北工商|美的蒸烤设备|BTBU Robot|OpenFire Household|Midea Steam Roast/);
   await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(400);
  await p.screenshot({path:'docs/device-naming/'+name+'.png'});
   console.log(name);
 };
 try{
 const expert='http://127.0.0.1:5173/', db='http://127.0.0.1:5174/';
 const {devices}=await (await p.request.get(expert+'api/devices')).json();
 for(const [url,sel,name] of [[expert+'#devices','.device-library-grid','expert'],[db,'.device-distribution','database']]){
  await p.goto(url);
  for(const spec of Object.values(devices))await p.locator(sel).getByText(spec.display_name,{exact:true}).first().waitFor();
  if(name==='database') await p.locator('.metric-card strong').first().waitFor();
  await shot(name);
 }
 await p.goto(expert+'#devices');
 for (const [alias, id] of [['BTBU Robot','btbu_robot'], ['Midea Steam Roast','midea_steam_roast'], ['OpenFire Household','openfire_household']]) {
  await p.getByPlaceholder('搜索设备').fill(alias);
  await p.locator('.device-library-grid').getByText(devices[id].display_name,{exact:true}).waitFor();
  assert.equal(await p.locator('.device-library-card').count(),1);
 }
 for(const [id,{display_name:name}] of Object.entries(devices)){
  await p.goto(expert+'#kb');
  await p.getByRole('button',{name:'设备工艺',exact:true}).first().click();
  await p.locator('.kb-filters select').first().selectOption(id);
  await p.locator('.kb-filters button').getByText('查询').click();
  const row=p.locator('.kb-row').filter({hasText:name}).first();
  await p.waitForFunction(name => [...document.querySelectorAll('.kb-row:not(.kb-th)')].every(r => r.textContent.includes(name)),name);
  await row.click();
  await p.getByText(name+'工艺图谱',{exact:true}).first().waitFor();
  await p.locator('svg.kb-svg').first().waitFor();
  await shot('expert-'+id);
  await p.goto(db+'#device');
  await p.locator('.ant-select').filter({has:p.locator('[aria-label="设备类型"]')}).first().click();
  await p.locator('.ant-select-item-option-content').getByText(name,{exact:true}).or(p.locator('.ant-select-item-option-content').filter({hasText:name})).first().click();
  const res=p.waitForResponse(r=>r.url().includes('device_id='+id));
  await p.getByRole('button',{name:/查\s*询/,exact:true}).first().click();
  const items=(await (await res).json()).items;
  assert(items.length && items.every(x=>x.device_id===id && x.display_name===name));
  await p.waitForFunction(name => [...document.querySelectorAll('.device-label')].every(r => r.textContent.includes(name)),name);
  await p.locator('tr').filter({hasText:name}).first().locator('.table-link').click();
  await p.locator('.graph-node').first().waitFor();
  await p.locator('.detail-tags').getByText(name,{exact:true}).waitFor();
  await shot('database-'+id);
 }
 }catch(e){ console.log((await p.locator('body').innerText()).slice(0,450));throw e; }finally{await browser.close()}
})()