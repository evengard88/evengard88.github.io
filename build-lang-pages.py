#!/usr/bin/env python3
"""
One page per language for the landing: English at /, the rest at /ru/, /de/, … — the layout
search engines expect (Google indexes a URL in ONE language; text swapped in by a script on a
single URL is never seen in the other twelve).

Source of truth stays landing/index.html — the English page with every translation in its
script (the `L` table). This script:
  - writes landing/<lang>/index.html with the text, title, description and social tags already
    in that language (no script needed to read it), relative links made absolute;
  - rewrites the hreflang block and the footer language links on every page, the root included;
  - renders pricing.html in every language using pricing.json and pricing.css;
  - writes landing/sitemap.xml with each page and its language alternates.

Run after editing index.html:   python3 landing/build-lang-pages.py
Needs node (to read the translation table exactly as the browser does).
"""
import datetime
import hashlib
import html
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "https://snakemeasurer.com"
SRC = os.path.join(HERE, "index.html")

OG_LOCALE = {
    "en": "en_US", "ru": "ru_RU", "es": "es_ES", "fr": "fr_FR", "de": "de_DE", "pt": "pt_BR",
    "it": "it_IT", "uk": "uk_UA", "nl": "nl_NL", "pl": "pl_PL", "ja": "ja_JP", "ko": "ko_KR", "ar": "ar_AR",
}
# Only these translations are shipped in composeApp/src/webMain/resources.
# Keep the same English fallback as policySuffix in the page's language-switching script.
POLICY_SUFFIX = {"en": "", **{code: f"-{code}" for code in ("ru", "es", "fr", "de", "pt", "it")}}


def page_url(code):
    return SITE + ("/" if code == "en" else f"/{code}/")


def path_url(code):
    return "/" if code == "en" else f"/{code}/"


def read_table(src):
    start = src.index("var L = {")
    end = src.index("/* Privacy/terms file suffixes", start)
    js = src[start:end].strip().rstrip(";") + ";\nprocess.stdout.write(JSON.stringify(L));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def languages(src):
    sel = src[src.index('id="langSelect"'):]
    sel = sel[:sel.index("</select>")]
    return re.findall(r'<option value="([a-z]{2})">([^<]+)</option>', sel)


def hreflang_block(langs):
    lines = ["    <!-- hreflang — one address per language (build-lang-pages.py) -->",
             f'    <link rel="alternate" hreflang="x-default" href="{page_url("en")}">']
    lines += [f'    <link rel="alternate" hreflang="{c}" href="{page_url(c)}">' for c, _ in langs]
    return "\n".join(lines) + "\n"


def replace_hreflang(page, langs):
    pat = re.compile(r'    <!-- hreflang[^\n]*-->\n(?:    <link rel="alternate" hreflang="[^"]+" href="[^"]+">\n)+')
    if not pat.search(page):
        sys.exit("hreflang block not found")
    return pat.sub(lambda m: hreflang_block(langs), page, count=1)


def lang_links(langs, current):
    parts = []
    for c, name in langs:
        cur = ' aria-current="page"' if c == current else ""
        parts.append(f'<a href="{path_url(c)}" hreflang="{c}" lang="{c}"{cur}>{html.escape(name)}</a>')
    return "".join(parts)


def replace_lang_links(page, langs, current):
    pat = re.compile(r'(<nav class="footer-langs" aria-label="Language">).*?(</nav>)', re.S)
    if not pat.search(page):
        sys.exit("footer-langs slot not found")
    return pat.sub(lambda m: m.group(1) + "<!--LANG_LINKS-->" + lang_links(langs, current) + m.group(2), page, count=1)


def set_attr_content(page, selector_re, value):
    """Set content="…" of the single tag matched by selector_re (a regex for the tag's start)."""
    pat = re.compile(r'(<meta ' + selector_re + r' content=")[^"]*(")')
    if not pat.search(page):
        sys.exit(f"meta not found: {selector_re}")
    return pat.sub(lambda m: m.group(1) + html.escape(value, quote=True) + m.group(2), page, count=1)


