const AREOSA = [-8.602, 41.171, -8.557, 41.201];
const ANNOTATIONS = {
  whole: {
    late: {COD4: 'above', ERM3: 'above', ARSM2: 'right', MPL4: 'left', '0BLRB': 'below'},
    wait: {COD4: 'above', ERM3: 'above', AFEI2: 'above', ARSM2: 'right', MPL7: 'left', '0BLRB': 'below'},
  },
  areosa: {
    late: {ARSM2: 'below', AFEI2: 'above'},
    wait: {AFEI2: 'above', ARSM2: 'below', BRO2: 'right'},
  },
};

function limits(route) {
  const points = route.flat();
  const x = points.map(p => p[0]), y = points.map(p => p[1]);
  return [Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)];
}

function viewport(bounds, width, height, zoomed) {
  const [west, south, east, north] = bounds;
  const cos = Math.cos((south + north) / 2 * Math.PI / 180);
  const xPad = zoomed ? 28 : width < 550 ? 50 : 110;
  const scale = Math.min((width - xPad * 2) / ((east - west) * cos), (height - 82) / (north - south));
  return {
    project: (lon, lat) => [width / 2 + (lon - (west + east) / 2) * cos * scale,
      height / 2 - (lat - (south + north) / 2) * scale],
    metres: distance => distance / 111195 * scale,
  };
}

function drawPaths(ctx, lines, project, width, height, color, weight) {
  ctx.strokeStyle = color;
  ctx.lineWidth = weight;
  ctx.beginPath();
  for (const line of lines) {
    const points = line.map(([x, y]) => project(x, y));
    if (points.every(([x]) => x < 0) || points.every(([x]) => x > width) ||
        points.every(([, y]) => y < 0) || points.every(([, y]) => y > height)) continue;
    points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  }
  ctx.stroke();
}

export function mountMap(section, data, text) {
  const canvas = section.querySelector('canvas'), chart = canvas.parentElement;
  const pins = section.querySelector('[data-pins]'), select = section.querySelector('select');
  const label = section.querySelector('[data-stop-name]'), description = section.querySelector('[data-stop-text]');
  const legend = section.querySelector('[data-map-legend]');
  const whole = limits(data.route);
  let measure = 'late', view = 'whole', run = 'baseline', chosen = 'MPL4';
  const displayName = id => text.locations[id] ?? data.stops[id][0];
  const values = () => measure === 'wait' ? data.holding.sites :
    Object.fromEntries(Object.entries(data.cases[run].checks_by_stop).map(([id, v]) => [id, v.late]));
  const radius = (value, max) => value ? 4 + Math.sqrt(value / max) * 15 : 0;

  function showSelected() {
    const row = data.cases[run].checks_by_stop[chosen];
    label.textContent = `${displayName(chosen)} (${chosen})`;
    description.textContent = measure === 'wait' ? text.waitDetail(data.holding.sites[chosen] ?? 0) :
      row ? text.lateDetail(row.late, row.checks, row.peak_late) : text.noChecks;
    select.value = chosen;
    for (const button of pins.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button.dataset.stop === chosen));
    }
  }

  function draw() {
    const {width, height} = chart.getBoundingClientRect();
    const scale = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const ctx = canvas.getContext('2d');
    ctx.scale(scale, scale);
    const {project, metres} = viewport(view === 'areosa' ? AREOSA : whole, width, height, view === 'areosa');
    drawPaths(ctx, data.roads, project, width, height, '#d4dedf', 1);
    drawPaths(ctx, data.route, project, width, height, '#f9fcfb', 7);
    drawPaths(ctx, data.route, project, width, height, '#285a75', 3.2);
    const current = values(), max = measure === 'late' ? Math.max(...Object.values(data.cases.baseline.checks_by_stop).map(row => row.late)) :
      Math.max(...Object.entries(data.holding.sites).filter(([id]) => id in data.stops).map(([, value]) => value));
    const marks = Object.entries(current).filter(([id, value]) => id in data.stops && value > 0).sort((a, b) => a[1] - b[1]);
    const labeled = new Set([...Object.keys(ANNOTATIONS[view][measure]), chosen]);
    ctx.fillStyle = '#ad452e99';
    ctx.strokeStyle = '#fbfcfc';
    ctx.lineWidth = 1.15;
    for (const [id, value] of marks) {
      if (labeled.has(id)) continue;
      const [, lon, lat] = data.stops[id], [x, y] = project(lon, lat);
      ctx.beginPath();
      ctx.arc(x, y, radius(value, max), 0, 2 * Math.PI);
      ctx.fill();
      ctx.stroke();
    }
    const distance = view === 'areosa' ? 500 : 1000;
    const bar = chart.querySelector('[data-scale]');
    bar.style.width = `${metres(distance)}px`;
    bar.textContent = view === 'areosa' ? '500 m' : '1 km';

    for (const pin of pins.querySelectorAll('button')) {
      const [, lon, lat] = data.stops[pin.dataset.stop];
      const [x, y] = project(lon, lat), value = current[pin.dataset.stop] ?? 0;
      pin.hidden = x < 12 || x > width - 12 || y < 12 || y > height - 12;
      pin.style.left = `${x}px`;
      pin.style.top = `${y}px`;
      pin.style.setProperty('--pin', `${2 * radius(value, max) || 11}px`);
    }
  }

  function render() {
    const current = values();
    select.replaceChildren();
    const available = new Set([...Object.keys(current), ...Object.keys(ANNOTATIONS[view][measure]), chosen]);
    const inView = id => {
      if (view === 'whole') return true;
      const [, lon, lat] = data.stops[id], [w, s, e, n] = AREOSA;
      return w <= lon && lon <= e && s <= lat && lat <= n;
    };
    for (const id of [...available].filter(id => id in data.stops && inView(id))
      .sort((a, b) => (current[b] ?? 0) - (current[a] ?? 0) || a.localeCompare(b))) {
      select.add(new Option(`${displayName(id)} (${id})`, id));
    }
    pins.replaceChildren();
    for (const id of new Set([...Object.keys(ANNOTATIONS[view][measure]), chosen])) {
      if (!(id in data.stops)) continue;
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `pin ${ANNOTATIONS[view][measure][id] ?? 'unlabeled'}${!current[id] ? ' route-pin' : ''}`;
      button.dataset.stop = id;
      button.setAttribute('aria-label', `${displayName(id)} (${id})`);
      const name = document.createElement('span');
      name.textContent = displayName(id);
      button.append(name);
      button.onclick = () => { chosen = id; showSelected(); };
      pins.append(button);
    }
    for (const button of section.querySelectorAll('[data-metric], [data-view], [data-run]')) {
      button.setAttribute('aria-pressed', String([measure, view, run].includes(
        button.dataset.metric ?? button.dataset.view ?? button.dataset.run)));
    }
    section.querySelector('[data-scenario-group]').hidden = measure === 'wait';
    legend.textContent = measure === 'wait' ? text.waitLegend : text.lateLegend;
    showSelected();
    draw();
  }

  section.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.dataset.metric) {
      measure = button.dataset.metric;
      chosen = measure === 'wait' ? 'AFEI2' : view === 'areosa' ? 'ARSM2' : 'MPL4';
    } else if (button.dataset.view) {
      view = button.dataset.view;
      chosen = measure === 'wait' ? 'AFEI2' : view === 'areosa' ? 'ARSM2' : 'MPL4';
    } else if (button.dataset.run) {
      run = button.dataset.run;
    } else return;
    render();
  });
  select.addEventListener('change', () => { chosen = select.value; render(); });
  new ResizeObserver(draw).observe(chart);
  render();
}
