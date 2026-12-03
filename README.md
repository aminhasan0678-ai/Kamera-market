# Market idarəetmə sistemi

## Daxildir
- Market qeydiyyatı və marketə görə ayrı məlumatlar
- Admin və satıcı rolları
- Məhsul əlavə etmə, redaktə, silmə
- Barkodla satış və brauzer kamerası ilə barkod oxuma (HTTPS tələb edir)
- Endirimli qiymət
- Stokun satış zamanı azalması
- Günlük satış tarixçəsi
- Stokdakı malların mümkün qazanc hesabı
- Satıcı üçün alış qiymətinin API cavabında da gizlədilməsi

## Lokal işə salmaq
Python 3.10+ quraşdırın:
```bash
pip install -r requirements.txt
python app.py
```
Sonra `http://127.0.0.1:5000` açın.

## Render-ə yerləşdirmə
1. Bu qovluqdakı faylları GitHub-da yeni repository-yə yükləyin.
2. Render-də New -> Web Service -> GitHub repository seçin.
3. `render.yaml` parametrlərini yoxlayın.
4. `DATABASE_URL` üçün davamlı PostgreSQL provayderinin bağlantı ünvanını əlavə edin.
5. `SECRET_KEY`-i təsadüfi uzun məxfi dəyər edin.

Diqqət: Render Free Web Service 15 dəqiqə fəaliyyətsizlikdən sonra yuxuya gedir; ilk sorğu təxminən 1 dəqiqə çəkə bilər. Render-in pulsuz Postgres bazası 30 gündən sonra bitir. İstehsalat market satışları üçün pulsuz demo hostinqinə etibar etməyin; davamlı və ehtiyat nüsxəli DB seçin. Pulsuz hostinq həqiqi 24/7 fasiləsiz işləməyə zəmanət vermir.

## Vacib təhlükəsizlik qeydləri
- İlk yerləşdirmədən əvvəl `SECRET_KEY` mütləq dəyişdirilməlidir.
- Canlı istifadə üçün HTTPS, CSRF qoruması, ehtiyat nüsxə və PostgreSQL provayderinin dayanıqlılığı yoxlanmalıdır.
- Bu başlanğıc versiyası test üçündür; real pul dövriyyəsinə keçməzdən əvvəl sınaqdan keçirin.
