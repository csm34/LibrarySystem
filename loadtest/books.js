import http from 'k6/http';
import { check } from 'k6';

export const options = {
  vus: 20,          // ayni anda 20 sanal kullanici
  duration: '15s',  // 15 saniye boyunca
};

export default function () {
    const res = http.get('http://api-gateway/api/books');;
  check(res, { 'status 200': (r) => r.status === 200 });
}