// Сценарій без браузера. Мінімальні замінники DOM і сховища для перевірки
// переходів клієнта. Модуль app.js та HTTP-сервер використовуються без змін.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const base = process.argv[2];
const realFetch = globalThis.fetch;
let offline = false;
globalThis.fetch = (url,options) => {
  if(offline) throw Error('Offline');
  return realFetch(base+url,options);
};
class Element {
  constructor(){
    this.value=''; this.children=[]; this.textContent=''; this.hidden=false;
    this.classList={toggle(){}};
  }
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this.children=items}
  querySelector(){return this}
  querySelectorAll(){return []}
  showModal(){this.open=true}
  close(){this.open=false}
  reset(){}
  checkValidity(){return true}
}
const items = {};
const html=readFileSync(new URL('./static/index.html', import.meta.url),'utf8');
for(const [,id] of html.matchAll(/ id="([^"]+)"/g)) items[id]=new Element();
const obj = key => {assert.ok(items[key],key); return items[key]};
globalThis.document={getElementById: obj,createElement:()=>new Element(),
  querySelector:()=>new Element(),querySelectorAll:()=>[],addEventListener(){}};
globalThis.window={addEventListener(){}};
const mem=new Map();
Object.defineProperty(globalThis,'localStorage',{value:{getItem:k=>mem.get(k),setItem:(k,v)=>mem.set(k,v)}});
let formValues={name:'Кефір',qty:'400',unit:'мл',place:'Холодильник',due:'2027-01-01',kind:'use',lead:'2'};
globalThis.FormData=class { [Symbol.iterator](){return Object.entries(formValues)[Symbol.iterator]()} };
globalThis.setInterval=()=>0;
const delay=ms=>new Promise(res=>setTimeout(res,ms));
await import('./static/app.js');
const rows=()=>obj('list').children.filter(e=>e.className==='row');
async function waitCount(n){
  for(let i=0;i<150 && (rows().length!==n || rows()[0]?.children[4]?.disabled);i++) await delay(20);
  assert.equal(rows().length,n);
}
await waitCount(6);
console.log('GET',rows().length,'lots');
obj('bell').onclick();
assert.equal(obj('alerts').children.length,4);
obj('reminders').close();
obj('query').value='молоко';
obj('query').oninput();
assert.equal(rows().length,2);
obj('counts').children[2].onclick();
assert.equal(rows().length,1);
console.log('Reminders: 4, name search: 2, filtered: 1');
obj('home').onclick();
obj('add').onclick();
assert.equal(obj('editor').open,true);
obj('product').onsubmit({preventDefault(){}});
await waitCount(7);
assert.ok(!obj('editor').open);
obj('query').value='кефір';
obj('query').oninput();
assert.equal(rows().length,1);
rows()[0].children[4].onclick();
await obj('used').onclick();
assert.equal(rows().length,0);
obj('archive').onclick();
assert.equal(rows().length,1);
await rows()[0].children[4].onclick();
await waitCount(7);
obj('history').onclick();
assert.equal(rows().length,9);
console.log('Add, archive, restore: 7 lots, 9 events');
obj('home').onclick();
offline=true;
await obj('refresh').onclick();
assert.equal(obj('add').disabled,true);
assert.equal(obj('connection').hidden,false);
assert.equal(rows().length,7);
offline=false;
await obj('refresh').onclick();
assert.equal(obj('add').disabled,false);
console.log('Interrupted fetch: 7 rows read-only, reconnected OK');