def localise(src, L, code, langs):
    s = L.get(code, {})
    en = L["en"]

    def t(key):
        return s.get(key) or en.get(key)

    page = src
    page = page.replace('<html lang="en">', f'<html lang="{code}"' + (' dir="rtl"' if code == "ar" else "") + ">", 1)

    title = f"{t('app_name')} — {t('hero_title')}"
    page = re.sub(r"<title>[^<]*</title>", lambda m: f"<title>{html.escape(title)}</title>", page, count=1)
    page = set_attr_content(page, r'name="description"', t("hero_sub"))
    if s.get("meta_keywords"):
        page = set_attr_content(page, r'name="keywords"', s["meta_keywords"])
    page = set_attr_content(page, r'property="og:title"', title)
    page = set_attr_content(page, r'property="og:description"', t("hero_sub"))
    page = set_attr_content(page, r'name="twitter:title"', title)
    page = set_attr_content(page, r'name="twitter:description"', t("hero_sub"))
    page = set_attr_content(page, r'property="og:url"', page_url(code))
    page = page.replace(f'<link rel="canonical" href="{page_url("en")}">', f'<link rel="canonical" href="{page_url(code)}">', 1)
    page = set_attr_content(page, r'property="og:locale"', OG_LOCALE[code])
    page = page.replace(f'<meta property="og:locale:alternate" content="{OG_LOCALE[code]}">',
                        f'<meta property="og:locale:alternate" content="{OG_LOCALE["en"]}">', 1)

    # Visible text: what the page's script would put there, already in the HTML.
    def text_sub(m):
        key = m.group(3)
        val = t(key)
        return m.group(1) + (html.escape(val, quote=False) if val else m.group(4)) + m.group(5)
    page = re.sub(r'(<(\w+)\b[^>]*\bdata-t="([^"]+)"[^>]*>)(.*?)(</\2>)', text_sub, page, flags=re.S)

    def aria_sub(m):
        val = t(m.group(2))
        return m.group(1) + (html.escape(val, quote=True) if val else m.group(3)) + m.group(4)
    page = re.sub(r'(<[^>]*\bdata-t-aria="([^"]+)"[^>]*\baria-label=")([^"]*)(")', aria_sub, page)

    # Structured data: strings that are an English translation replaced by this language's.
    def ld_sub(m):
        block = m.group(0)
        for key, en_val in en.items():
            if not isinstance(en_val, str) or (len(en_val) < 12 and not re.fullmatch(r"q[0-9]+", key)) or not t(key) or t(key) == en_val:
                continue
            block = block.replace(json.dumps(en_val, ensure_ascii=False)[1:-1], json.dumps(t(key), ensure_ascii=False)[1:-1])
        if '"inLanguage"' not in block:
            block = block.replace('"@context"', f'"inLanguage": "{code}",\n        "@context"', 1)
        return block
    page = re.sub(r'<script type="application/ld\+json">.*?</script>', ld_sub, page, flags=re.S)

    # Match the first image request to the language before scripts run.
    if code == "ru":
        for layout in ("wide", "phone"):
            stem = f"/assets/hero-measurement-{layout}"
            page = page.replace(f'"{stem}.webp"', f'"{stem}-ru.webp"')
        page = page.replace(f'alt="{en["hero_photo"]}"', f'alt="{html.escape(t("hero_photo"), quote=True)}"')

    # Store badges and policy links, as the script would set them.
    apple = "en" if code in ("uk", "ar") else code
    page = re.sub(r'src="badges/app-store-en\.svg"', f'src="/badges/app-store-{apple}.svg"', page)
    page = re.sub(r'src="badges/google-play-en\.png"', f'src="/badges/google-play-{code}.png"', page)
    suffix = POLICY_SUFFIX.get(code, "")
    # The root has real links after the first generation; don't require the old href="#" stub.
    page = re.sub(r'<a href="[^"]*" id="privacyLink"', f'<a href="/app/privacy-policy{suffix}.html" id="privacyLink"', page, count=1)
    page = re.sub(r'<a href="[^"]*" id="termsLink"', f'<a href="/app/terms{suffix}.html" id="termsLink"', page, count=1)

    page = page.replace('href="/pricing.html"', f'href="/{code}/pricing.html"')
    # "What's new" has its own page per language (build-whats-new.py).
    page = page.replace('href="/whats-new.html"', f'href="/{code}/whats-new.html"')
    page = page.replace('href="/whats-new/', f'href="/{code}/whats-new/')

    # The page's script: this page's language, not a guess.
    if "var PAGE_LANG = 'en'; /*PAGE_LANG*/" not in page:
        sys.exit("PAGE_LANG marker not found")
    page = page.replace("var PAGE_LANG = 'en'; /*PAGE_LANG*/", f"var PAGE_LANG = '{code}'; /*PAGE_LANG*/", 1)

    # Relative addresses would resolve under /<lang>/: make them absolute.
    page = re.sub(r'\b(src|href)="(?!https?:|/|#|mailto:|tel:|data:)([^"]+)"', r'\1="/\2"', page)

    page = replace_lang_links(page, langs, code)
    return page


