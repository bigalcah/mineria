import requests
import redis
import time
import re
import ast, os
import sys

# Flush config for immediate logs without buffering
sys.stdout.reconfigure(line_buffering=True)

r = redis.Redis(host="redis", port=6379, decode_responses=True)

GITHUB_API = "https://api.github.com"
GITHUB_TOKEN = os.getenv('GITHUB_TOKEN')
HEADERS = {}
if GITHUB_TOKEN:
    HEADERS["Authorization"] = f"Bearer {GITHUB_TOKEN}"


def get_repositories(lang, page):
    url = f"{GITHUB_API}/search/repositories"
    params = {
        "q": f"language:{lang}",
        "sort": "stars",
        "order": "desc",
        "per_page": 2,
        "page": page
    }
    try:
        res = requests.get(url, headers=HEADERS, params=params)
        return res.json().get("items", [])
    except requests.exceptions.RequestException as e:
        print(f"Network error in get_repositories: {e}")
        return []


def get_repo_files(owner, repo):
    url = f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
    try:
        res = requests.get(url, headers=HEADERS)
    except requests.exceptions.RequestException as e:
        print(f"Network error in get_repo_files: {e}")
        return []

    if res.status_code != 200:
        return []

    data = res.json()
    return data.get("tree", [])


def get_file_content(owner, repo, path):
    url = f"{GITHUB_API}/repos/{owner}/{repo}/contents/{path}"
    try:
        res = requests.get(url, headers=HEADERS)
    except requests.exceptions.RequestException as e:
        print(f"Network error in get_file_content: {e}")
        return None

    if res.status_code == 403:
        reset = int(res.headers.get("X-RateLimit-Reset", time.time() + 60))
        sleep_time = max(0, reset - int(time.time())) + 1
        print(f"Rate limit hit in get_file_content! Sleeping for {sleep_time}s")
        time.sleep(sleep_time)
        return get_file_content(owner, repo, path)

    if res.status_code != 200:
        return None

    data = res.json()
    if data.get("encoding") == "base64":
        import base64
        return base64.b64decode(data["content"]).decode("utf-8", errors="ignore")

    return None

# ----------------------------
# Parsing Python
# ----------------------------

def extract_python_functions(code):
    words = []
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                words += split_words(node.name)
    except:
        pass
    return words

# ----------------------------
# Parsing Java (regex simple)
# ----------------------------

def extract_java_functions(code):
    words = []
    # Captura firmas más complejas ignorando generic types y modificadores
    pattern = r'(?:public|private|protected|static|final|native|synchronized|abstract|transient|\s)*\s+[\w\<\>\[\]\?\,\s]+\s+([a-zA-Z_]\w*)\s*\('

    matches = re.findall(pattern, code)

    for match in matches:
        name = match
        # Evitar palabras reservadas de Java que puedan haberse colado
        if name not in ['if', 'for', 'while', 'switch', 'catch', 'new']:
            words += split_words(name)

    return words

# ----------------------------
# Normalización nombres
# ----------------------------

def split_words(name):
    parts = name.split('_')
    words = []

    for part in parts:
        words += re.findall(r'[A-Z]?[a-z]+', part)

    return [w.lower() for w in words if w]

# ----------------------------
# MAIN
# ----------------------------

def main():
    print("Miner REAL iniciado...")

    page = 1
    while True:
        for query_lang in ["python", "java"]:
            repos = get_repositories(query_lang, page)

            for repo in repos:
                owner = repo["owner"]["login"]
                name = repo["name"]

                print(f"Procesando: {owner}/{name} (Lang: {query_lang}, Page: {page})")

                files = get_repo_files(owner, name)

                for f in files:
                    path = f["path"]

                    if path.endswith(".py") or path.endswith(".java"):
                        content = get_file_content(owner, name, path)

                        if not content:
                            continue

                        if path.endswith(".py"):
                            words = extract_python_functions(content)
                            lang = "python"
                        else:
                            words = extract_java_functions(content)
                            lang = "java"

                        for w in words:
                            r.publish("words", f"{lang}:{w}")

        page += 1
        time.sleep(15)

if __name__ == "__main__":
    main()