import {words} from './article-copy.mjs';
import {policyCopy, references} from './policy-copy.mjs';
import {mountMap} from './article-map.mjs';
import {mountTrafficEvidence} from './traffic-data.mjs';

const url = new URL(location.href);
const lang = url.searchParams.get('lang') === 'en' ? 'en' : 'pt';
const text = words[lang];
const policy = policyCopy[lang];
const num = new Intl.NumberFormat(lang === 'pt' ? 'pt-PT' : 'en-GB');
const $ = id => document.getElementById(id);
const archive = `technical.html?lang=${lang}&dimension=2d#replay`;
const evidenceRoot = 'traffic/full-transit/';
const sourceRoot = 'https://github.com/Cabeda/invicta/tree/codex/invicta-701-report';

function mapArticle() {
  return `<figure class="map" aria-labelledby="map-title">
    <div class="map-tools">
      <div class="buttons" role="group" aria-label="${text.metric}">
        <button type="button" data-metric="late">${text.lateMode}</button>
        <button type="button" data-metric="wait">${text.waitMode}</button>
      </div>
      <div class="buttons" role="group" aria-label="${text.overview}">
        <button type="button" data-view="whole">${text.whole}</button>
        <button type="button" data-view="areosa">${text.areosa}</button>
      </div>
    </div>
    <div class="map-image">
      <canvas role="img" aria-label="${text.mapDescription}"></canvas>
      <div data-pins></div>
      <span class="north" aria-hidden="true">↑ N</span>
      <span data-scale aria-hidden="true"></span>
      <a class="credit" href="https://www.openstreetmap.org/copyright">${text.mapOsm}</a>
    </div>
    <div class="map-key">
      <span class="map-legend"><i></i><span data-map-legend></span></span>
      <div class="buttons" data-scenario-group role="group" aria-label="${text.run}">
        <button type="button" data-run="baseline">${text.baseline}</button>
        <button type="button" data-run="candidate">${text.candidate}</button>
      </div>
    </div>
    <div class="map-detail">
      <div aria-live="polite"><strong data-stop-name></strong><p data-stop-text></p></div>
      <label>${text.mapStop}<select></select></label>
    </div>
    <figcaption>${text.mapSource}</figcaption>
  </figure>`;
}

function bars(title, unit, rows, series, limit) {
  return `<figure class="chart">
    <h3>${title}</h3>
    <p class="chart-unit">${unit}</p>
    <ul class="chart-key" aria-hidden="true">${series.map((label, i) => `<li><i class="series-${i}"></i>${label}</li>`).join('')}</ul>
    <div class="chart-rows">${rows.map(([label, ...values]) => `<div class="chart-row"><div class="chart-name">${label}</div>
      <div class="chart-bars">${values.map((value, i) => `<div class="bar-row"><span class="bar series-${i}" style="width:${value / limit * 100}%" aria-hidden="true"></span>
        <span class="value"><span class="sr-only">${series[i]} </span>${num.format(value)}</span></div>`).join('')}</div>
    </div>`).join('')}</div>
  </figure>`;
}

function waits(holding) {
  const values = ['AFEI2', 'ARSM2', 'MPL7'].map(id => holding.sites[id]);
  return `<figure class="wait-table"><figcaption>${text.sites}</figcaption>
    <dl>${['AFEI2', 'ARSM2', 'MPL7'].map((id, index) => `<div>
      <dt>${text.locations[id]} <small>${id}</small></dt><dd>${num.format(values[index])}</dd>
    </div>`).join('')}</dl></figure>`;
}

