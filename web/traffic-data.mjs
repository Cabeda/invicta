const fields = ['station', 'direction', 'start', 'end', 'count', 'unit', 'source'];

function columns(line) {
  const values = [];
  let rest = line;
  while (true) {
    const field = /^(?:"((?:[^"]|"")*)"|([^",]*))(,|$)/.exec(rest);
    if (!field) throw Error('Invalid CSV quoting');
    values.push((field[1]?.replaceAll('""', '"') ?? field[2]).trim());
    if (!field[3]) return values;
    rest = rest.slice(field[0].length);
  }
}

function minutes(time) {
  const match = /^(\d{1,2}):([0-5]\d)(?::00)?$/.exec(time);
  if (!match || Number(match[1]) >= 48) throw Error('Use HH:MM for times in the service day');
  return 60 * Number(match[1]) + Number(match[2]);
}

export function parseTrafficCounts(text) {
  const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/).filter(line => line.trim());
  if (!lines.length || columns(lines.shift()).join(',') !== fields.join(','))
    throw Error('Use the columns in the traffic count template');
  const groups = new Map();
  const rows = lines.map((line, index) => {
    const values = columns(line);
    if (values.length !== fields.length || values.some(value => !value))
      throw Error(`Incomplete count on row ${index + 2}`);
    const [station, direction, start, end, count, unit] = values;
    const begin = minutes(start), finish = minutes(end), volume = Number(count);
    if (!/^\d+(?:\.\d+)?$/.test(count) || volume > 10 ** 6 || begin >= finish
        || !['vehicles', 'uvle'].includes(unit) || (unit === 'vehicles' && !Number.isInteger(volume)))
      throw Error(`Invalid volume, unit or interval on row ${index + 2}`);
    const key = JSON.stringify([station, direction]);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push([begin, finish]);
    return values;
  });
  if (!rows.length) throw Error('Provide at least one traffic count');
  for (const intervals of groups.values()) {
    intervals.sort(([a], [b]) => a - b);
    if (intervals.some(([begin], index) => index > 0 && intervals[index - 1][1] > begin))
      throw Error('Intervals overlap at a station and direction');
  }
  return rows;
}

function encode(rows) {
  return [fields.join(','), ...rows.map(values => values.map(value => '"' + value.replaceAll('"', '""') + '"').join(','))].join('\n') + '\n';
}

export function trafficEvidenceHTML(lang, areosaVerification = false, corridorStudy = false) {
  const pt = lang === 'pt';
  const stations = areosaVerification ? 'traffic/areosa/traffic-sites-single.json' : 'traffic/traffic-sites.json';
  return `<section id="traffic-data">
    <h2>${pt ? 'Tráfego e proposta' : 'Traffic and proposal'}</h2>
    <p data-traffic-finding role="status"></p>
    ${corridorStudy ? `<p><a href="traffic/full-transit/holding.md" download>${pt ? 'Descarregar a análise de chegadas antecipadas e espaços de espera' : 'Download the early arrival and waiting-space analysis'}</a> ·
      <a href="traffic/full-transit/early-holds.json" download>${pt ? 'Descarregar tempos de espera por paragem' : 'Download waiting times by stop'}</a></p>
    <p><a href="traffic/full-transit/report.md" download>${pt ? 'Descarregar o estudo inicial com as 16 linhas do corredor' : 'Download the initial 16-line corridor study'}</a> ·
      <a href="traffic/full-transit/results.json" download>${pt ? 'Descarregar resultados iniciais e cobertura' : 'Download initial results and coverage'}</a></p>` : ''}
    ${areosaVerification ? `<p><a href="traffic/areosa/report.md" download>${pt ? 'Descarregar a verificação da Areosa e os testes de dia completo' : 'Download the Areosa verification and full-day tests'}</a> ·
      <a href="traffic/areosa/pedido-dados.pt.md" download>${pt ? 'Descarregar o pedido de dados' : 'Download the data request in Portuguese'}</a></p>` : ''}
    <p><a href="traffic/report.md" download>${pt ? 'Descarregar a comparação inicial' : 'Download the initial comparison'}</a> ·
      <a href="traffic/traffic-counts.csv" download>${pt ? 'Descarregar as contagens usadas' : 'Download the counts used'}</a> ·
      <a href="${stations}" download>${pt ? 'Descarregar a localização dos postos' : 'Download the station mapping'}</a></p>
    <label for="trafficCounts">${pt ? 'Fornecer novas contagens (CSV)' : 'Provide new traffic counts (CSV)'}</label>
    <input id="trafficCounts" type="file" accept=".csv,text/csv">
    <p class="fine">${pt ? 'Use a mesma estrutura do ficheiro de contagens. O ficheiro é validado neste dispositivo. Descarregue o ficheiro validado para correr o estudo com SUMO.' : 'Use the same columns as the sample counts. The file is checked on this device. Download the validated file to run the study with SUMO.'}</p>
    <p data-traffic-status role="status"></p>
    <button type="button" data-traffic-export disabled>${pt ? 'Descarregar CSV validado' : 'Download validated CSV'}</button>
  </section>`;
}

export function mountTrafficEvidence(section, lang, study, draft) {
  const pt = lang === 'pt';
  const finding = section.querySelector('[data-traffic-finding]');
  const status = section.querySelector('[data-traffic-status]');
  const button = section.querySelector('[data-traffic-export]');
  const input = section.querySelector('input[type="file"]');
  if (study?.pilot?.summary) finding.textContent = study.pilot.summary[pt ? 'pt' : 'en'];
  const show = () => {
    button.disabled = !draft.rows;
    if (draft.error) {
      status.textContent = pt ? 'Ficheiro inválido. Consulte as colunas e os intervalos do modelo.' : draft.error;
    } else if (draft.rows) {
      status.textContent = pt ? `${draft.rows.length} intervalos válidos. Falta atualizar a simulação.` :
        `${draft.rows.length} valid intervals. Simulation update pending.`;
    }
  };
  let selection = 0;
  input.onchange = async () => {
    const current = ++selection;
    const file = input.files[0];
    if (!file) return;
    try {
      if (file.size > 2_000_000) throw Error('Use a count file under 2 MB');
      const rows = parseTrafficCounts(await file.text());
      if (current !== selection || !section.isConnected) return;
      Object.assign(draft, {rows, error: null});
    } catch (error) {
      if (current !== selection || !section.isConnected) return;
      Object.assign(draft, {rows: null, error: error.message});
    }
    show();
  };
  button.onclick = () => {
    if (!draft.rows) return;
    const url = URL.createObjectURL(new Blob([encode(draft.rows)], {type: 'text/csv'}));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'traffic-counts.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  show();
}
