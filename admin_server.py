import os
import re
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
import shutil

PORT = 8000
SITE_JSON_PATH = os.path.join("data", "site.json")

BENGALI_DIGITS = {"0":"০", "1":"১", "2":"২", "3":"৩", "4":"৪", "5":"৫", "6":"৬", "7":"৭", "8":"৮", "9":"৯"}

def to_bn_digits(n):
    return "".join(BENGALI_DIGITS.get(ch, ch) for ch in str(n))

def load_site():
    if not os.path.exists(SITE_JSON_PATH):
        return {
            "sections": [
                {"id": "alochyo", "title": "আলোচ্য", "order": 1, "categories": []},
                {"id": "other", "title": "অন্যান্য", "order": 2, "categories": []}
            ],
            "categories": []
        }
    try:
        with open(SITE_JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading {SITE_JSON_PATH}: {e}")
        return {"sections": [], "categories": []}

    # Normalize structure if sections missing
    if "sections" not in data:
        cats = data.get("categories", [])
        data["sections"] = [
            {"id": "alochyo", "title": "আলোচ্য", "order": 1, "categories": cats},
            {"id": "other", "title": "অন্যান্য", "order": 2, "categories": []}
        ]
    data["categories"] = get_all_categories(data)
    return data

def save_site(site):
    os.makedirs(os.path.dirname(SITE_JSON_PATH), exist_ok=True)
    # Keep flat categories synchronized for backwards compatibility
    site["categories"] = get_all_categories(site)
    with open(SITE_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(site, f, ensure_ascii=False, indent=2)

def get_sections(site):
    return site.get("sections", [])

def get_all_categories(site):
    cats = []
    for sec in site.get("sections", []):
        for c in sec.get("categories", []):
            cat_copy = dict(c)
            cat_copy["section_id"] = sec.get("id")
            cats.append(cat_copy)
    return cats

def find_section_by_id(site, sec_id):
    for sec in site.get("sections", []):
        if sec.get("id") == sec_id:
            return sec
    return None

def find_section_and_category(site, cat_id):
    for sec in site.get("sections", []):
        for c in sec.get("categories", []):
            if c.get("id") == cat_id:
                return sec, c
    return None, None

def get_desktop_nav_html(site, prefix="", active_cat_id=None):
    sections = get_sections(site)
    html_parts = []
    for sec in sections:
        cats = sec.get("categories", [])
        if not cats:
            continue
        sec_title = sec.get("title", "")
        is_active = False
        if active_cat_id:
            is_active = any(c.get("id") == active_cat_id for c in cats)
        active_attr = ' class="active"' if is_active else ''

        items_html = []
        for c in cats:
            items_html.append(f'<li><a href="{prefix}{c["id"]}.html">{c["title"]}</a></li>')

        dropdown_body = "\n                        ".join(items_html)
        html_parts.append(f'''<li class="dropdown">
                    <a href="#" onclick="event.preventDefault();"{active_attr}>{sec_title}</a>
                    <ul class="dropdown-menu">
                        {dropdown_body}
                    </ul>
                </li>''')
    return "\n                ".join(html_parts)

def get_mobile_nav_html(site, prefix="", active_cat_id=None):
    sections = get_sections(site)
    html_parts = []
    for sec in sections:
        cats = sec.get("categories", [])
        if not cats:
            continue
        sec_id = sec.get("id", "")
        sec_title = sec.get("title", "")

        items_html = []
        for c in cats:
            items_html.append(f'<li><a href="{prefix}{c["id"]}.html">{c["title"]}</a></li>')

        dropdown_body = "\n                    ".join(items_html)
        html_parts.append(f'''<li>
                <a href="#" onclick="toggleMobileSub(event, 'mobile-sec-{sec_id}')">{sec_title} ▾</a>
                <ul class="mobile-sub-menu" id="mobile-sec-{sec_id}">
                    {dropdown_body}
                </ul>
            </li>''')
    return "\n            ".join(html_parts)

def render_block(b):
    b_type = b.get("type", "text")
    content = b.get("content", "").strip()
    if not content:
        return ""
    if b_type == "arabic":
        return f'            <div class="section arabic-verse">{content}</div>'
    elif b_type == "english":
        return f'            <div class="section english-translation">{content}</div>'
    elif b_type == "bangla":
        return f'            <div class="section bangla-translation">{content}</div>'
    elif b_type == "reference":
        return f'            <div class="reference-bar">{content}</div>'
    elif b_type == "heading":
        return f'            <h2 class="card-heading">{content}</h2>'
    elif b_type == "note":
        return f'            <div class="section note-content">{content}</div>'
    else:
        return f'            <div class="section text-content">{content}</div>'

def render_card(card):
    blocks = card.get("blocks", [])
    rendered_blocks = [render_block(b) for b in blocks]
    valid_blocks = [rb for rb in rendered_blocks if rb]
    blocks_html = "\n".join(valid_blocks)
    return f'        <div class="dua-card">\n{blocks_html}\n        </div>'

SUBPAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="bn">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" href="../media/logo.svg" type="image/svg+xml">
    <title>{title} - মিসবাহ</title>
    <link rel="stylesheet" href="../assets/style.css">
</head>

<body>

    <nav>
        <div class="nav-left">
            <a href="../index.html" class="logo">মিসবাহ</a>
        </div>

        <div class="nav-center">
            <p class="bismillah">بسم الله الرحمن الرحيم</p>
        </div>

        <div class="nav-right">
            <ul>
                <li><a href="../index.html">প্রচ্ছদ</a></li>
                {desktop_nav}
                <li><a href="../about.html">উদ্দেশ্য</a></li>
            </ul>
        </div>
    </nav>

    <nav class="mobile-nav">
        <div class="mobile-top-bar">
            <div class="m-left"><a href="../index.html" class="logo">মিসবাহ</a></div>
            <div class="m-center">
                <p class="mobile-bismillah">بسم الله</p>
            </div>
            <div class="m-right"><button class="hamburger" onclick="toggleMobileMenu()">☰</button></div>
        </div>
        <ul id="mobile-menu-list">
            <li><a href="../index.html">প্রচ্ছদ</a></li>
            {mobile_nav}
            <li><a href="../about.html">উদ্দেশ্য</a></li>
        </ul>
    </nav>

    <header class="{id}-hero" style="{header_style}">
        <h1 style="{h1_style}">{title}</h1>
    </header>

    <div class="container boxed">
        <div class="topic-label-section">সূচি</div>

        <div class="topics-grid">
{topics_grid}
        </div>
    </div>
    <br>

    <footer>
        <p class="text" style="color: gold; font-weight: bold; margin: 0;">السلام عليكم ورحمة الله وبركاته</p>
    </footer>

    <script>
        function toggleMobileMenu() {
            var menu = document.getElementById('mobile-menu-list');
            menu.classList.toggle('show');
        }
        function toggleMobileSub(e, id) {
            e.preventDefault();
            var targetId = id || 'mobile-sub';
            var sub = document.getElementById(targetId);
            if (sub) {
                sub.style.display = sub.style.display === 'block' ? 'none' : 'block';
            }
        }
        window.onclick = function (event) {
            if (!event.target.matches('.hamburger') && !event.target.closest('#mobile-menu-list')) {
                var menu = document.getElementById('mobile-menu-list');
                if (menu && menu.classList.contains('show')) {
                    menu.classList.remove('show');
                }
            }
        }
    </script>

</body>
</html>
"""

LEAF_TEMPLATE = """<!DOCTYPE html>
<html lang="bn">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" href="../../media/logo.svg" type="image/svg+xml">
    <title>{title} - মিসবাহ</title>
    <link rel="stylesheet" href="../../assets/style.css">
</head>

<body>

    <nav>
        <div class="nav-left">
            <a href="../../index.html" class="logo">মিসবাহ</a>
        </div>

        <div class="nav-center">
            <p class="bismillah">بسم الله الرحمن الرحيم</p>
        </div>

        <div class="nav-right">
            <ul>
                <li><a href="../../index.html">প্রচ্ছদ</a></li>
                {desktop_nav}
                <li><a href="../../about.html">উদ্দেশ্য</a></li>
            </ul>
        </div>
    </nav>

    <nav class="mobile-nav">
        <div class="mobile-top-bar">
            <div class="m-left"><a href="../../index.html" class="logo">মিসবাহ</a></div>
            <div class="m-center">
                <p class="mobile-bismillah">بسم الله</p>
            </div>
            <div class="m-right"><button class="hamburger" onclick="toggleMobileMenu()">☰</button></div>
        </div>
        <ul id="mobile-menu-list">
            <li><a href="../../index.html">প্রচ্ছদ</a></li>
            {mobile_nav}
            <li><a href="../../about.html">উদ্দেশ্য</a></li>
        </ul>
    </nav>

    <div class="header">
        {title}
    </div>
    <div class="master-container">
{sections_html}
    </div>

    <footer>
        <p class="text" style="color: gold; font-weight: bold; margin: 0;">السلام عليكم ورحمة الله وبركاته</p>
    </footer>

    <script>
        function toggleMobileMenu() {
            var menu = document.getElementById('mobile-menu-list');
            menu.classList.toggle('show');
        }
        function toggleMobileSub(e, id) {
            e.preventDefault();
            var targetId = id || 'mobile-sub';
            var sub = document.getElementById(targetId);
            if (sub) {
                sub.style.display = sub.style.display === 'block' ? 'none' : 'block';
            }
        }
        window.onclick = function (event) {
            if (!event.target.matches('.hamburger') && !event.target.closest('#mobile-menu-list')) {
                var menu = document.getElementById('mobile-menu-list');
                if (menu && menu.classList.contains('show')) {
                    menu.classList.remove('show');
                }
            }
        }
    </script>

</body>
</html>
"""

def render_sub_page(cat, site):
    os.makedirs("sub", exist_ok=True)
    cat_id = cat["id"]
    cat_title = cat["title"]
    header_image = cat.get("header_image", "").strip()

    if header_image:
        header_style = f"background: url('../media/{header_image}') center/cover; box-shadow: inset 0 0 0 1000px rgba(0, 0, 0, 0.3); padding: 70px 20px; text-align: center; color: white;"
        h1_style = "font-size: 3rem; margin: 0; text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.6);"
    else:
        header_style = "background-color: #064e3b; padding: 70px 20px; text-align: center; color: white;"
        h1_style = "font-size: 3rem; margin: 0;"

    topic_cards = []
    for idx, page in enumerate(cat.get("pages", []), 1):
        icon_html = f'\n                <div class="topic-icon">{page["icon"]}</div>' if page.get("icon") else ''
        card_html = f'''            <a href="../leaf/{cat_id}/{page["filename"]}" class="topic-card">{icon_html}
                <div class="topic-text">{page["title"]}</div>
            </a>'''
        topic_cards.append(card_html)
    topics_grid_html = "\n\n".join(topic_cards)

    desktop_nav = get_desktop_nav_html(site, prefix="", active_cat_id=cat_id)
    mobile_nav = get_mobile_nav_html(site, prefix="", active_cat_id=cat_id)

    html = SUBPAGE_TEMPLATE.replace("{id}", cat_id)
    html = html.replace("{title}", cat_title)
    html = html.replace("{header_style}", header_style)
    html = html.replace("{h1_style}", h1_style)
    html = html.replace("{desktop_nav}", desktop_nav)
    html = html.replace("{mobile_nav}", mobile_nav)
    html = html.replace("{topics_grid}", topics_grid_html)

    file_path = os.path.join("sub", f"{cat_id}.html")
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html)

def render_leaf_page(cat, page, site):
    cat_id = cat["id"]
    os.makedirs(os.path.join("leaf", cat_id), exist_ok=True)

    title = page.get("title", "")
    sections_data = page.get("sections")
    if not sections_data:
        sections_data = [{
            "section_title": page.get("section_title", ""),
            "cards": page.get("cards", [])
        }]

    rendered_sections = []
    for sec in sections_data:
        sec_title = (sec.get("section_title") or "").strip()
        sec_cards = sec.get("cards", [])
        cards_html = "\n\n".join(render_card(c) for c in sec_cards)
        parts = []
        if sec_title:
            parts.append(f'        <div class="section-title">{sec_title}</div>')
        if cards_html:
            parts.append(cards_html)
        if parts:
            rendered_sections.append("\n\n".join(parts))

    sections_html = "\n\n".join(rendered_sections)

    desktop_nav = get_desktop_nav_html(site, prefix="../../sub/", active_cat_id=cat_id)
    mobile_nav = get_mobile_nav_html(site, prefix="../../sub/", active_cat_id=cat_id)

    html = LEAF_TEMPLATE.replace("{title}", title)
    html = html.replace("{desktop_nav}", desktop_nav)
    html = html.replace("{mobile_nav}", mobile_nav)
    html = html.replace("{sections_html}", sections_html)

    file_path = os.path.join("leaf", cat_id, page["filename"])
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html)

def render_index(site):
    if not os.path.exists("index.html"):
        return
    with open("index.html", "r", encoding="utf-8") as f:
        content = f.read()

    sections = get_sections(site)
    section_blocks = []
    for sec in sections:
        cats = sec.get("categories", [])
        if not cats:
            continue
        sec_title = sec.get("title", "")
        cards = []
        for cat in cats:
            cards.append(f'''            <a href="sub/{cat["id"]}.html" class="subject-card">
                <h3>{cat["title"]}</h3>
                <p>{cat.get("description", "")}</p>
            </a>''')
        grid_body = "\n\n".join(cards)

        section_blocks.append(f'''        <section class="section-group">
            <h2 class="section-title"> {sec_title} </h2>
            <div class="subjects-grid">
{grid_body}
            </div>
        </section>''')

    sections_html = "\n\n".join(section_blocks)

    # 1. Update Sections Container
    if "<!-- SECTIONS_START -->" in content and "<!-- SECTIONS_END -->" in content:
        content = re.sub(
            r'<!-- SECTIONS_START -->.*?<!-- SECTIONS_END -->',
            f'<!-- SECTIONS_START -->\n{sections_html}\n        <!-- SECTIONS_END -->',
            content,
            flags=re.DOTALL
        )
    else:
        # Replace original single container
        pattern = r'(<div class="container"[^>]*>)(.*?)(</div>\s*<footer>)'
        content = re.sub(
            pattern,
            f'\\1\n        <!-- SECTIONS_START -->\n{sections_html}\n        <!-- SECTIONS_END -->\n    \\3',
            content,
            flags=re.DOTALL
        )

    # 2. Update Desktop Nav
    desk_nav = get_desktop_nav_html(site, prefix="sub/")
    if "<!-- DESKTOP_NAV_START -->" in content and "<!-- DESKTOP_NAV_END -->" in content:
        content = re.sub(
            r'<!-- DESKTOP_NAV_START -->.*?<!-- DESKTOP_NAV_END -->',
            f'<!-- DESKTOP_NAV_START -->\n                {desk_nav}\n                <!-- DESKTOP_NAV_END -->',
            content,
            flags=re.DOTALL
        )
    else:
        pattern = r'(<li><a href="index\.html"[^>]*>প্রচ্ছদ</a></li>\s*)(.*?)(<li><a href="about\.html">উদ্দেশ্য</a></li>)'
        content = re.sub(
            pattern,
            f'\\1<!-- DESKTOP_NAV_START -->\n                {desk_nav}\n                <!-- DESKTOP_NAV_END -->\n                \\3',
            content,
            flags=re.DOTALL
        )

    # 3. Update Mobile Nav
    mob_nav = get_mobile_nav_html(site, prefix="sub/")
    if "<!-- MOBILE_NAV_START -->" in content and "<!-- MOBILE_NAV_END -->" in content:
        content = re.sub(
            r'<!-- MOBILE_NAV_START -->.*?<!-- MOBILE_NAV_END -->',
            f'<!-- MOBILE_NAV_START -->\n            {mob_nav}\n            <!-- MOBILE_NAV_END -->',
            content,
            flags=re.DOTALL
        )
    else:
        pattern = r'(<li><a href="index\.html"[^>]*>প্রচ্ছদ</a></li>\s*)(.*?)(<li><a href="about\.html">উদ্দেশ্য</a></li>)'
        # In mobile menu
        sub_pattern = r'(<ul id="mobile-menu-list">\s*<li><a href="index\.html"[^>]*>প্রচ্ছদ</a></li>\s*)(.*?)(<li><a href="about\.html">উদ্দেশ্য</a></li>)'
        content = re.sub(
            sub_pattern,
            f'\\1<!-- MOBILE_NAV_START -->\n            {mob_nav}\n            <!-- MOBILE_NAV_END -->\n            \\3',
            content,
            flags=re.DOTALL
        )

    # 4. Ensure mobile toggle script supports target id
    if "var targetId = id || 'mobile-sub';" not in content:
        old_fn = "function toggleMobileSub(e) {\n            e.preventDefault();\n            var sub = document.getElementById('mobile-sub');\n            sub.style.display = sub.style.display === 'block' ? 'none' : 'block';\n        }"
        new_fn = "function toggleMobileSub(e, id) {\n            e.preventDefault();\n            var targetId = id || 'mobile-sub';\n            var sub = document.getElementById(targetId);\n            if (sub) {\n                sub.style.display = sub.style.display === 'block' ? 'none' : 'block';\n            }\n        }"
        content = content.replace(old_fn, new_fn)

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(content)

def render_about(site):
    if not os.path.exists("about.html"):
        return
    with open("about.html", "r", encoding="utf-8") as f:
        content = f.read()

    desk_nav = get_desktop_nav_html(site, prefix="sub/")
    if "<!-- DESKTOP_NAV_START -->" in content and "<!-- DESKTOP_NAV_END -->" in content:
        content = re.sub(
            r'<!-- DESKTOP_NAV_START -->.*?<!-- DESKTOP_NAV_END -->',
            f'<!-- DESKTOP_NAV_START -->\n                {desk_nav}\n                <!-- DESKTOP_NAV_END -->',
            content,
            flags=re.DOTALL
        )
    else:
        pattern = r'(<li><a href="index\.html"[^>]*>প্রচ্ছদ</a></li>\s*)(.*?)(<li><a href="about\.html"[^>]*>উদ্দেশ্য</a></li>)'
        content = re.sub(
            pattern,
            f'\\1<!-- DESKTOP_NAV_START -->\n                {desk_nav}\n                <!-- DESKTOP_NAV_END -->\n                \\3',
            content,
            flags=re.DOTALL
        )

    mob_nav = get_mobile_nav_html(site, prefix="sub/")
    if "<!-- MOBILE_NAV_START -->" in content and "<!-- MOBILE_NAV_END -->" in content:
        content = re.sub(
            r'<!-- MOBILE_NAV_START -->.*?<!-- MOBILE_NAV_END -->',
            f'<!-- MOBILE_NAV_START -->\n            {mob_nav}\n            <!-- MOBILE_NAV_END -->',
            content,
            flags=re.DOTALL
        )
    else:
        sub_pattern = r'(<ul id="mobile-menu-list">\s*<li><a href="index\.html"[^>]*>প্রচ্ছদ</a></li>\s*)(.*?)(<li><a href="[^"]*">উদ্দেশ্য</a></li>)'
        content = re.sub(
            sub_pattern,
            f'\\1<!-- MOBILE_NAV_START -->\n            {mob_nav}\n            <!-- MOBILE_NAV_END -->\n            \\3',
            content,
            flags=re.DOTALL
        )

    if "var targetId = id || 'mobile-sub';" not in content:
        old_fn = "function toggleMobileSub(e) {\n            e.preventDefault();\n            var sub = document.getElementById('mobile-sub');\n            sub.style.display = sub.style.display === 'block' ? 'none' : 'block';\n        }"
        new_fn = "function toggleMobileSub(e, id) {\n            e.preventDefault();\n            var targetId = id || 'mobile-sub';\n            var sub = document.getElementById(targetId);\n            if (sub) {\n                sub.style.display = sub.style.display === 'block' ? 'none' : 'block';\n            }\n        }"
        content = content.replace(old_fn, new_fn)

    with open("about.html", "w", encoding="utf-8") as f:
        f.write(content)

def render_all():
    site = load_site()
    sections = get_sections(site)
    for sec in sections:
        for cat in sec.get("categories", []):
            render_sub_page(cat, site)
            for page in cat.get("pages", []):
                render_leaf_page(cat, page, site)
    render_index(site)
    render_about(site)
    print("Successfully rendered all pages from site.json!")

class AdminRequestHandler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, PUT, DELETE")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def send_json(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(body, ensure_ascii=False).encode("utf-8"))

    def get_clean_path(self):
        url = urllib.parse.urlparse(self.path)
        path = url.path
        if path.startswith("/misbah"):
            path = path[7:]
        path = re.sub(r"/+", "/", path)
        return path, url

    def do_GET(self):
        clean_path, url = self.get_clean_path()

        if clean_path == "/api/structure":
            site = load_site()
            self.send_json(200, {
                "sections": get_sections(site),
                "categories": get_all_categories(site)
            })
            return

        elif clean_path == "/api/media":
            media_files = []
            if os.path.exists("media"):
                media_files = [f for f in sorted(os.listdir("media")) if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp'))]
            self.send_json(200, {"files": media_files})
            return

        elif clean_path == "/api/get-section":
            params = urllib.parse.parse_qs(url.query)
            sec_id = params.get("id", [""])[0].strip().lower()
            site = load_site()
            sec = find_section_by_id(site, sec_id)
            if sec:
                self.send_json(200, {"section": sec})
            else:
                self.send_json(404, {"error": "Section not found"})
            return

        elif clean_path == "/api/get-category":
            params = urllib.parse.parse_qs(url.query)
            cat_id = params.get("id", [""])[0].strip().lower()
            site = load_site()
            sec, cat = find_section_and_category(site, cat_id)
            if cat:
                self.send_json(200, {"category": cat, "section_id": sec.get("id") if sec else ""})
            else:
                self.send_json(404, {"error": "Category not found"})
            return

        elif clean_path == "/api/get-leaf-page":
            params = urllib.parse.parse_qs(url.query)
            cat_id = params.get("category", [""])[0].strip().lower()
            filename = params.get("filename", [""])[0].strip()
            site = load_site()
            sec, cat = find_section_and_category(site, cat_id)
            if cat:
                for page in cat.get("pages", []):
                    if page["filename"] == filename:
                        self.send_json(200, {"category": cat_id, "section_id": sec.get("id") if sec else "", "page": page})
                        return
            self.send_json(404, {"error": "Leaf page not found"})
            return

        elif clean_path == "/api/export-data":
            site = load_site()
            content = json.dumps(site, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="site.json"')
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        # Static files
        clean_path_norm = clean_path.rstrip("/")
        if clean_path_norm in ("", "/admin", "/admin.html"):
            file_path = "admin.html"
        elif clean_path_norm in ("/index", "/index.html"):
            file_path = "index.html"
        else:
            file_path = clean_path.lstrip("/")

        if os.path.exists(file_path) and os.path.isfile(file_path):
            self.send_response(200)
            if file_path.endswith(".html"):
                self.send_header("Content-Type", "text/html; charset=utf-8")
            elif file_path.endswith(".css"):
                self.send_header("Content-Type", "text/css; charset=utf-8")
            elif file_path.endswith(".js"):
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
            elif file_path.endswith(".svg"):
                self.send_header("Content-Type", "image/svg+xml")
            elif file_path.endswith((".png", ".jpg", ".jpeg")):
                self.send_header("Content-Type", "image/jpeg" if file_path.endswith((".jpg", ".jpeg")) else "image/png")
            elif file_path.endswith(".json"):
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_error(404, "File Not Found")

    def do_POST(self):
        clean_path, url = self.get_clean_path()
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)
        try:
            data = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception as e:
            self.send_json(400, {"error": f"Invalid JSON: {e}"})
            return

        # --- SECTION MANAGEMENT APIS ---
        if clean_path == "/api/create-section":
            sec_id = data.get("id", "").strip().lower()
            sec_title = data.get("title", "").strip()

            if not sec_id or not sec_title:
                self.send_json(400, {"error": "বিভাগ আইডি ও নাম আবশ্যক (ID and Title required)"})
                return

            if not re.match(r"^[a-z0-9_-]+$", sec_id):
                self.send_json(400, {"error": "বিভাগ আইডিতে শুধু ইংরেজি বর্ণ, সংখ্যা, হাইফেন বা আন্ডারস্কোর হতে পারে"})
                return

            site = load_site()
            if find_section_by_id(site, sec_id):
                self.send_json(400, {"error": f"বিভাগ '{sec_id}' ইতিমধ্যে বিদ্যমান"})
                return

            new_sec = {
                "id": sec_id,
                "title": sec_title,
                "order": len(get_sections(site)) + 1,
                "categories": []
            }
            site.setdefault("sections", []).append(new_sec)
            save_site(site)
            render_all()
            self.send_json(200, {"success": True, "section": new_sec})

        elif clean_path == "/api/edit-section":
            sec_id = data.get("id", "").strip().lower()
            sec_title = data.get("title", "").strip()

            if not sec_id or not sec_title:
                self.send_json(400, {"error": "বিভাগ আইডি ও নাম আবশ্যক"})
                return

            site = load_site()
            sec = find_section_by_id(site, sec_id)
            if not sec:
                self.send_json(404, {"error": "Section not found"})
                return

            sec["title"] = sec_title
            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        elif clean_path == "/api/delete-section":
            sec_id = data.get("id", "").strip().lower()
            if not sec_id:
                self.send_json(400, {"error": "Missing section ID"})
                return

            site = load_site()
            sections = get_sections(site)
            target_sec = find_section_by_id(site, sec_id)
            if not target_sec:
                self.send_json(404, {"error": "Section not found"})
                return

            # Clean up categories under this section
            for cat in target_sec.get("categories", []):
                cat_id = cat.get("id")
                sub_file = os.path.join("sub", f"{cat_id}.html")
                if os.path.exists(sub_file):
                    os.remove(sub_file)
                leaf_dir = os.path.join("leaf", cat_id)
                if os.path.exists(leaf_dir):
                    shutil.rmtree(leaf_dir)

            site["sections"] = [s for s in sections if s.get("id") != sec_id]
            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        elif clean_path == "/api/reorder-sections":
            order = data.get("order", [])
            if not isinstance(order, list):
                self.send_json(400, {"error": "Invalid order list"})
                return

            site = load_site()
            sec_map = {s["id"]: s for s in get_sections(site)}
            reordered = []
            for sid in order:
                if sid in sec_map:
                    reordered.append(sec_map.pop(sid))
            reordered.extend(sec_map.values())
            for idx, s in enumerate(reordered, 1):
                s["order"] = idx
            site["sections"] = reordered
            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        # --- CATEGORY MANAGEMENT APIS ---
        elif clean_path in ("/api/create-category", "/api/create-sub-page"):
            cat_id = data.get("id", "").strip().lower()
            cat_title = data.get("title", "").strip()
            cat_desc = data.get("description", "").strip()
            header_image = data.get("header_image", "").strip()
            sec_id = data.get("section_id", "").strip().lower()

            if not cat_id or not cat_title:
                self.send_json(400, {"error": "ক্যাটাগরি আইডি ও নাম আবশ্যক"})
                return

            if not re.match(r"^[a-z0-9_-]+$", cat_id):
                self.send_json(400, {"error": "ক্যাটাগরি আইডিতে শুধু ইংরেজি বর্ণ, সংখ্যা, হাইফেন হতে পারে"})
                return

            site = load_site()
            existing_sec, existing_cat = find_section_and_category(site, cat_id)
            if existing_cat:
                self.send_json(400, {"error": f"ক্যাটাগরি '{cat_id}' ইতিমধ্যে বিদ্যমান"})
                return

            sections = get_sections(site)
            target_sec = None
            if sec_id:
                target_sec = find_section_by_id(site, sec_id)
            if not target_sec:
                if sections:
                    target_sec = sections[0]
                else:
                    target_sec = {"id": "alochyo", "title": "আলোচ্য", "order": 1, "categories": []}
                    site["sections"] = [target_sec]

            new_cat = {
                "id": cat_id,
                "title": cat_title,
                "description": cat_desc,
                "header_image": header_image,
                "order": len(target_sec.get("categories", [])) + 1,
                "pages": []
            }
            target_sec.setdefault("categories", []).append(new_cat)
            save_site(site)
            render_all()
            self.send_json(200, {"success": True, "category": new_cat})

        elif clean_path == "/api/edit-category":
            cat_id = data.get("id", "").strip().lower()
            cat_title = data.get("title", "").strip()
            cat_desc = data.get("description", "").strip()
            header_image = data.get("header_image", "").strip()
            target_sec_id = data.get("section_id", "").strip().lower()

            if not cat_id or not cat_title:
                self.send_json(400, {"error": "ক্যাটাগরি আইডি ও নাম আবশ্যক"})
                return

            site = load_site()
            current_sec, cat = find_section_and_category(site, cat_id)
            if not cat:
                self.send_json(404, {"error": "ক্যাটাগরি পাওয়া যায়নি"})
                return

            cat["title"] = cat_title
            cat["description"] = cat_desc
            cat["header_image"] = header_image

            # Move category if section changed
            if target_sec_id and current_sec and current_sec.get("id") != target_sec_id:
                new_sec = find_section_by_id(site, target_sec_id)
                if new_sec:
                    current_sec["categories"] = [c for c in current_sec.get("categories", []) if c.get("id") != cat_id]
                    cat["order"] = len(new_sec.get("categories", [])) + 1
                    new_sec.setdefault("categories", []).append(cat)

            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        elif clean_path in ("/api/delete-category", "/api/delete-sub-page"):
            cat_id = data.get("id", "").strip().lower()
            if not cat_id:
                self.send_json(400, {"error": "Missing Category ID"})
                return

            site = load_site()
            for sec in get_sections(site):
                sec["categories"] = [c for c in sec.get("categories", []) if c.get("id") != cat_id]

            save_site(site)

            sub_file = os.path.join("sub", f"{cat_id}.html")
            if os.path.exists(sub_file):
                os.remove(sub_file)
            leaf_dir = os.path.join("leaf", cat_id)
            if os.path.exists(leaf_dir):
                shutil.rmtree(leaf_dir)

            render_all()
            self.send_json(200, {"success": True})

        elif clean_path == "/api/reorder-categories":
            sec_id = data.get("section_id", "").strip().lower()
            order = data.get("order", [])
            if not isinstance(order, list):
                self.send_json(400, {"error": "Invalid order list"})
                return

            site = load_site()
            if sec_id:
                sec = find_section_by_id(site, sec_id)
                if sec:
                    cat_map = {c["id"]: c for c in sec.get("categories", [])}
                    reordered = []
                    for cid in order:
                        if cid in cat_map:
                            reordered.append(cat_map.pop(cid))
                    reordered.extend(cat_map.values())
                    for idx, c in enumerate(reordered, 1):
                        c["order"] = idx
                    sec["categories"] = reordered
            else:
                # Global reordering across sections
                all_cats = {c["id"]: c for c in get_all_categories(site)}
                for sec in get_sections(site):
                    sec["categories"].sort(key=lambda c: order.index(c["id"]) if c["id"] in order else 999)
                    for idx, c in enumerate(sec["categories"], 1):
                        c["order"] = idx

            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        # --- LEAF PAGE MANAGEMENT APIS ---
        elif clean_path == "/api/create-leaf-page":
            cat_id = data.get("category", "").strip().lower()
            filename = data.get("filename", "").strip()
            if not filename.endswith(".html"):
                filename += ".html"
            title = data.get("title", "").strip()
            icon = data.get("icon", "").strip()
            section_title = data.get("section_title", "বিস্তারিত").strip()
            raw_sections = data.get("sections")
            raw_cards = data.get("cards")
            raw_items = data.get("items", [])

            if not cat_id or not filename or not title:
                self.send_json(400, {"error": "Missing required fields (category, filename, title)"})
                return

            site = load_site()
            sec, target_cat = find_section_and_category(site, cat_id)
            if not target_cat:
                self.send_json(404, {"error": f"ক্যাটাগরি '{cat_id}' পাওয়া যায়নি"})
                return

            for p in target_cat.get("pages", []):
                if p["filename"] == filename:
                    self.send_json(400, {"error": f"File '{filename}' already exists in '{cat_id}'"})
                    return

            slug = filename.replace('.html', '')
            if raw_sections is not None:
                normalized_sections = []
                all_cards = []
                card_idx = 0
                for s in raw_sections:
                    s_title = (s.get("section_title") or "").strip()
                    s_cards = []
                    for c in s.get("cards", []):
                        card_idx += 1
                        cid = c.get("id") or f"c_{cat_id}_{slug}_{card_idx}"
                        card_obj = {
                            "id": cid,
                            "order": len(s_cards) + 1,
                            "blocks": c.get("blocks", [])
                        }
                        s_cards.append(card_obj)
                        all_cards.append(card_obj)
                    normalized_sections.append({
                        "section_title": s_title,
                        "cards": s_cards
                    })
                cards = all_cards
                first_section_title = normalized_sections[0]["section_title"] if normalized_sections else section_title
            else:
                cards = []
                if raw_cards is not None:
                    for idx, c in enumerate(raw_cards, 1):
                        card_id = c.get("id") or f"c_{cat_id}_{slug}_{idx}"
                        cards.append({
                            "id": card_id,
                            "order": idx,
                            "blocks": c.get("blocks", [])
                        })
                else:
                    for idx, item in enumerate(raw_items, 1):
                        blocks = []
                        if item.get("arabic"):
                            blocks.append({"type": "arabic", "content": item["arabic"]})
                        if item.get("english"):
                            blocks.append({"type": "english", "content": item["english"]})
                        if item.get("bangla"):
                            blocks.append({"type": "bangla", "content": item["bangla"]})
                        if item.get("reference"):
                            blocks.append({"type": "reference", "content": item["reference"]})
                        cards.append({
                            "id": f"c_{cat_id}_{slug}_{idx}",
                            "order": idx,
                            "blocks": blocks
                        })
                normalized_sections = [{"section_title": section_title, "cards": cards}]
                first_section_title = section_title

            new_page = {
                "filename": filename,
                "title": title,
                "icon": icon,
                "section_title": first_section_title,
                "order": len(target_cat.get("pages", [])) + 1,
                "cards": cards,
                "sections": normalized_sections
            }
            target_cat.setdefault("pages", []).append(new_page)
            save_site(site)
            render_all()
            self.send_json(200, {"success": True, "page": new_page})

        elif clean_path == "/api/edit-leaf-page":
            cat_id = data.get("category", "").strip().lower()
            filename = data.get("filename", "").strip()
            title = data.get("title", "").strip()
            icon = data.get("icon", "").strip()
            section_title = data.get("section_title", "").strip()
            raw_sections = data.get("sections")
            cards = data.get("cards")

            if not cat_id or not filename:
                self.send_json(400, {"error": "Missing category or filename"})
                return

            site = load_site()
            sec, target_cat = find_section_and_category(site, cat_id)
            if not target_cat:
                self.send_json(404, {"error": "Category not found"})
                return

            target_page = None
            for p in target_cat.get("pages", []):
                if p["filename"] == filename:
                    target_page = p
                    break

            if not target_page:
                self.send_json(404, {"error": "Page not found"})
                return

            if title:
                target_page["title"] = title
            target_page["icon"] = icon

            slug = filename.replace('.html', '')
            if raw_sections is not None:
                normalized_sections = []
                all_cards = []
                card_idx = 0
                for s in raw_sections:
                    s_title = (s.get("section_title") or "").strip()
                    s_cards = []
                    for c in s.get("cards", []):
                        card_idx += 1
                        cid = c.get("id") or f"c_{cat_id}_{slug}_{card_idx}"
                        card_obj = {
                            "id": cid,
                            "order": len(s_cards) + 1,
                            "blocks": c.get("blocks", [])
                        }
                        s_cards.append(card_obj)
                        all_cards.append(card_obj)
                    normalized_sections.append({
                        "section_title": s_title,
                        "cards": s_cards
                    })
                target_page["sections"] = normalized_sections
                target_page["section_title"] = normalized_sections[0]["section_title"] if normalized_sections else section_title
                target_page["cards"] = all_cards
            else:
                if section_title:
                    target_page["section_title"] = section_title

                if cards is not None:
                    updated_cards = []
                    for idx, c in enumerate(cards, 1):
                        cid = c.get("id") or f"c_{cat_id}_{slug}_{idx}"
                        updated_cards.append({
                            "id": cid,
                            "order": idx,
                            "blocks": c.get("blocks", [])
                        })
                    target_page["cards"] = updated_cards
                    target_page["sections"] = [{
                        "section_title": target_page.get("section_title", ""),
                        "cards": updated_cards
                    }]

            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        elif clean_path == "/api/delete-leaf-page":
            cat_id = data.get("category", "").strip().lower()
            filename = data.get("filename", "").strip()
            if not cat_id or not filename:
                self.send_json(400, {"error": "Missing parameters"})
                return

            site = load_site()
            sec, target_cat = find_section_and_category(site, cat_id)
            if target_cat:
                target_cat["pages"] = [p for p in target_cat.get("pages", []) if p["filename"] != filename]

            save_site(site)
            leaf_file = os.path.join("leaf", cat_id, filename)
            if os.path.exists(leaf_file):
                os.remove(leaf_file)

            render_all()
            self.send_json(200, {"success": True})

        elif clean_path == "/api/reorder-pages":
            cat_id = data.get("category", "").strip().lower()
            order = data.get("order", [])
            if not cat_id or not isinstance(order, list):
                self.send_json(400, {"error": "Invalid parameters"})
                return

            site = load_site()
            sec, target_cat = find_section_and_category(site, cat_id)
            if target_cat:
                p_map = {p["filename"]: p for p in target_cat.get("pages", [])}
                reordered = []
                for fn in order:
                    if fn in p_map:
                        reordered.append(p_map.pop(fn))
                reordered.extend(p_map.values())
                for idx, p in enumerate(reordered, 1):
                    p["order"] = idx
                target_cat["pages"] = reordered

            save_site(site)
            render_all()
            self.send_json(200, {"success": True})

        elif clean_path == "/api/import-data":
            if not isinstance(data, dict):
                self.send_json(400, {"error": "Invalid site data structure."})
                return
            if "sections" not in data and "categories" in data:
                data["sections"] = [
                    {"id": "alochyo", "title": "আলোচ্য", "order": 1, "categories": data["categories"]},
                    {"id": "other", "title": "অন্যান্য", "order": 2, "categories": []}
                ]
            save_site(data)
            render_all()
            self.send_json(200, {"success": True})

        else:
            self.send_error(404, "Endpoint not found")

class ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True

if __name__ == "__main__":
    print(f"Starting local admin server on http://localhost:{PORT}")
    server = ReusableHTTPServer(("0.0.0.0", PORT), AdminRequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping admin server...")
        server.server_close()
