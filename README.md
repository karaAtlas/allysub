# AllySub (v0.1.0)

Oyun içi altyazıları ve konuşmaları gerçek zamanlı olarak yakalayıp Türkçe'ye çeviren, Windows için geliştirilmiş hafif ve otomatik bir masaüstü aracıdır.

## Özellikler

- **Otomatik Ekran Takibi (OCR):** `RapidOCR` ile belirlenen ekran bölgesindeki veya tüm ekrandaki altyazıları otomatik algılar ve gereksiz tekrarları filtreler.
- **Oyun Sesi Çevirisi:** `faster-whisper` desteği ile oyun içi sesleri dinleyip metne dökerek çevirir.
- **Çevrimiçi & Çevrimdışı Motorlar:** İnternet olmadan **NLLB-200** (`CTranslate2`) ile tamamen çevrimdışı veya **Google Translate** ile çevrimiçi çalışabilir.
- **Oyun Profilleri & Otomatik Algılama:** Oyunların kurulu olduğu klasörü tarayarak oyun açıldığında OCR'ı otomatik başlatır; her oyun için ayrı alan ve dil profili saklar.
- **Özelleştirilebilir Altyazı (Overlay):** Tıklamaları arkaya geçiren (click-through) şeffaf katman; yazı tipi, boyut ve renk özelleştirmesi.
- **Global Kısayollar:** Oyun içindeyken Alt+Tab yapmadan kontrol imkânı (arayüzden değiştirilebilir; varsayılan `F9` OCR Başlat/Durdur, `F10` Altyazı Gizle/Göster).
- **Sistem Tepsisi & Önbellek:** Saat yanına küçültme ve aynı cümleleri anında göstermek için kalıcı JSON çeviri önbelleği.

## Kurulum (Kullanıcılar İçin)

1. Sağ taraftaki [**Releases**](https://github.com/karaAtlas/allysub/releases) bölümünden `AllySub_Setup.exe` dosyasını indirin.
2. Kurulum sihirbazını çalıştırıp kurulumu tamamlayın ve masaüstü kısayolundan başlatın.

## Geliştirici Kurulumu (Kaynak Koddan)

```powershell
git clone [https://github.com/karaAtlas/allysub.git](https://github.com/karaAtlas/allysub.git)
cd allysub
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
