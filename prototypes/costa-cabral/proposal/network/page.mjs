import {mountCorridor} from './corridor.mjs';
function byId(id) {
  const element = document.getElementById(id);
  if (!element) throw new Error(`Missing network page element ${id}`);
  return element;
}
const language = /** @type {HTMLSelectElement} */ (byId('language'));
const search = /** @type {HTMLInputElement} */ (byId('search'));
const copy = {
  en: {
    title: 'Proposals for the STCP network', description: 'Bus timetables, line proposals and changes that need to work together.',
    'language-label': 'Language', 'line-title': 'Bus lines', 'search-label': 'Find a line or destination',
    'route-col': 'Line', 'journey-col': 'Trips', 'study-col': 'Proposal', 'master-title': 'Joint simulation', 'jump-master': 'View the joint simulation',
    download: 'Download the simulation plan', source: 'STCP GTFS source', review: 'Read the proposal',
    needs_study: 'Study pending', geometry_draft: 'Route mapped', needs_revision: 'Proposal needs revision',
    locally_passing: 'Passed line tests', loadError: 'The network data could not be loaded. Reload to try again.',
    jointPending: 'A full-network simulation is pending. Early buses wait until the scheduled departure at each stop where they continue. Up to one minute late is allowed.',
    roster: (n, date) => `${n} bus lines · Service day ${date}`,
    matching: (n, total) => `${n} of ${total} lines`, mapped: (n, shared, other) => `${n} mapped trips · ${shared} road edges shared with line ${other}`,
    peak: (n, total) => `${n}/${total} wider rush-hour checks passed`,
    screening: (lines, change, split) => `Bus-only screening${change ? ` · ${change}` : ''}. Late checks by line ${lines}.${split ? ` Provisional berths at ${split}.` : ''}`,
    past: 'earlier plan',
    missing: n => `${n} lines still need a locally passing study.`, collision: (label, a, b) => `${label} has conflicting changes ${a} and ${b}.`,
  },
  pt: {
    title: 'Propostas para a rede STCP', description: 'Horários, propostas por linha e alterações que precisam de funcionar em conjunto.',
    'language-label': 'Idioma', 'line-title': 'Linhas de autocarro', 'search-label': 'Procurar linha ou destino',
    'route-col': 'Linha', 'journey-col': 'Viagens', 'study-col': 'Proposta', 'master-title': 'Simulação conjunta', 'jump-master': 'Ver a simulação conjunta',
    download: 'Descarregar o plano de simulação', source: 'Fonte GTFS da STCP', review: 'Ler a proposta',
    needs_study: 'Estudo pendente', geometry_draft: 'Percurso mapeado', needs_revision: 'Proposta por rever',
    locally_passing: 'Testes da linha aprovados', loadError: 'Não foi possível carregar a rede. Atualize a página para tentar novamente.',
    jointPending: 'Falta simular toda a rede em conjunto. Quando chegam cedo a uma paragem onde prosseguem viagem, os autocarros esperam pela hora de partida prevista. Admite-se até um minuto de atraso.',
    roster: (n, date) => `${n} linhas de autocarro · Dia de serviço ${date}`,
    matching: (n, total) => `${n} de ${total} linhas`, mapped: (n, shared, other) => `${n} viagens mapeadas · ${shared} troços em comum com a linha ${other}`,
    peak: (n, total) => `${n}/${total} verificações cumpridas nos períodos de ponta`,
    screening: (lines, change, split) => `Teste só com autocarros${change ? ` · ${change}` : ''}. Atrasos por linha ${lines}.${split ? ` Locais de paragem provisórios em ${split}.` : ''}`,
    past: 'plano anterior',
    missing: n => `${n} linhas ainda precisam de um estudo aprovado.`, collision: (label, a, b) => `${label} tem duas alterações incompatíveis (${a} e ${b}).`,
  },
};

let portfolio;
const normalise = value => value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
/** @template {keyof HTMLElementTagNameMap} Tag @param {Tag} tag @param {string} value */
const node = (tag, value) => Object.assign(document.createElement(tag), {textContent: value});

