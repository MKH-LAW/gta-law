#!/usr/bin/env python3
"""Serve the local operational dashboard of a vault (loopback only by default)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import socket
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import build_court_graph_registry as graph
import court_control_actions as actions
import court_dashboard_data as data
import vault_config


ROOT = vault_config.vault_root()
WRITE_LOCK = threading.Lock()
HTML = r"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Судебный контроль</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --ink: #17202a;
      --muted: #667085;
      --line: #d7dde5;
      --panel: #ffffff;
      --accent: #246b63;
      --warn: #a75d16;
      --bad: #b42318;
      --ok: #157a48;
      --blue: #1b5f9e;
      --soft-bad: #fff0ed;
      --soft-warn: #fff7e6;
      --soft-ok: #eaf7ef;
      --soft-info: #eaf3fb;
      --soft-neutral: #f1f3f6;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--ink);
      background: var(--bg);
      letter-spacing: 0;
    }
    header {
      height: 58px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 20px;
      border-bottom: 1px solid var(--line);
      background: var(--panel);
    }
    h1 { font-size: 18px; margin: 0; font-weight: 650; }
    main { display: grid; grid-template-columns: 320px minmax(0, 1fr); min-height: calc(100vh - 58px); }
    aside {
      padding: 16px;
      border-right: 1px solid var(--line);
      background: #fbfcfd;
      overflow: auto;
    }
    section { min-width: 0; overflow: auto; }
    label { display: block; font-size: 12px; color: var(--muted); margin: 14px 0 6px; }
    input, select {
      width: 100%;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--ink);
      border-radius: 6px;
      padding: 8px 10px;
      font: inherit;
    }
    .tabs, .metrics, .toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .tabs { padding: 12px 18px 0; }
    button {
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 7px 10px;
      background: #fff;
      color: var(--ink);
      font: inherit;
      cursor: pointer;
    }
    button.active { border-color: var(--accent); background: #eaf4f1; color: #0f504a; }
    button.icon { width: 34px; height: 34px; padding: 0; font-size: 17px; }
    .metrics { padding: 14px 18px; }
    .metric {
      min-width: 132px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      padding: 10px 12px;
    }
    .metric strong { display: block; font-size: 21px; }
    .metric span { color: var(--muted); font-size: 12px; }
    .view { display: none; padding: 0 18px 24px; }
    .view.active { display: block; }
    .split { display: grid; grid-template-columns: minmax(460px, 1.05fr) minmax(520px, 1.15fr); gap: 14px; }
    .panel {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      min-width: 0;
      overflow: auto;
    }
    .panel h2 {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin: 0;
      padding: 11px 12px;
      font-size: 14px;
      border-bottom: 1px solid var(--line);
      background: #fafbfc;
    }
    table { width: 100%; border-collapse: collapse; table-layout: fixed; }
    th, td {
      border-bottom: 1px solid #ebeff4;
      padding: 8px 9px;
      vertical-align: top;
      overflow-wrap: anywhere;
    }
    th { text-align: left; color: var(--muted); font-weight: 600; font-size: 12px; background: #fbfcfd; }
    tr:hover td { background: #f5faf8; }
    .nowrap { white-space: nowrap; }
    .subline { display: block; color: var(--muted); font-size: 12px; margin-top: 2px; }
    .badge {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      max-width: 100%;
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 2px 9px;
      font-size: 12px;
      font-weight: 650;
      overflow-wrap: anywhere;
    }
    .badge.bad { color: var(--bad); background: var(--soft-bad); border-color: #ffc9c0; }
    .badge.warn { color: var(--warn); background: var(--soft-warn); border-color: #ffd899; }
    .badge.ok { color: var(--ok); background: var(--soft-ok); border-color: #bfe8cb; }
    .badge.info { color: #135d8c; background: var(--soft-info); border-color: #bad9ef; }
    .badge.neutral { color: #4d5a68; background: var(--soft-neutral); border-color: var(--line); }
    .queue-list { display: grid; }
    .action-buckets { display: grid; gap: 12px; }
    .bucket-tabs { display: flex; gap: 8px; flex-wrap: wrap; margin: 0 0 12px; }
    .action-row {
      display: grid;
      grid-template-columns: minmax(104px, 0.5fr) minmax(260px, 1.25fr) minmax(180px, 0.9fr) minmax(130px, 0.55fr) minmax(160px, 0.7fr);
      gap: 10px;
      align-items: start;
      padding: 11px 12px;
      border-bottom: 1px solid #ebeff4;
      background: var(--panel);
    }
    .action-row:hover { background: #f5faf8; }
    .action-title {
      border: none;
      background: none;
      color: var(--blue);
      padding: 0;
      text-align: left;
      font-weight: 650;
    }
    .action-state { font-weight: 700; }
    .action-state .subline { font-weight: 500; }
    .severity-overdue .action-state { color: var(--bad); }
    .severity-candidate_response_review .action-state,
    .severity-needs_review .action-state { color: var(--warn); }
    .evidence-line { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 4px; }
    .action-controls { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
    dialog {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 0;
      width: min(620px, calc(100vw - 32px));
    }
    dialog form { padding: 16px; display: grid; gap: 10px; }
    dialog menu { display: flex; gap: 8px; justify-content: flex-end; padding: 0; margin: 8px 0 0; }
    .queue-item {
      display: grid;
      grid-template-columns: minmax(110px, 0.45fr) minmax(220px, 1fr);
      gap: 8px 12px;
      padding: 10px 12px;
      border-bottom: 1px solid #ebeff4;
    }
    .queue-item:hover { background: #f5faf8; }
    .queue-title { font-weight: 650; }
    .queue-meta { color: var(--muted); font-size: 12px; margin-top: 3px; }
    .queue-route {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 8px;
      color: var(--muted);
      font-size: 12px;
      margin-top: 6px;
    }
    .status { font-weight: 650; }
    .status.bad { color: var(--bad); }
    .status.warn { color: var(--warn); }
    .status.ok { color: var(--ok); }
    .muted { color: var(--muted); }
    .graph {
      width: 100%;
      min-height: 420px;
      background: #fff;
      border-top: 1px solid var(--line);
    }
    .chain-meta {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
      padding: 12px;
      border-top: 1px solid var(--line);
      background: #fbfcfd;
    }
    .chain-meta div { min-width: 0; }
    .chain-meta b { display: block; font-size: 11px; color: var(--muted); }
    .chain-dashboard { display: grid; gap: 14px; }
    .chain-layout { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(320px, 0.75fr); gap: 14px; }
    .chain-timeline { display: grid; gap: 0; padding: 6px 0; }
    .chain-step {
      display: grid;
      grid-template-columns: 116px 22px minmax(0, 1fr);
      gap: 10px;
      padding: 10px 12px;
      border-bottom: 1px solid #ebeff4;
    }
    .chain-step:last-child { border-bottom: 0; }
    .chain-step-date { color: var(--muted); font-size: 12px; }
    .chain-step-marker {
      width: 14px;
      height: 14px;
      border-radius: 50%;
      margin-top: 3px;
      background: var(--soft-neutral);
      border: 2px solid #98a2b3;
    }
    .chain-step-marker.bad { border-color: var(--bad); background: var(--soft-bad); }
    .chain-step-marker.warn { border-color: var(--warn); background: var(--soft-warn); }
    .chain-step-marker.ok { border-color: var(--ok); background: var(--soft-ok); }
    .chain-step-marker.info { border-color: #135d8c; background: var(--soft-info); }
    .chain-step-title { display: flex; align-items: baseline; gap: 6px; flex-wrap: wrap; font-weight: 650; }
    .chain-step-meta, .chain-step-relations { color: var(--muted); font-size: 12px; margin-top: 4px; }
    .chain-step-relations { display: grid; gap: 3px; }
    .chain-side { display: grid; gap: 14px; align-content: start; }
    .chain-summary { display: grid; gap: 10px; padding: 12px; }
    .chain-summary b { display: block; font-size: 11px; color: var(--muted); }
    .details {
      padding: 12px;
      display: grid;
      gap: 8px;
      border-top: 1px solid var(--line);
    }
    .doc-link, .doc-title {
      color: var(--blue);
      text-decoration: none;
      border: none;
      background: none;
      padding: 0;
      font: inherit;
      cursor: pointer;
      text-align: left;
    }
    .doc-link:hover, .doc-title:hover { text-decoration: underline; }
    .doc-title { font-weight: 650; }
    .doc-title-row { display: flex; align-items: baseline; gap: 6px; }
    .note-icon {
      border: none;
      background: none;
      padding: 0;
      font-size: 13px;
      line-height: 1;
      cursor: pointer;
      flex: none;
      opacity: 0.75;
    }
    .note-icon:hover { opacity: 1; }
    .status-stack { display: inline-flex; align-items: center; gap: 6px; }
    .status-cell { display: grid; gap: 4px; align-items: start; }
    .status-deadline { display: block; color: var(--muted); font-size: 12px; line-height: 1.25; }
    .status-chip {
      justify-self: start;
      max-width: 100%;
      border-radius: 6px;
      padding: 3px 7px;
      font-size: 12px;
      font-weight: 700;
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    .status-chip.bad { color: var(--bad); background: var(--soft-bad); }
    .status-chip.warn { color: var(--warn); background: var(--soft-warn); }
    .status-chip.ok { color: var(--ok); background: var(--soft-ok); }
    .status-chip.info { color: #135d8c; background: var(--soft-info); }
    .status-chip.neutral { color: #4d5a68; background: var(--soft-neutral); }
    .dir-icon {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 26px;
      height: 26px;
      border-radius: 7px;
      font-size: 14px;
      font-weight: 700;
      flex: none;
    }
    .deadline-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
      flex: none;
    }
    .appeal-flag { font-size: 12px; flex: none; }
    .deadline-dot[data-chain]:not([data-chain=""]),
    .appeal-flag[data-chain]:not([data-chain=""]) { cursor: pointer; }
    .note {
      margin: 0 18px 14px;
      color: var(--muted);
      max-width: 980px;
    }
    .documents-table { min-width: 920px; }
    .documents-table th:nth-child(1), .documents-table td:nth-child(1) { width: 116px; }
    .documents-table th:nth-child(2), .documents-table td:nth-child(2) { width: 126px; }
    .documents-table th:nth-child(3), .documents-table td:nth-child(3) { width: 220px; }
    @media (max-width: 920px) {
      main { grid-template-columns: 1fr; }
      aside { border-right: 0; border-bottom: 1px solid var(--line); }
      .split { grid-template-columns: 1fr; }
      .graph { min-height: 360px; }
      .chain-layout { grid-template-columns: 1fr; }
      .queue-item { grid-template-columns: 1fr; }
      .action-row { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Судебный контроль</h1>
    <div class="toolbar">
      <span id="today" class="muted"></span>
      <button class="icon" id="reload" title="Обновить данные">↻</button>
    </div>
  </header>
  <main>
    <aside>
      <label for="q">Поиск</label>
      <input id="q" placeholder="документ, орган, номер, статус">
      <label for="person">ФИО / участник</label>
      <select id="person"><option value="">Все участники</option></select>
      <label for="chainSelect">Цепочка</label>
      <select id="chainSelect"></select>
      <label for="kind">Тип документа</label>
      <select id="kind"><option value="">Все типы</option></select>
      <label for="authority">Орган / суд / ФССП</label>
      <select id="authority"><option value="">Все органы</option></select>
      <label for="actionBucket">Очередь</label>
      <select id="actionBucket">
        <option value="requires_action">Требует действия</option>
        <option value="awaiting_response">Ожидаем ответа</option>
        <option value="review">На проверке</option>
        <option value="completed">Завершено</option>
      </select>
      <label for="trackType">Трек</label>
      <select id="trackType">
        <option value="">Все треки</option>
        <option value="administrative_appeal">Административное обжалование</option>
        <option value="court_proceeding">Суд</option>
        <option value="unclassified">Контрольные сроки</option>
      </select>
    </aside>
    <section>
      <nav class="tabs">
        <button data-tab="actions" class="active">Очередь</button>
        <button data-tab="control">Сроки</button>
        <button data-tab="chains">Цепочки</button>
        <button data-tab="documents">Документы</button>
        <button data-tab="queues">Проверить</button>
      </nav>
      <div class="metrics" id="metrics"></div>
      <div class="view active" id="actions"></div>
      <div class="view" id="control"></div>
      <div class="view" id="chains"></div>
      <div class="view" id="documents"></div>
      <div class="view" id="queues"></div>
    </section>
  </main>
  <dialog id="decisionDialog">
    <form method="dialog" id="decisionForm">
      <strong id="decisionTitle">Решение по задаче</strong>
      <input type="hidden" name="actionId">
      <input type="hidden" name="eventType">
      <label for="supportingDocument">Документ-основание</label>
      <select id="supportingDocument" name="supportingDocument"></select>
      <label for="candidateDocument">Документ-кандидат</label>
      <select id="candidateDocument" name="candidateDocument"></select>
      <label for="decisionComment">Комментарий</label>
      <input id="decisionComment" name="comment">
      <menu>
        <button value="cancel">Отмена</button>
        <button id="decisionSubmit" value="default">Сохранить</button>
      </menu>
    </form>
  </dialog>
  <script>
    let payload;
    let state = { tab: 'actions', q: '', person: '', chain: '', kind: '', authority: '', actionBucket: 'requires_action', trackType: '' };
    const $ = (id) => document.getElementById(id);
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const includes = (value, q) => String(value ?? '').toLowerCase().includes(q);
    const clip = (s, n=90) => String(s ?? '').length > n ? String(s ?? '').slice(0, n - 1).trim() + '…' : String(s ?? '');
    const docLink = (doc) => `<button type="button" class="doc-link" data-open-doc="${esc(doc.document_id || doc.node_id || '')}">${esc(doc.document_id || doc.node_id || '')}</button>`;
    const DIR_GLYPH = { in: '↓', out: '↑', neutral: '▪' };
    const DIR_TITLE = { in: 'входящий', out: 'исходящее', neutral: 'документ' };
    const TONE_COLOR = {
      ok: ['var(--ok)', 'var(--soft-ok)'],
      bad: ['var(--bad)', 'var(--soft-bad)'],
      info: ['#135d8c', 'var(--soft-info)'],
      neutral: ['#4d5a68', 'var(--soft-neutral)'],
    };
    const TONE_PHRASE = {
      ok: 'ответ получен',
      bad: 'отказ по существу',
      info: 'отправлено / без решения по существу',
      neutral: 'сервисное уведомление или приложение',
    };
    const RELATION_META = {
      challenges: { icon: '🚩', label: 'обжалует' },
      responds_to: { icon: '↩️', label: 'отвечает на' },
      references: { icon: '🔗', label: 'ссылается на' },
      refers_to: { icon: '🔗', label: 'ссылается на' },
      evidence_for: { icon: '📎', label: 'доказательство для' },
      uses_as_evidence: { icon: '📎', label: 'использует как доказательство' },
      registered_as: { icon: '🗂️', label: 'зарегистрирован как' },
      supporting_motion_for: { icon: '📎', label: 'обосновывает ходатайство' },
      requests_action: { icon: '❗', label: 'требует действия' },
      cancels_collection_measure: { icon: '⛔', label: 'отменяет меру взыскания' },
    };
    const relationLabelText = (type) => {
      const meta = RELATION_META[type];
      return meta ? `${meta.icon} ${meta.label}` : String(type || '').replace(/_/g, ' ');
    };
    const firstOwnChainId = (doc) => {
      const member = payload.chain_members.find(m => m.document_id === doc.document_id);
      return member ? member.chain_id : '';
    };
    const deadlinesForDoc = (doc) => {
      const ids = new Set(doc.deadline_ids || []);
      return (payload.deadlines?.all || []).filter(d =>
        ids.has(d.deadline_id) || (d.document_ids || []).includes(doc.document_id)
      );
    };
    const nearestDeadline = (items) => {
      return (items || [])
        .filter(d => d.control_date)
        .slice()
        .sort((a, b) => String(a.control_date).localeCompare(String(b.control_date)))[0];
    };
    const waitingUntilLine = (date, label='Ожидаем до') => date ? `<span class="status-deadline">${esc(label)} ${esc(date)}</span>` : '';
    const dirIcon = (d) => {
      const glyph = DIR_GLYPH[d.direction] || '▪';
      let [color, bg] = TONE_COLOR[d.outcome_tone] || TONE_COLOR.neutral;
      if (d.outcome_tone === 'neutral' && d.direction === 'neutral') color = '#98a2b3';
      const title = `${DIR_TITLE[d.direction] || d.direction || ''} · ${TONE_PHRASE[d.outcome_tone] || ''}`;
      return `<span class="dir-icon" style="color:${color};background:${bg}" title="${esc(title)}">${glyph}</span>`;
    };
    const statusCell = (d) => {
      const fallbackChain = firstOwnChainId(d);
      let deadline = '';
      if (d.deadline_severity) {
        const color = d.deadline_severity === 'urgent' ? 'var(--bad)' : 'var(--warn)';
        const chainId = d.deadline_chain_id || fallbackChain;
        deadline = `<span class="deadline-dot" data-chain="${esc(chainId)}" style="background:${color}" title="${esc(d.deadline_severity_reason || '')}"></span>`;
      }
      let appeal = '';
      if (d.appeal_flag) {
        const details = d.appeal_details || [];
        const tooltip = details.map(a => `${a.direction === 'challenges' ? 'обжалует' : 'обжаловано'}: ${a.title}`).join('; ');
        const chainId = (details[0] && details[0].chain_id) || fallbackChain;
        appeal = `<span class="appeal-flag" data-chain="${esc(chainId)}" title="${esc(tooltip)}">🚩</span>`;
      }
      return `<span class="status-stack">${dirIcon(d)}${deadline}${appeal}</span>`;
    };
    const documentById = () => new Map(payload.documents.map(d => [d.document_id, d]));
    const ACTION_STATE_LABELS = {
      overdue: 'Просрочено',
      awaiting_response: 'Ожидаем ответа',
      acceptance_expected: 'Ожидаем принятия',
      candidate_response_review: 'На проверке',
      needs_review: 'На проверке',
      needs_decision: 'Нужно решение',
      planned: 'Запланировано',
      completed: 'Завершено',
      needs_action: 'Требует действия',
    };
    function actionStateLabel(state) {
      return ACTION_STATE_LABELS[state] || String(state || 'Требует действия').replace(/_/g, ' ');
    }
    function actionDocs(ids) {
      const docs = payload.document_lookup || {};
      return (ids || []).map(id => docs[id]).filter(Boolean);
    }
    function docButton(doc, kind='source') {
      const attr = kind === 'note' ? 'data-open-note' : 'data-open-doc';
      const label = kind === 'note' ? 'Заметка' : (doc.short_title || doc.title || doc.document_id);
      return `<button type="button" class="doc-link" ${attr}="${esc(doc.document_id)}">${esc(label)}</button>`;
    }
    function evidenceSignals(a) {
      const parts = [];
      actionDocs(a.basis_document_ids).slice(0, 2).forEach(doc => parts.push(docButton(doc)));
      if (a.candidate_document_id && payload.document_lookup?.[a.candidate_document_id]) {
        parts.push(docButton(payload.document_lookup[a.candidate_document_id]));
      }
      if (a.supporting_document_id && payload.document_lookup?.[a.supporting_document_id]) {
        parts.push(docButton(payload.document_lookup[a.supporting_document_id]));
      }
      return `<div class="evidence-line">${parts.join('') || '<span class="muted">Подтверждающие документы не привязаны</span>'}</div>`;
    }
    function filteredActions() {
      const q = state.q.toLowerCase();
      const items = payload.actions?.[state.actionBucket] || [];
      return items.filter(a =>
        (!state.trackType || a.track_type === state.trackType) &&
        (!state.authority || [a.route_from, a.route_to, a.court_name].some(v => v === state.authority || includes(v, state.authority.toLowerCase()))) &&
        (!q || [a.action_id, a.title, a.action_type_label, a.track_label, a.route_from, a.route_to, a.court_name, a.case_number, a.due_date, a.due_date_source].some(v => includes(v, q)))
      );
    }
    function actionRow(a) {
      const stateDeadline = ['awaiting_response', 'acceptance_expected', 'overdue'].includes(a.display_state)
        ? waitingUntilLine(a.due_date)
        : '';
      const controls = `
        <div class="action-controls">
          <button type="button" data-decision="${esc(a.action_id)}" data-event-type="response_confirmed">Подтвердить ответ</button>
          <button type="button" data-decision="${esc(a.action_id)}" data-event-type="candidate_rejected">Отклонить кандидат</button>
          <button type="button" data-decision="${esc(a.action_id)}" data-event-type="completed">Завершить</button>
        </div>`;
      return `<article class="action-row severity-${esc(a.display_state)}">
        <div class="action-state">${esc(actionStateLabel(a.display_state))}${stateDeadline}</div>
        <div class="action-main"><button class="action-title" type="button" data-action-detail="${esc(a.action_id)}">${esc(a.title)}</button>
          <span class="subline">${esc(a.action_type_label)} · ${esc(a.track_label)} · ${esc(a.action_id)}</span>
          ${controls}</div>
        <div class="action-route">${esc(a.route_label || '')}</div>
        <div class="action-deadline">${esc(a.due_date || 'Срок не указан')}<span class="subline">${esc(a.due_date_source || 'Требует проверки')}</span></div>
        <div class="action-signals">${evidenceSignals(a)}<span class="subline">${esc((a.basis_document_ids || []).join(', '))}</span></div>
      </article>`;
    }
    async function load() {
      const res = await fetch('/api/dashboard.json', { cache: 'no-store' });
      if (!res.ok) throw new Error('Не удалось загрузить данные контроля');
      payload = await res.json();
      $('today').textContent = `данные на ${payload.today}`;
      hydrateFilters();
      render();
    }
    function hydrateFilters() {
      const chainSelect = $('chainSelect');
      const selected = chainSelect.value || state.chain;
      chainSelect.innerHTML = '<option value="">Все цепочки</option>' + payload.chains.slice(0, 250).map(c =>
        `<option value="${esc(c.chain_id)}">${esc(c.display_name || c.chain_id)}</option>`).join('');
      chainSelect.value = selected;
      fillSelect('person', payload.facets?.people || [], 'Все участники');
      fillSelect('kind', payload.facets?.document_kinds || [], 'Все типы');
      fillSelect('authority', payload.facets?.authorities || [], 'Все органы');
    }
    function fillSelect(id, values, emptyLabel='Все') {
      const el = $(id), selected = el.value;
      el.innerHTML = `<option value="">${esc(emptyLabel)}</option>` + values.map(item => {
        const value = typeof item === 'string' ? item : item.value;
        const label = typeof item === 'string' ? item : item.label;
        return `<option value="${esc(value)}">${esc(label)}</option>`;
      }).join('');
      el.value = selected;
    }
    function metric(label, value, cls='') {
      return `<div class="metric"><strong class="${cls}">${esc(value)}</strong><span>${esc(label)}</span></div>`;
    }
    function renderMetrics() {
      const s = payload.stats;
      $('metrics').innerHTML = [
        metric('документов', s.documents),
        metric('связей документов', s.relations),
        metric('требует действия', payload.action_stats?.requires_action || 0, (payload.action_stats?.overdue || 0) ? 'status bad' : ''),
        metric('ожидаем ответа', payload.action_stats?.awaiting_response || 0, 'status warn'),
        metric('на проверке', payload.action_stats?.review || 0),
        metric('завершено', payload.action_stats?.completed || 0)
      ].join('');
    }
    function filteredDocs() {
      const q = state.q.toLowerCase();
      const chainDocs = state.chain ? new Set(payload.chain_members.filter(m => m.chain_id === state.chain).map(m => m.document_id)) : null;
      return payload.documents.filter(d =>
        (!q || [d.document_id, d.short_title, d.title, d.summary, d.from_label, d.to_label, d.registration_number, d.submission_number, d.related_enforcement_number, d.counterparty_label, d.current_status, d.process_status_label].some(v => includes(v, q))) &&
        (!state.person || (d.person_filters || []).includes(state.person)) &&
        (!state.kind || d.kind_label === state.kind) &&
        (!state.authority || (d.authority_filters || []).includes(state.authority)) &&
        (!chainDocs || chainDocs.has(d.document_id))
      );
    }
    function table(headers, rowsHtml) {
      return `<div class="panel"><table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rowsHtml || '<tr><td colspan="6" class="muted">Нет строк</td></tr>'}</tbody></table></div>`;
    }
    function panelTable(title, headers, rowsHtml, className='') {
      return `<div class="panel"><h2><span>${esc(title)}</span></h2><table class="${esc(className)}"><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rowsHtml || '<tr><td colspan="6" class="muted">Нет строк</td></tr>'}</tbody></table></div>`;
    }
    function panelBlock(title, bodyHtml) {
      return `<div class="panel"><h2><span>${esc(title)}</span></h2>${bodyHtml || '<div class="details muted">Нет строк</div>'}</div>`;
    }
    function deadlineRows(items) {
      const docs = documentById();
      return items.map(d => `<tr>
        <td class="nowrap">${esc(d.control_date)}<br><span class="muted">${esc(d.days_delta)} дн.</span></td>
        <td><span class="badge ${d.days_delta < 0 || d.deadline_status === 'overdue' ? 'bad' : 'warn'}">${esc(d.deadline_status)}</span><span class="subline">${esc(d.filing_status)}</span></td>
        <td>${esc(d.title)}<br><span class="muted">${esc(d.target_authority || '')}</span></td>
        <td>${(d.document_ids || []).map(id => {
          const doc = docs.get(id);
          return doc ? `${docLink(doc)}<span class="subline">${esc(doc.short_title)}</span>` : esc(id);
        }).join('')}</td>
      </tr>`).join('');
    }
    function docRows(docs) {
      return docs.map(d => {
        const deadline = d.deadline_control_date || nearestDeadline(deadlinesForDoc(d))?.control_date || '';
        const deadlineLabel = d.process_status_label === 'Ждем ответ' ? 'Ожидаем до' : 'Контроль до';
        const deadlineLine = d.deadline_severity || d.process_status_label === 'Ждем ответ' ? waitingUntilLine(deadline, deadlineLabel) : '';
        return `<tr>
        <td class="nowrap">${esc(d.display_date || '')}</td>
        <td><div class="status-cell"><span class="status-chip ${esc(d.process_status_class || 'neutral')}" title="${esc(d.process_status_scope || '')}">${esc(d.process_status_label || 'На контроле')}</span>${deadlineLine}${statusCell(d)}</div></td>
        <td>${esc(d.counterparty_label || '')}</td>
        <td><div class="doc-title-row"><button type="button" class="doc-title" data-open-doc="${esc(d.document_id || '')}" title="открыть исходный PDF/файл">${esc(d.short_title || d.title || '')}</button><button type="button" class="note-icon" data-open-note="${esc(d.document_id || '')}" title="открыть карточку документа в Obsidian">📝</button></div><span class="subline">${esc(d.kind_label || d.document_kind || '')} · исходный тип: ${esc(d.document_kind || '')} · ${esc(d.procedural_role || '')}</span></td>
      </tr>`;
      }).join('');
    }
    function renderActions() {
      const labels = {
        requires_action: 'Требует действия',
        awaiting_response: 'Ожидаем ответа',
        review: 'На проверке',
        completed: 'Завершено',
      };
      const bucketButtons = Object.keys(labels).map(bucket =>
        `<button type="button" class="${state.actionBucket === bucket ? 'active' : ''}" data-action-bucket="${esc(bucket)}">${esc(labels[bucket])} (${esc((payload.actions?.[bucket] || []).length)})</button>`
      ).join('');
      const rows = filteredActions().map(actionRow).join('');
      $('actions').innerHTML = `<div class="bucket-tabs">${bucketButtons}</div>
        <div class="panel"><div class="action-buckets">${rows || '<div class="details muted">Нет задач в этой очереди</div>'}</div></div>`;
    }
    function renderControl() {
      const bucket = payload.deadlines.overdue.length ? payload.deadlines.overdue : payload.deadlines.due_soon;
      $('control').innerHTML = panelTable('Контроль сроков и ответов', ['Контрольная дата', 'Статус срока', 'Контрольное действие', 'Связанные документы'], deadlineRows(bucket));
    }
    function renderDocuments() {
      $('documents').innerHTML = panelTable('Документы', ['Дата документа', 'Статус', 'Контрагент', 'Документ'], docRows(filteredDocs().slice(0, 250)), 'documents-table');
    }
    function renderQueues() {
      const o = payload.open_loops;
      const queueRows = (items) => `<div class="queue-list">${items.map(d => `<div class="queue-item">
        <div><span class="nowrap">${esc(d.display_date || '')}</span><span class="subline">${docLink(d)}</span>${statusCell(d)}</div>
        <div><div class="queue-title">${esc(d.short_title || '')}</div>
          <div class="queue-meta">${esc(d.kind_label || d.document_kind || '')} · исходный тип: ${esc(d.document_kind || '')} · ${esc(d.procedural_role || '')}</div>
          <div class="queue-route"><span>От: ${esc(d.from_label || '')}</span><span>Кому: ${esc(d.to_label || '')}</span></div>
          <div class="queue-meta">${esc(d.reason || '')}</div>
        </div>
      </div>`).join('')}</div>`;
      $('queues').innerHTML = `<div class="split">
        ${panelBlock('Исходящие: ответ не найден', queueRows(o.outgoing_without_direct_response.slice(0, 80)))}
        ${panelBlock('Входящие: возможно нужно действие', queueRows(o.incoming_without_direct_reaction.slice(0, 80)))}
      </div>`;
    }
    function renderChainGraph(chainId) {
      const members = payload.chain_members.filter(m => m.chain_id === chainId);
      const ids = new Set(members.map(m => m.document_id));
      const rels = payload.relations.filter(r => r.chain_id === chainId || (ids.has(r.source_node_id) && ids.has(r.target_node_id)));
      const width = 1100, rowH = 86, height = Math.max(320, members.length * rowH + 50);
      const nodeW = 460;
      const yById = new Map(members.map((m, i) => [m.document_id, 46 + i * rowH]));
      const nodes = members.map((m) => {
        const y = yById.get(m.document_id);
        const badgeColor = m.outcome_tone === 'bad' ? '#b42318' : m.outcome_tone === 'ok' ? '#157a48' : m.outcome_tone === 'info' ? '#135d8c' : '#4d5a68';
        return `<g><rect x="24" y="${y-27}" width="${nodeW}" height="62" rx="6" fill="#f8fafc" stroke="#cfd7e2"/>
          <text x="38" y="${y-8}" font-size="12" font-weight="650">${esc(clip(m.short_title || m.title, 58))}</text>
          <text x="38" y="${y+10}" font-size="11" fill="#667085">${esc((m.display_date || '') + ' · ' + (m.from_label || '') + ' -> ' + (m.to_label || ''))}</text>
          <text x="38" y="${y+27}" font-size="11" fill="${badgeColor}">${esc(DIR_TITLE[m.direction] || m.direction || '')} · ${esc(m.document_id)}</text></g>`;
      }).join('');
      const edges = rels.map((r, i) => {
        const sy = yById.get(r.source_node_id), ty = yById.get(r.target_node_id);
        if (sy == null || ty == null) return '';
        const startX = 24 + nodeW;
        const mid = startX + 70 + (i % 6) * 78;
        return `<path d="M${startX} ${sy} C ${mid} ${sy}, ${mid} ${ty}, ${startX} ${ty}" fill="none" stroke="#246b63" stroke-width="1.5" marker-end="url(#arrow)"/>
          <text x="${mid + 6}" y="${(sy + ty) / 2}" font-size="11" fill="#246b63">${esc(relationLabelText(r.relation_type))}</text>`;
      }).join('');
      return `<svg class="graph" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" preserveAspectRatio="xMinYMin meet" role="img">
        <defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#246b63"/></marker></defs>
        ${edges}${nodes}
      </svg>`;
    }
    function relationLinesForDoc(doc, rels) {
      const docs = documentById();
      const lines = rels
        .filter(r => r.source_node_id === doc.document_id || r.target_node_id === doc.document_id)
        .slice(0, 4)
        .map(r => {
          const outgoing = r.source_node_id === doc.document_id;
          const otherId = outgoing ? r.target_node_id : r.source_node_id;
          const other = docs.get(otherId);
          const prefix = outgoing ? 'Связан с' : 'Связан от';
          const label = relationLabelText(r.relation_type);
          const title = other ? (other.short_title || other.title || otherId) : otherId;
          return `<span>${esc(prefix)}: ${esc(label)} - <button type="button" class="doc-link" data-open-doc="${esc(otherId)}">${esc(clip(title, 80))}</button></span>`;
        });
      return lines.length ? `<div class="chain-step-relations">${lines.join('')}</div>` : '';
    }
    function chainTimelineRows(members, rels) {
      return members.map((m, index) => {
        const deadline = m.deadline_control_date || nearestDeadline(deadlinesForDoc(m))?.control_date || '';
        const deadlineLabel = m.process_status_label === 'Ждем ответ' ? 'Ожидаем до' : 'Контроль до';
        const deadlineLine = deadline ? `<span class="subline">${esc(deadlineLabel)} ${esc(deadline)}</span>` : '';
        return `<div class="chain-step">
          <div class="chain-step-date">${esc(m.display_date || 'дата не указана')}<span class="subline">${esc(m.document_id || '')}</span></div>
          <div class="chain-step-marker ${esc(m.process_status_class || 'neutral')}" title="${esc(m.process_status_label || '')}"></div>
          <div>
            <div class="chain-step-title"><button type="button" class="doc-link" data-open-doc="${esc(m.document_id || '')}">${esc(clip(m.short_title || m.title || '', 130))}</button><button type="button" class="note-icon" data-open-note="${esc(m.document_id || '')}" title="открыть карточку документа в Obsidian">📝</button></div>
            <div class="chain-step-meta">${esc(index + 1)}. ${esc(m.process_status_label || 'На контроле')} · ${esc(m.counterparty_label || '')}</div>
            ${deadlineLine}
            ${relationLinesForDoc(m, rels)}
          </div>
        </div>`;
      }).join('');
    }
    function chainDeadlines(chainId, members) {
      const memberIds = new Set(members.map(m => m.document_id));
      return (payload.deadlines?.all || []).filter(d =>
        (d.chain_ids || []).includes(chainId) || (d.document_ids || []).some(id => memberIds.has(id))
      );
    }
    function chainDeadlineRows(items) {
      return items.slice(0, 8).map(d => `<tr>
        <td class="nowrap">${esc(d.control_date || '')}</td>
        <td><span class="badge ${d.days_delta < 0 || d.deadline_status === 'overdue' ? 'bad' : 'warn'}">${esc(d.deadline_status || '')}</span><span class="subline">${esc(d.days_delta ?? '')} дн.</span></td>
        <td>${esc(d.title || d.next_action || '')}<span class="subline">${esc(d.target_authority || '')}</span></td>
      </tr>`).join('');
    }
    function renderChains() {
      const chain = payload.chains.find(c => c.chain_id === state.chain) || payload.chains[0];
      if (!chain) { $('chains').innerHTML = '<p class="muted">Цепочек нет</p>'; return; }
      const members = payload.chain_members.filter(m => m.chain_id === chain.chain_id);
      const rels = payload.relations.filter(r => r.chain_id === chain.chain_id);
      const deadlines = chainDeadlines(chain.chain_id, members);
      const nextDeadline = nearestDeadline(deadlines);
      $('chains').innerHTML = `<div class="chain-dashboard">
        <div class="panel"><h2><span>${esc(chain.display_name || chain.chain_id)}</span><span class="muted">${esc(chain.chain_id)}</span></h2>
          <div class="chain-summary">
            <div><b>Статус цепочки</b>${esc(chain.current_status || 'не указан')}</div>
            <div><b>Следующее действие</b>${esc(chain.next_action || 'не указано')}</div>
            <div><b>Ближайший срок</b>${nextDeadline ? `${esc(nextDeadline.control_date)} · ${esc(nextDeadline.title || nextDeadline.next_action || '')}` : 'нет активного срока'}</div>
            <div><b>Объем</b>${esc(members.length)} документов / ${esc(rels.length)} связей</div>
          </div>
        </div>
        <div class="chain-layout">
          <div class="panel"><h2><span>Лента цепочки</span><span class="muted">документы по датам</span></h2><div class="chain-timeline">${chainTimelineRows(members, rels) || '<div class="details muted">Нет документов</div>'}</div></div>
          <div class="chain-side">
            ${panelTable('Ближайшие сроки', ['Дата', 'Статус', 'Что контролируем'], chainDeadlineRows(deadlines), '')}
            ${panelTable('Связи между документами', ['Документ-источник', 'Как связан', 'Документ-цель'], relationRows(rels))}
          </div>
        </div>
        ${panelTable('Все документы цепочки', ['Дата документа', 'Статус', 'Контрагент', 'Документ'], docRows(members), 'documents-table')}
      </div>`;
    }
    function relationRows(rels) {
      const docs = documentById();
      const docCell = (id) => {
        const doc = docs.get(id);
        if (!doc) return esc(id);
        return `<button type="button" class="doc-link" data-open-doc="${esc(id)}" title="открыть исходный PDF/файл">${esc(doc.short_title || doc.title || id)}</button>`;
      };
      return rels.map(r => `<tr>
        <td>${docCell(r.source_node_id)}</td>
        <td title="${esc(r.relation_type)}">${esc(relationLabelText(r.relation_type))}</td>
        <td>${docCell(r.target_node_id)}</td>
      </tr>`).join('');
    }
    function render() {
      renderMetrics();
      document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === state.tab));
      document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('active', b.dataset.tab === state.tab));
      renderActions();
      renderControl();
      renderChains();
      renderDocuments();
      renderQueues();
    }
    document.querySelectorAll('.tabs button').forEach(b => b.addEventListener('click', () => { state.tab = b.dataset.tab; render(); }));
    $('q').addEventListener('input', e => { state.q = e.target.value; render(); });
    $('person').addEventListener('change', e => { state.person = e.target.value; render(); });
    $('chainSelect').addEventListener('change', e => { state.chain = e.target.value; render(); });
    $('kind').addEventListener('change', e => { state.kind = e.target.value; render(); });
    $('authority').addEventListener('change', e => { state.authority = e.target.value; render(); });
    $('actionBucket').addEventListener('change', e => { state.actionBucket = e.target.value; render(); });
    $('trackType').addEventListener('change', e => { state.trackType = e.target.value; render(); });
    $('reload').addEventListener('click', load);
    async function openNote(documentId) {
      try {
        const res = await fetch(`/api/open-note?doc=${encodeURIComponent(documentId)}`);
        const body = await res.json().catch(() => ({}));
        if (!res.ok || !body.ok) alert(body.reason || 'Не удалось открыть карточку в Obsidian');
      } catch (err) {
        alert('Не удалось открыть карточку в Obsidian: ' + err);
      }
    }
    async function openDocument(documentId) {
      try {
        const res = await fetch(`/api/open-source?doc=${encodeURIComponent(documentId)}`);
        const body = await res.json().catch(() => ({}));
        if (res.ok && body.ok) return;
        alert(body.reason || 'Исходный файл не найден для этого документа');
      } catch (err) {
        alert('Не удалось открыть исходный файл: ' + err);
      }
    }
    function allActions() {
      return Object.values(payload.actions || {}).flat();
    }
    function openDecision(actionId, eventType) {
      const action = allActions().find(a => a.action_id === actionId);
      if (!action) return;
      const dialog = $('decisionDialog');
      const form = $('decisionForm');
      form.elements.actionId.value = actionId;
      form.elements.eventType.value = eventType;
      $('decisionTitle').textContent = `${actionStateLabel(action.display_state)}: ${action.title}`;
      const options = ['<option value="">Документ не выбран</option>'].concat(payload.documents.map(doc =>
        `<option value="${esc(doc.document_id)}">${esc(doc.document_id + ' · ' + (doc.short_title || doc.title || ''))}</option>`
      ));
      form.elements.supportingDocument.innerHTML = options.join('');
      form.elements.candidateDocument.innerHTML = options.join('');
      form.elements.supportingDocument.value = action.supporting_document_id || action.candidate_document_id || '';
      form.elements.candidateDocument.value = action.candidate_document_id || '';
      form.elements.comment.value = '';
      $('decisionSubmit').disabled = ['completed', 'response_confirmed'].includes(eventType) && !form.elements.supportingDocument.value;
      dialog.showModal();
    }
    async function submitDecision(form) {
      const eventType = form.elements.eventType.value;
      const body = {
        action_id: form.elements.actionId.value,
        event_type: eventType,
        supporting_document_id: form.elements.supportingDocument.value,
        candidate_document_id: form.elements.candidateDocument.value,
        comment: form.elements.comment.value,
      };
      const response = await fetch('/api/actions', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.reason || 'Не удалось сохранить решение');
      await load();
    }
    $('supportingDocument').addEventListener('change', () => {
      const form = $('decisionForm');
      $('decisionSubmit').disabled = ['completed', 'response_confirmed'].includes(form.elements.eventType.value) && !form.elements.supportingDocument.value;
    });
    $('decisionForm').addEventListener('submit', async e => {
      if (e.submitter?.value === 'cancel') return;
      e.preventDefault();
      try {
        await submitDecision(e.currentTarget);
        $('decisionDialog').close();
      } catch (err) {
        alert(err.message || err);
      }
    });
    document.body.addEventListener('click', e => {
      const bucketTarget = e.target.closest('[data-action-bucket]');
      if (bucketTarget) { state.actionBucket = bucketTarget.dataset.actionBucket; $('actionBucket').value = state.actionBucket; render(); return; }
      const decisionTarget = e.target.closest('[data-decision]');
      if (decisionTarget) { openDecision(decisionTarget.dataset.decision, decisionTarget.dataset.eventType); return; }
      const detailTarget = e.target.closest('[data-action-detail]');
      if (detailTarget) { state.tab = 'actions'; render(); return; }
      const docTarget = e.target.closest('[data-open-doc]');
      if (docTarget) { openDocument(docTarget.dataset.openDoc); return; }
      const noteTarget = e.target.closest('[data-open-note]');
      if (noteTarget) { openNote(noteTarget.dataset.openNote); return; }
      const target = e.target.closest('[data-chain]');
      if (!target) return;
      const chainId = target.dataset.chain;
      if (!chainId) return;
      state.tab = 'chains';
      state.chain = chainId;
      render();
    });
    load().catch(() => {
      document.querySelector('section').innerHTML = '<div class="view active"><div class="panel"><div class="details">Не удалось загрузить данные контроля <button class="icon" onclick="location.reload()" title="Обновить данные">↻</button></div></div></div>';
    });
  </script>
</body>
</html>
"""


