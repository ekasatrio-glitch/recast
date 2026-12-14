// Exercise edit, incomplete review, draft round-trip, packet identity, and final export in memory.
const assert=require('node:assert/strict');
const test=require('node:test');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../tools/p2_confirm_form.html'),'utf8');
const script=html.split('<script>')[1].split('</script>')[0];
function page(){
 const controls={};
 function get(key){
  return controls[key]??={id:key,options:[],disabled:false,value:'',textContent:'',add(x){this.options.push(x)},click(){if(!this.disabled)this.onclick?.()}};
 }
 const pack={packet:'1',batch:'fixture',items:[{token:'n1',left:'Contoh satu',right:'A'},{token:'n2',left:'Contoh dua',right:'B'}]};
 get('packet').textContent=JSON.stringify(pack);
 const options=['same','different','unclear'].map(value=>({value}));
 let saved=null;
 const context={
  document:{getElementById:get,querySelectorAll:()=>options,body:{append(){}},createElement:()=>({click(){},remove(){}})},
  URL:{createObjectURL(b){saved=b;return 'blob:test'},revokeObjectURL(){}},
  Blob,Option:function(name,value){this.textContent=name;this.value=value},
  window:{addEventListener(){}},confirm:()=>true,setTimeout:f=>f()
 };
 vm.runInNewContext(script,context);
 const input=(id,x)=>{get(id).value=x;get(id).oninput({target:get(id)})};
 const vote=i=>options[i].onchange();
 const resume=async data=>get('file').onchange({target:{files:[{size:1024,text:async()=>JSON.stringify(data)}]}});
 return {get,input,vote,resume,saved:async()=>saved?JSON.parse(await saved.text()):null};
}
test('No automatic answers, drafts resume at the first incomplete item',async()=>{
 const a=page();
 assert.equal(a.get('left').textContent,'Contoh satu');
 assert.equal(a.get('finish').disabled,true);
 a.input('personal','R-1');a.vote(0);a.get('next').click();a.vote(1);
 assert.equal(a.get('count').textContent,'1 dari 2 lengkap');
 a.get('finish').click();assert.equal(await a.saved(),null);
 a.get('draft').click();const draft=await a.saved();
 assert.equal(draft.final,false);
 const b=page();await b.resume(draft);
 assert.equal(b.get('left').textContent,'Contoh dua');
 assert.equal(b.get('personal').value,'R-1');
 b.input('reason','Satuan pengukuran berbeda.');
 assert.equal(b.get('finish').disabled,false);
 b.get('finish').click();const result=await b.saved();
 assert.equal(result.final,true);
 assert.deepEqual(result.answers.map(v=>v.choice),['same','different']);
});
test('A different packet cannot replace an in-progress review',async()=>{
 const a=page();a.input('personal','R-2');a.get('draft').click();
 const draft=await a.saved();const b=page();
 await b.resume({...draft,packet:'2'});
 assert.equal(b.get('personal').value,'');
 assert.match(b.get('notice').textContent,/tidak cocok/);
 await b.resume({...draft,answers:draft.answers.reverse()});
 assert.equal(b.get('personal').value,'');
 b.vote(2);b.input('reason',' ');assert.equal(b.get('progress').value,0);
});
