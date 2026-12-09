'use strict';

const textField = (key, label) => ({key, label, type: 'text'});
const field = (key, label, unit = '') => ({key, label, unit, type: 'decimal'});
const relation = (key,label) => ({key,label,type:'relation'});
const catalog = {
  ranking: {
    title: 'Ранжирование заказов', description: 'Метод анализа иерархий по выручке, обеспеченности кадрами и сроку.',
    fields: [field('wRevenue','Вес выручки'),field('wStaff','Вес кадров'),field('wTime','Вес срока')],
    columns: [textField('name','Заказ'),field('revenue','Выручка','млн руб.'),field('staff','Работники','чел.'),field('time','Срок','дн.')]
  },
  portfolio: {
    title: 'Формирование портфеля', description: 'Выбор из пяти лидеров рейтинга с учётом бюджета и других ограничений.',
    fields: [field('budget','Доступный бюджет','млн руб.'),field('profit','Порог прибыли, строго выше','млн руб.'),
             field('labor','Лимит труда','чел.-ч'),field('risk','Лимит риска','баллы'),
             relation('dependent','Зависимый заказ'),relation('prerequisite','Требуемый заказ'),
             relation('alternativeA','Или — первый заказ'),relation('alternativeB','Или — второй заказ')],
    columns: [textField('name','Заказ'),field('budget','Бюджет','млн руб.'),field('profit','Прибыль','млн руб.'),
              field('labor','Труд','чел.-ч'),field('risk','Риск','баллы'),field('urgency','Срочность','1–3')]
  },
  production: {
    title: 'Производственный план', description: 'Оптимальный выпуск трёх видов продукции по выбранному заказу.',
    fields: [field('labor','Труд','чел.-ч'),field('concrete','Бетон','м³'),field('steel','Арматура','т')],
    columns: [textField('name','Продукция'),field('labor','Труд','чел.-ч/парт.'),field('concrete','Бетон','м³/парт.'),
              field('steel','Арматура','т/парт.'),field('margin','Доход','тыс. руб./парт.'),field('min','Минимум','партий')]
  },
  repair: {
    title: 'Распределение средств на ремонт', description: 'Выбор пакетов ремонта по объектам с максимальным сокращением простоев.',
    fields: [field('budget','Ремонтный бюджет','тыс. руб.')],
    columns: [textField('name','Объект'),
      ...['Минимальный','Расширенный','Капитальный'].flatMap((label,i)=>[
        field('cost'+i,label+' · затраты','тыс. руб.'),field('gain'+i,label+' · эффект','маш.-ч')
      ])]
  }
};

const $ = id => document.getElementById(id);
const fmt = new Intl.NumberFormat('ru-RU',{maximumFractionDigits:5});
const show = value => typeof value === 'number' ? fmt.format(value) : value;
const drafts = {};
const results = {};
let examples;
let current = 'ranking';
let ticket = 0;
let version = 0;

function element(tag,text) {
  const node=document.createElement(tag);
  if(text!==undefined) node.textContent=text;
  return node;
}

function caption(field) {
  return [field.label,field.unit].filter(Boolean).join(', ');
}

function input(field,value,row) {
  const isRelation=field.type==='relation';
  const node=element(isRelation?'select':'input');
  if (isRelation) {
    node.append(new Option('Без ограничения','0'));
    drafts.portfolio.rows.forEach((project,i)=>node.append(new Option(project.name || 'Строка '+(i+1), String(i+1))));
  } else {
    node.type='text';
    node.maxLength=field.type==='text'?100:16;
    node.required=true;
    if (field.type==='decimal') node.inputMode='decimal';
    if (field.key==='name') node.dataset.name='';
    node.readOnly=current==='portfolio' && field.key==='name';
  }
  node.value=value ?? '';
  node.dataset.key=field.key;
  if (row!==undefined) node.dataset.row=String(row);
  node.setAttribute('aria-label',caption(field)+(row===undefined?'':', строка '+(row+1)));
  return node;
}

function table(headers,body,title,forInput=false) {
  const view=element('table');
  view.append(element('caption',title));
  const head=view.createTHead().insertRow();
  for (const header of headers) {
    const th=element('th',header);
    th.scope='col';
    head.append(th);
  }
  const tbody=view.createTBody();
  for (const row of body) {
    const tr=tbody.insertRow();
    for (const value of row) {
      const td=tr.insertCell();
      if (forInput) td.append(value);
      else td.textContent=show(value);
    }
  }
  return view;
}

function report(error='') {
  $('feedback').textContent=error;
}

function display(result) {
  $('results').hidden=!result;
  if(!result) return;
  $('metrics').replaceChildren(...result.metrics.map(({label,value,unit})=>{
    const item=element('div');
    item.append(element('small',label),element('strong',[show(value),unit].filter(val=>val!=='').join(' ')));
    return item;
  }));
  $('table').replaceChildren(table(result.headers,result.rows,'Расчётные показатели'));
  $('note').textContent=result.note;
  $('next').hidden=!['ranking','portfolio'].includes(current);
  $('next').textContent=current==='ranking'?'Перейти к формированию портфеля':'Перейти к производственному плану';
}

