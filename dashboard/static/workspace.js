/* Daily operator workspace. All decisions still use the reviewed proposal flow. */
const work = {page:0, pageSize:50, category:'requires_action', deadline:'waiting', reviewOnly:false, sources:null, audit:null, quality:'unregistered', loading:false};
const workEvidence = document.querySelector('meta[name="gta-evidence"]')?.content === '1';
const workAllTabs = [
  ['control','Поданные документы и сроки','Работа'], ['actions','Рабочая очередь','Работа'], ['chains','Дела и цепочки','Работа'],
  ['documents','Карточки документов','Материалы'], ['originals','Оригиналы','Материалы'], ['evidence','Поиск доказательств','Материалы'],
  ['quality','Полнота базы','Проверка'], ['queues','Связи и ответы','Проверка'], ['proposals','Решения на подтверждение','Проверка']
];
const workTabs = workAllTabs.filter(tab => workEvidence || tab[0] !== 'evidence');
const workHints = {
  actions:'Что требует внимания и какое действие нужно проверить следующим.',
  control:'Дата документа = дата подачи. Контроль рассмотрения без ожидания регистрации органом.',
  documents:'Карточки с реквизитами, источниками и связями. Это не количество физических файлов.',
  chains:'Хронология документов и контрольных действий по выбранной цепочке.',
  originals:'Физические файлы в папке оригиналов. Каталог строится командой python3 -m dashboard --audit.',
  evidence:'Поиск по сохранённым текстам. Выводы сверяются с исходным документом.',
  quality:'Полнота переноса и полнота юридического учёта — разные проверки.',
  queues:'Возможные пробелы связей. Отсутствие связи не доказывает отсутствие ответа.',
  proposals:'Проверьте основание перед записью. Никакие жалобы отсюда не отправляются.'
};
const workDate = value => /^\d{4}-\d{2}-\d{2}$/.test(value || '') ? value.split('-').reverse().join('.') : (value || 'Дата не указана');
const workStamp = value => value ? new Date(value).toLocaleString('ru-RU',{dateStyle:'short',timeStyle:'short'}) : 'нет данных';
const workStatusNames = {
  control_overdue:'Просрочен контроль', due_today:'Срок сегодня', due_soon:'Срок в ближайшие 7 дней',
  waiting:'Ожидаем ответа', suspended:'Контроль приостановлен', superseded:'Заменён уточнённым контролем',
  resolved:'Контроль закрыт / ответ отмечен', response_review:'Возможный ответ — сверить',
  awaiting_response:'Ожидаем ответа', overdue:'Контрольная дата прошла', overdue_no_response:'Дата прошла, ответ не зафиксирован',
  response_received:'Ответ получен', planned:'Запланировано', pending:'Ожидает проверки', upcoming:'Предстоящий срок',
  needs_review:'Требует сверки', manual_review:'Ручная проверка', completed:'Завершено', cancelled:'Отменено',
  confirmed:'Подтверждено', presumed:'Предполагается — проверить', unknown:'Не установлено',
  awaiting_court_materials_check:'Проверить материалы суда', awaiting_court_receipt:'Ожидаем получение судом',
  court_returned_appeal_control_separate:'Жалоба возвращена, отдельный контроль', defect_to_cure_text_unknown:'Недостатки: требуется текст определения',
  interim_response_received:'Получен промежуточный ответ', cured_awaiting_court_action:'Недостатки устранены, ожидаем суд',
  cure_filed_awaiting_court_confirmation:'Устранение подано, ожидаем подтверждение', registered_awaiting_ruling:'Зарегистрировано, ожидаем определение',
  awaiting_court_registration:'Ожидаем регистрацию судом', partially_resolved_awaiting_formal_response:'Частично решено, ожидаем официальный ответ',
  accepted_awaiting_hearing:'Принято, ожидаем заседание', awaiting_registration:'Ожидаем регистрацию',
  new_motion_filed_awaiting_ruling:'Ходатайство подано, ожидаем определение', action_required:'Требует действия',
  cure_package_sent:'Пакет устранения отправлен', hearing_scheduled:'Заседание назначено',
  cure_package_sent_awaiting_registration:'Пакет отправлен, ожидаем регистрацию',
  cure_package_attached_ruling_pending:'Пакет приобщён, ожидаем определение',
  in_document:'Указано в документе', calculated:'Расчётная дата', manual:'Указано вручную'
};
const workLabel = value => workStatusNames[value] || String(value || 'Не указано').replaceAll('_',' ');
const legacyActionStateLabel=actionStateLabel;
actionStateLabel=value=>workStatusNames[value]||legacyActionStateLabel(value);
const workEmpty = message => `<div class="work-empty"><strong>${esc(message)}</strong><p>Измените условия или сбросьте фильтры.</p><button data-work-reset>Сбросить фильтры</button></div>`;
const workToast = message => { $('workToast').textContent=message; $('workToast').hidden=false; clearTimeout(work.toastTimer); work.toastTimer=setTimeout(()=>{$('workToast').hidden=true;},6000); };

