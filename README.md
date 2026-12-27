# Kütüphane Yönetim Sistemi (Mikro servis Mimarisi)

BLM5126 İleri Yazılım Mimarisi final projesi. Kitap, üye, stok, ödünç/iade ve bildirim işlemlerini
yöneten, birbirinden bağımsız çalışan beş mikroservisten oluşan bir kütüphane sistemidir.

## Mimari Özeti

```
                 Streamlit Arayüz (8501)
                          |
                 Nginx API Gateway (8080)
                          |
   +----------+-----------+-----------+-------------+
   |          |           |           |             |
 Book       Member     Inventory     Loan       Notification
Service     Service     Service     Service       Service
(x3 kopya)     |           |           |             ^
   |          |           |           |             |
 book_db   member_db  inventory_db  loan_db    notification_db
                                       |             |
                                       +-> RabbitMQ -+
                                    (book.borrowed, book.returned)
```

| Servis | Sorumluluk | Veritabanı |
|---|---|---|
| Book Service | Kitap bilgisi (ad, yazar, ISBN), arama | `book_db` |
| Member Service | Üye kaydı | `member_db` |
| Inventory Service | Kopya sayısı, kopya ayırma ve iade alma | `inventory_db` |
| Loan Service | Ödünç verme, iade, gecikme cezası (günlük 5 TL) | `loan_db` |
| Notification Service | Olayları dinler, bildirim kaydı oluşturur | `notification_db` |
| API Gateway (Nginx) | Tek giriş noktası, isteği ilgili servise yönlendirir | - |
| Arayüz (Streamlit) | Gateway üzerinden tüm işlemleri sunan basit web arayüzü | - |

## Temel Tasarım Kararları

- **Database per Service:** Her servisin kendi veri tabanı vardır, servisler birbirinin veri tabanına erişmez.
  Geliştirme kolaylığı için tek bir PostgreSQL konteyneri içinde beş ayrı veritabanı olarak kurulmuştur.
- **Senkron iletişim (REST):** Cevabı hemen bilinmesi gereken işlemler için. Loan, ödünç verirken Member
  Service'e "üye var mı?", Inventory Service'e "bir kopya ayır" diye sorar.
- **Asenkron iletişim (RabbitMQ):** Loan Service ödünç ve iade sonrası `book.borrowed` ve `book.returned`
  olaylarını yayınlar, Notification Service dinler. Loan, Notification'ı hiç çağırmaz.
- **Hata toleransı:** Notification Service kapalıyken ödünç verme başarılı olur, mesaj kalıcı kuyrukta
  bekler ve servis açılınca teslim edilir (kalıcı kuyruk, kalıcı mesaj, mesaj onayı).
  Bir servise ulaşılamazsa çağıran servis `503` döner, çökmez.
- **Eşzamanlılık:** Kopya ayırma tek bir koşullu SQL güncellemesiyle yapılır, iki kişi son kopyayı aynı anda
  almaya çalışsa biri başarılı olur.
- **Yatay ölçekleme:** Book Service birden fazla kopya olarak çalıştırılabilir, Gateway istekleri dağıtır.

## Çalıştırma

Gereksinim: Docker Desktop.

```bash
docker compose up --build --scale book-service=3
```

İlk çalıştırma birkaç dakika sürer. Kopya sayısını belirtmeden `docker compose up --build` de çalışır
(Book Service tek kopya olur). Arka planda çalıştırmak için `-d` ekleyin.

| Adres | Ne |
|---|---|
| http://localhost:8501 | Arayüz |
| http://localhost:8080/api/books | Gateway üzerinden API (books, members, inventory, loans, notifications) |
| http://localhost:8002/docs | Member Service (Swagger) |
| http://localhost:8003/docs | Inventory Service (Swagger) |
| http://localhost:8004/docs | Loan Service (Swagger) |
| http://localhost:8005/docs | Notification Service (Swagger) |
| http://localhost:15672 | RabbitMQ yönetim ekranı (guest / guest) |

Book Service ölçeklenebilir olduğu için bilgisayara port açmaz, yalnızca Gateway üzerinden erişilir.

Durdurmak için `docker compose down`. Verileri de silmek için `docker compose down -v`.
Veritabanları yalnızca ilk kurulumda oluşturulur (`db/init.sql`), şemayı sıfırlamak için `-v` gerekir.

## Hızlı Deneme