def build_pricing(translations, langs):
    """Render the approved US offers on the SM paywall, including prices without JavaScript."""
    with open(os.path.join(HERE, "pricing.json"), encoding="utf-8") as f:
        copy = json.load(f)
    if set(copy) != {code for code, _ in langs} or any(set(t) != set(copy["en"]) for t in copy.values()):
        sys.exit("pricing.json must contain the same fields for every site language")
    with open(os.path.join(HERE, "pricing.css"), "rb") as f:
        css = hashlib.sha256(f.read()).hexdigest()[:12]
    alternates = '\n'.join(
        f'    <link rel="alternate" hreflang="{lang}" href="{page_url(lang)}pricing.html">'
        for lang, _ in langs
    )
    icons = {
        "free": '<path d="M4 8V5a1 1 0 0 1 1-1h3m8 0h3a1 1 0 0 1 1 1v3m0 8v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><circle cx="12" cy="12" r="4"/>',
        "measurer": '<path d="m3 16 13-13 5 5L8 21zM7 12l2 2m1-5 3 3m0-6 2 2"/>',
        "premium": '<path d="M6 3h12a2 2 0 0 1 2 2v16H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM4 19c0-1 .9-2 2-2h14M8 12l3-3 2 2 3-4"/>',
    }
    for code, _ in langs:
        t = {key: html.escape(val) for key, val in copy[code].items()}
        nav = {key: html.escape(translations[code][key]) for key in ("whats_new", "terms", "privacy", "nav_cta")}
        heading = t["title"].replace("Snake Measurer", "Snake&nbsp;Measurer")
        home = path_url(code)
        suffix = POLICY_SUFFIX.get(code, "")
        direction = ' dir="rtl"' if code == 'ar' else ''
        options = '\n'.join(
            f'                    <option lang="{lang}" value="{path_url(lang)}pricing.html"{" selected" if code == lang else ""}>{html.escape(label)}</option>'
            for lang, label in langs
        )

        def usd(value):
            if code not in ("en", "ja", "ko", "ar"):
                value = value.replace(".", ",")
            amount = value + "\u00a0$" if code in ("fr", "ru", "de", "uk", "pl", "es", "it") else "$" + value
            return f'<bdi dir="ltr">{amount}</bdi>'

        def plan(kind, name, amount, keys):
            price = usd(amount)
            if kind != "free":
                price = f'{t["year"]} {price}' if code in ("ko", "ja") else f'{price} {t["year"]}'
            if kind == "measurer":
                description = f'''<dl class="billing">
                    <div><dt>{t["six"]}</dt><dd>{usd("4.99")}</dd></div>
                    <div><dt>{t["lifetime"]}</dt><dd>{usd("24.99")}</dd></div>
                </dl>'''
            else:
                description = f'<p class="billing">{t["start" if kind == "free" else "more"]}</p>'
            items = '\n'.join(f'                    <li>{t[key]}</li>' for key in keys)
            return f'''            <article class="plan {kind}">
                <h2><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{icons[kind]}</svg>{name}</h2>
                <p class="price">{price}</p>
                {description}
                <ul>
{items}
                </ul>
            </article>'''

        page = f'''<!DOCTYPE html>
<!-- Generated by landing/build-lang-pages.py from pricing.json and the shared landing translations. -->
<html lang="{code}"{direction}>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{t["title"]}</title>
    <meta name="description" content="{t["free"]} · Measurer · Premium. {t["intro"]}">
    <link rel="canonical" href="{page_url(code)}pricing.html">
    <link rel="alternate" hreflang="x-default" href="{SITE}/pricing.html">
{alternates}
    <meta name="theme-color" content="#F2F2F7" media="(prefers-color-scheme: light)">
    <meta name="theme-color" content="#141416" media="(prefers-color-scheme: dark)">
    <link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
    <link rel="icon" type="image/x-icon" href="/favicon.ico">
    <script>(function(){{try{{var s=localStorage.getItem('landing_theme');if(s==='dark'||(s!=='light'&&matchMedia('(prefers-color-scheme: dark)').matches))document.documentElement.classList.add('dark');}}catch(e){{}}}})();</script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Onest:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/site.css">
    <link rel="stylesheet" href="/pricing.css?v={css}">
</head>
<body>
    <header>
        <div class="header-inner">
            <a href="{home}" class="logo"><img src="/icon-192.png" alt="" width="32" height="32"><span>Snake Measurer</span></a>
            <nav class="nav-links">
                <a class="opt" href="{home}">{t["home"]}</a>
                <a class="opt" href="{home}whats-new.html">{nav["whats_new"]}</a>
                <a class="opt btn" href="/app/">{nav["nav_cta"]}</a>
                <select class="lang-select" aria-label="Language" onchange="location.assign(this.value)">
{options}
                </select>
            </nav>
        </div>
    </header>
    <main>
        <h1>{heading}</h1>
        <p class="subtitle">{t["intro"]}</p>
        <div class="plans">
{plan("free", t["free"], "0", ["snakes", "saved", "trial", "basic"])}
{plan("measurer", "Measurer", "7.99", ["profiles10", "unlimited", "auto", "basic"])}
{plan("premium", "Premium", "12.99", ["profiles150", "unlimited", "schedules", "photos"])}
        </div>
        <p class="note account">{t["account"]}</p>
        <p class="note">{t["region"]}</p>
        <a class="btn" href="/app/">{t["open"]}</a>
        <section class="manage">
            <h2>{t["manage"]}</h2>
            <p>{t["renew"]}</p>
            <div class="stores">
                <a href="https://apps.apple.com/account/subscriptions">App Store</a>
                <a href="https://play.google.com/store/account/subscriptions">Google Play</a>
            </div>
            <p>{t["web"]}</p>
            <a href="/refund-policy.html">{t["refund"]}</a>
        </section>
    </main>
    <footer>
        <div class="legal">
            <a href="{home}">{t["home"]}</a>
            <a href="{home}whats-new.html">{nav["whats_new"]}</a>
            <a href="/app/terms{suffix}.html">{nav["terms"]}</a>
            <a href="/app/privacy-policy{suffix}.html">{nav["privacy"]}</a>
            <a dir="ltr" href="mailto:support@snakemeasurer.com">support@snakemeasurer.com</a>
        </div>
        <p>© 2026 Snake Measurer</p>
    </footer>
</body>
</html>
'''
        with open(os.path.join(HERE, home.strip('/'), 'pricing.html'), 'w', encoding='utf-8') as f:
            f.write(page)


