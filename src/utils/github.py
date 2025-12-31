import re

def extract_github_links(text: str) -> list[str]:
    """
    Extract all GitHub links from a string, including Markdown links.
    """
    markdown_url_pattern = re.compile(r'\[.*?\]\((https://github\.com/.*?)\)')
    plain_url_pattern = re.compile(r'https://github\.com/[^\s)]+')

    urls = markdown_url_pattern.findall(text)
    urls += [u for u in plain_url_pattern.findall(text) if u not in urls]
    return urls


def classify_github_link(url: str) -> str:
    """
    Classify a GitHub URL as 'root', 'repo', or 'unknown'.
    """
    url = url.split('?')[0].rstrip('/')
    path = url.replace('https://github.com/', '')

    if path and '/' not in path:
        return 'root'
    elif path.count('/') == 1:
        return 'repo'
    else:
        return 'unknown'


def extract_task_repos_from_text(text: str) -> list[str]:
    """
    Extract only task GitHub repos from text (body or subject),
    excluding root URLs and ignoring resume content.
    """
    urls = extract_github_links(text)
    task_repos = [url for url in urls if classify_github_link(url) == 'repo']
    return task_repos