1. Arayüzde **Üyeler** sekmesinden üye, **Kitaplar** sekmesinden kopya sayısıyla birlikte kitap ekleyin.
2. **Ödünç / İade** sekmesinden ödünç verin, raftaki müsait kopya sayısının düştüğünü görün, iade edin.
3. **Bildirimler** sekmesinde RabbitMQ üzerinden gelen bildirimleri görün.
4. Bir servisi durdurun (`docker compose stop notification-service`) ve arayüzde **Yenile**'ye basın.
   Servis, sol panelde ve **Panel** sekmesindeki sistem haritasında kırmızı görünür.

Gecikme cezasını denemek için ödünç verirken "3 gün gecikmiş ödünç ver" kutusunu işaretleyin, sonra iade edin
(3 gün x 5 TL = 15 TL).

## Yapılan Testler

- **Bağımsızlık:** Bir servis durdurulduğunda diğerleri çalışmaya devam eder.
- **Hata toleransı:** Inventory kapalıyken ödünç verme `503` döner, Loan Service ayakta kalır. Notification
  kapalıyken ödünç verme başarılıdır ve bildirim servis açılınca teslim edilir.
- **Yük dağılımı:** Her yanıtta `X-Served-By` başlığı, isteği hangi Book Service kopyasının yanıtladığını
  gösterir. Bir kopya durdurulduğunda yük kalanlara dağılır.
- **Yük testi (k6, 20 eşzamanlı kullanıcı, 15 sn, `loadtest/books.js`):**

| Ölçüm | 1 kopya | 3 kopya |
|---|---|---|
| Toplam istek | 1910 | 2837 |
| Saniyedeki istek | 126 | 188 |
| Ortalama yanıt süresi | 157.6 ms | 105.5 ms |
| p(95) yanıt süresi | 234 ms | 252 ms |
| Başarısız istek | %0 | %0 |

Tüm servisler tek bir makinede çalıştığı için artış kopya sayısıyla doğrusal değildir.

- **Eşzamanlılık testi (k6, `loadtest/reserve.js`):** 2 kopyası olan bir kitaba aynı anda 20 "kopya ayır" isteği
  gönderilir. Tam 2 istek başarılı olur (200), 18 istek reddedilir (409), stok negatife düşmez.

Testleri çalıştırmak için (sistem ayaktayken, Linux / macOS):

```bash
docker run --rm -i --network librarysystem_default grafana/k6 run - < loadtest/books.js
docker run --rm -i --network librarysystem_default grafana/k6 run - < loadtest/reserve.js
```

Windows PowerShell:

```powershell
Get-Content loadtest/books.js -Raw | docker run --rm -i --network librarysystem_default grafana/k6 run -
Get-Content loadtest/reserve.js -Raw | docker run --rm -i --network librarysystem_default grafana/k6 run -
```

Ağ adı, projenin bulunduğu klasörün adından gelir (`LibrarySystem` -> `librarysystem_default`). Klasörün adı
farklıysa doğru adı `docker network ls` ile görebilirsiniz.

## Bilinen Sınırlar ve İyileştirme Önerileri

- Kimlik doğrulama ve yetkilendirme yoktur.
- PostgreSQL ve RabbitMQ parolaları `docker-compose.yml` içinde açık yazılıdır, yalnızca yerel kullanım içindir.
- Olay yayınlama, veritabanı yazımıyla aynı işlemde değildir. RabbitMQ erişilemezse olay kaybolabilir
  (Outbox deseniyle çözülebilir).
- Servisler arası çağrılarda yeniden deneme (retry) ve devre kesici (circuit breaker) yoktur.
- Okuma ağırlıklı uç noktalar için önbellek (Redis) eklenebilir.
- Merkezi loglama ve dağıtık izleme (ELK, OpenTelemetry) eklenebilir.
- Kitap ve stok kaydı iki ayrı adımdır, aralarındaki tutarlılık ileride Saga ile yönetilebilir.

## Klasör Yapısı

```
LibrarySystem/
├── docker-compose.yml
├── db/init.sql
├── book-service/
├── member-service/
├── inventory-service/
├── loan-service/
├── notification-service/
├── api-gateway/nginx.conf
├── frontend/
└── loadtest/ (books.js, reserve.js)
```

## Teknolojiler

Python 3.12, FastAPI, SQLAlchemy, PostgreSQL 16, RabbitMQ 3, Nginx, Streamlit, Docker Compose, k6.
