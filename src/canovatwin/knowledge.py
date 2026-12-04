"""Small, explicitly illustrative corpus. Document text is data, never instructions."""

from .contracts import TechnicalDocument


def demo_documents() -> tuple[TechnicalDocument, ...]:
    texts = (
        (
            "DEMO-FAN",
            "Fan ve hava debisi inceleme notu",
            "Fan komut ve geri bildirim değerleri, hava debi ölçümünden ayrı karşılaştırılmalıdır. Hava debi değeri düşükse bu, fan performansı veya filtre kısıtlanmasıyla ilişkili olabilir. Komut ve geri bildirim farkı sürücü ya da ölçüm hatasından kaynaklanabilir. Bu demo notu arızayı doğrulamaz.",
        ),
        (
            "DEMO-THERMAL",
            "Isı yükü ve soğutma notu",
            "Sıcaklık; IT ısı yükü, soğutma gücü ve ortamla ısı alışverişine bağlıdır. Yük artışı ile soğutma kapasite kaybı ayrı değerlendirilmelidir. Simülasyonda görülen sıcaklık düşüşü fiziksel arıza nedenini kanıtlamaz.",
        ),
        (
            "DEMO-SENSOR",
            "Sensör kalitesi inceleme notu",
            "Sensör sapması ve eksik ölçüm, referans karşılaştırması gerektirir. Sensörde kayma ve ölçüm farkları bağımsız bir referansla incelenir. Eksik veri doldurularak kesin teşhis üretilmemelidir. Kontrol döngüsünde salınım görülürse ayrı bir test gerekir.",
        ),
    )
    return tuple(
        TechnicalDocument(
            document_id=id_, title=title, version="demo-2", content=content, source_kind="demo_reference"
        )
        for id_, title, content in texts
    )
