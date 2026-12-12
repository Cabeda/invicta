const copy = {
  pt: {
    label: 'Imagine uma manhã na Areosa',
    headline: 'Chegou à paragem às 08h29. Já perdeu o 701 das 08h30?',
    story: 'Se o autocarro sair dois minutos antes, sim. Se ficar preso na fila da Rua de D. Afonso Henriques, a espera começa ali e o atraso pode chegar às paragens seguintes. Quem depende do 701 precisa de poder contar com a hora afixada nos dois casos.',
    example: 'Exemplo ilustrativo de um horário',
    earlier: 'Partiu cedo',
    posted: 'Hora afixada',
    later: 'Partiu tarde',
    question: 'O que pode mudar na rua?',
    evidence: 'Ver os resultados',
    action: 'Pedir um ensaio',
    requestTitle: 'Uma pergunta para a próxima reunião pública',
    request: 'Quando vão a STCP e os municípios testar a partida a horas no 701 e publicar os resultados por paragem? Na Areosa, peço que meçam as filas nos dois sentidos e avaliem uma via BUS todo o dia onde houver espaço. Nos troços com restrições, estudem uma via BUS nas horas de ponta. Publiquem também os tempos de viagem nas ruas vizinhas e o custo de cada opção.',
    invite: 'Leve esta pergunta à Assembleia Municipal do Porto ou da Maia. Se usa a linha, junte a paragem, o sentido, a data, a hora afixada e a hora a que as portas abriram ou o autocarro partiu. Uma partida cedo também conta.',
    copy: 'Copiar pergunta',
    link: 'Copiar ligação para o relatório',
    done: 'Copiado.',
    fallback: 'Selecione e copie o texto abaixo.',
  },
  en: {
    label: 'Picture a morning in Areosa',
    headline: 'You arrive at 08:29. Have you missed the 08:30 bus?',
    story: 'If the 701 leaves two minutes early, you have. If it gets stuck in the queue on Rua de D. Afonso Henriques, you wait and the next stops may inherit the delay. Riders need to count on the posted time in both cases.',
    example: 'Illustrative timetable example',
    earlier: 'Left early',
    posted: 'Posted time',
    later: 'Left late',
    question: 'What could change on the street?',
    evidence: 'See the results',
    action: 'Ask for a trial',
    requestTitle: 'A question for the next public meeting',
    request: 'When will STCP and the municipalities test on-time departures on the 701 and publish the results by stop? In Areosa, please measure queues in both directions and assess all-day bus lanes wherever space allows. On constrained sections, assess peak-only lanes. Publish travel times on neighbouring streets and the cost of each option too.',
    invite: 'Take this question to a Porto or Maia municipal assembly meeting. If you ride the line, add your stop, direction, date, posted time and when the doors opened or the bus left. Early departures count too.',
    copy: 'Copy question',
    link: 'Copy report link',
    done: 'Copied.',
    fallback: 'Select and copy the text below.',
  },
};

export function openingScene(lang) {
  const t = copy[lang];
  return `<h1>${t.headline}</h1>
    <div class="departure-strip" role="group" aria-label="${t.example}">
      <div><time>08:28</time>${t.earlier}</div>
      <div><time>08:30</time>${t.posted}</div>
      <div><time>08:35</time>${t.later}</div>
    </div>
    <p class="scene-caption">${t.example}</p>
    <p class="scene-story">${t.story}</p>
    <nav class="reader-links"><a href="#peak-traffic">${t.question}</a><a href="#proposal">${t.evidence}</a><a href="#public-trial">${t.action}</a></nav>`;
}

export function publicTrial(lang) {
  const t = copy[lang];
  return `<section id="public-trial" class="public-trial"><h2>${t.requestTitle}</h2>
    <blockquote id="trial-question">${t.request}</blockquote>
    <p>${t.invite}</p>
    <div class="trial-actions"><button type="button" data-copy="question">${t.copy}</button>
      <button type="button" data-copy="link">${t.link}</button></div>
    <p role="status" class="copy-status"></p><textarea hidden readonly aria-label="${t.fallback}"></textarea>
    </section>`;
}

export function enableSharing(lang) {
  const section = document.getElementById('public-trial');
  const status = section.querySelector('[role=status]');
  const fallback = section.querySelector('textarea');
  const t = copy[lang];
  section.addEventListener('click', async event => {
    const button = event.target.closest('button[data-copy]');
    if (!button) return;
    const url = new URL(`?lang=${lang}`, location.href);
    const value = button.dataset.copy === 'question' ? t.request : url.href;
    fallback.hidden = true;
    try {
      await navigator.clipboard.writeText(value);
      status.textContent = t.done;
    } catch {
      status.textContent = t.fallback;
      fallback.value = value;
      fallback.hidden = false;
      fallback.select();
    }
  });
}
