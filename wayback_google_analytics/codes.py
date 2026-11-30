from bs4 import BeautifulSoup
import re


def _iter_script_blobs(html, include_gtm_iframes=False):
    """Yield inline script bodies, script src URLs, and optional GTM noscript iframe URLs."""
    if not html:
        return
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script"):
        src = script.get("src")
        if src:
            yield src
        if script.text:
            yield script.text
    if include_gtm_iframes:
        for iframe in soup.find_all("iframe"):
            src = iframe.get("src", "")
            if "googletagmanager.com/ns.html" in src:
                yield src


def get_UA_code(html):
    """Returns UA codes (w/o duplicates) from given html, or empty list if not found.

    Args:
        html (str): Raw html.

    Returns:
        ["UA-12345678-1", "UA-12345678-2", ...]
    """
    pattern = re.compile(r"(?<![A-Za-z0-9_-])UA-\d[\d-]{3,14}\d(?![A-Za-z0-9_-])")
    UA_codes = []
    for blob in _iter_script_blobs(html):
        UA_codes.extend(pattern.findall(blob))
    return list(dict.fromkeys(UA_codes))


def get_GA_code(html):
    """Returns GA4 codes (w/o duplicates) from given html, or empty list if not found.

    Args:
        html (str): Raw html.

    Returns:
        ["G-PSW1MY7HB4", "G-1234567890", ...]
    """
    pattern = re.compile(
        r"(?<![A-Za-z0-9_-])G-(?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{3,14}(?![A-Za-z0-9_-])"
    )
    GA_codes = []
    for blob in _iter_script_blobs(html):
        GA_codes.extend(pattern.findall(blob))
    return list(dict.fromkeys(GA_codes))


def get_GTM_code(html):
    """Returns GTM codes (w/o duplicates) from given html, or empty list if not found.

    Args:
        html (str): Raw html.

    Returns:
        ["GTM-5LK5XV6", "GTM-1234567890", ...]
    """
    pattern = re.compile(
        r"(?<![A-Za-z0-9_-])GTM-(?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{0,14}(?![A-Za-z0-9_-])"
    )
    GTM_codes = []
    for blob in _iter_script_blobs(html, include_gtm_iframes=True):
        GTM_codes.extend(pattern.findall(blob))
    return list(dict.fromkeys(GTM_codes))