function renderLines(text) {
  const query = normalise(search.value.trim());
  const matches = portfolio.lines.filter(line => normalise([line.id, ...line.names].join(' ')).includes(query));
  byId('matches').textContent = text.matching(matches.length, portfolio.lines.length);
  byId('routes').replaceChildren(...matches.map(line => {
    const row = document.createElement('tr');
    const name = row.insertCell();
    const official = node('a', line.id);
    official.href = `https://stcp.pt/${language.value === 'en' ? 'en/lines' : 'pt/linhas'}/${encodeURIComponent(line.id)}`;
    name.append(official, node('span', line.names.join(' · ')));
    row.insertCell().textContent = line.scheduled_trips ?? '—';
    const study = row.insertCell();
    study.className = 'study';
    study.append(node('strong', text[line.status]));
    if (line.preparation) study.append(node('span', text.mapped(line.preparation.mapped_trips,
      line.preparation.shared_road_edges, line.preparation.shared_with)));
    if (line.review) {
      study.append(node('span', text.peak(line.review.wider_peak_on_time, line.review.wider_peak_checks)));
      const link = node('a', text.review);
      link.href = line.report;
      study.append(link);
    }
    if (line.shared_changes?.length) {
      const titles = line.shared_changes.map(id => portfolio.master.changes.find(change => change.id === id).asset_reference.label);
      study.append(node('span', titles.join(' · ')));
    }
    const conflicts = portfolio.master.conflicts.filter(c => c.lines.includes(line.id));
    for (const c of conflicts) study.append(node('strong', text.collision(c.asset, ...c.changes)));
    if (line.corridor_current !== undefined) {
      const link = node('a', language.value === 'pt' ? 'Resultados do teste conjunto' : 'Joint test results');
      link.href = '#corridor';
      study.append(link);
    }
    return row;
  }));
}

function render() {
  const lang = language.value;
  const text = copy[lang];
  document.documentElement.lang = lang;
  document.title = `Invicta · ${text.title}`;
  for (const [id, label] of Object.entries(text)) {
    const element = document.getElementById(id);
    if (element && typeof label === 'string') element.textContent = label;
  }
  if (!portfolio) {
    byId('status').textContent = text.loadError;
    return;
  }
  const master = portfolio.master;
  byId('status').textContent = text.roster(portfolio.lines.length, portfolio.source.service_date);
  byId('master-status').textContent = `${text.jointPending} ${text.missing(master.missing_line_evidence.length)}`;
  byId('screenings').replaceChildren(...portfolio.joint_screenings.map(screening => node('li', text.screening(
    Object.entries(screening.lines).map(([line, metrics]) => `${line} (${metrics.late_checks})`).join(', '),
    screening.matches_current_plan ? master.changes.find(change => change.id === screening.change)?.asset_reference.label : text.past,
    screening.unverified_terminal_splits.join(', ')))));
  byId('changes').replaceChildren(...master.changes.map(change =>
    node('li', `${change.asset_reference.label} · ${change.lines.join(', ')}${change.historical ? ' · ' + text.past : ''}`)));
  const labels = new Map(master.changes.map(change => [change.asset, change.asset_reference.label]));
  byId('conflicts').replaceChildren(...master.conflicts.map(({asset, changes}) =>
    node('li', text.collision(labels.get(asset), ...changes))));
  mountCorridor(byId('corridor'), portfolio, lang, './');
  renderLines(text);
}

language.value = new URLSearchParams(location.search).get('lang') === 'en' ? 'en' : 'pt';
language.addEventListener('change', render);
search.addEventListener('input', () => { if (portfolio) renderLines(copy[language.value]); });
try {
  const response = await fetch('portfolio.json');
  if (!response.ok) throw new Error('Portfolio unavailable');
  portfolio = await response.json();
  if (portfolio.schema !== 'invicta.stcp-portfolio.v1') portfolio = undefined;
} catch {
  portfolio = undefined;
}
render();