function table(baseline, options) {
  const keys = ['shared-feira', 'shared-mercado', 'shared-marques', 'shared-feira-marques'];
  const rows = [[text.baseline, baseline], ...keys.map((key, index) => [text.options[index], options[key]])];
  return `<div class="table-scroll" tabindex="0" role="region" aria-label="${text.scenarioTitle}">
    <table><thead><tr>${text.cols.map(title => `<th scope="col">${title}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(([name, row]) => `<tr><th scope="row">${name}</th>
      <td>${row.late}</td><td>${row.peak_late}</td><td>${row.network_late}</td><td>${row.collisions}</td></tr>`).join('')}
    </tbody></table></div>`;
}

function review(baseline, options) {
  return `<section class="story-section review" id="evidence" aria-labelledby="review-title">
    <div class="prose"><h2 id="review-title">${text.reviewTitle}</h2><p>${text.reviewText}</p></div>
    <ul class="downloads">
      <li><a href="stop-audit.csv" download>${policy.auditDownload}</a></li>
      <li><a href="timetable-checks.csv" download>${text.checks}</a></li>
      <li><a href="${evidenceRoot}early-holds.json" download>${text.raw}</a></li>
      <li><a href="article-data.json" download>${text.mapData}</a></li>
    </ul>
    <details><summary>${text.method}</summary>
      <div class="detail-body"><p>${text.methodText}</p><a href="${evidenceRoot}holding.md">${text.sourceList[4]}</a></div>
    </details>
    <details><summary>${text.scenarioTitle}</summary>${table(baseline, options)}</details>
    <details><summary>${text.inputs}</summary>
      <div class="detail-body" id="review-inputs">
        <p data-traffic-finding hidden></p>
        <label for="review-counts">${lang === 'pt' ? 'Fornecer novas contagens (CSV)' : 'Provide new traffic counts (CSV)'}</label>
        <input id="review-counts" type="file" accept=".csv,text/csv" aria-describedby="traffic-local">
        <p id="traffic-local">${lang === 'pt' ? 'O ficheiro é validado neste dispositivo. Para testar os novos dados, descarregue o CSV validado e execute de novo a simulação.' : 'The file is checked on this device. Download the validated CSV to use it in a new simulation.'}</p>
        <p data-traffic-status role="status"></p>
        <button type="button" data-traffic-export disabled>${lang === 'pt' ? 'Descarregar CSV validado' : 'Download validated CSV'}</button>
        <ul>${['traffic/traffic-counts.csv', 'traffic/areosa/sources.md', evidenceRoot + 'berths.json',
          evidenceRoot + 'report.md'].map((href, i) => `<li><a href="${href}">${text.sourceList[i]}</a></li>`).join('')}
          <li><a href="${sourceRoot}">${text.reviewCode}</a></li>
        </ul>
      </div>
    </details>
    <details><summary>${text.replayTitle}</summary>
      <div class="detail-body"><p>${text.replayText}</p><a href="${archive}">${text.replay}</a></div>
    </details>
  </section>`;
}


const duration = seconds => `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
const clock = seconds => new Date((seconds % 86400) * 1000).toISOString().slice(11, 19);

function observedEvidence(observed) {
  const {lateness_low, lateness_high} = observed.example;
  return `<aside class="field-note">
    <h3>${policy.fieldTitle}</h3>
    <p>${policy.field(duration(lateness_low), duration(lateness_high), observed.passages, observed.trips)}</p>
    <a class="source-note" href="../701-observations.json">${policy.fieldSource}</a>
  </aside>`;
}

function timetableRule() {
  return `<div class="prose rule-text">
    <h3>${policy.goalTitle}</h3><p>${policy.goal}</p>
  </div><dl class="stats rule-list">
    ${policy.goals.map((goal, i) => `<div><dt>${goal}</dt><dd>${policy.goalWindows[i]}</dd></div>`).join('')}
  </dl>`;
}

function bunching(earlier, feira) {
  const example = earlier.headways.example;
  if (!example) return '';
  const first = Math.min(example.first_scheduled, example.first_arrival, example.following_arrival);
  const last = Math.max(example.following_scheduled, example.first_arrival, example.following_arrival);
  const position = time => 5 + (time - first) / (last - first) * 90;
  const rows = [[policy.scheduled, example.first_scheduled, example.following_scheduled],
    [policy.simulated, example.first_arrival, example.following_arrival]];
  return `<figure class="pair-figure">
    <h3>${policy.bunchTitle(example.actual_gap)}</h3>
    <p>${policy.bunch(example.planned_gap / 60, example.actual_gap)}</p>
    <div class="pair-timeline">
      ${rows.map(([label, a, b], i) => `<div class="pair-row">
        <strong>${label}</strong>
        <div class="pair-track" aria-hidden="true">
          <span class="series-${i}" style="left:${position(a)}%"></span>
          <span class="series-${i}" style="left:${position(b)}%"></span>
        </div>
        <span>${clock(a)} · ${clock(b)}</span>
      </div>`).join('')}
    </div>
    <figcaption>${policy.bunchExplanation} ${policy.bunchCounts(earlier.headways.near_together_pairs,
      num.format(earlier.headways.checked_pairs), feira.headways.near_together_pairs, num.format(feira.headways.checked_pairs))}</figcaption>
  </figure>`;
}