def main():
    src = open(SRC, encoding="utf-8").read()
    L = read_table(src)
    langs = languages(src)
    codes = [c for c, _ in langs]
    missing = [c for c in codes if c not in L]
    if missing:
        sys.exit(f"no translations for {missing}")

    root = replace_lang_links(replace_hreflang(src, langs), langs, "en")
    root = root.replace('<a href="#" id="privacyLink"', '<a href="/app/privacy-policy.html" id="privacyLink"', 1)
    root = root.replace('<a href="#" id="termsLink"', '<a href="/app/terms.html" id="termsLink"', 1)
    if root != src:
        open(SRC, "w", encoding="utf-8").write(root)

    for code in codes:
        if code == "en":
            continue
        out_dir = os.path.join(HERE, code)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(localise(root, L, code, langs))

    build_pricing(L, langs)
    today = datetime.date.today().isoformat()
    alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c}" href="{page_url(c)}"/>' for c in codes)
    alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{page_url("en")}"/>'
    urls = []
    for c in codes:
        urls.append(f"  <url>\n    <loc>{page_url(c)}</loc>\n    <lastmod>{today}</lastmod>\n    <priority>{'1.0' if c == 'en' else '0.9'}</priority>{alts}\n  </url>")
    wn_alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c}" href="{SITE}{"/whats-new.html" if c == "en" else f"/{c}/whats-new.html"}"/>' for c in codes)
    wn_alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}/whats-new.html"/>'
    for c in codes:
        loc = SITE + ("/whats-new.html" if c == "en" else f"/{c}/whats-new.html")
        urls.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{today}</lastmod>\n    <priority>0.6</priority>{wn_alts}\n  </url>")
    # Release posts (build-whats-new.py): one URL per language that has the text, linked as alternates.
    import glob
    posts = {}
    for f in glob.glob(os.path.join(HERE, "whats-new", "*", "index.html")) + glob.glob(os.path.join(HERE, "*", "whats-new", "*", "index.html")):
        rel = os.path.relpath(os.path.dirname(f), HERE).split(os.sep)
        lang, ver = ("en", rel[1]) if rel[0] == "whats-new" else (rel[0], rel[2])
        posts.setdefault(ver, {})[lang] = SITE + "/" + "/".join(rel) + "/"
    for ver, by_lang in sorted(posts.items()):
        p_alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c}" href="{u}"/>' for c, u in sorted(by_lang.items()))
        if "en" in by_lang:
            p_alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{by_lang["en"]}"/>'
        for c, u in sorted(by_lang.items()):
            urls.append(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{today}</lastmod>\n    <priority>0.5</priority>{p_alts}\n  </url>")
    pricing_alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c}" href="{page_url(c)}pricing.html"/>' for c in codes)
    pricing_alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}/pricing.html"/>'
    for c in codes:
        urls.append(f"  <url>\n    <loc>{page_url(c)}pricing.html</loc>\n    <lastmod>{today}</lastmod>\n    <priority>0.7</priority>{pricing_alts}\n  </url>")
    # Privacy Policy and Terms intentionally carry noindex and must not be in the sitemap.
    for path, prio in [("/app/", "0.8"), ("/refund-policy.html", "0.3")]:
        urls.append(f"  <url>\n    <loc>{SITE}{path}</loc>\n    <lastmod>{today}</lastmod>\n    <priority>{prio}</priority>\n  </url>")
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
               + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap)
    print(f"pages: {len(codes) - 1} languages + root; sitemap: {len(urls)} urls")


if __name__ == "__main__":
    main()
