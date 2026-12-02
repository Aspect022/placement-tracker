"""Label links by where they go: forms, documents, job portals."""

from __future__ import annotations

from urllib.parse import urlparse

_APPLY_HOSTS = (
    "unstop.com",
    "hackerearth.com",
    "joinsuperset.com",
    "superset.com",
    "linkedin.com",
    "naukri.com",
    "myworkdayjobs.com",
    "lever.co",
    "greenhouse.io",
    "smartrecruiters.com",
    "freshteam.com",
    "hirist.com",
    "instahyre.com",
    "wellfound.com",
    "internshala.com",
    "hackerrank.com",
    "mettl.com",
    "amcat",
    "cocubes.com",
    "talentlms",
    "zohorecruit",
    "keka.com",
    "darwinbox",
)


def label_for(url: str) -> str:
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    path = urlparse(url).path.lower()
    if host == "forms.gle" or (host == "docs.google.com" and path.startswith("/forms")):
        return "Apply (Google Form)"
    if host in ("forms.office.com", "forms.microsoft.com") or host.endswith("typeform.com"):
        return "Apply (Form)"
    if host in (
        "drive.google.com",
        "docs.google.com",
        "1drv.ms",
        "onedrive.live.com",
    ) or host.endswith("sharepoint.com"):
        return "Document"
    if host in ("t.me", "telegram.me"):
        return "Telegram"
    if (
        any(h in host for h in _APPLY_HOSTS)
        or "career" in host
        or "/career" in path
        or "/jobs" in path
    ):
        return "Apply"
    if host.startswith(("chat.whatsapp.com", "wa.me")):
        return "WhatsApp group"
    return host or "Link"


def label_links(links: list[dict]) -> list[dict]:
    out, seen = [], set()
    for link in links:
        url = link.get("url", "")
        key = url.rstrip("/").lower()
        if not url or key in seen:
            continue
        seen.add(key)
        out.append({"label": label_for(url), "url": url})
    return out


def is_apply_link(url: str) -> bool:
    return label_for(url).startswith("Apply")
