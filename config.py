import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "China Weekly Newsletter")
EMAIL_TO = [e.strip() for e in os.getenv("EMAIL_TO", "").split(",") if e.strip()]
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")
PORT = int(os.getenv("PORT", 5000))

DB_PATH = os.path.join(os.path.dirname(__file__), "newsletter.db")

# Fuentes RSS — neutras/especializadas, sin sensacionalismo político
RSS_FEEDS = [
    # Medios chinos en inglés
    {"url": "https://www.chinadaily.com.cn/rss/china_rss.xml",         "source": "China Daily"},
    {"url": "https://www.chinadaily.com.cn/rss/business_rss.xml",      "source": "China Daily Business"},
    # Medios independientes con buena cobertura de China
    {"url": "https://www.sixthtone.com/feed",                          "source": "Sixth Tone"},
    {"url": "https://www.scmp.com/rss/91/feed",                        "source": "SCMP Tech"},
    {"url": "https://www.scmp.com/rss/4/feed",                         "source": "SCMP Science"},
    # Ciencia y tecnología con cobertura china
    {"url": "https://www.nature.com/natasia.rss",                      "source": "Nature Asia"},
    {"url": "https://feeds.feedburner.com/IeeeSpectrum",               "source": "IEEE Spectrum"},
    # General positivo / curiosidades
    {"url": "https://www.globaltimes.cn/rss/outbrain.xml",             "source": "Global Times"},
    {"url": "https://www.xinhuanet.com/english/rss/chinalatestnews.xml","source": "Xinhua"},
]

# Palabras clave para filtrar artículos relevantes (en inglés)
CHINA_KEYWORDS = [
    "china", "chinese", "beijing", "shanghai", "shenzhen", "hong kong",
    "huawei", "alibaba", "tencent", "baidu", "xiaomi", "byd",
    "yangtze", "pearl river", "tibetan", "silk road", "belt and road",
]

# Palabras clave para DESCARTAR (noticias sensacionalistas o políticas negativas)
DISCARD_KEYWORDS = [
    "genocide", "concentration camp", "uyghur detention", "crackdown dissidents",
    "spy balloon", "military threat", "invasion taiwan",
]

ARTICLES_PER_DAY = 5
NEWSLETTER_ARTICLES = 7  # artículos por newsletter semanal
