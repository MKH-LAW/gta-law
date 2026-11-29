// Extend the existing Russian operational UI without changing its queue rules.
const courtToken = document.querySelector('meta[name="csrf-token"]').content;
const courtEsc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function courtPost(path, body) {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':courtToken}, body:JSON.stringify(body)});
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.reason || 'Не удалось выполнить действие');
  return result;
}
openNote = function(id) { window.open('/note?doc=' + encodeURIComponent(id), '_blank', 'noopener'); };
openDocument = function(id) { window.open('/source?doc=' + encodeURIComponent(id), '_blank', 'noopener'); };
document.getElementById('decisionSubmit').textContent = 'Сохранить предложение';
submitDecision = async function(form) {
  await courtPost('/api/actions', {action_id:form.elements.actionId.value,event_type:form.elements.eventType.value,
    supporting_document_id:form.elements.supportingDocument.value,candidate_document_id:form.elements.candidateDocument.value,comment:form.elements.comment.value});
  await courtOutbox();
  document.getElementById('outboxPanel').open = true;
};
async function courtStatus() {
  try {
    const s = await (await fetch('/api/status')).json();
    const stamp = s.last_success ? new Date(s.last_success).toLocaleString('ru-RU') : 'ещё не получен';
    document.getElementById('syncState').textContent = (s.error ? 'Обновление графа не удалось — ' : s.stale ? 'Граф требует обновления — ' : 'Граф проверен — ') + stamp;
    document.querySelector('.status-bar').classList.toggle('stale', s.stale || !!s.error);
  } catch { document.getElementById('syncState').textContent = 'Нет связи с локальным сервисом'; }
}
const courtEventLabels = {completed:'Завершить',response_confirmed:'Подтвердить ответ',candidate_linked:'Привязать кандидата',candidate_rejected:'Отклонить кандидата',reopened:'Возобновить',decision_recorded:'Зафиксировать решение',state_changed:'Изменить состояние'};
async function courtOutbox() {
  const {items, confirmation_available, current_digest} = await (await fetch('/api/outbox')).json();
  document.getElementById('outboxItems').dataset.currentDigest = current_digest || '';
  const active = items.filter(x => x.status === 'awaiting_review');
  document.getElementById('outboxCount').textContent = active.length ? `(${active.length})` : '';
  document.getElementById('outboxItems').innerHTML = active.length ? active.map(x => `<article class="outbox-card"><h3>${courtEsc(x.title)}</h3>
    <div>${courtEsc(courtEventLabels[x.event.event_type] || x.event.event_type)} · ${courtEsc(new Date(x.created_at).toLocaleString('ru-RU'))}</div>
    <div>Документ: ${courtEsc(x.event.supporting_document_id || x.event.candidate_document_id || 'не указан')}</div>
    <p>${courtEsc(x.event.comment)}</p>${confirmation_available ? `<button data-confirm-proposal="${courtEsc(x.id)}">Подтвердить запись в журнал</button>` : ''}<button data-cancel-proposal="${courtEsc(x.id)}">Отменить предложение</button></article>`).join('') : '<p>Нет предложений, ожидающих проверки.</p>';
}
document.getElementById('outboxItems').addEventListener('click', async event => {
  const confirmButton = event.target.closest('[data-confirm-proposal]');
  if (confirmButton) {
    if (!confirm('Подтверждаете это решение и выбранный документ-основание? Запись будет добавлена в журнал контрольных действий хранилища.')) return;
    confirmButton.disabled = true;
    try {
      await courtPost('/api/outbox/confirm', {id:confirmButton.dataset.confirmProposal,confirmed:true,current_digest:document.getElementById('outboxItems').dataset.currentDigest});
      await courtOutbox(); await load(); await courtStatus();
    } catch(error) { alert(error.message); await courtOutbox(); }
    return;
  }
  const button = event.target.closest('[data-cancel-proposal]');
  if (!button) return;
  try { await courtPost('/api/outbox/cancel', {id:button.dataset.cancelProposal}); await courtOutbox(); }
  catch(error) { alert(error.message); }
});
document.getElementById('evidenceForm')?.addEventListener('submit', async event => {
  event.preventDefault();
  const button = document.getElementById('evidenceSubmit');
  const status = document.getElementById('evidenceState');
  const results = document.getElementById('evidenceResults');
  button.disabled = true; status.textContent = 'Поиск источников…'; results.replaceChildren();
  try {
    const r = await courtPost('/api/search', {query:document.getElementById('evidenceQuery').value.trim()});
    status.textContent = r.evidence.length ? `Найдено источников: ${r.evidence.length}. ${r.status === 'needs_review' ? 'Результат неполон или требует сверки.' : 'Показаны выдержки из сохранённых текстов.'}` : 'Подходящие фрагменты не найдены. Это не доказывает отсутствие документа или ответа.';
    status.textContent += r.retrieval_mode === 'exact_identifiers' ? ' Поиск по точным номерам.' : r.retrieval_mode === 'lexical_fallback' ? ' Семантический поиск недоступен; выполнен текстовый поиск.' : '';
    results.innerHTML = r.evidence.map(e => {
      const id = /^DOC-\d{4}-\d{6}$/.test(e.logical_document_id || '') ? e.logical_document_id : null;
      return `<article class="evidence-card"><h3>${e.source_kind === 'extracted_source' ? 'Текст исходного документа' : 'Карточка или запись реестра'} · ${courtEsc(e.logical_document_id || e.document_id)}</h3>
      <small>${courtEsc(e.source_path || 'Путь к оригиналу не указан')}</small>
      ${id ? `<p><a target="_blank" rel="noopener" href="/note?doc=${encodeURIComponent(id)}">Карточка</a><a target="_blank" rel="noopener" href="/source?doc=${encodeURIComponent(id)}">Исходный документ</a></p>` : '<p>Привязка к канонической карточке требует проверки.</p>'}
      ${e.warnings.length ? '<p>Реквизиты или связь с запросом требуют проверки по оригиналу.</p>' : ''}
      ${e.passages.map(p => `<small>Строка ${Number(p.line)}</small><pre>${courtEsc(p.quote)}</pre>`).join('')}
      <details><summary>Происхождение</summary><small>SHA-256 сохранённого текста: ${courtEsc(e.sha256)}</small><small>Распознанный текст требует сверки с оригиналом.</small></details></article>`;
    }).join('');
  } catch(error) { status.textContent = error.message; }
  finally { button.disabled = false; }
});
courtStatus(); courtOutbox().catch(() => {});
setInterval(courtStatus, 60000);
function refreshControlClock(){
 if (!document.getElementById('decisionDialog')?.open && !document.getElementById('workDetail')?.open && !document.hidden) load().catch(() => {});
}
setInterval(refreshControlClock, 60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshControlClock();});
