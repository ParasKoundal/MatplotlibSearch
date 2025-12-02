import matplotlib
import matplotlib.pyplot as plt
import mpl_toolkits.mplot3d
import pkgutil
import inspect
import json
import importlib
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

# ---------------------------------------------------------
# 1. SCANNING LOGIC
# ---------------------------------------------------------
print("1. Scanning local Matplotlib library...")

raw_items = []
seen_entries = set()

def get_doc_summary(obj):
    try:
        doc = inspect.getdoc(obj)
        if not doc: return ""
        summary = doc.split('\n\n')[0].replace('\n', ' ')
        return summary[:200] + "..." if len(summary) > 200 else summary
    except: return ""

def construct_candidate_url(fqn, module_name):
    if "mpl_toolkits" in module_name: return None 
    return f"https://matplotlib.org/stable/api/_as_gen/{fqn}.html"

def get_search_url(term):
    return f"https://matplotlib.org/stable/search.html?q={term}"

def add_item(name, obj, module_name, parent_class=None):
    unique_key = (id(obj), parent_class if parent_class else "root")
    if unique_key in seen_entries: return
    seen_entries.add(unique_key)

    try: sig = str(inspect.signature(obj))
    except: sig = "()"

    if parent_class:
        fqn = f"{module_name}.{parent_class}.{name}"
        title = f"{parent_class}.{name}"
        if "SecondaryAxis" in parent_class: full_code = f"secax.{name}{sig}"
        elif "Axes" in parent_class: full_code = f"ax.{name}{sig}"
        elif "Figure" in parent_class: full_code = f"fig.{name}{sig}"
        else: full_code = f"obj.{name}{sig}"
    else:
        fqn = f"{module_name}.{name}"
        title = name
        full_code = f"plt.{name}{sig}" if module_name == 'matplotlib.pyplot' else f"{module_name}.{name}{sig}"

    clean_cat = module_name.replace('matplotlib.', '').replace('mpl_toolkits.', '').split('.')[0].upper()
    
    raw_items.append({
        "cat": clean_cat,
        "title": title,
        "desc": get_doc_summary(obj),
        "code": full_code,
        "candidate_url": construct_candidate_url(fqn, module_name),
        "search_url": get_search_url(title)
    })

target_modules = [
    'matplotlib.pyplot', 'matplotlib.axes', 'matplotlib.figure',
    'matplotlib.artist', 'matplotlib.animation', 'matplotlib.colors',
    'matplotlib.cm', 'matplotlib.dates', 'matplotlib.ticker',
    'matplotlib.patches', 'matplotlib.lines', 'matplotlib.widgets',
    'mpl_toolkits.mplot3d'
]

try:
    from matplotlib.axes import SecondaryAxis
    if 'matplotlib.axes' not in target_modules: target_modules.append('matplotlib.axes')
except ImportError: pass

for mod_name in target_modules:
    try:
        module = importlib.import_module(mod_name)
        for name, obj in inspect.getmembers(module):
            if name.startswith('_'): continue
            if mod_name == 'matplotlib.pyplot' and inspect.isclass(obj): continue
            
            if inspect.isfunction(obj):
                if hasattr(obj, '__module__') and obj.__module__ and 'matplotlib' in obj.__module__:
                    add_item(name, obj, mod_name)
            
            if inspect.isclass(obj):
                if hasattr(obj, '__module__') and obj.__module__ and 'matplotlib' in obj.__module__:
                    add_item(name, obj, mod_name)
                    for method_name, method in inspect.getmembers(obj):
                        if not method_name.startswith('_') and inspect.isfunction(method):
                             add_item(method_name, method, mod_name, parent_class=name)
    except ImportError: pass

for key, default in matplotlib.rcParams.items():
    raw_items.append({
        "cat": "CONFIG",
        "title": key,
        "desc": f"Default: {default}",
        "code": f"plt.rcParams['{key}'] = {default}",
        "candidate_url": "https://matplotlib.org/stable/users/explain/customizing.html",
        "search_url": get_search_url(key)
    })

print(f"   -> Found {len(raw_items)} items.")

# ---------------------------------------------------------
# 2. VALIDATION LOGIC
# ---------------------------------------------------------
print("\n2. Validating URLs...")

final_database = []

def check_url(item):
    url = item["candidate_url"]
    if not url:
        item["direct_url"] = None
        return item
    try:
        req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=3) as response:
            if response.getcode() == 200: item["direct_url"] = url
            else: item["direct_url"] = None
    except Exception:
        item["direct_url"] = None
    del item["candidate_url"]
    return item

with ThreadPoolExecutor(max_workers=50) as executor:
    futures = [executor.submit(check_url, item) for item in raw_items]
    for i, future in enumerate(as_completed(futures)):
        final_database.append(future.result())
        if i % 500 == 0: print(f"   -> Verified {i}/{len(raw_items)}...")

print("   -> Validation Complete.")

