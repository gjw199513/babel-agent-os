/* Hallmark · pre-emit critique: P5 H4 E4 S5 R5 V4 */
(() => {
  'use strict';
  const D = window.ATLAS_DATA;
  if (!D || !window.markdownit) {
    document.getElementById('content').textContent = '本地数据或阅读器未载入。请保留整个文件夹，运行 scripts/build.py 后重新打开 index.html。';
    return;
  }
  const patterns = new Map(D.patterns.map(p => [p.id, p]));
  const sources = new Map(D.sources.map(s => [s.id, s]));
  const courses = new Map(D.courses.map(c => [c.id, c]));
  const axes = new Map(D.axes.map(a => [a.id, a]));
  const topologies = new Map(D.topologies.map(t => [t.id, t]));
  const el = id => document.getElementById(id);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pad = n => String(n).padStart(2, '0');
  const detail = /** @type {HTMLDialogElement} */ (el('detail-dialog'));
  const reader = /** @type {HTMLDialogElement} */ (el('reader-dialog'));
  const about = /** @type {HTMLDialogElement} */ (el('about-dialog'));
  const search = /** @type {HTMLInputElement} */ (el('search'));
  const filter = /** @type {HTMLSelectElement} */ (el('course-filter'));
  const CONTENT = el('content');
  const STORE_KEY = 'babel-agent-design-atlas:draft:v1';
  const views = {
    matrix: ['双轴矩阵','Agent 设计知识地图','以《设计模式之美》为骨架，将实战方案与生产经验放回同一张设计地图。'],
    learning: ['学习主线','沿着骨架，连起来读','每读一篇设计模式，就带着一个问题，接着读相关案例与工程边界。'],
    guides: ['设计应用','从设计问题出发','选一条真实任务，把模式组合成有输入、有边界、可验证的设计。'],
    library: ['课程索引','从文章回到模式','一篇文章可以属于多个位置。查看每一处关联，再进入对应段落。'],
    draft: ['我的设计卡','把阅读变成设计决策','保存自己的目标、模式选择与验证计划。草稿只保存在当前浏览器。']
  };
  let state;
  let storageAvailable = true;
  let draft = {goal:'',constraints:'',success:'',notes:'',selected:[],strengths:{}};
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) || 'null');
    if (saved && typeof saved === 'object') {
      for (const key of ['goal','constraints','success','notes']) if (typeof saved[key] === 'string') draft[key] = saved[key];
      if (Array.isArray(saved.selected)) draft.selected = [...new Set(saved.selected.filter(id => patterns.has(id)))];
      if (saved.strengths && typeof saved.strengths === 'object') {
        for (const a of D.axes) if (['None','Light','Heavy'].includes(saved.strengths[a.id])) draft.strengths[a.id] = saved.strengths[a.id];
      }
    }
  } catch { storageAvailable = false; }
  const md = window.markdownit({html:false,linkify:false,typographer:false,breaks:false});
  md.renderer.rules.image = (tokens, i) => `<span class="missing-figure">原文插图未收录${tokens[i].content ? '：' + esc(tokens[i].content) : ''}</span>`;
  const baseLink = md.renderer.rules.link_open || ((tokens, i, options, env, self) => self.renderToken(tokens, i, options));
  md.renderer.rules.link_open = (tokens, i, options, env, self) => {
    const token = tokens[i];
    const href = token.attrGet('href') || '';
    if (/^https?:\/\//i.test(href)) {
      token.attrSet('target','_blank');
      token.attrSet('rel','noopener noreferrer');
    } else if (href && !href.startsWith('#')) {
      // Resolve only known local Markdown sources; never reinterpret an arbitrary local URL.
      try {
        const sourcePath = env.source?.path || '';
        const decoded = decodeURIComponent(href).replace(/^\.\//,'');
        const normalized = sourcePath.slice(0, sourcePath.lastIndexOf('/') + 1) + decoded.split('#')[0];
        const matched = D.sources.find(s => s.path === normalized);
        if (matched) {
          token.attrSet('href', linkHash({read:matched.id,line:0}));
          token.attrSet('data-source',matched.id);
        } else {
          token.attrSet('href','#');
          token.attrSet('data-action','unavailable-link');
          token.attrSet('title','这个相对链接未包含在本地课程材料中');
        }
      } catch { token.attrSet('href','#'); }
    }
    return baseLink(tokens, i, options, env, self);
  };

  function parseState() {
    const p = new URLSearchParams(location.hash.slice(1));
    return {
      view: Object.hasOwn(views, p.get('view')) ? p.get('view') : 'matrix',
      axis: axes.has(p.get('axis')) || p.get('axis') === 'foundation' ? p.get('axis') : 'all',
      course: courses.has(p.get('course')) ? p.get('course') : 'all',
      q: (p.get('q') || '').slice(0,200),
      pattern: patterns.has(p.get('pattern')) ? p.get('pattern') : '',
      read: sources.has(p.get('read')) ? p.get('read') : '',
      line: Math.max(0, Math.min(100000, Number(p.get('line')) || 0)),
      route: D.guides.routes.some(r => r.id === p.get('route')) ? p.get('route') : D.guides.routes[0]?.id
    };
  }
  function linkHash(patch) {
    const next = {...state,...patch};
    const p = new URLSearchParams();
    for (const [k,v] of Object.entries(next)) if (v && v !== 'all' && !(k === 'route' && v === D.guides.routes[0]?.id)) p.set(k,String(v));
    return '#' + p.toString();
  }
  function navigate(patch, replace = false) {
    const hash = linkHash(patch);
    if (replace) { history.replaceState(null,'',hash); render(); }
    else if (hash !== location.hash) location.hash = hash;
    else render();
  }
  function sourceButton(id, label, line = 0, klass = 'text-button') {
    return `<button class="${klass}" data-source="${esc(id)}" data-line="${line}">${esc(label)}</button>`;
  }
  function patternButton(id, klass = 'pattern-chip') {
    const p = patterns.get(id);
    return p ? `<button class="${klass}" data-pattern="${esc(id)}">${pad(p.number)} ${esc(p.name)}</button>` : '';
  }
  function courseBadge(id) {
    const c = courses.get(id);
    return `<span class="course-badge ${esc(c.color)}">${esc(c.short)}</span>`;
  }
  function edgesFor(id, filtered = false) {
    return D.links.filter(e => e.pattern === id && (!filtered || state.course === 'all' || sources.get(e.source).course === state.course));
  }
  function countLabel(id) {
    const links = edgesFor(id,true);
    return D.courses.filter(c => c.id !== 'design' && (state.course === 'all' || state.course === c.id)).map(c => {
      const count = new Set(links.filter(e => sources.get(e.source).course === c.id).map(e => e.source)).size;
      return count ? `<span class="count-${esc(c.color)}">${esc(c.short.slice(0,2))} ${count}</span>` : '';
    }).filter(Boolean).join('<span class="count-divider" aria-hidden="true">·</span>') || '骨架原文';
  }
  function queryMatch(text) {
    return state.q.trim().toLowerCase().split(/\s+/).filter(Boolean).every(q => String(text).toLowerCase().includes(q));
  }
  function matches(p) {
    if (state.axis !== 'all' && p.axis !== state.axis) return false;
    const links = edgesFor(p.id,true);
    if (state.course !== 'all' && state.course !== 'design' && !links.length) return false;
    return !state.q || queryMatch([p.name,p.summary,p.question,p.decision,p.artifact,...links.map(e => `${sources.get(e.source).title} ${e.why} ${e.excerpt}`)].join(' '));
  }
  function empty(message = '没有找到符合条件的模式。') {
    return `<div class="empty-state"><span aria-hidden="true">⌕</span><h2>${message}</h2><p>试试更短的关键词，或查看全部课程来源。</p><button class="button primary" data-action="reset">重置筛选</button></div>`;
  }
  function tile(p, variant = null) {
    return `<button class="matrix-node${variant ? ' variant' : ''}" data-pattern="${p.id}" aria-label="${esc(p.name + '，' + (variant ? '循环变体' : topologies.get(p.topology).name) + '，查看课程关联')}"><span class="node-number">${pad(p.number)}${variant ? ' / 变体' : ''}</span><strong>${esc(variant?.label || p.name)}</strong><span class="node-counts">${countLabel(p.id)}</span></button>`;
  }
  function renderMatrix() {
    if (state.axis === 'foundation') return renderLearning();
    const visible = D.patterns.filter(p => p.kind === 'pattern' && matches(p));
    if (!visible.length) return empty();
    const activeAxes = D.axes.filter(a => state.axis === 'all' || a.id === state.axis);
    const cell = (a,t) => visible.flatMap(p => {
      if (p.axis !== a.id) return [];
      return p.topology === t.id ? [tile(p)] : (p.variants || []).filter(v => v.topology === t.id).map(v => tile(p,v));
    }).join('');
    return `<div class="matrix-topline"><span>认知功能 <b>×</b> 执行拓扑</span><span class="legend">${D.courses.map(c => courseBadge(c.id)).join('')}</span></div>
      <div class="matrix-wrap"><table class="matrix-table"><caption class="sr-only">七类认知功能与六种执行拓扑的模式矩阵</caption><thead><tr><th scope="col" class="axis-corner">做什么 ↓<br>怎样组织 →</th>${D.topologies.map(t => `<th scope="col"><button class="topology-head" data-topology="${t.id}"><span class="topology-shape" aria-hidden="true">${t.shape}</span><strong>${t.name}</strong><small>${t.en}</small></button></th>`).join('')}</tr></thead><tbody>${activeAxes.map(a => `<tr><th scope="row"><button class="axis-heading" data-pattern="${a.intro}"><strong>${a.name}</strong><small>${a.verb}</small></button></th>${D.topologies.map(t => `<td>${cell(a,t) || '<span class="empty-cell" aria-hidden="true">—</span><span class="sr-only">未设独立模式</span>'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <div class="matrix-mobile">${activeAxes.map(a => `<section class="mobile-axis"><div class="section-heading"><h2>${a.name}<span>${a.verb}</span></h2>${patternButton(a.intro,'text-button')}</div><div class="mobile-node-grid">${visible.filter(p => p.axis === a.id).map(p => `<div class="mobile-node"><span class="topology-tag">${topologies.get(p.topology).name}</span>${tile(p)}</div>`).join('') || '<p class="muted">当前筛选无匹配模式。</p>'}</div></section>`).join('')}</div>
      <p class="matrix-note">${D.patterns.filter(p => p.kind === 'pattern').length} 个已收录具体模式 · RAG 循环是第 13 讲明确讨论的变体 · 空格不代表待办。<button class="text-button" data-action="about">查看落格依据</button></p>
      <div class="crosscut"><span class="small-kicker">贯穿所有模式</span>${D.guides.crosscutting.map((c,i) => `<button data-crosscut="${i}">${c.name}<span>↗</span></button>`).join('')}</div>
      <section class="foundation-band"><div><div class="small-kicker">先建立共同语言</div><h2>范式、坐标与源码证据</h2></div><div class="foundation-links">${D.patterns.filter(p => p.kind === 'foundation').map(p => patternButton(p.id,'foundation-link')).join('')}</div></section>
      ${renderPending()}`;
  }
  function renderPending() {
    return `<details class="pending-section"><summary>治理模块的收录边界<span>3 个导论中已提及的主题</span></summary><p>以下独立正文尚未收录。先通过已有实战材料阅读，保留补充位置。</p>${D.guides.pending.map(p => `<div class="pending-row"><h3>${esc(p.name)}</h3><div><span class="status-label">${esc(p.status)}</span><p>${esc(p.note)}</p>${p.sources.map(id => sourceButton(id,`${courses.get(sources.get(id).course).short} ${pad(sources.get(id).number)}`)).join(' · ')}</div></div>`).join('')}</details>`;
  }
  function renderLearning() {
    const visible = D.patterns.filter(matches);
    if (!visible.length) return empty();
    const groups = [{id:'foundation',name:'范式觉醒',question:'先建立一套可以选型、讨论与核验的语言。'},...D.axes];
    return `<div class="reading-tip"><span class="tip-number">01 → 02 → 03</span><p>先读骨架定义，再看实战如何实现，最后用排雷案例检查边界。</p></div>${groups.filter(g => visible.some(p => p.axis === g.id)).map(g => `<section class="learning-group"><div class="section-heading"><div><h2>${g.name}</h2><p>${esc(g.question)}</p></div><span class="small-kicker">${visible.filter(p => p.axis === g.id).length} 篇主线</span></div><div class="chapter-list">${visible.filter(p => p.axis === g.id).map(p => `<article class="chapter-row"><span class="chapter-number">${pad(p.number)}</span><div><button class="chapter-title" data-pattern="${p.id}">${esc(p.name)}</button><p>${esc(p.question)}</p></div><span class="chapter-meta">${p.topology ? topologies.get(p.topology).name : p.kind === 'intro' ? '模块导论' : '基础方法'}<small>${countLabel(p.id)}</small></span><button class="icon-button" data-pattern="${p.id}" aria-label="查看${esc(p.name)}的关联">↗</button></article>`).join('')}</div></section>`).join('')}`;
  }
  function renderLibrary() {
    let found = D.sources.filter(s => state.course === 'all' || s.course === state.course);
    if (state.axis !== 'all') found = found.filter(s => D.patterns.some(p => p.source === s.id && p.axis === state.axis) || D.links.some(e => e.source === s.id && patterns.get(e.pattern).axis === state.axis));
    found = found.filter(s => queryMatch(`${s.title} ${s.markdown}`));
    if (!found.length) return empty('没有找到符合条件的文章。');
    return `<p class="library-count">${found.length} 篇文章 · 可以从原文反查它所支撑的设计模式</p>${D.courses.filter(c => found.some(s => s.course === c.id)).map(c => `<section class="library-group"><div class="section-heading"><h2>${courseBadge(c.id)} ${esc(c.name)}</h2><span class="small-kicker">${found.filter(s => s.course === c.id).length} 篇</span></div>${found.filter(s => s.course === c.id).map(s => {
      const related = s.course === 'design' ? D.patterns.filter(p => p.source === s.id).map(p => p.id) : [...new Set(D.links.filter(e => e.source === s.id).map(e => e.pattern))];
      return `<article class="source-row"><div class="source-row-heading"><span class="chapter-number">${pad(s.number)}</span><h3>${esc(s.title.replace(/^\d+[｜|]\s*/,''))}</h3>${sourceButton(s.id,'读原文 ↗',0,'button')}</div><div class="source-related"><span>关联位置</span>${related.map(id => patternButton(id)).join('')}</div></article>`;
    }).join('')}</section>`).join('')}`;
  }
  function renderGuides() {
    const route = D.guides.routes.find(r => r.id === state.route) || D.guides.routes[0];
    return `<div class="route-tabs" aria-label="设计问题">${D.guides.routes.map(r => `<button data-route="${r.id}" aria-pressed="${r.id === route.id}" class="route-tab ${r.id === route.id ? 'selected' : ''}">${r.title}</button>`).join('')}</div>
      <section class="route-workspace"><div class="route-lead"><span class="small-kicker">DESIGN QUESTION</span><h2>${esc(route.question)}</h2><p>${esc(route.case)}</p><div class="route-patterns">${route.patterns.map((id,i) => `${i ? '<span class="route-arrow" aria-hidden="true">→</span>' : ''}${patternButton(id)}`).join('')}</div></div><div class="route-body"><ol class="route-steps">${route.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ol><aside class="route-output"><h3>这次设计要留下什么</h3><p>${esc(route.deliverable)}</p><h3>怎样验证</h3><p>${esc(route.acceptance)}</p><h3>先做到哪一步</h3><p>${esc(route.avoid)}</p><button class="button primary" data-add-route="${route.id}">加入设计卡</button></aside></div><div class="route-sources"><span>串读原文</span>${route.sources.map(id => sourceButton(id,`${courses.get(sources.get(id).course).short} ${pad(sources.get(id).number)}`,0,'source-pill')).join('')}</div></section>
      <section class="tensions"><div class="section-heading"><div><span class="small-kicker">保留分歧，再做取舍</span><h2>三门课不完全一致的地方</h2></div><span class="editor-label">编者综合判断</span></div>${D.guides.tensions.map(t => `<details class="tension"><summary>${esc(t.title)}<span>+</span></summary><div class="tension-body"><div class="tension-comparison"><p>${esc(t.a)}</p><p>${esc(t.b)}</p></div><div class="synthesis"><strong>用于设计时</strong><p>${esc(t.decision)}</p></div><div class="link-row">${t.sources.map(id => sourceButton(id,`${courses.get(sources.get(id).course).short} ${pad(sources.get(id).number)}`)).join('')}${t.patterns.map(id => patternButton(id)).join('')}</div></div></details>`).join('')}</section>`;
  }
  function renderDraft() {
    return `<div class="draft-intro"><p>${esc(D.guides.method.intro)}</p>${sourceButton(D.guides.method.source,'读模式选型卡原文 ↗')}</div><form id="draft-form"><div class="draft-fields"><label>真实任务与用户目标<textarea name="goal" rows="3" placeholder="例如：在不重复执行已完成操作的前提下，恢复一个中断的退款任务。">${esc(draft.goal)}</textarea></label><label>成功标准<textarea name="success" rows="3" placeholder="用外部可检查的结果描述完成。">${esc(draft.success)}</textarea></label><label>不可违反的约束<textarea name="constraints" rows="3" placeholder="权限、预算、数据范围、人工接管条件……">${esc(draft.constraints)}</textarea></label></div><div class="section-heading"><h2>七类功能的需求强度</h2><span class="muted">None / Light / Heavy</span></div><div class="strengths">${D.axes.map(a => `<label><span>${a.name}</span><select name="strength-${a.id}" aria-label="${a.name}需求强度"><option value="">未判断</option>${['None','Light','Heavy'].map(v => `<option ${draft.strengths[a.id] === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label>`).join('')}</div><div class="section-heading"><h2>已选模式 <span>${draft.selected.length}</span></h2><button type="button" class="text-button" data-action="matrix">回地图选模式 ↗</button></div><div class="draft-patterns">${draft.selected.length ? draft.selected.map(id => {
      const p = patterns.get(id);
      return `<article><div class="draft-pattern-head">${patternButton(id,'chapter-title')}<button type="button" class="text-button" data-remove="${id}" aria-label="移除${esc(p.name)}">移除</button></div><p>${esc(p.question)}</p><dl><dt>设计工件</dt><dd>${esc(p.artifact)}</dd><dt>验证问题</dt><dd>${esc(p.test)}</dd></dl></article>`;
    }).join('') : '<p class="draft-empty">在模式详情或设计路线中选择“加入设计卡”，把要采用的机制放在这里。</p>'}</div><label class="draft-notes">本次取舍与下一步验证<textarea name="notes" rows="6" placeholder="哪些能力刻意留空？为什么选这些模式？先验证哪个最关键的失败场景？">${esc(draft.notes)}</textarea></label><div class="draft-actions"><span id="save-status" class="muted">${storageAvailable ? '草稿保存在当前浏览器，可导出留档。' : '浏览器无法持久保存，请导出 Markdown 留档。'}</span><button type="button" class="button primary" data-action="export">导出 Markdown</button></div></form>`;
  }

  function renderDetail() {
    if (!state.pattern) { if (detail.open) detail.close(); return; }
    const p = patterns.get(state.pattern);
    const links = edgesFor(p.id,true);
    const section = p.axis === 'foundation' ? '范式觉醒' : axes.get(p.axis).name;
    el('detail-content').innerHTML = `<header class="dialog-bar"><span>${section}${p.topology ? ' / '+topologies.get(p.topology).name : ''}</span><button class="icon-button" data-action="close-detail" aria-label="关闭模式详情">×</button></header><div class="detail-body"><div class="detail-eyebrow"><span class="chapter-number">${pad(p.number)}</span><span>设计模式之美 · ${p.kind === 'pattern' ? '具体模式' : p.kind === 'intro' ? '模块导论' : '基础方法'}</span></div><h2 id="detail-title">${esc(p.name)}</h2><p class="detail-question">${esc(p.question)}</p><div class="detail-tools">${sourceButton(p.source,'读骨架原文 ↗',0,'button primary')}<button class="button" data-save="${p.id}" aria-pressed="${draft.selected.includes(p.id)}">${draft.selected.includes(p.id) ? '已加入设计卡 ✓' : '加入设计卡'}</button></div><section class="core-summary"><div class="section-heading"><h3>核心判断</h3><span class="editor-label">编者归纳</span></div><p>${esc(p.summary)}</p><dl><dt>做设计时</dt><dd>${esc(p.decision)}</dd><dt>留下的工件</dt><dd>${esc(p.artifact)}</dd><dt>验收这一点</dt><dd>${esc(p.test)}</dd></dl>${p.coordinateAnchor ? `<p class="coordinate-proof">主坐标来自课程正文 · ${sourceButton(p.coordinateSource || p.source,'查看落格依据',p.coordinateLine)}</p>` : ''}${(p.variants || []).map(v => `<p class="variant-note">${esc(v.note)}</p>`).join('')}</section><section class="evidence-section"><div class="section-heading"><h3>把抽象落到具体</h3><span class="muted">${links.length} 处关联</span></div><p class="section-intro">以下关联与用法由本地图整理；引文保留原文措辞。</p>${D.courses.filter(c => c.id !== 'design').map(c => {
      const linked = links.filter(e => sources.get(e.source).course === c.id);
      if (!linked.length) return '';
      return `<div class="evidence-course-heading">${courseBadge(c.id)}<span>${c.role}</span></div>${linked.map(e => {
        const s = sources.get(e.source);
        return `<article class="evidence-card"><div class="evidence-meta"><span>${pad(s.number)} · ${esc(e.role)}</span><span>原文 L${e.line}</span></div><h4>${esc(s.title.replace(/^\d+[｜|]\s*/,''))}</h4><p>${esc(e.why)}</p><details class="quote-details"><summary>查看原文摘录</summary><blockquote>${esc(e.excerpt)}</blockquote></details><div class="evidence-actions">${sourceButton(s.id,'读对应段落 ↗',e.line)}${sourceButton(s.id,'读全文')}</div></article>`;
      }).join('')}`;
    }).join('') || '<p class="muted">当前来源筛选下没有关联。切换为全部来源可查看已整理材料。</p>'}</section><section class="related-patterns"><h3>顺着这条线继续</h3><div>${p.related.map(id => patternButton(id)).join('')}</div></section></div>`;
    if (!detail.open) detail.showModal();
    detail.scrollTop = 0;
  }
  function renderMarkdown(source) {
    const tokens = md.parse(source.markdown,{source});
    const used = new Set();
    for (const token of tokens) {
      if (token.map && token.block && token.type !== 'inline' && token.nesting !== -1) {
        const line = token.map[0] + source.lineOffset + 1;
        if (!used.has(line)) {
          token.attrSet('id',`L${line}`);
          token.attrSet('data-line',String(line));
          token.attrSet('data-end-line',String(token.map[1] + source.lineOffset));
          used.add(line);
        }
      }
    }
    return md.renderer.render(tokens,md.options,{source});
  }
  function renderReader() {
    if (!state.read) { if (reader.open) reader.close(); return; }
    const s = sources.get(state.read);
    const relatedEdges = D.links.filter(e => e.source === s.id);
    const relatedIds = s.course === 'design' ? D.patterns.filter(p => p.source === s.id).map(p => p.id) : [...new Set(relatedEdges.map(e => e.pattern))];
    el('reader-content').innerHTML = `<header class="reader-bar"><div>${courseBadge(s.course)}<span>${pad(s.number)} / 原文阅读</span></div><div><a class="button" href="${esc(s.href)}" target="_blank" rel="noopener">Markdown 原文件 ↗</a><button class="icon-button" data-action="close-reader" aria-label="关闭原文阅读">×</button></div></header><div class="reader-grid"><aside class="reader-aside"><div class="small-kicker">这篇文章连接到</div><div class="reader-patterns">${relatedIds.map(id => patternButton(id)).join('')}</div>${relatedEdges.length ? `<h3>关联段落</h3><nav>${relatedEdges.map(e => `<button data-source="${s.id}" data-line="${e.line}" class="reader-jump"><span>${esc(patterns.get(e.pattern).name)}</span><small>${esc(e.role)} · L${e.line}</small></button>`).join('')}</nav>` : '<p>骨架定义与跨课程关联，可从上方模式入口查看。</p>'}<p class="reader-note">按本地 Markdown 呈现。元数据不参与正文展示；未收录原文插图。</p></aside><div class="reader-reading"><h2 id="reader-title" class="sr-only">${esc(s.title)}</h2><div id="reader-position" class="reader-position">${state.line ? '已定位关联段落 · 原文件第 '+state.line+' 行' : '课程原文 · 阅读后可返回模式继续串读'}</div><article id="markdown-body" class="markdown-body">${renderMarkdown(s)}</article></div></div>`;
    if (!reader.open) reader.showModal();
    reader.scrollTop = 0;
    if (state.line) {
      requestAnimationFrame(() => {
        const blocks = [...reader.querySelectorAll('[data-line]')];
        const candidates = blocks.filter(b => Number(b.getAttribute('data-line')) <= state.line && Number(b.getAttribute('data-end-line')) >= state.line);
        const best = candidates.sort((a,b) => (Number(a.getAttribute('data-end-line')) - Number(a.getAttribute('data-line'))) - (Number(b.getAttribute('data-end-line')) - Number(b.getAttribute('data-line'))))[0] || blocks.filter(b => Number(b.getAttribute('data-line')) <= state.line).at(-1);
        if (best) { best.classList.add('source-highlight'); best.scrollIntoView({block:'center',behavior:'instant'}); }
      });
    }
  }
  function renderAbout(extra = '') {
    const skip = D.excluded.filter(s => s.kind !== 'metadata');
    const metadata = D.excluded.filter(s => s.kind === 'metadata');
    el('about-content').innerHTML = `<header class="dialog-bar"><h2 id="about-title">收录说明与扩展</h2><button class="icon-button" data-action="close-about" aria-label="关闭说明">×</button></header><div class="about-body">${extra}<h3>本次收录</h3><div class="coverage-table">${D.courses.map(c => `<div><span>${esc(c.name)}</span><strong>${D.sources.filter(s => s.course === c.id).length} 篇</strong></div>`).join('')}</div><ul>${D.guides.scopeNotes.map(n => `<li>${esc(n)}</li>`).join('')}</ul><h3>继续加入新课程</h3><p>课程、模式、关联和设计路线分别存放。新增课程登记后，可把任意文章的多个段落接入现有模式；无需改动网页布局。</p><ol><li>在 <code>data/courses.json</code> 登记课程目录和正式正文范围。</li><li>在 <code>data/links.json</code> 填写模式、关联理由和一段准确的原文锚点。</li><li>运行 <code>python3 scripts/build.py</code> 与 <code>python3 scripts/validate.py</code>，检查文章覆盖、原文锚点和失效引用。</li></ol><p>具体字段及示例见同目录的 <a href="README.md" target="_blank" rel="noopener">README</a>。原文仍由 Markdown 管理，网页数据由脚本重新生成。</p><details><summary>未纳入主线的 ${skip.length} 篇附属内容</summary><ul>${skip.map(s => `<li><strong>${esc(courses.get(s.course).short)}</strong> · ${esc(s.title)}</li>`).join('')}</ul></details><p class="muted">另排除 ${metadata.length} 份采集更新记录。没有删除任何原文。</p></div>`;
    if (!about.open) about.showModal();
    about.scrollTop = 0;
  }
  function render() {
    const previous = state;
    state = parseState();
    const [short,title,description] = views[state.view];
    el('view-title').textContent = title;
    el('view-description').textContent = description;
    el('breadcrumb').textContent = '知识地图 / '+short;
    el('headline-stat').innerHTML = state.view === 'matrix' ? `<strong>${D.patterns.length}<span>篇主线</span></strong><div>${D.sources.length - D.patterns.length} 篇实战 · ${D.links.length} 处关联</div>` : '';
    el('primary-nav').innerHTML = Object.entries(views).filter(([id]) => id !== 'draft').map(([id,[name]],i) => `<a href="${linkHash({view:id,pattern:'',read:'',line:0})}" aria-current="${state.view === id ? 'page' : 'false'}"><span class="nav-index">0${i+1}</span>${name}</a>`).join('');
    el('axis-nav').innerHTML = [{id:'all',name:'全部认知功能'},{id:'foundation',name:'范式觉醒'},...D.axes].map(a => `<button data-axis="${a.id}" class="${state.axis === a.id ? 'active' : ''}" aria-pressed="${state.axis === a.id}"><span>${a.name}</span><small>${a.id === 'all' ? D.patterns.length : D.patterns.filter(p => p.axis === a.id).length}</small></button>`).join('');
    search.value = state.q;
    filter.value = state.course;
    el('toolbar').hidden = ['guides','draft'].includes(state.view);
    el('clear-filter').hidden = !state.q && state.axis === 'all' && state.course === 'all';
    const notices = [];
    if (state.axis !== 'all') notices.push(state.axis === 'foundation' ? '范式觉醒' : axes.get(state.axis).name);
    if (state.course !== 'all') notices.push(courses.get(state.course).short);
    if (state.q) notices.push(`“${state.q}”`);
    el('filter-state').textContent = !['guides','draft'].includes(state.view) && notices.length ? `正在查看：${notices.join(' / ')} · ${state.view === 'library' ? '原文全文检索' : '模式与关联摘要检索'}` : '';
    // Preserve the invoking control while opening/closing a modal so native
    // dialog focus restoration and keyboard navigation continue to work.
    const changedMain = !previous || ['view','axis','course','q','route'].some(key => previous[key] !== state[key]) || state.view === 'draft';
    if (changedMain) CONTENT.innerHTML = ({matrix:renderMatrix,learning:renderLearning,guides:renderGuides,library:renderLibrary,draft:renderDraft}[state.view])();
    updateSaved();
    if (!previous || previous.pattern !== state.pattern || previous.course !== state.course) renderDetail();
    if (!previous || previous.read !== state.read || previous.line !== state.line) renderReader();
    if (previous && previous.view !== state.view) window.scrollTo({top:0,behavior:'instant'});
    document.title = `${state.read ? sources.get(state.read).title : state.pattern ? patterns.get(state.pattern).name : title} · Agent 知识地图`;
    el('app').classList.remove('nav-open');
    el('menu-toggle').setAttribute('aria-expanded','false');
  }
  function saveDraft() {
    try { localStorage.setItem(STORE_KEY,JSON.stringify(draft)); storageAvailable = true; }
    catch { storageAvailable = false; }
    if (el('save-status')) el('save-status').textContent = storageAvailable ? '已保存在当前浏览器。' : '浏览器无法持久保存，请导出 Markdown 留档。';
    updateSaved();
  }
  function updateSaved() {
    el('draft-count').textContent = String(draft.selected.length);
    document.querySelectorAll('[data-save]').forEach(b => {
      const saved = draft.selected.includes(b.getAttribute('data-save'));
      b.textContent = saved ? '已加入设计卡 ✓' : '加入设计卡';
      b.setAttribute('aria-pressed',String(saved));
    });
  }
  function showNotice(message) {
    el('notice').textContent = message;
    el('notice').hidden = false;
    setTimeout(() => { el('notice').hidden = true; },5000);
  }
  function exportDraft() {
    const lines = ['# Agent 设计卡','',`## 真实任务\n\n${draft.goal || '待填写'}`,`\n## 成功标准\n\n${draft.success || '待填写'}`,`\n## 硬约束\n\n${draft.constraints || '待填写'}`,'\n## 需求强度','',...D.axes.map(a => `- ${a.name}：${draft.strengths[a.id] || '未判断'}`),'\n## 已选模式',''];
    for (const id of draft.selected) {
      const p = patterns.get(id);
      const s = sources.get(p.source);
      lines.push(`### ${pad(p.number)} ${p.name}`,'',`设计问题：${p.question}`,'',`取舍建议（知识地图归纳）：${p.decision}`,'',`工件：${p.artifact}`,'',`验证：${p.test}`,'',`骨架原文（仓库相对路径）：\`${s.path}\``,'','实战关联：','');
      for (const edge of edgesFor(id)) lines.push(`- ${sources.get(edge.source).title}，L${edge.line}：${edge.why} 原文：\`${sources.get(edge.source).path}\``);
      lines.push('');
    }
    lines.push('## 本次取舍与下一步验证','',draft.notes || '待填写','','---',`本卡由 ${D.courses.length} 门课程的知识地图生成。引用路径相对于 Babel Agent OS 仓库根目录；建议不代表功能已实现或通过验收。`);
    const url = URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/markdown;charset=utf-8'}));
    const a = document.createElement('a'); a.href = url; a.download = 'Agent-设计卡.md'; a.click();
    setTimeout(() => URL.revokeObjectURL(url),1000);
  }
  document.addEventListener('click',event => {
    const target = event.target instanceof Element ? event.target.closest('button,a') : null;
    if (!target) return;
    const d = /** @type {HTMLElement} */ (target).dataset;
    if (d.pattern) { event.preventDefault(); navigate({pattern:d.pattern,read:'',line:0}); }
    else if (d.source) { event.preventDefault(); navigate({read:d.source,line:Number(d.line)||0}); }
    else if (d.axis) navigate({axis:d.axis,view:state.view === 'learning' || state.view === 'library' ? state.view : 'matrix',pattern:'',read:''});
    else if (d.route) navigate({route:d.route});
    else if (d.save) {
      draft.selected = draft.selected.includes(d.save) ? draft.selected.filter(id => id !== d.save) : [...draft.selected,d.save];
      saveDraft();
    } else if (d.remove) { draft.selected = draft.selected.filter(id => id !== d.remove); saveDraft(); CONTENT.innerHTML = renderDraft(); }
    else if (d.addRoute) {
      const route = D.guides.routes.find(r => r.id === d.addRoute);
      draft.selected = [...new Set([...draft.selected,...route.patterns])];
      saveDraft(); navigate({view:'draft',pattern:'',read:''});
    } else if (d.topology) {
      const t = topologies.get(d.topology);
      renderAbout(`<section class="topology-explanation"><h3>${esc(t.name)} / ${t.en}</h3><p>${esc(t.risk)}</p><p><strong>设计控制：</strong>${esc(t.control)}</p></section>`);
    } else if (d.crosscut !== undefined) {
      const c = D.guides.crosscutting[Number(d.crosscut)];
      renderAbout(`<section class="topology-explanation"><h3>${esc(c.name)}</h3><p>${esc(c.note)}</p><div class="link-row">${c.sources.map(id => sourceButton(id,`${courses.get(sources.get(id).course).short} ${pad(sources.get(id).number)}`)).join('')}</div></section>`);
    } else if (d.action) {
      switch (d.action) {
        case 'reset': navigate({q:'',axis:'all',course:'all'}); break;
        case 'about': renderAbout(); break;
        case 'close-about': about.close(); break;
        case 'close-detail': navigate({pattern:''}); break;
        case 'close-reader': navigate({read:'',line:0}); break;
        case 'draft': navigate({view:'draft',pattern:'',read:''}); break;
        case 'matrix': navigate({view:'matrix',pattern:'',read:'',axis:'all',q:'',course:'all'}); break;
        case 'export': exportDraft(); break;
        case 'unavailable-link': event.preventDefault(); showNotice('这个相对链接未包含在本地课程材料中，请查看 Markdown 原文件。'); break;
      }
    }
    if ((d.source || d.pattern) && about.open) about.close();
  });
  let searchTimer;
  search.addEventListener('input',() => { clearTimeout(searchTimer); searchTimer = setTimeout(() => navigate({q:search.value},true),160); });
  filter.addEventListener('change',() => navigate({course:filter.value}));
  el('clear-filter').addEventListener('click',() => navigate({q:'',axis:'all',course:'all'}));
  el('menu-toggle').addEventListener('click',() => {
    const opened = el('app').classList.toggle('nav-open'); el('menu-toggle').setAttribute('aria-expanded',String(opened));
  });
  document.addEventListener('input',event => {
    const t = event.target;
    if (!(t instanceof HTMLTextAreaElement || t instanceof HTMLSelectElement) || !t.closest('#draft-form')) return;
    if (t.name.startsWith('strength-')) draft.strengths[t.name.slice(9)] = t.value;
    else if (['goal','success','constraints','notes'].includes(t.name)) draft[t.name] = t.value;
    saveDraft();
  });
  document.addEventListener('submit',e => { if (e.target instanceof Element && e.target.id === 'draft-form') e.preventDefault(); });
  document.addEventListener('keydown',event => {
    if ((event.key === '/' || ((event.metaKey || event.ctrlKey) && event.key === 'k')) && !['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName) && !detail.open && !reader.open && !about.open && !el('toolbar').hidden) {
      event.preventDefault(); search.focus();
    }
  });
  for (const dialog of [detail,reader,about]) {
    dialog.addEventListener('cancel',event => {
      event.preventDefault();
      if (dialog === reader) navigate({read:'',line:0});
      else if (dialog === detail) navigate({pattern:''});
      else dialog.close();
    });
    dialog.addEventListener('click',event => {
      if (event.target !== dialog) return;
      const r = dialog.getBoundingClientRect();
      if (event.clientX >= r.left && event.clientX <= r.right && event.clientY >= r.top && event.clientY <= r.bottom) return;
      if (dialog === reader) navigate({read:'',line:0});
      else if (dialog === detail) navigate({pattern:''});
      else dialog.close();
    });
  }
  filter.innerHTML = '<option value="all">全部课程来源</option>'+D.courses.map(c => `<option value="${c.id}">${esc(c.short)}</option>`).join('');
  window.addEventListener('hashchange',render);
  render();
})();
