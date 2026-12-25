import {today, status, ordinal, reminder} from './dates.js';
const $ = id => document.getElementById(id);
const form = $('product');
const editor = $('editor');
const titles = {home:'Мої запаси', archive:'Архів', history:'Журнал змін'};
const groups = {all:'Усі партії', late:'Дата минула', now:'Сьогодні', soon:'Незабаром', later:'Пізніше'};
const actions = {used:'Використано', waste:'Списано', restore:'Відновлено', add:'Додано', edit:'Змінено'};
const fmt = iso => iso.split('-').reverse().join('.');
const label = item => item.kind === 'use' ? 'Вжити до' : 'Краще спожити до';
const read = key => {try {return JSON.parse(localStorage.getItem(key))} catch {return null}};
function store(key, data) {
  try {localStorage.setItem(key, JSON.stringify(data)); return true}
  catch {return false}
}
let data = read('inventory') || {lots:[],events:[]};
let page = 'home', filter = 'all', editing = null, online = false, busy = false;
let timer, sequence = 0, cached = true;
function toast(text) {
  clearTimeout(timer);
  $('message').textContent = text;
  $('message').hidden = false;
  timer = setTimeout(() => $('message').hidden = true, 3500);
}
function node(tag, text, cls='') {
  const n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  return n;
}
function pair(title, detail, bold=false) {
  const cell = node('div','');
  cell.append(node(bold ? 'b':'span',title), node('small', detail));
  return cell;
}
const active = () => data.lots.filter(i => i.state === 'active');
const urgent = () => active().filter(i => status(i) !== 'later');
function badge(i) {
  const k = status(i);
  const d = ordinal(i.due) - ordinal(today());
  const text = k === 'now' ? groups.now : k === 'late' ? groups.late :
    d === 1 ? 'Завтра' : 'Через '+d+' дн.';
  return node('div',text,'badge '+k);
}
function navigate(next, group='all') {
  page = next;
  filter = group;
  $('query').value = $('location').value = '';
  render();
}
function render() {
  $('today').textContent = new Date().toLocaleDateString('uk-UA',
    {weekday:'long',day:'numeric',month:'long',year:'numeric'});
  document.querySelector('h1').textContent = titles[page];
  for (const id in titles) $(id).classList.toggle('chosen',page === id);
  $('add').disabled = !online;
  $('connection').hidden = online && cached;
  $('connection').textContent = online ? 'Копію не збережено. Перевірте пам’ять браузера.' :
    data.time ? 'Сервер недоступний. Відкрито останню копію лише для читання.' :
    'Немає зв’язку та збереженої копії. Запустіть сервер і натисніть «Оновити».';
  $('sync').textContent = data.time ? 'Оновлено '+new Date(data.time).toLocaleString('uk-UA') : '';
  $('bell').querySelector('span').textContent = 'Нагадування ('+urgent().length+')';
  $('counts').hidden = page !== 'home';
  $('counts').replaceChildren();
  const items = active();
  for (const [k,title] of Object.entries(groups)) {
    const count = k === 'all' ? items.length : items.filter(i=>status(i)===k).length;
    const btn = node('button',title, filter===k ? 'chosen':'');
    btn.append(node('b',count));
    btn.onclick = () => {filter=k; render()};
    $('counts').append(btn);
  }
  const log = page === 'history';
  const rows = log ? data.events : page === 'home' ? items : data.lots.filter(i=>i.state!=='active');
  const list = $('list');
  list.replaceChildren();
  const head = node('div','','row head');
  for (const h of ['Продукт','Місце','Дата на упаковці',log?'Подія':page==='home'?'Залишок часу':'Стан',log?'Час (UTC)':'Дія'])
    head.append(node('span',h));
  list.append(head);
  let count = 0;
  for (const r of rows) {
    const i = log ? r.snapshot : r;
    if (filter!=='all' && filter!==status(i)) continue;
    if (!i.name.toLowerCase().includes($('query').value.trim().toLowerCase())) continue;
    if ($('location').value && $('location').value!==i.place) continue;
    count++;
    const row = node('div','','row');
    row.append(pair(i.name, i.qty+' '+i.unit+' · № '+i.id,true),
      node('div',i.place),pair(fmt(i.due),label(i)));
    if (log) {
      row.append(pair(actions[r.action],'Версія '+r.rev),pair(fmt(r.stamp.slice(0,10)),r.stamp.slice(11)));
    } else {
      const arch = page==='archive';
      const btn = node('button',arch?'Відновити':'Відкрити');
      btn.disabled = !online || busy;
      btn.onclick = () => arch ? write(i, 'restore') : edit(i);
      row.append(arch?node('b', actions[i.state]):badge(i),btn);
    }
    list.append(row);
  }
  if (!count) list.append(node('div',!data.lots.length && online && page==='home' ?
    'Додайте перший продукт і вкажіть дату з упаковки.' : 'Немає записів для відображення.','empty'));
  $('total').textContent = 'Показано записів — '+count+(log?' (останні 100 подій)':'');
  if ($('reminders').open) showAlerts();
}
async function refresh() {
  const id = ++sequence;
  try {
    const response = await fetch('/api/lots',{cache:'no-store'});
    if (!response.ok) throw Error();
    const result = await response.json();
    if (id !== sequence) return;
    data = {...result, time:Date.now()};
    online = true;
    cached = store('inventory',data);
    notify().catch(()=>{});
  } catch {
    if (id!==sequence) return;
    online = false;
  }
  render();
}
function hint() {
  const item = Object.fromEntries(new FormData(form));
  $('hint').textContent = item.due && form.checkValidity() ?
    'Початок нагадувань — '+fmt(reminder(item))+'.' :
    'Перенесіть дату й тип маркування з упаковки.';
}
function edit(item=null) {
  editing = item;
  form.reset();
  if (item) for (const input of form.querySelectorAll('[name]')) input.value = item[input.name];
  $('problem').textContent = '';
  editor.querySelector('h2').textContent = item ? 'Партія № '+item.id : 'Додати продукт';
  $('actions').hidden = !item;
  hint();
  editor.showModal();
}
async function write(item,action,values) {
  if (busy || !online) return toast('Спочатку оновіть список.');
  busy = true;
  sequence++;
  let ok = false;
  try {
    const payload = item ? {action,rev:item.rev,item:values} : values;
    const resp = await fetch('/api/lots'+(item?'/'+item.id:''),{
      method:item?'PATCH':'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(payload)});
    const result = await resp.json();
    if (!resp.ok) {
      if (resp.status===409) editor.close();
      if (editor.open) $('problem').textContent=result.error;
      else toast(result.error);
    } else {
      ok = true;
      editor.close();
      toast(actions[action]+' — '+result.name);
    }
  } catch {
    editor.close();
    toast('Немає підтвердження. Перед повторенням перевірте журнал.');
  } finally {
    busy = false;
    if (ok && ['add','edit','restore'].includes(action)) navigate('home');
    await refresh();
  }
}
function showAlerts() {
  $('alerts').replaceChildren();
  for (const i of urgent()) {
    const el = pair(i.name+' · № '+i.id,label(i)+' '+fmt(i.due)+' · '+i.place,true);
    el.append(badge(i));
    $('alerts').append(el);
  }
  if (!urgent().length) $('alerts').append(node('p','Нагадувань немає.'));
  const supported = 'Notification' in window && 'serviceWorker' in navigator;
  const on = supported && Notification.permission==='granted' && read('notify');
  $('enable').hidden = !supported;
  $('enable').textContent = on ? 'Вимкнути сповіщення':'Увімкнути сповіщення';
  $('notice').textContent = !supported ? 'Доступні нагадування у списку.' :
    Notification.permission==='denied' ? 'Дозвіл заблоковано в налаштуваннях браузера.' :
    'Системне сповіщення надходить під час оновлення відкритого застосунку. Після закриття доставка не гарантується.';
  if (!$('reminders').open) $('reminders').showModal();
}
async function notify() {
  if (!online || !read('notify') || !('Notification' in window) ||
      Notification.permission!=='granted' || !urgent().length) return;
  const key = today()+'|'+urgent().map(i=>i.id+'-'+i.rev).join(',');
  if (read('sent')===key) return;
  const sw = await navigator.serviceWorker.ready;
  await sw.showNotification('Вчасно · Перевірте запаси',{
    body:'Партій у списку нагадувань — '+urgent().length, tag:'vchasno'});
  store('sent',key);
}
$('enable').onclick = async () => {
  if (read('notify') && Notification.permission==='granted') store('notify',false);
  else if (await Notification.requestPermission()==='granted') {
    store('notify',true);
    notify().catch(()=>toast('Не вдалося показати сповіщення.'));
  }
  showAlerts();
};
for (const id in titles) $(id).onclick = () => navigate(id);
for (const button of document.querySelectorAll('.close')) button.onclick=()=>button.closest('dialog').close();
for (const id of ['waste','used']) $(id).onclick=()=>write(editing,id);
$('add').onclick = () => edit();
$('bell').onclick = showAlerts;
$('query').oninput = $('location').onchange = render;
$('refresh').onclick = refresh;
form.oninput = hint;
form.onsubmit = e => {
  e.preventDefault();
  const v = Object.fromEntries(new FormData(form));
  v.qty = Number(v.qty);
  v.lead = Number(v.lead);
  write(editing,editing?'edit':'add',v);
};
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(()=>toast('Кеш оболонки недоступний.'));
window.addEventListener('online',refresh);
window.addEventListener('offline',refresh);
document.addEventListener('visibilitychange',()=>{if (!document.hidden) refresh()});
setInterval(()=>{if (!busy) refresh()},60000);
refresh();