# ---------------------------------------------------------
# 3. HTML GENERATION
# ---------------------------------------------------------
html_template = """
<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <title>Matplotlib Complete Index</title>
    <style>
        :root {
            --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            --mono: "SF Mono", "Fira Code", Consolas, monospace;
            --radius: 16px;
            --shadow-sm: 0 2px 8px rgba(0,0,0,0.08);
            --shadow-lg: 0 12px 32px rgba(0,0,0,0.12);
            --trans: 0.3s cubic-bezier(0.2, 0.8, 0.2, 1);
        }

        [data-theme="dark"] {
            --bg: #0f0f11;
            --surface: #1c1c1e;
            --surface-hover: #2c2c2e;
            --text: #ffffff;
            --text-sub: #8e8e93;
            --border: #2c2c2e;
            --accent: #0a84ff;
            --accent-glow: rgba(10, 132, 255, 0.15);
            --code-bg: #111112;
            --header-bg: rgba(28, 28, 30, 0.8);
        }

        [data-theme="light"] {
            --bg: #f2f2f7;
            --surface: #ffffff;
            --surface-hover: #ffffff;
            --text: #000000;
            --text-sub: #636366;
            --border: #e5e5ea;
            --accent: #007aff;
            --accent-glow: rgba(0, 122, 255, 0.1);
            --code-bg: #f2f2f7;
            --header-bg: rgba(255, 255, 255, 0.8);
        }

        body {
            background-color: var(--bg);
            color: var(--text);
            font-family: var(--font);
            margin: 0;
            display: flex;
            flex-direction: column;
            height: 100vh;
            overflow: hidden;
            transition: background var(--trans);
        }

        /* --- HEADER --- */
        .header {
            background: var(--header-bg);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-bottom: 1px solid var(--border);
            padding: 20px 30px;
            display: flex;
            align-items: center;
            gap: 20px;
            z-index: 100;
        }

        .search-group {
            flex-grow: 1;
            display: flex;
            gap: 12px;
            max-width: 800px;
        }

        input {
            flex-grow: 1;
            padding: 14px 24px;
            font-size: 1rem;
            background: var(--surface);
            border: 1px solid transparent;
            color: var(--text);
            border-radius: 99px;
            outline: none;
            box-shadow: var(--shadow-sm);
            transition: var(--trans);
        }
        input:focus {
            box-shadow: 0 0 0 4px var(--accent-glow);
            border-color: var(--accent);
        }

        /* The Live Search Button in Header */
        .live-docs-btn {
            white-space: nowrap;
            display: flex;
            align-items: center;
            background: var(--surface);
            color: var(--accent);
            text-decoration: none;
            padding: 0 24px;
            border-radius: 99px;
            font-weight: 600;
            font-size: 0.9rem;
            border: 1px solid transparent;
            box-shadow: var(--shadow-sm);
            transition: var(--trans);
        }
        .live-docs-btn:hover {
            background: var(--surface-hover);
            transform: translateY(-1px);
            box-shadow: var(--shadow-lg);
        }

        .controls { display: flex; gap: 10px; margin-left: auto; }
        
        button {
            background: var(--surface);
            border: 1px solid transparent;
            color: var(--text-sub);
            padding: 10px 20px;
            font-weight: 600;
            border-radius: 99px;
            cursor: pointer;
            transition: var(--trans);
        }
        button:hover { background: var(--surface-hover); color: var(--text); }
        button.active { background: var(--text); color: var(--bg); }

        /* --- GRID --- */
        #container {
            flex-grow: 1;
            overflow-y: auto;
            padding: 30px;
        }

        .view-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
            gap: 20px;
        }
        
        .view-list {
            display: flex;
            flex-direction: column;
            gap: 12px;
            max-width: 900px;
            margin: 0 auto;
        }

        /* --- CARD --- */
        .card {
            background: var(--surface);
            border-radius: var(--radius);
            padding: 24px;
            display: flex;
            flex-direction: column;
            transition: var(--trans);
            border: 1px solid transparent;
            box-shadow: var(--shadow-sm);
        }
        .view-grid .card:hover {
            transform: translateY(-4px);
            box-shadow: var(--shadow-lg);
            border-color: var(--border);
        }

        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }
        
        .title {
            font-family: var(--mono);
            font-weight: 700;
            color: var(--accent);
            font-size: 0.95rem;
        }
        
        .cat {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-sub);
            background: var(--bg);
            padding: 4px 10px;
            border-radius: 8px;
        }

        .desc {
            font-size: 0.9rem;
            color: var(--text-sub);
            line-height: 1.6;
            margin-bottom: 20px;
            flex-grow: 1;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }

        .code-box {
            background: var(--code-bg);
            padding: 12px 16px;
            border-radius: 12px;
            font-family: var(--mono);
            font-size: 0.85rem;
            color: var(--text);
            margin-bottom: 20px;
            cursor: pointer;
            border: 1px solid transparent;
            transition: var(--trans);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .code-box:hover { border-color: var(--accent); background: var(--bg); }

        .actions { display: flex; gap: 10px; margin-top: auto; }
        
        .btn-link {
            flex-grow: 1;
            text-align: center;
            text-decoration: none;
            padding: 10px;
            border-radius: 10px;
            font-size: 0.85rem;
            font-weight: 600;
            transition: var(--trans);
            background: var(--bg);
            color: var(--text);
        }
        .btn-link:hover { background: var(--surface-hover); }
        
        .btn-primary { background: var(--accent); color: white; }
        .btn-primary:hover { opacity: 0.9; background: var(--accent); }
        
        .btn-icon { flex-grow: 0; width: 40px; display: flex; align-items: center; justify-content: center; }

        /* List View */
        .view-list .card { flex-direction: row; align-items: center; padding: 16px 24px; gap: 20px; }
        .view-list .card-header { margin: 0; width: 200px; flex-shrink: 0; flex-direction: column; align-items: flex-start; gap: 5px; }
        .view-list .desc { display: none; }
        .view-list .code-box { margin: 0; flex-grow: 1; margin-bottom: 0; }
        .view-list .actions { margin: 0; width: 220px; flex-shrink: 0; }

    </style>
</head>
<body>

<div class="header">
    <div class="search-group">
        <input type="text" id="search" placeholder="Search commands..." autofocus>
        <a href="https://matplotlib.org/stable/search.html" target="_blank" id="live-docs-btn" class="live-docs-btn">Search Online Docs</a>
    </div>
    <div class="controls">
        <button onclick="setView('grid')" id="btn-grid" class="active">Grid</button>
        <button onclick="setView('list')" id="btn-list">Rows</button>
        <button onclick="toggleTheme()">Theme</button>
    </div>
</div>

<div id="container" class="view-grid"></div>

<script>
    const DB = __DATA_JSON__;
    const container = document.getElementById('container');
    const searchInput = document.getElementById('search');
    const liveDocsBtn = document.getElementById('live-docs-btn');
    let currentTheme = 'dark';
    
    function setView(view) {
        container.className = `view-${view}`;
        document.getElementById('btn-grid').className = view === 'grid' ? 'active' : '';
        document.getElementById('btn-list').className = view === 'list' ? 'active' : '';
    }

    function toggleTheme() {
        currentTheme = currentTheme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', currentTheme);
    }

    function render(term = "") {
        container.innerHTML = "";
        term = term.toLowerCase().trim();
        const keywords = term.split(" ");
        let count = 0;

        // Update Live Button in Header
        if (term.length > 0) {
            liveDocsBtn.href = `https://matplotlib.org/stable/search.html?q=${term}`;
            liveDocsBtn.innerText = `Search Docs for "${term}"`;
        } else {
            liveDocsBtn.href = "https://matplotlib.org/stable/search.html";
            liveDocsBtn.innerText = "Search Online Docs";
        }

        for (const item of DB) {
            const text = (item.title + " " + item.cat + " " + item.desc).toLowerCase();
            if (!keywords.every(k => text.includes(k))) continue;
            
            count++;
            if (count > 60) break;

            const div = document.createElement('div');
            div.className = 'card';
            
            let actionButtons = '';
            if (item.direct_url) {
                actionButtons = `
                    <a href="${item.direct_url}" target="_blank" class="btn-link btn-primary">Direct Docs &#8599;</a>
                    <a href="${item.search_url}" target="_blank" class="btn-link btn-icon" title="Search Docs instead">&#128269;</a>
                `;
            } else {
                actionButtons = `
                    <a href="${item.search_url}" target="_blank" class="btn-link">Search Docs &#128269;</a>
                `;
            }

            div.innerHTML = `
                <div class="card-header">
                    <div class="title">${item.title}</div>
                    <span class="cat">${item.cat}</span>
                </div>
                <div class="desc">${item.desc}</div>
                <div class="code-box" onclick="copy(this)">${item.code}</div>
                <div class="actions">${actionButtons}</div>
            `;
            container.appendChild(div);
        }
        
        if (count === 0) container.innerHTML = '<div style="text-align:center; padding:40px; color:var(--text-sub);">No matches found. Try the button above.</div>';
    }

    function copy(el) {
        navigator.clipboard.writeText(el.innerText);
        const original = el.style.borderColor;
        el.style.borderColor = "var(--accent)";
        setTimeout(() => el.style.borderColor = original, 200);
    }

    let timeout;
    searchInput.addEventListener('input', (e) => {
        clearTimeout(timeout);
        timeout = setTimeout(() => render(e.target.value), 50);
    });

    render();
</script>
</body>
</html>
"""

print("3. Writing Final HTML file...")
final_html = html_template.replace("__DATA_JSON__", json.dumps(final_database))
with open("pltSearch.html", "w", encoding="utf-8") as f:
    f.write(final_html)

print("Done! Open 'mpl_final.html'.")
