const {chromium}=require('playwright-core');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
 const patient=await browser.newPage({viewport:{width:390,height:844}});
 const staff=await browser.newPage();
 const frames=[[],[]];
 for(const [i,page] of [patient,staff].entries()){
    page.setDefaultTimeout(7000);
    page.on('pageerror',e=>console.error(e));
    page.on('websocket',ws=>ws.on('framereceived',({payload})=>{if(payload==='refresh')frames[i].push(Date.now())}));
    await page.addInitScript(()=>{
      const interval=window.setInterval;
      window.setInterval=(fn,ms,...args)=>ms===15000?0:interval(fn,ms,...args);
    });
 }
 await patient.goto(process.env.PATIENT_URL || 'http://127.0.0.1:8076/');
 await staff.goto(process.env.STAFF_URL || 'http://localhost:8077/desk/');
 await staff.fill('#id_username',process.env.DESK_USER || 'desk');
 await staff.fill('#id_password',process.env.DESK_PASSWORD);
 await staff.getByText('Sign in',{exact:true}).click();
 for(const p of [patient,staff])await p.locator('#live').getByText('Live').waitFor();
 async function check(page,i,selector,expected){
    let before=frames[i].length,start=Date.now();
    await page.click('#action');
    const target=[patient,staff][i].locator(selector);
    await target.filter({hasText:expected}).waitFor();
    if(frames[i].length<=before)throw Error('No remote refresh frame');
    console.log(selector,await target.innerText(),Date.now()-start,'ms',frames[i].length-before,'remote frames');
 }
 await check(patient,1,'#list',/G\d+/);
 let code=await staff.locator('#list span').first().innerText();
 await patient.locator('#code').filter({hasText:code}).waitFor();
 await check(staff,0,'#title','your turn');
 await staff.locator('#action').filter({hasText:'Finish'}).waitFor();
 await check(staff,0,'#hint','complete');
 console.log('PASS',code);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