def allowlisted_workspace_file(root: Path, source_path: str) -> Path | None:
    """Resolve a vault-relative path; it must stay inside the vault or the
    configured sources root (``GTA_SOURCES_ROOT``). Symlinks that lead out of
    those directories are only accepted when the link itself lives inside."""
    try:
        root_resolved = root.resolve()
        workspace_path = vault_config.resolve_source_path(root_resolved, source_path)
        if workspace_path is None:
            return None
        boundaries = [root_resolved, vault_config.sources_root(root_resolved)]
        boundary = next(
            (base for base in boundaries if workspace_path.is_relative_to(base)), None
        )
        if boundary is None:
            return None
    except OSError:
        return None
    if workspace_path.is_file():
        return workspace_path
    try:
        resolved = workspace_path.resolve()
        resolved.relative_to(boundary)
    except (OSError, ValueError):
        return None
    return resolved if resolved.is_file() else None


def resolve_source_pdf(root: Path, snapshot_path: str) -> Path | None:
    snapshot_file = allowlisted_workspace_file(root, snapshot_path)
    if not snapshot_file:
        return None
    try:
        markdown_text = snapshot_file.read_text(encoding="utf-8")
    except OSError:
        return None
    source_rel = data.extract_source_file_path(markdown_text)
    if not source_rel:
        return None
    return allowlisted_workspace_file(root, source_rel)