// Keep the source adapter and existing semantic rules; reorganize its controls.
document.body.classList.add('work-app');
document.querySelector('header h1').innerHTML='<span class="work-brand"><img src="/logo.svg" class="work-logo" alt="">GTA LAW</span><span>Судебный контроль</span>';
document.querySelector('header').insertAdjacentHTML('afterbegin','<button id="workMenu" aria-label="Открыть навигацию" aria-expanded="false">☰</button>');
document.querySelector('.toolbar').insertAdjacentHTML('beforeend','<span class="local-mark">Локально</span>');
const workAside=document.querySelector('main > aside');
const workSection=document.querySelector('main > section');
const workFilters=document.createElement('div'); workFilters.id='workFilters';
while(workAside.firstChild) workFilters.append(workAside.firstChild);
workAside.append(workFilters);
document.querySelector('.tabs').remove();
let workGroup='';
workAside.insertAdjacentHTML('afterbegin','<nav id="workNav" aria-label="Разделы">'+workTabs.map(([id,label,group])=>{
 const heading=workGroup!==group?`<p class="nav-group">${esc(group)}</p>`:''; workGroup=group;
 return heading+`<button data-work-tab="${id}" aria-current="false"><span>${esc(label)}</span><small id="navCount-${id}"></small></button>`;
}).join('')+'</nav>');
workSection.insertAdjacentHTML('afterbegin','<div class="work-heading"><div><p class="eyebrow" id="workEyebrow">Работа</p><h2 id="workTitle">Рабочая очередь</h2><p id="workHint"></p></div><button id="workFiltersToggle" aria-expanded="false">Фильтры</button></div><div id="workError" class="work-error" role="alert" hidden></div><div id="workChips" aria-label="Применённые фильтры"></div>');
workFilters.insertAdjacentHTML('afterbegin','<div class="filter-heading"><strong>Условия отбора</strong><button data-work-reset>Сбросить</button></div>');
const workSearch=document.createElement('div');workSearch.id='workSearchBar';
workSearch.append(document.querySelector('label[for="q"]'),$('q'));
document.querySelector('.work-heading').after(workSearch);
const workFilterGrid=document.createElement('div');workFilterGrid.className='work-filter-fields';
for(const id of ['person','chainSelect','kind','authority','actionBucket','trackType']){
 const field=document.createElement('div');field.className='work-filter-field';
 field.append(document.querySelector(`label[for="${id}"]`),$(id));workFilterGrid.append(field);
}
workFilters.append(workFilterGrid);workSearch.after(workFilters);
for(const id of ['originals','evidence','quality','proposals']){const section=document.createElement('div');section.id=id;section.className='view';workSection.append(section);}
for(const [panel,id] of [['evidencePanel','evidence'],['outboxPanel','proposals']]){const el=$(panel);if(!el)continue;el.open=true;$(id).append(el);}
document.querySelector('.side-panels').remove();
document.body.insertAdjacentHTML('beforeend','<div id="workToast" role="status" hidden></div><dialog id="workDetail" aria-labelledby="workDetailTitle"><div class="detail-top"><span class="eyebrow">Карточка контроля</span><button data-work-close aria-label="Закрыть подробности">✕</button></div><div id="workDetailBody"></div></dialog>');
$('decisionTitle').insertAdjacentHTML('afterend','<p class="decision-hint">Сейчас сохраняется только предложение. Запись в журнал потребует отдельного подтверждения.</p>');
$('supportingDocument').insertAdjacentHTML('beforebegin','<input id="decisionDocFilter" class="decision-document-search" aria-label="Найти документ-основание" placeholder="Найти по названию, номеру или DOC…"><span id="decisionMatchCount"></span>');
$('supportingDocument').insertAdjacentHTML('afterend','<button type="button" id="decisionDocPreview">Проверить выбранную карточку ↗</button>');
$('q').placeholder='Номер, название, орган…';
$('q').setAttribute('aria-label','Поиск в текущем разделе');
$('reload').setAttribute('aria-label','Обновить данные');
$('reload').title='Обновить данные';

