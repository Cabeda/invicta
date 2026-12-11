const words = {
  en: {
    title: 'What happens to the next bus that uses the same street?',
    lead: 'Sixteen STCP lines ran together. In the first traffic run, waiting until departure time improved the 701, 702 and 703. Adding a shared waiting space at Areosa (Feira) then helped the 701 at rush hour. Both neighbouring lines lost punctual visits in that same period. Across the two repeats the effect changed sign on both lines.',
    use: 'The departure rule applies across the simulated corridor. The lines scheduled to call at the Feira stop are',
    conflict: 'The registered waiting rule and space can operate together. The case for a street change still depends on what happens to other passengers.',
    stale: 'The shared plan has changed or contains an overlapping claim. These figures describe an earlier package. A new joint test is required.',
    how: 'Each cell counts on-time visits out of all scheduled visits in the simulated area. The last column isolates the extra effect of the Feira space. Choose a period to see who gains and who loses.',
    day: 'All day', peak: 'Rush hours', cols: ['Line', 'Selected stops only', 'Wait at every stop', 'Wait + Feira', 'Feira gain'],
    part: 'The 701 and 702 were modeled end to end. The 703 was modeled in sections on either side of an unmapped detour near Sonhos. At a section boundary only the modeled arrival or departure can be checked. Added lines have scheduled bus movements and limited passenger-demand detail.',
    generic: 'Compare the registered operating changes in the same simulated corridor. Results are reported only for modeled visits.',
    rest: 'Show all participating lines', whole: 'Whole line', section: 'Corridor sections',
    evidence: 'Download joint results and evidence hashes', empty: 'No scheduled visits',
  },
  pt: {
    title: 'O que acontece ao próximo autocarro que usa a mesma rua?',
    lead: 'Simulámos 16 linhas da STCP em conjunto. No primeiro teste com tráfego, esperar pela hora de partida melhorou os resultados da 701, da 702 e da 703. Acrescentar um espaço de espera na Areosa (Feira) ajudou a 701 na ponta. As duas linhas vizinhas perderam visitas a horas nesse mesmo período. Nas repetições, o efeito mudou de sinal em ambas.',
    use: 'A regra de espera aplica-se a todo o corredor simulado. As linhas com paragem prevista na Feira são',
    conflict: 'A regra de espera e o espaço na Feira são compatíveis no registo. Uma intervenção na rua depende também do que acontece aos passageiros das outras linhas.',
    stale: 'O plano partilhado mudou ou inclui alterações sobrepostas. Estes resultados pertencem a uma combinação anterior. É preciso repetir o teste conjunto.',
    how: 'Cada célula mostra as visitas a horas entre as previstas na área simulada. A última coluna isola o efeito adicional do espaço na Feira. Escolha um período para ver que linhas ganham ou perdem.',
    day: 'Dia completo', peak: 'Horas de ponta', cols: ['Linha', 'Só pontos de controlo', 'Esperar em todas', 'Espera + Feira', 'Ganho da Feira'],
    part: 'A 701 e a 702 foram simuladas de ponta a ponta. A 703 foi simulada por troços, antes e depois de um desvio por cartografar perto de Sonhos. Nos extremos de cada troço só é possível avaliar a chegada ou a partida simulada. Nas linhas adicionais, o modelo reproduz as circulações previstas e dispõe de poucos dados sobre a procura de passageiros.',
    generic: 'Compare as alterações registadas no mesmo corredor simulado. Os resultados abrangem apenas as visitas modeladas.',
    rest: 'Ver todas as linhas simuladas', whole: 'Linha completa', section: 'Troços simulados',
    evidence: 'Descarregar os resultados conjuntos e as assinaturas dos dados', empty: 'Sem visitas previstas',
  },
};

export function mountCorridor(host, portfolio, lang, networkRoot) {
  const evidence = portfolio.corridor;
  if (!evidence) return;
  const t = words[lang], pt = lang === 'pt';
  let data = evidence.scenarios, selectedPeriod = 'peak';
  const seeds = {[evidence.seed]: data, ...evidence.repeats};
  const format = new Intl.NumberFormat(pt ? 'pt-PT' : 'en-GB');
  const signed = new Intl.NumberFormat(pt ? 'pt-PT' : 'en-GB', {signDisplay:'exceptZero'});
  const selected = ['701','702','703'];
  const bundle = portfolio.master.shared_proposal;
  const firstStudy = evidence.changes.join('|') === 'feira-shared-space|wait-every-stop' && evidence.seed === 17;
  const users = bundle.changes['feira-shared-space']?.direct_lines;
  const cols = firstStudy ? t.cols : [t.cols[0], t.cols[1], t.cols[2], pt ? 'Conjunto' : 'Package', pt ? 'Ganho adicional' : 'Extra gain'];
  host.innerHTML = `<div class="prose"><h2>${t.title}</h2><p>${firstStudy ? t.lead : t.generic}</p>
    <p>${!evidence.current ? t.stale : firstStudy && users ? t.use + ' ' + users.join(', ') + '. ' + t.conflict : evidence.changes.join(' · ')}</p></div>
    <figure class="evidence-figure"><p>${firstStudy ? t.how : t.generic}</p><div class="buttons" role="group" aria-label="${pt ? 'Período' : 'Period'}">
      <button type="button" data-period="day">${t.day}</button><button type="button" data-period="peak">${t.peak}</button></div>
      <label>${pt ? 'Repetição da simulação' : 'Simulation run'} <select data-seed>${Object.keys(seeds).map(seed =>
        `<option value="${seed}">${seed}</option>`).join('')}</select></label>
      <div data-rows></div><details><summary>${t.rest}</summary><div data-all-rows></div></details><figcaption>${t.part}</figcaption></figure>
    <a href="${networkRoot}portfolio.json" download>${t.evidence}</a>`;
  function table(lines, peak) {
    const score = peak ? 'peak_on_time' : 'on_time', scheduled = peak ? 'peak_calls' : 'calls';
    return `<table class="scorecard"><thead><tr>${cols.map(s => `<th scope="col">${s}</th>`).join('')}</tr></thead><tbody>${lines.map(line => {
      const row = data.package.lines[line];
      const delta = row[score] - data.wait.lines[line][score];
      const values = ['start','wait','package'].map(k => {
        const sample = data[k].lines[line];
        return sample[scheduled] ? `${format.format(sample[score])} / ${format.format(sample[scheduled])}` : '—';
      });
      values.push(row[scheduled] ? signed.format(delta) : '—');
      return `<tr><th scope="row">${line}<small>${evidence.scenarios.package.lines[line].scope === 'whole_line' ? t.whole : t.section}</small></th>${values.map((v,i) =>
        `<td><span class="cell-label" aria-hidden="true">${cols[i+1]}</span><span>${v}</span></td>`).join('')}</tr>`;
    }).join('')}</tbody></table>`;
  }
  function show(period) {
    selectedPeriod = period;
    for (const b of host.querySelectorAll('[data-period]')) b.setAttribute('aria-pressed',String(b.dataset.period === period));
    host.querySelector('[data-rows]').innerHTML = table(selected.filter(l => l in data.package.lines), period === 'peak');
    host.querySelector('[data-all-rows]').innerHTML = table(Object.keys(data.package.lines), period === 'peak');
  }
  for (const b of host.querySelectorAll('[data-period]')) b.addEventListener('click', () => show(b.dataset.period));
  const select = host.querySelector('[data-seed]');
  select.value = String(evidence.seed);
  select.addEventListener('change', () => { data = seeds[select.value]; show(selectedPeriod); });
  show('peak');
}
