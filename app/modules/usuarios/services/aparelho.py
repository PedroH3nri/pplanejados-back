NAVEGADORES = (
    ("Edg/", "Edge"),
    ("OPR/", "Opera"),
    ("SamsungBrowser/", "Samsung Internet"),
    ("Firefox/", "Firefox"),
    ("FxiOS/", "Firefox"),
    ("CriOS/", "Chrome"),
    ("Chrome/", "Chrome"),
    ("Safari/", "Safari"),
)
SISTEMAS = (
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("Windows", "Windows"),
    ("Mac OS X", "Mac"),
    ("Macintosh", "Mac"),
    ("CrOS", "Chromebook"),
    ("Linux", "Linux"),
)


def nome_do_aparelho(user_agent: str | None) -> str:
    """Resume o User-Agent em "navegador no sistema", sem guardar o texto completo."""
    texto = (user_agent or "")[:512]
    navegador = next((nome for marca, nome in NAVEGADORES if marca in texto), "Navegador")
    sistema = next((nome for marca, nome in SISTEMAS if marca in texto), None)
    return f"{navegador} no {sistema}" if sistema else navegador