def resolve_source_file(root: Path, con: Any, document_id: str) -> Path | None:
    variants = con.execute(
        """
        SELECT source_path
        FROM file_variants
        WHERE document_id = ?
        ORDER BY CASE lower(file_type) WHEN 'pdf' THEN 0 ELSE 1 END, variant_id
        """,
        (document_id,),
    ).fetchall()
    for row in variants:
        path = allowlisted_workspace_file(root, str(row["source_path"] or ""))
        if path:
            return path
    snapshot = con.execute(
        "SELECT snapshot_path FROM documents WHERE document_id = ?", (document_id,)
    ).fetchone()
    return resolve_source_pdf(root, snapshot["snapshot_path"]) if snapshot else None


def submit_action_event(root: Path, db_path: Path, raw: dict[str, Any]) -> dict[str, str]:
    with WRITE_LOCK:
        journal = root / graph.CONTROL_ACTIONS
        existing_events = actions.read_events(journal)
        event = dict(raw)
        now = dt.datetime.now(dt.timezone.utc)
        event.setdefault("event_id", actions.next_identifier(existing_events, "ACTEV", now))
        event.setdefault("recorded_at", now.isoformat(timespec="seconds"))
        event.setdefault("recorded_by", "dashboard")
        with data.connect(db_path) as con:
            normalized = actions.prepare_dashboard_event(event, con, now=now)
        staged_journal = actions.write_staged_append(journal, normalized)
        staged_db = db_path.with_suffix(".pending.sqlite")
        try:
            graph.build_graph(root, staged_db, control_actions_path=staged_journal)
            staged_journal.replace(journal)
            staged_db.replace(db_path)
        except Exception:
            staged_journal.unlink(missing_ok=True)
            staged_db.unlink(missing_ok=True)
            raise
    return {"event_id": normalized["event_id"], "action_id": normalized["action_id"]}