function workNavigate(tab){
 if(!workTabs.some(x=>x[0]===tab)) return;
 state.tab=tab; work.page=0;
 document.body.classList.remove('nav-open'); $('workMenu').setAttribute('aria-expanded','false');
 render();
 try{sessionStorage.setItem('court-work-tab',tab);}catch{}
}
function workReset(){
 for(const [key,id] of [['q','q'],['person','person'],['chain','chainSelect'],['kind','kind'],['authority','authority'],['trackType','trackType']]){state[key]='';$(id).value='';}
 work.page=0;work.reviewOnly=false;work.deadline='waiting';render();
}
function workPager(count){
 const pages=Math.max(1,Math.ceil(count/work.pageSize));work.page=Math.min(work.page,pages-1);
 return `<div class="work-pager"><span>${count ? work.page*work.pageSize+1 : 0}–${Math.min((work.page+1)*work.pageSize,count)} из ${count}</span><div><button data-work-page="${work.page-1}" ${work.page===0?'disabled':''} aria-label="Предыдущая страница">←</button><span>Страница ${work.page+1} / ${pages}</span><button data-work-page="${work.page+1}" ${work.page+1>=pages?'disabled':''} aria-label="Следующая страница">→</button></div></div>`;
}
function workFilteredDocs(){return filteredDocs().filter(d=>!work.reviewOnly||d.needs_review);}
filteredActions=function(){
 const allowed=(state.person||state.kind)?new Set(payload.documents.filter(d=>(!state.person||(d.person_filters||[]).includes(state.person))&&(!state.kind||d.kind_label===state.kind)).map(d=>d.document_id)):null;
 const chainDocs=state.chain?new Set(payload.chain_members.filter(m=>m.chain_id===state.chain).map(m=>m.document_id)):null;
 const q=state.q.toLowerCase();
 return allActions().filter(a=>(work.category==='requires_action'?a.queue_bucket==='requires_action':a.work_category===work.category)
  &&(!state.trackType||a.track_type===state.trackType)
  &&(!state.authority||[a.route_from,a.route_to,a.court_name].some(v=>v===state.authority||includes(v,state.authority.toLowerCase())))
  &&(!q||[a.action_id,a.title,a.action_type_label,a.track_label,a.route_from,a.route_to,a.court_name,a.case_number,a.due_date,a.work_reason,a.next_action].some(v=>includes(v,q)))
  &&(!chainDocs||(a.chain_ids||[]).includes(state.chain)||(a.basis_document_ids||[]).some(id=>chainDocs.has(id)))&&(!allowed||(a.basis_document_ids||[]).some(id=>allowed.has(id))));
};
function workDateLine(date,delta){
 if(!date)return '<span class="muted">Дата не указана</span>';
 const relative=delta===0?'Сегодня':delta===1?'Завтра':delta<0?`Дата прошла · ${Math.abs(delta)} дн.`:Number.isFinite(delta)?`Через ${delta} дн.`:'';
 return `<strong>${esc(workDate(date))}</strong><span class="subline">${esc(relative)}</span>`;
}
function actionReasonLabel(reason){return {overdue_control:'Просрочен контроль',control_due_soon:'Срок контроля скоро',verify_candidate_response:'Сверить кандидат ответа',assess_confirmed_response:'Оценить подтверждённый ответ',verify_response_status:'Проверить отметку об ответе',awaiting_response:'Ожидаем ответа',verify_control_data:'Проверить данные контроля',completed:'Завершено'}[reason]||'Проверить данные контроля';}
renderMetrics=function(){
 if(state.tab!=='actions'){$('metrics').hidden=true;return;} $('metrics').hidden=false;
 const queue=payload.work_queue;
 if(queue?.version!==1){$('metrics').innerHTML=workEmpty('Контракт рабочих категорий недоступен. Обновите данные.');return;}
 const categories=[{id:'requires_action',label:'Требует действия — общий индикатор',count:queue.requires_action,hint:`Сумма первых трёх категорий · всего ${queue.total} карточек контроля`},...queue.categories];
 $('metrics').innerHTML=categories.map(c=>`<button class="work-metric ${work.category===c.id?'selected':''} tone-${c.requires_action?'requires_action':c.id} ${c.id==='requires_action'?'work-aggregate':''}" data-work-category="${esc(c.id)}" aria-pressed="${work.category===c.id}"><span>${esc(c.label)}</span><strong>${c.count}</strong><small>${esc(c.hint)}</small></button>`).join('');
};
renderActions=function(){
 const filtered=filteredActions();const pager=workPager(filtered.length);
 const items=filtered.slice(work.page*work.pageSize,(work.page+1)*work.pageSize);
 const categoryLabel=work.category==='requires_action'?'Требует действия: три рабочие категории':payload.work_queue?.categories.find(c=>c.id===work.category)?.label;
 $('actions').innerHTML=`<div class="view-toolbar"><strong>${esc(categoryLabel)}</strong><span class="muted">${items.length} задач · сначала приоритетные</span></div>`+(items.length?'<div class="work-action-list">'+items.map(a=>`<article class="work-action severity-${esc(a.display_state)}"><div class="work-action-date">${workDateLine(a.due_date,a.days_delta)}</div><div class="work-action-main"><div class="work-action-tags"><span class="badge ${a.display_state==='overdue'?'bad':a.needs_review?'warn':'neutral'}">${esc(a.work_category_label)}</span><span>${esc(a.track_label)}</span>${a.has_response_candidate?'<span class="review-mark">Есть кандидат ответа</span>':''}</div><button class="action-title" data-work-action="${esc(a.action_id)}">${esc(a.title)}</button><p>${esc(a.route_to||a.court_name||a.route_label||'Орган не указан')}</p><p>${esc(a.next_action)}</p><small>${(a.basis_document_ids||[]).length} документов-оснований${a.case_number?' · '+esc(a.case_number):''}</small></div><button class="work-open" data-work-action="${esc(a.action_id)}">Разобрать <span aria-hidden="true">↗</span></button></article>`).join('')+'</div>':workEmpty('В этой очереди нет подходящих задач'));
 $('actions').insertAdjacentHTML('afterbegin',pager);
 $('actions').insertAdjacentHTML('beforeend',pager);
 const countLabel=$('actions').querySelector('.view-toolbar .muted');
 if(countLabel)countLabel.textContent=`${filtered.length} задач · сначала приоритетные`;
};
renderControl=function(){
 const groups=CourtDeadlineView.build(payload);
 const automatic=groups.all.some(d=>d.calculation);
 const labels={waiting:'Ответ не отмечен',elapsed:'Просрочен контроль',soon:'Ближайшие 7 дней',unverified:automatic?'Правило / дата нужны':'Подачу проверить',responses:'Ответ отмечен',candidates:'Возможные ответы',automatic:'Автоконтроль',filed:'Все поданные',all:'Все сроки'};
 const allowed=(state.person||state.kind)?new Set(payload.documents.filter(d=>(!state.person||(d.person_filters||[]).includes(state.person))&&(!state.kind||d.kind_label===state.kind)).map(d=>d.document_id)):null;
 let rows=(groups[work.deadline]||groups.waiting).filter(d=>{
  const docs=(d.document_ids||[]).map(id=>payload.document_lookup[id]).filter(Boolean);
  return (!state.q||[d.title,d.deadline_id,d.next_action,d.target_authority,...(d.document_ids||[]),...docs.flatMap(x=>[x.title,x.registration_number,x.submission_number])].some(v=>includes(v,state.q.toLowerCase())))&&(!state.authority||includes(d.target_authority,state.authority.toLowerCase()))&&(!state.chain||(d.chain_ids||[]).includes(state.chain))&&(!allowed||(d.document_ids||[]).some(id=>allowed.has(id)));
 });
 rows=rows.slice().sort((a,b)=>String(a.control_date||'9999').localeCompare(String(b.control_date||'9999')));
 const cards=`<div class="deadline-overview">${[['waiting','Контроль рассмотрения','Поданные, без отмеченного ответа'],['elapsed','Просрочен контроль','Истёк срок по внешнему правилу или 14 дней внутреннего контроля'],['soon','В ближайшие 7 дней','Включая сегодняшнюю дату'],['unverified',automatic?'Нужно правило или дата':'Подачу нужно подтвердить',automatic?'Нет фиксированного правила или исходной даты':'Не считать доказанной просрочкой']].map(([id,label,hint])=>`<button data-work-deadline="${id}" class="deadline-stat ${work.deadline===id?'selected':''}"><span>${esc(label)}</span><strong>${groups[id].length}</strong><small>${esc(hint)}</small></button>`).join('')}</div>`;
 const chips=`<div class="work-segments">${Object.entries(labels).map(([id,label])=>`<button data-work-deadline="${id}" class="${id===work.deadline?'active':''}" aria-pressed="${id===work.deadline}">${esc(label)} <span>${groups[id].length}</span></button>`).join('')}</div>`;
 const reviewLabels={missingDates:'Нет собственной даты',sourceDateReview:'Подтвердить дату по документу',missingRules:'Нужны правило / основание',calendarReview:'Календарь года не проверен'};
 const reviewChips=automatic&&['unverified',...Object.keys(reviewLabels)].includes(work.deadline)?`<div class="deadline-guidance">Причины ${groups.unverified.length} записей контроля разделены без пересечений. Наличие даты ещё не означает, что она проверена по оригиналу.</div><div class="work-segments" aria-label="Причины проверки срока">${Object.entries(reviewLabels).map(([id,label])=>`<button data-work-deadline="${id}" class="${id===work.deadline?'active':''}" aria-pressed="${id===work.deadline}">${esc(label)} <span>${groups[id].length}</span></button>`).join('')}</div>`:'';
 const pager=workPager(rows.length);
 const entries=rows.slice(work.page*work.pageSize,(work.page+1)*work.pageSize).map(d=>{
  const docs=(d.document_ids||[]).map(id=>payload.document_lookup[id]).filter(Boolean);const outgoing=docs.find(x=>x.direction==='out');
  const title=outgoing?(outgoing.short_title||outgoing.title):d.title;
  const response=d.responseRecorded?'Ответ отмечен в учёте':d.partialResponse?'Промежуточный ответ':(d.action?.candidate_document_id||d.calculation?.response_candidate)?'Возможный ответ — сверить':'Ответ не зафиксирован';
  return `<article class="sent-entry"><div class="sent-document"><button class="action-title" data-work-deadline-detail="${esc(d.deadline_id)}">${esc(title)}</button><p>${esc(d.target_authority||'Получатель не указан')}</p><small>${outgoing?esc(outgoing.document_id)+' · ':''}${esc(d.deadline_id)}${d.calculation?.origin==='automatic'?' · автоконтроль':''}${!docs.length?' · нет привязанной карточки':''}</small><div class="sent-links">${outgoing?`<button class="text-action" data-open-doc="${esc(outgoing.document_id)}">Поданный документ ↗</button>`:''}</div></div>
  <div class="sent-filing"><span class="mobile-label">Подача</span><strong>${esc(workDate(d.filing_date))}</strong><span class="subline">${d.calculation&&d.filed?'Дата документа = подача':d.filing_status==='confirmed'?'Подтверждена в реестре':d.filing_status==='presumed'?'Подачу подтвердить':'Не относится к подаче'}</span></div>
  <div class="sent-date"><span class="mobile-label">Контрольная дата</span>${workDateLine(d.control_date,d.days_delta)}${d.calculation?`<span class="subline">${esc(d.calculation.rule_label)}</span>`:''}${d.needsCheck?'<span class="review-mark">Основание требует сверки</span>':''}</div>
  <div class="sent-response"><span class="mobile-label">Рассмотрение</span><span class="response-indicator ${d.responseRecorded?'has-response':''}">${esc(response)}</span><small class="${d.control_status==='control_overdue'?'review-mark':''}">${esc(workLabel(d.control_status||d.deadline_status))}</small><button class="work-open" data-work-deadline-detail="${esc(d.deadline_id)}">Разобрать →</button></div></article>`;
 }).join('');
 const calendarYears=groups.all.find(d=>d.calculation?.calendar_years)?.calculation.calendar_years.join(', ')||'2026';
 const notice=automatic?`Автоконтроль включён: дата документа = подача; регистрация и пересылка срок не сдвигают. Рабочие дни — календарь РФ ${calendarYears}, часовой пояс — GTA_TIMEZONE. Даты старого реестра сохранены в подробностях.`:'Даты и подтверждение подачи — из реестра.';
 $('control').innerHTML=`<div class="deadline-guidance" role="status">${esc(notice)} Просрочен контроль: ${groups.elapsed.length}; срок сегодня: ${groups.soon.filter(d=>d.days_delta===0).length}. «Ответ не зафиксирован» не доказывает отсутствие ответа или нарушение закона.</div>`+cards+chips+reviewChips+pager+(rows.length?'<div class="sent-register"><div class="sent-header"><span>Что направили / получатель</span><span>Когда подали</span><span>До какой даты ждём</span><span>Ответ / следующее действие</span></div>'+entries+'</div>':workEmpty('Нет документов по выбранным условиям'))+pager;
};
renderDocuments=function(){
 const docs=workFilteredDocs();const pager=workPager(docs.length);const rows=docs.slice(work.page*work.pageSize,(work.page+1)*work.pageSize);
 $('documents').innerHTML=`<div class="view-toolbar"><strong>${docs.length} карточек</strong><label class="inline-check"><input id="workReviewOnly" type="checkbox" ${work.reviewOnly?'checked':''}> Только требующие сверки</label></div>`+pager+(rows.length?'<div class="panel work-doc-panel"><table class="work-doc-table"><thead><tr><th>Дата</th><th>Документ и реквизиты</th><th>Орган / участник</th><th>Статус</th><th>Источник</th></tr></thead><tbody>'+rows.map(d=>`<tr><td>${esc(workDate(d.display_date))}</td><td><button class="doc-title" data-work-doc="${esc(d.document_id)}">${esc(d.short_title||d.title)}</button><span class="subline">${esc(d.document_id)} · ${esc(d.kind_label||d.document_kind)}</span>${d.registration_number?'<span class="subline">№ '+esc(d.registration_number)+'</span>':''}</td><td>${esc(d.counterparty_label||d.author_authority||'Не указан')}</td><td><span class="status-chip ${esc(d.process_status_class||'neutral')}">${esc(d.process_status_label||'На контроле')}</span>${d.needs_review?'<span class="subline review-mark">Нужна сверка</span>':''}</td><td><button class="text-action" data-open-doc="${esc(d.document_id)}">Оригинал ↗</button><button class="text-action" data-open-note="${esc(d.document_id)}">Карточка ↗</button></td></tr>`).join('')+'</tbody></table></div>':workEmpty('Документы не найдены'))+pager;
};
async function workAudit(){
 if(work.audit)return work.audit;
 if(work.auditPromise)return work.auditPromise;
 work.auditPromise=fetch('/api/coverage').then(r=>{if(!r.ok)throw new Error('Аудит недоступен');return r.json();}).then(value=>{work.audit=value;return value;}).finally(()=>{work.auditPromise=null;});
 return work.auditPromise;
}
function workRenderQuality(){
 if(!work.audit){$('quality').innerHTML='<p role="status">Загружаем аудит полноты…</p>';workAudit().then(()=>{if(state.tab==='quality')render();}).catch(()=>{$('quality').innerHTML='<p>Аудит не построен. Выполните <code>python3 -m dashboard --audit</code>. <a href="/coverage">Открыть отчёт</a></p>';});return;}
 const s=work.audit.summary;
 const categories={unregistered:'Без файловой записи',registered_missing:'Файла нет на диске',sha_mismatch:'Изменилось содержимое'};
 const rows=work.audit[work.quality].filter(x=>!state.q||includes(x.path,state.q.toLowerCase()));const pager=workPager(rows.length);
 $('quality').innerHTML=`<div class="quality-summary"><div><span>Карточки</span><strong>${s.graph.documents}</strong></div><div><span>Оригиналы в области проверки</span><strong>${s.original_files}</strong></div><div><span>Различные контрольные суммы</span><strong>${s.unique_original_sha256}</strong></div><div><span>Файлы без записи</span><strong>${s.unregistered_paths}</strong></div></div><div class="audit-note"><strong>Проверка от ${esc(workStamp(s.checked_at))}</strong><p>Сверены ${s.canonical_files} канонических файлов. Просканированы основные форматы в папке оригиналов; изображения, архивы и другие папки не входят в число оригиналов. Это датированный аудит, не проверка всех юридических связей.</p><button data-work-review-docs>${s.needs_review_cards} карточки с флагом проверки →</button></div><div class="work-segments">${Object.entries(categories).map(([id,label])=>`<button data-work-quality="${id}" class="${work.quality===id?'active':''}">${esc(label)} <span>${work.audit[id].length}</span></button>`).join('')}</div>`+pager+workSourceRows(rows.slice(work.page*work.pageSize,(work.page+1)*work.pageSize))+pager;
}
function workSourceRows(rows){return rows.length?'<div class="source-list">'+rows.map(x=>{const name=esc(x.path.split('/').pop()),dir=esc(x.path.substring(0,x.path.lastIndexOf('/'))),symbol=esc(x.path.split('.').pop().toUpperCase());if(x.missing)return `<article><span class="file-symbol">${symbol}</span><div><span>${name}</span><small>${dir}</small></div><span class="muted">файла нет</span></article>`;return `<article><span class="file-symbol">${symbol}</span><div><a href="/original?key=${esc(x.key)}" target="_blank" rel="noopener">${name}</a><small>${dir}</small></div><span class="muted">${((x.bytes||0)/1048576).toLocaleString('ru-RU',{maximumFractionDigits:2})} МБ</span><a class="source-open" href="/original?key=${esc(x.key)}" target="_blank" rel="noopener">Открыть ↗</a></article>`;}).join('')+'</div>':workEmpty('Файлы не найдены');}
function workRenderOriginals(){
 if(!work.sources){$('originals').innerHTML='<p role="status">Загружаем каталог оригиналов…</p>';if(!work.sourcePromise)work.sourcePromise=fetch('/api/sources').then(r=>{if(!r.ok)throw new Error();return r.json();}).then(value=>{work.sources=value;if(state.tab==='originals')render();}).catch(()=>{$('originals').innerHTML='<p>Каталог не построен. Выполните <code>python3 -m dashboard --audit</code>. <a href="/sources">Открыть отдельный каталог</a></p>';}).finally(()=>{work.sourcePromise=null;});return;}
 const rows=work.sources.files.filter(x=>!state.q||includes(x.path,state.q.toLowerCase()));const pager=workPager(rows.length);
 $('originals').innerHTML=`<div class="view-toolbar"><strong>${rows.length} физических файлов</strong><span class="muted">Инвентарь: ${esc(workStamp(work.sources.checked_at))}</span></div>`+pager+workSourceRows(rows.slice(work.page*work.pageSize,(work.page+1)*work.pageSize))+pager;
}
renderQueues=function(){
 const allowed=new Set(filteredDocs().map(d=>d.document_id));
 const rows=[...payload.open_loops.outgoing_without_direct_response.map(d=>({...d,reviewLabel:'Исходящее: прямая связь с ответом не найдена'})),...payload.open_loops.incoming_without_direct_reaction.map(d=>({...d,reviewLabel:'Входящее: проверить необходимость действия'}))].filter(d=>allowed.has(d.document_id));
 const pager=workPager(rows.length);
 $('queues').innerHTML='<p class="deadline-guidance">Это проверка связей, а не установленная просрочка или доказательство отсутствия ответа.</p>'+pager+(rows.length?'<div class="related-docs">'+rows.slice(work.page*work.pageSize,(work.page+1)*work.pageSize).map(d=>`<article><small>${esc(d.reviewLabel)}</small><button class="doc-title" data-work-doc="${esc(d.document_id)}">${esc(d.short_title||d.title)}</button><small>${esc(workDate(d.display_date))} · ${esc(d.document_id)}</small><p>${esc(d.reason||'Требуется сверка связей с исходными документами.')}</p></article>`).join('')+'</div>':workEmpty('Нет документов по выбранным условиям'))+pager;
};
function workDetail(title,body){$('workDetailBody').innerHTML=`<h2 id="workDetailTitle">${esc(title)}</h2>${body}`;$('workDetail').showModal();}
function workFields(entries){return '<dl class="work-fields">'+entries.map(([name,value])=>`<div><dt>${esc(name)}</dt><dd>${esc(value||'Не указано')}</dd></div>`).join('')+'</dl>';}
function workRelated(ids){return '<div class="related-docs">'+[...new Set(ids||[])].map(id=>{const d=payload.document_lookup[id];return d?`<article><button class="doc-title" data-work-doc="${esc(id)}">${esc(d.short_title||d.title)}</button><small>${esc(id)} · ${esc(workDate(d.display_date))}</small><div><button data-open-doc="${esc(id)}">Оригинал ↗</button><button data-open-note="${esc(id)}">Карточка ↗</button></div></article>`:`<p>${esc(id)} — карточка не найдена</p>`;}).join('')+'</div>';}
function workShowAction(id){
 const a=allActions().find(x=>x.action_id===id);if(!a)return;
 const controls=a.queue_bucket==='completed'?`<button data-decision="${esc(id)}" data-event-type="reopened">Предложить возобновление</button>`:`<button class="primary" data-decision="${esc(id)}" data-event-type="response_confirmed">Зафиксировать полученный ответ</button><button data-decision="${esc(id)}" data-event-type="completed">Предложить завершение</button>${a.candidate_document_id?`<button data-decision="${esc(id)}" data-event-type="candidate_rejected">Отклонить кандидат</button>`:''}`;
 workDetail(a.title,`<p class="detail-status">${esc(a.work_category_label)}${a.needs_review?' · требуется сверка основания':''}</p>`+workFields([['Причина',a.work_reason],['Следующий шаг',a.next_action],['Контрольная дата',workDate(a.due_date)],['Основание даты',workLabel(a.due_date_source)],['Получатель',a.route_to||a.court_name],['Вид действия',a.action_type_label],['Дело',a.case_number],['Идентификатор',a.action_id]])+(a.calculations||[]).map(workCalculation).join('')+`<h3>Документы-основания</h3>${workRelated([...(a.basis_document_ids||[]),a.supporting_document_id,a.candidate_document_id,...(a.response_candidate_ids||[])].filter(Boolean))||'<p>Документы не привязаны.</p>'}<div class="detail-decisions"><p>Сначала сверка источника, затем предложение. Запись в журнал — только после отдельного подтверждения.</p>${controls}</div>`);
}
function workShowDoc(id){const d=payload.document_lookup[id];if(!d)return;if($('workDetail').open)$('workDetail').close();workDetail(d.short_title||d.title,`<p class="detail-status">${esc(d.process_status_label)}${d.needs_review?' · карточка требует сверки':''}</p><div class="detail-links"><button class="primary" data-open-doc="${esc(id)}">Оригинал ↗</button><button data-open-note="${esc(id)}">Карточка / Obsidian ↗</button></div>`+workFields([['Дата',workDate(d.display_date)],['Номер регистрации',d.registration_number],['Номер подачи',d.submission_number],['Отправитель',d.from_label],['Получатель',d.to_label],['Карточка',id]])+`<h3>Содержание карточки</h3><p class="detail-summary">${esc(d.summary||'Описание отсутствует.')}</p><h3>Следующее действие из карточки</h3><p>${esc(d.next_action||'Не указано; требуется разбор.')}</p>`);}
function workCalculation(a){
 if(!a)return '';
 const sources=(a.sources||[]).filter(url=>/^https:\/\//.test(url)).map((url,i)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">Источник нормы ${i+1} ↗</a>`).join(' · ');
 return '<h3>Автоматический расчёт контроля</h3>'+workFields([['Статус контроля',workLabel(a.status)],['Правило контроля',a.rule_label],['Внешнее правило',({confirmed:'Подтверждено',needs_verification:'Требует сверки',not_determined:'Не определено'})[a.external_rule_status]],['Исходная дата',({missing:'Не указана',needs_source_review:'Нужно проверить по источнику',document_date_verified:'Проверена',document_date_presumed:'По дате документа'})[a.source_date_status]],['Дата начала',workDate(a.trigger_date)],['Формула',a.formula||'Расчёт не выполнен; прежняя дата не используется для просрочки'],['Основание расчёта',a.basis],['Прежняя дата реестра',workDate(a.registry_control_date)],['Правила проверены',workDate(a.rule_checked_on)]])+`<p>${esc(a.clock_note)}</p><p>${sources}</p>${a.issues?.length?'<h4>Что требует сверки</h4><ul>'+a.issues.map(s=>`<li>${esc(s)}</li>`).join('')+'</ul>':''}`+(a.response_candidate_ids?.length?'<h3>Возможные ответы по связям реестра</h3>'+workRelated(a.response_candidate_ids):'');
}
function workShowDeadline(id){
 const d=payload.deadlines.all.find(x=>x.deadline_id===id);if(!d)return;
 const action=allActions().find(a=>(a.deadline_ids||[]).includes(id));
 workDetail(d.title,`<ol class="review-steps"><li>Проверить тип документа</li><li>Сверить срок и полученный ответ</li><li>Зафиксировать подтверждённое решение</li></ol>`+workFields([['Когда подали',workDate(d.filing_date)],['Сведения о подаче в реестре',workLabel(d.filing_status)],['Канал подачи',d.filing_channel],['Контрольная дата',workDate(d.control_date)],['Статус в реестре',workLabel(d.deadline_status)],['Получатель',d.target_authority],['Основание срока из реестра',d.legal_basis],['Следующее действие из реестра',d.next_action]])+workCalculation(d.calculation)+`<h3>Документы и подтверждения</h3>${workRelated(d.document_ids)}${action?`<div class="detail-decisions"><p>Если ответ получен, выберите его документ-основание. Сохраняется предложение для отдельного подтверждения, не отправка обращения и не автоматическое закрытие срока.</p><button class="primary" data-decision="${esc(action.action_id)}" data-event-type="response_confirmed">Зафиксировать полученный ответ</button><button data-work-action="${esc(action.action_id)}">Другие действия →</button></div>`:''}`);
}

render=function(){
 if(!payload)return;
 const tab=workTabs.find(x=>x[0]===state.tab)||workTabs[0];
 $('workTitle').textContent=tab[1];$('workEyebrow').textContent=tab[2];$('workHint').textContent=workHints[state.tab];
 document.querySelectorAll('.view').forEach(v=>v.classList.toggle('active',v.id===state.tab));
 document.querySelectorAll('[data-work-tab]').forEach(b=>b.setAttribute('aria-current',b.dataset.workTab===state.tab?'page':'false'));
 const fullFilters=['actions','control','documents','queues'].includes(state.tab);
 for(const id of ['person','chainSelect','kind','authority','actionBucket','trackType']){const visible=(fullFilters||(state.tab==='chains'&&id==='chainSelect'))&&(id!=='actionBucket')&&(id!=='trackType'||state.tab==='actions');$(id).hidden=!visible;document.querySelector(`label[for="${id}"]`).hidden=!visible;$(id).parentElement.hidden=!visible;}
 const searchable=['actions','control','documents','originals','quality','queues'].includes(state.tab);workFilters.hidden=!(fullFilters||state.tab==='chains');$('workFiltersToggle').hidden=workFilters.hidden;workSearch.hidden=!searchable;
 const filters=[['q','Поиск'],['person','Участник'],['chain','Цепочка'],['kind','Тип'],['authority','Орган'],['trackType','Трек']].filter(([key])=>state[key]&&(key==='q'?searchable:key==='trackType'?state.tab==='actions':fullFilters||(key==='chain'&&state.tab==='chains')));
 $('workChips').innerHTML=filters.map(([key,label])=>`<button data-work-clear="${key}" title="Убрать условие">${esc(label)}: ${esc(state[key])} <span aria-hidden="true">×</span></button>`).join('');
 for(const [id,count] of [['actions',payload.action_stats.all],['documents',payload.documents.length],['control',payload.deadlines.all.length],['chains',payload.chains.length],['originals',work.audit?.summary.original_files||work.sources?.files.length||'']])$('navCount-'+id).textContent=count;
 renderMetrics();
 const renders={actions:renderActions,control:renderControl,documents:renderDocuments,chains:renderChains,queues:renderQueues,originals:workRenderOriginals,quality:workRenderQuality};
 if(renders[state.tab])renders[state.tab]();
};
const workOldLoad=load;
$('reload').removeEventListener('click',workOldLoad);
load=async function(){
 if(work.loading)return;work.loading=true;$('reload').disabled=true;$('workError').hidden=true;
 try{const response=await fetch('/api/dashboard.json',{cache:'no-store'});if(!response.ok)throw new Error();payload=await response.json();payload.document_lookup=Object.fromEntries(payload.documents.map(d=>[d.document_id,d]));$('today').textContent=workDate(payload.today);hydrateFilters();render();}
 catch(error){$('workError').textContent=payload?'Не удалось обновить данные. Показана последняя загруженная версия.':'Данные не загрузились. Нажмите «Обновить данные», чтобы повторить.';$('workError').hidden=false;}
 finally{work.loading=false;$('reload').disabled=false;}
};
$('reload').addEventListener('click',async()=>{try{await courtPost('/api/refresh',{});}catch{}work.audit=null;work.sources=null;work.auditPromise=null;work.sourcePromise=null;await load();courtStatus();courtOutbox();});
const workOldSubmit=submitDecision;
submitDecision=async function(form){await workOldSubmit(form);workNavigate('proposals');workToast('Предложение сохранено. Проверьте его перед записью в журнал.');};
const workOldOutbox=courtOutbox;
courtOutbox=async function(){await workOldOutbox();$('navCount-proposals').textContent=$('outboxCount').textContent.replace(/[()]/g,'');};
const workOldDecision=openDecision;
openDecision=function(id,eventType){workOldDecision(id,eventType);$('decisionDocFilter').value='';$('decisionMatchCount').textContent='Поиск среди '+payload.documents.length+' карточек';const candidateEvent=['candidate_linked','candidate_rejected'].includes(eventType);$('candidateDocument').hidden=!candidateEvent;document.querySelector('label[for="candidateDocument"]').hidden=!candidateEvent;$('decisionDocPreview').disabled=!$('supportingDocument').value;};
$('decisionDocFilter').addEventListener('input',event=>{const query=event.target.value.toLowerCase();const selected=$('supportingDocument').value;const docs=payload.documents.filter(d=>d.document_id===selected||[d.document_id,d.title,d.registration_number,d.submission_number].some(v=>includes(v,query)));$('supportingDocument').innerHTML='<option value="">Документ не выбран</option>'+docs.map(d=>`<option value="${esc(d.document_id)}">${esc(d.document_id+' · '+(d.short_title||d.title))}</option>`).join('');$('supportingDocument').value=selected;$('decisionMatchCount').textContent='Подходит карточек: '+docs.length;});
$('supportingDocument').addEventListener('change',()=>{$('decisionDocPreview').disabled=!$('supportingDocument').value;});
$('decisionDocPreview').addEventListener('click',()=>{if($('supportingDocument').value)openNote($('supportingDocument').value);});
document.addEventListener('click',event=>{
 const target=event.target.closest('button');if(!target)return;
 if(target.hasAttribute('data-work-tab'))workNavigate(target.dataset.workTab);
 if(target.hasAttribute('data-work-category')){work.category=target.dataset.workCategory;work.page=0;render();}
 if(target.hasAttribute('data-work-page')){work.page=Number(target.dataset.workPage);render();window.scrollTo({top:0,behavior:'instant'});}
 if(target.hasAttribute('data-work-reset'))workReset();
 if(target.hasAttribute('data-work-deadline')){work.deadline=target.dataset.workDeadline;work.page=0;render();}
 if(target.hasAttribute('data-work-quality')){work.quality=target.dataset.workQuality;work.page=0;render();}
 if(target.hasAttribute('data-work-review-docs')){workReset();work.reviewOnly=true;workNavigate('documents');}
 if(target.hasAttribute('data-work-clear')){const key=target.dataset.workClear;state[key]='';$({chain:'chainSelect'}[key]||key).value='';work.page=0;render();}
 if(target.hasAttribute('data-work-action')){if($('workDetail').open)$('workDetail').close();workShowAction(target.dataset.workAction);}
 if(target.hasAttribute('data-work-doc'))workShowDoc(target.dataset.workDoc);
 if(target.hasAttribute('data-work-deadline-detail'))workShowDeadline(target.dataset.workDeadlineDetail);
 if(target.hasAttribute('data-work-close'))$('workDetail').close();
});
document.body.addEventListener('click',event=>{if(event.target.closest('[data-decision]')&&$('workDetail').open)$('workDetail').close();},true);
document.addEventListener('change',event=>{if(event.target.id==='workReviewOnly'){work.reviewOnly=event.target.checked;work.page=0;render();}});
workFilters.addEventListener('input',()=>{work.page=0;},true);
$('q').addEventListener('input',()=>{work.page=0;},true);
workFilters.addEventListener('change',()=>{work.page=0;},true);
$('workMenu').addEventListener('click',()=>{const open=document.body.classList.toggle('nav-open');$('workMenu').setAttribute('aria-expanded',String(open));});
$('workFiltersToggle').addEventListener('click',()=>{const open=document.body.classList.toggle('filters-open');$('workFiltersToggle').setAttribute('aria-expanded',String(open));$('q').focus();});
document.addEventListener('keydown',event=>{if(event.key==='/'&&!workSearch.hidden&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)&&!document.querySelector('dialog[open]')){event.preventDefault();$('q').focus();}});
state.tab='control';
try{const saved=sessionStorage.getItem('court-work-tab');if(workTabs.some(x=>x[0]===saved))state.tab=saved;}catch{}
$('workTitle').textContent=workTabs.find(x=>x[0]===state.tab)[1];$('workHint').textContent='Загружаем данные…';
workAudit().then(()=>{if(payload)render();}).catch(()=>{});
courtOutbox().catch(()=>{});
load();
