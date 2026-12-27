// Eszamanlilik testi: 2 kopyasi olan kitaba ayni anda 20 "kopya ayir" istegi gider.
// Beklenen: tam 2 istek basarili (200), 18 istek reddedilir (409), stok 0'da kalir.
import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const BASE = __ENV.BASE || 'http://api-gateway/api';
const JSON_HEADER = { headers: { 'Content-Type': 'application/json' } };
const ayrilan = new Counter('ayrilan_kopya');
const reddedilen = new Counter('reddedilen_istek');
http.setResponseCallback(http.expectedStatuses(200, 201, 409));

export const options = {
  scenarios: { ayni_anda: { executor: 'per-vu-iterations', vus: 20, iterations: 1 } },
  thresholds: { ayrilan_kopya: ['count==2'], reddedilen_istek: ['count==18'] },
};

export function setup() {
  const kitap = http.post(`${BASE}/books`, JSON.stringify({ title: 'Eszamanlilik Testi', author: 'k6' }), JSON_HEADER).json();
  http.post(`${BASE}/inventory`, JSON.stringify({ book_id: kitap.id, total_copies: 2 }), JSON_HEADER);
  return { id: kitap.id };
}

export default function (veri) {
  const r = http.post(`${BASE}/inventory/${veri.id}/reserve`);
  if (r.status === 200) ayrilan.add(1);
  if (r.status === 409) reddedilen.add(1);
  check(r, { '200 ya da 409': (x) => x.status === 200 || x.status === 409 });
}

export function teardown(veri) {
  const stok = http.get(`${BASE}/inventory/${veri.id}`).json();
  console.log(`Test sonrasi musait kopya: ${stok.available_copies} / ${stok.total_copies}`);
}