def available_port(host: str, preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sock.connect_ex((host, preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


class Handler(BaseHTTPRequestHandler):
    root: Path = ROOT
    db_path: Path = ROOT / data.DEFAULT_GRAPH_DB

    def send_bytes(
        self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(
        self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK
    ) -> None:
        self.send_bytes(
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            status,
        )

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/":
                self.send_bytes(HTML.encode("utf-8"), "text/html; charset=utf-8")
            elif parsed.path == "/favicon.ico":
                self.send_bytes(b"", "image/x-icon", HTTPStatus.NO_CONTENT)
            elif parsed.path == "/api/dashboard.json":
                payload = data.build_dashboard_payload(self.root, self.db_path)
                self.send_bytes(
                    json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    "application/json; charset=utf-8",
                )
            elif parsed.path == "/open":
                doc_id = parse_qs(parsed.query).get("doc", [""])[0]
                with data.connect(self.db_path) as con:
                    row = con.execute(
                        "SELECT snapshot_path FROM documents WHERE document_id = ?",
                        (doc_id,),
                    ).fetchone()
                if not row:
                    self.send_error(HTTPStatus.NOT_FOUND, "Document not found")
                    return
                self.send_response(HTTPStatus.FOUND)
                self.send_header(
                    "Location",
                    data.obsidian_uri(vault_config.obsidian_vault_name(self.root), row["snapshot_path"]),
                )
                self.end_headers()
            elif parsed.path == "/api/open-note":
                doc_id = parse_qs(parsed.query).get("doc", [""])[0]
                with data.connect(self.db_path) as con:
                    row = con.execute(
                        "SELECT snapshot_path FROM documents WHERE document_id = ?",
                        (doc_id,),
                    ).fetchone()
                if not row:
                    self.send_json(
                        {"ok": False, "reason": "Документ не найден"},
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                uri = data.obsidian_uri(vault_config.obsidian_vault_name(self.root), row["snapshot_path"])
                vault_config.open_with_system(uri)
                self.send_json({"ok": True})
            elif parsed.path in {"/api/open-source", "/api/open-pdf"}:
                doc_id = parse_qs(parsed.query).get("doc", [""])[0]
                with data.connect(self.db_path) as con:
                    row = con.execute(
                        "SELECT snapshot_path FROM documents WHERE document_id = ?",
                        (doc_id,),
                    ).fetchone()
                if not row:
                    self.send_json(
                        {"ok": False, "reason": "Документ не найден"},
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                with data.connect(self.db_path) as con:
                    source_path = resolve_source_file(self.root, con, doc_id)
                if not source_path:
                    self.send_json(
                        {
                            "ok": False,
                            "reason": "Исходный файл не найден для этого документа",
                        },
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                vault_config.open_with_system(str(source_path))
                self.send_json({"ok": True})
            else:
                self.send_error(HTTPStatus.NOT_FOUND)
        except Exception:
            self.send_json(
                {"ok": False, "reason": "Не удалось выполнить запрос дашборда"},
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/actions":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = self.headers.get("Content-Type", "")
        if "application/json" not in content_type:
            self.send_json({"ok": False, "reason": "Ожидается JSON"}, HTTPStatus.BAD_REQUEST)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        try:
            raw = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json({"ok": False, "reason": "Некорректный JSON"}, HTTPStatus.BAD_REQUEST)
            return
        if not isinstance(raw, dict):
            self.send_json({"ok": False, "reason": "Ожидается JSON-объект"}, HTTPStatus.BAD_REQUEST)
            return
        allowed = {
            "action_id",
            "event_type",
            "supporting_document_id",
            "candidate_document_id",
            "comment",
            "state",
            "title",
            "due_date",
            "due_date_source",
        }
        if set(raw) - allowed:
            self.send_json({"ok": False, "reason": "Неизвестное поле"}, HTTPStatus.BAD_REQUEST)
            return
        try:
            result = submit_action_event(self.root, self.db_path, raw)
        except LookupError as exc:
            reason = str(exc)
            status = HTTPStatus.NOT_FOUND if "unknown" in reason else HTTPStatus.BAD_REQUEST
            self.send_json({"ok": False, "reason": reason}, status)
            return
        except ValueError as exc:
            self.send_json({"ok": False, "reason": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        except Exception:
            self.send_json(
                {"ok": False, "reason": "Не удалось сохранить решение контроля"},
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return
        self.send_json({"ok": True, **result})

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"{self.address_string()} - {fmt % args}", file=sys.stderr)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Serve the local dashboard of a vault.")
    parser.add_argument("--root", type=Path, default=None,
                        help="Vault root. Defaults to $GTA_VAULT_ROOT, then the current directory.")
    parser.add_argument("--db", type=Path, default=data.DEFAULT_GRAPH_DB)
    parser.add_argument("--host", default=vault_config.dashboard_host())
    parser.add_argument("--port", type=int, default=vault_config.dashboard_port())
    args = parser.parse_args(argv)
    root = vault_config.vault_root(args.root)
    db_path = args.db if args.db.is_absolute() else root / args.db
    port = available_port(args.host, args.port)
    Handler.root = root
    Handler.db_path = db_path
    server = ThreadingHTTPServer((args.host, port), Handler)
    print(f"http://{args.host}:{port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
