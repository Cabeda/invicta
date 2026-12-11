const labels = {
  en: {
    gps: 'The starting model ran ahead of the two buses we could track',
    gpsKey: ['Bus in the traffic simulation', 'Bus on the street · GPS time window'],
    trip: 'Inbound trip',
    gpsLead: (earlier, all) => `At ${earlier} of ${all} matched stops, the simulated bus had already left before the earliest time its real counterpart could have passed. Each row matches the same trip, stop and timetable. Positions further right mean a longer delay.`,
    gpsEnd: 'The first ten readings follow one bus. The last follows another. Both ran towards Bolhão on the same evening. The model uses generated traffic and passenger requests. This comparison checks how closely it reproduced those trips. It cannot establish the usual delay on the 701.',
    gpsData: 'Inspect the matched times in seconds', stop: 'Stop', gpsFrom: 'GPS passage', modelFrom: 'Simulated stop or pass',
    failedTitle: 'What kept the Feira package short of the target?',
    failedIntro: (misses, all) => `Each segment accounts for part of the ${misses} failed visits out of ${all} scheduled. A visit with both a late arrival and a late departure is counted once, under arrival.`,
    failedLabels: ['Arrived over a minute late', 'Arrived over a minute early', 'Passed without a stop', 'Missed departure window alone'],
    timing: (a, allA, b, allB) => `How much depends on the timetable itself? Of those failures, ${a} were at the ${allA} visits with estimated timetable times. Even at the ${allB} visits with fixed times, ${b} failed the same arrival-and-departure test.`,
    repeatTitle: 'Does the result survive a repeat?',
    repeatIntro: 'We kept the requests for buses, traffic and passengers fixed and ran the same weekday with three different random seeds. Each row shows how many additional stop visits passed after changing one thing. These are three versions of one modeled day.',
    repeatCols: ['Simulation seed', 'Wait everywhere, day / rush', 'Then add Feira, day / rush'],
    archive: 'Download the six repeat runs’ results and input hashes',
  },
  pt: {
    gps: 'O modelo inicial adiantou-se aos dois autocarros que conseguimos seguir',
    gpsKey: ['Autocarro na simulação com tráfego', 'Autocarro na rua · intervalo estimado por GPS'],
    trip: 'Circulação para o Bolhão',
    gpsLead: (earlier, all) => `Em ${earlier} das ${all} passagens comparadas, o autocarro simulado já tinha saído antes da primeira hora a que o autocarro real poderia ter passado. Cada linha compara a mesma circulação, paragem e horário. Quanto mais à direita, maior o atraso.`,
    gpsEnd: 'As primeiras dez leituras acompanham um autocarro. A última acompanha outro. Ambos seguiam para o Bolhão ao fim da tarde do mesmo dia. O modelo usa tráfego e procura de passageiros gerados para a simulação. A comparação mostra até que ponto reproduziu estas duas circulações. Falta medir o atraso habitual da 701.',
    gpsData: 'Consultar os tempos comparados, em segundos', stop: 'Paragem', gpsFrom: 'Passagem estimada por GPS', modelFrom: 'Paragem ou passagem simulada',
    failedTitle: 'O que faltou para cumprir o horário com o espaço na Feira?',
    failedIntro: (misses, all) => `Cada segmento representa uma parte das ${misses} visitas que falharam entre as ${all} previstas. Uma visita com chegada e partida tardias conta uma única vez, na chegada.`,
    failedLabels: ['Chegou com mais de um minuto de atraso', 'Chegou com mais de um minuto de avanço', 'Passou sem parar', 'Falhou apenas a hora de partida'],
    timing: (a, allA, b, allB) => `Quanto depende da precisão do próprio horário? Das visitas que falharam, ${a} tinham hora estimada, num total de ${allA} visitas com essa indicação. Mesmo nas ${allB} visitas com hora fixa, ${b} falharam o mesmo teste de chegada e partida.`,
    repeatTitle: 'O resultado mantém-se quando se repete a experiência?',
    repeatIntro: 'Mantivemos as mesmas circulações, veículos e pedidos de passageiros e repetimos o dia útil com três sementes aleatórias diferentes. Cada linha mostra quantas visitas adicionais passaram com cada alteração. São três versões do mesmo dia simulado.',
    repeatCols: ['Semente da simulação', 'Esperar em todas, dia / ponta', 'Acrescentar a Feira, dia / ponta'],
    archive: 'Descarregar os resultados das seis repetições e as assinaturas dos dados usados',
  },
};

