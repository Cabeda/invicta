import test from 'node:test';
import assert from 'node:assert/strict';
import {parseTrafficCounts, trafficEvidenceHTML} from './traffic-data.mjs';

const header = 'station,direction,start,end,count,unit,source\n';

test('imports sourced traffic counts and rejects ambiguity', () => {
  const count = 'areosa,in,7:45,08:45,520,uvle,"Porto, table 15"';
  assert.deepEqual(parseTrafficCounts(header + count)[0], ['areosa','in','7:45','08:45','520','uvle','Porto, table 15']);
  assert.throws(() => parseTrafficCounts(header + count + '\nareosa,in,08:00,08:30,11,vehicles,other'), /overlap/);
  assert.throws(() => parseTrafficCounts(header + 'areosa,in,08:00,08:30,1.1,vehicles,other'), /Invalid volume/);
});

test('both report languages expose the data upload and a downloadable example', () => {
  for (const language of ['pt','en']) {
    assert.match(trafficEvidenceHTML(language), /traffic-counts.csv/);
    assert.match(trafficEvidenceHTML(language), /id="trafficCounts"/);
    assert.match(trafficEvidenceHTML(language), /data-traffic-export disabled/);
  }
});