function render() {
  const task=catalog[current];
  const draft=drafts[current];
  $('task').textContent=task.title;
  $('description').textContent=task.description;
  for (const button of $('nav').children) {
    if (button.dataset.task===current) button.setAttribute('aria-current','page');
    else button.removeAttribute('aria-current');
  }
  const context=$('context');
  context.replaceChildren();
  if (current==='portfolio') {
    const message=element('p',draft.rows.every(row=>row.weight)
      ? 'Срочность 3 делает заказ обязательным. В каждой паре альтернатив выбирается ровно один заказ.'
      : 'Сначала рассчитайте рейтинг или загрузите контрольный пример портфеля.');
    message.className='context';
    context.append(message);
  }
  if (current==='production') {
    const label=element('label','Заказ из портфеля');
    const select=element('select');
    select.dataset.key='project';
    select.required=true;
    select.append(new Option('Выберите заказ',''));
    for (const project of draft.projects ?? []) select.append(new Option(project,project));
    select.value=draft.project;
    label.append(select);
    context.append(label);
  }
  $('fields').replaceChildren(...task.fields.map(field=>{
    const label=element('label',caption(field));
    label.append(input(field,draft[field.key]));
    return label;
  }));
  $('source').replaceChildren(table(task.columns.map(caption),draft.rows.map((row,i)=>
    task.columns.map(field=>input(field,row[field.key],i))),'Исходные данные',true));
  $('submit').disabled=false;
  report();
  display(results[current]);
}

function activate(key) {
  ticket++;
  current=key;
  render();
}

function clearDraft(key) {
  const columns=catalog[key].columns;
  const row=()=>Object.fromEntries(columns.map(({key})=>[key,'']));
  const base=Object.fromEntries(catalog[key].fields.map(({key,type})=>[key,type==='relation'?'0':'']));
  if(key==='ranking') Object.assign(base,{wRevenue:'5',wStaff:'3',wTime:'2'});
  if(key==='production') Object.assign(base,{project:'',projects:[]});
  drafts[key]={...base,rows:examples[key].rows.map(row)};
}

function useLeaders(leaders) {
  const draft=drafts.portfolio;
  const prior=new Map(draft.rows.map(row=>[row.name,row]));
  const sameOrder=leaders.every((leader,i)=>leader.name===draft.rows[i].name);
  draft.rows=leaders.map(({name,weight})=>({...prior.get(name),name,weight}));
  if (!sameOrder) {
    for (const key of ['dependent','prerequisite','alternativeA','alternativeB']) draft[key]='0';
  }
  delete results.portfolio;
  useProjects();
}

function useProjects(projects=[]) {
  const draft=drafts.production;
  draft.projects=projects;
  if (!projects.includes(draft.project)) draft.project=projects[0]??'';
  delete results.production;
}

function loadExample() {
  ticket++;
  version++;
  if(current==='ranking') {
    const unchanged=JSON.stringify(drafts.ranking)===JSON.stringify(examples.ranking);
    if (!unchanged) {
      drafts.portfolio.rows.forEach(row=>delete row.weight);
      delete results.portfolio;
      useProjects();
    }
  }
  if(current==='portfolio') useProjects();
  drafts[current]=structuredClone(examples[current]);
  if(current==='production') drafts.production.projects=[drafts.production.project];
  delete results[current];
  render();
}

$('form').addEventListener('input',event=>{
  const {key,row}=event.target.dataset;
  if(!key) return;
  version++;
  const draft=drafts[current];
  const target=row===undefined?draft:draft.rows[Number(row)];
  target[key]=event.target.value;
  delete results[current];
  if (current==='ranking') {
    drafts.portfolio.rows.forEach(row=>delete row.weight);
    delete results.portfolio;
    useProjects();
  }
  if (current==='portfolio') useProjects();
  display();
  report();
});

$('form').addEventListener('submit',async event=>{
  event.preventDefault();
  const task=current;
  const request=++ticket;
  const revision=version;
  report();
  delete results[task];
  display();
  $('submit').disabled=true;
  try {
    const response=await fetch('/api/calculate/'+task,{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(drafts[task])});
    const result=await response.json();
    if(request!==ticket || revision!==version) return;
    if(!response.ok) { report(result.error); return; }
    results[task]=result;
    if(task==='ranking') useLeaders(result.leaders);
    if(task==='portfolio') useProjects(result.projects);
    display(result);
    $('results').focus();
  } catch {
    if(request===ticket) report('Не удалось получить ответ сервера. Повторите расчёт.');
  } finally {
    if(request===ticket) $('submit').disabled=false;
  }
});

$('sample').addEventListener('click',loadExample);
$('next').addEventListener('click',()=>activate(current==='ranking'?'portfolio':'production'));

async function start() {
  try {
    const response=await fetch('/examples.json');
    if (!response.ok) throw new Error();
    examples=await response.json();
    for (const [key,task] of Object.entries(catalog)) {
      clearDraft(key);
      const button=element('button',task.title);
      button.type='button';
      button.dataset.task=key;
      button.addEventListener('click',()=>activate(key));
      $('nav').append(button);
    }
    loadExample();
  } catch {
    $('sample').disabled=true;
    $('submit').disabled=true;
    report('Не удалось загрузить исходные данные. Обновите страницу.');
  }
}
start();