export function streetFigure(data, lang) {
  const t = labels[lang];
  const pairs = data.observed.comparison;
  const early = pairs.filter(row => row.model_to < row.street_from).length;
  const trips = [...new Set(pairs.map(r => r.trip_id))];
  const ceiling = Math.ceil(Math.max(...pairs.map(row => Math.max(row.street_to, row.model_to))) / 300) * 300;
  const pos = n => 100 * n / ceiling;
  const band = (from, to, kind) => `<i class="${kind}" style="left:${pos(from)}%;width:${pos(to - from)}%"></i>`;
  const name = row => data.stops[row.stop_id][0];
  const seconds = (a, b) => a === b ? `${a}` : `${a}–${b}`;
  return `<figure class="evidence-figure" id="street-comparison"><h3>${t.gps}</h3>
    <p>${t.gpsLead(early, pairs.length)}</p>
    <ul class="range-key"><li><i class="model-band"></i>${t.gpsKey[0]}</li><li><i class="street-band"></i>${t.gpsKey[1]}</li></ul>
    <div aria-hidden="true">
      <div class="range-row"><span></span><div class="range-axis"><span>0</span><span>${ceiling / 180}</span><span>${ceiling / 90}</span><span>${ceiling / 60} min</span></div></div>
      ${trips.map((trip, i) => `<p class="trip-label">${t.trip} ${i + 1}</p>
        ${pairs.filter(r => r.trip_id === trip).map(row => `<div class="range-row">
          <span>${name(row)}</span><div class="range-track">${band(row.model_from, row.model_to, 'model-band')}${band(row.street_from, row.street_to, 'street-band')}</div></div>`).join('')}`).join('')}
    </div><figcaption>${t.gpsEnd}</figcaption>
    <details><summary>${t.gpsData}</summary><table><thead><tr>${[t.stop,t.modelFrom,t.gpsFrom].map(c => `<th scope="col">${c}</th>`).join('')}</tr></thead>
      <tbody>${pairs.map(r => `<tr><th scope="row">${name(r)}</th><td>${seconds(r.model_from, r.model_to)}</td><td>${seconds(r.street_from, r.street_to)}</td></tr>`).join('')}</tbody></table></details></figure>`;
}

export function failureFigure(data, lang, num) {
  const t = labels[lang], row = data.stop_audit.candidate;
  const failed = row.calls - row.on_time;
  const keys = ['late_arrival', 'early_arrival', 'no_stop', 'departure'];
  const sensitivity = data.timepoint_sensitivity;
  return `<figure class="evidence-figure"><h3>${t.failedTitle}</h3><p>${t.failedIntro(num.format(failed), num.format(row.calls))}</p>
    <div class="failure-bar" aria-hidden="true">${keys.map((k,i) => `<i class="reason-${i}" style="width:${row.failures[k] / failed * 100}%"></i>`).join('')}</div>
    <ul class="failure-key">${keys.map((k,i) => `<li><i class="reason-${i}"></i><b>${num.format(row.failures[k])}</b> ${t.failedLabels[i]}</li>`).join('')}</ul>
    <figcaption>${t.timing(...['0','1'].flatMap(key => [sensitivity[key].failed, sensitivity[key].calls].map(num.format)))}</figcaption></figure>`;
}

export function repeatsFigure(data, lang) {
  const t = labels[lang], repeats = data.repeat_runs;
  const signed = new Intl.NumberFormat(lang, {signDisplay:'exceptZero'});
  const seeds = [17, ...new Set(repeats.map(row => row.seed))];
  const rows = seeds.map(seed => {
    const load = role => seed === 17 ? data.stop_audit[role] : repeats.find(r => r.case === role && r.seed === seed);
    const change = (a, b) => ['on_time','peak_on_time'].map(k => signed.format(b[k] - a[k])).join(' / ');
    return [seed, change(load('timing_points'), load('baseline')), change(load('baseline'), load('candidate'))];
  });
  return `<figure class="evidence-figure" id="repeat-tests"><h3>${t.repeatTitle}</h3><p>${t.repeatIntro}</p>
    <table><thead><tr>${t.repeatCols.map(s => `<th scope="col">${s}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(([seed,a,b]) => `<tr><th scope="row">${seed}</th><td>${a}</td><td>${b}</td></tr>`).join('')}</tbody></table>
    <figcaption><a href="traffic/full-transit/repeat-traffic.json">${t.archive}</a></figcaption></figure>`;
}