function delayEvidence(data) {
  const {timing_points: prior, baseline, candidate} = data.stop_audit;
  const [old, held, feira, all] = [prior.on_time, baseline.on_time, candidate.on_time, prior.calls].map(num.format);
  const bins = ['late_arrival_1to3', 'late_arrival_3to15', 'late_arrival_15plus'];
  const values = bins.map((key, i) => [policy.lateBands[i], prior[key], candidate[key]]);
  return `<div class="prose after-figure">
    <h3>${policy.onTimeTitle}</h3><p>${policy.onTime(old, held, feira, all)}</p>
    <p>${policy.early(num.format(prior.early_departures), num.format(prior.early_passes))}</p>
  </div>
  ${bars(policy.lateTitle, policy.lateLegend, values, [policy.timingPoints, policy.feira],
    Math.ceil(Math.max(...values.flatMap(row => row.slice(1))) / 50) * 50)}
  ${bunching(prior, candidate)}`;
}

function toolbox(spacing) {
  const towardCodiceira = spacing['0'], towardBolhao = spacing['1'];
  const first = towardCodiceira.examples[0];
  const proper = value => value.toLocaleLowerCase(lang).replace(/(^|\s)\p{L}/gu, part => part.toLocaleUpperCase(lang));
  return `<section class="story-section" id="options" aria-labelledby="options-title">
    <div class="prose">
      <h2 id="options-title">${policy.toolboxTitle}</h2>
      <p>${policy.spacing(towardCodiceira.under_300, towardCodiceira.total, towardBolhao.under_300, towardBolhao.total)}</p>
      <p>${policy.spacingExample(proper(first.from_name).replace('B.v.', 'B.V.'), proper(first.to_name), Math.round(first.minimum_metres))}</p>
      <p>${policy.spacingSource}</p>
      <p class="source-note"><a href="${references.london}">${policy.spacingLinks[0]}</a> ·
        <a href="${references.france}">${policy.spacingLinks[1]}</a></p>
    </div>
    <dl class="toolbox">${policy.toolbox.map(([name, status, measure]) =>
      `<div><dt>${name}</dt><dd><strong>${status}</strong><p>${measure}</p></dd></div>`).join('')}</dl>
    <a href="stop-spacing.csv" download>${policy.spacingDownload}</a>
  </section>`;
}

function europeanResearch() {
  return `<section class="story-section research" aria-labelledby="research-title">
    <div class="prose"><h2 id="research-title">${policy.researchTitle}</h2>
      <ul>${policy.research.map(([place, claim, source, citation]) =>
        `<li><strong>${place}</strong> ${claim}
          <div class="source-note"><a href="${references[citation]}">${source}</a>
          ${citation === 'netherlands' ? ` · <a href="${references.hague}">${lang === 'pt' ? 'Comparação de Haia' : 'Hague tram comparison'}</a>` : ''}</div>
        </li>`).join('')}</ul>
    </div>
  </section>`;
}

function article(data) {
  const {baseline, candidate} = data.cases;
  const date = new Intl.DateTimeFormat(lang === 'pt' ? 'pt-PT' : 'en-GB',
    {dateStyle: 'full', timeZone: 'Europe/Lisbon'}).format(new Date(data.date + 'T12:00:00Z'));
  const top = ['MPL4','0BLRB','ARSM2'].reduce((sum, id) => sum + baseline.checks_by_stop[id].late, 0);
  const observed = baseline.observations.filter(row => row.direction === 'into-porto');
  const compareRows = [
    [text.periods[0], baseline.late, candidate.late],
    [text.periods[1], baseline.peak_late, candidate.peak_late],
    [text.periods[2], baseline.late - baseline.peak_late, candidate.late - candidate.peak_late],
  ];
  return `<article id="traffic-data">
    <header class="opening">
      <p class="route-label">${text.route}</p>
      <h1>${policy.title}</h1>
      <p class="lede">${policy.intro}</p>
      <p class="edition">${text.meta(date)}</p>
    </header>
    <section class="story-section" id="problem" aria-labelledby="practice-title">
      <div class="prose"><h2 id="practice-title">${policy.practiceTitle}</h2>
        <p>${policy.practice}</p><p>${policy.official}</p>
        <p class="source-note"><a href="${references.stcp}">${policy.stcpDocs[0]}</a> ·
          <a href="${references.timetable}">${policy.stcpDocs[1]}</a></p>
      </div>
      ${observedEvidence(data.observed)}
      <div class="prose after-figure"><h2 id="map-title">${text.mapTitle}</h2>
        <p>${text.concentration(baseline.late, top)}</p></div>
      ${mapArticle()}
      <div class="prose after-figure"><p>${text.scope}</p></div>
      <div class="columns">
        <div class="prose"><h3>${text.waitsTitle}</h3>
          <p>${text.waits(num.format(data.holding.early_arrivals_701), data.holding.long_waits_701)}</p></div>
        ${waits(data.holding)}
      </div>
    </section>
    <section class="story-section proposal" id="proposal" aria-labelledby="proposal-title">
      <div class="prose"><h2 id="proposal-title">${policy.approachTitle}</h2><p>${policy.approach}</p></div>
      ${timetableRule()}
      ${delayEvidence(data)}
      <div class="prose after-figure"><h3>${text.proposalTitle}</h3><p>${text.proposalText}</p>
        <p><a id="feira-map" href="#map-title">${text.seeFeira}</a></p></div>
      ${bars(text.comparisonTitle(candidate.late), text.comparisonLegend, compareRows,
        [text.baseline, text.candidate], Math.ceil(baseline.late / 20) * 20)}
      <div class="prose after-figure"><p>${text.result(baseline.network_late, candidate.network_late, baseline.collisions, candidate.collisions)}</p></div>
    </section>
    <section class="story-section" aria-labelledby="limits-title">
      <div class="prose"><h2 id="limits-title">${text.evidenceTitle}</h2>
        <p>${text.evidenceText(data.bus_only_late.join('–'))}</p></div>
      ${bars(text.countTitle, text.countLegend,
        observed.map(row => [`${row.start}–${row.end}`, row.count, Math.round(row.simulated_count)]),
        [text.observed, text.modeled], Math.max(...observed.map(row => row.count)))}
      <p class="source-note"><a href="traffic/areosa/sources.md#turning-counts">${text.countSource}</a></p>
    </section>
    ${toolbox(data.spacing)}
    ${europeanResearch()}
    ${review(baseline, data.options)}
  </article>`;
}

async function start() {
  if (location.hash === '#replay' || url.searchParams.has('evidence')) {
    location.replace(`technical.html${location.search}${location.hash}`);
    return;
  }
  document.documentElement.lang = lang;
  document.title = `${policy.title} | Invicta`;
  $('masthead').innerHTML = `<div class="masthead-inner"><a class="wordmark" href="../">Invicta</a>
    <nav aria-label="${lang === 'pt' ? 'Navegação' : 'Navigation'}">
      ${['problem', 'proposal', 'evidence'].map((id, i) => `<a href="#${id}">${text.contents[i]}</a>`).join('')}
      <a href="../network/">${text.network}</a>
      <a href="?lang=${lang === 'en' ? 'pt' : 'en'}${location.hash}" lang="${lang === 'en' ? 'pt' : 'en'}">${text.language}</a>
    </nav></div>`;
  $('footer').innerHTML = `<div>${text.footer}</div>`;
  try {
    const response = await fetch('article-data.json');
    if (!response.ok) throw new Error('Article data unavailable');
    const data = await response.json();
    if (data.schema !== 'invicta.701-public-report.v1') throw new Error('Unsupported article data');
    $('report').innerHTML = article(data);
    const map = document.querySelector('figure.map');
    mountMap(map, data, text);
    $('feira-map').addEventListener('click', () => {
      map.querySelector('[data-metric="wait"]').click();
      map.querySelector('[data-view="areosa"]').click();
    });
    mountTrafficEvidence($('review-inputs'), lang, null, {});
    if (location.hash) $(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
  } catch {
    $('load-status')?.remove();
    const status = document.createElement('p');
    status.setAttribute('role', 'alert');
    const link = document.createElement('a');
    link.href = evidenceRoot + 'holding.md';
    link.textContent = text.unavailable;
    status.append(link);
    $('report').prepend(status);
  }
}

start();
