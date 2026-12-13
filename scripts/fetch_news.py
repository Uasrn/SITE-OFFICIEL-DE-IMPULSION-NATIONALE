
import json
import re
import html
import os
import urllib.request
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

OUTPUT = "data/actualites.json"

FEEDS = {
    "politique": [
        ("Franceinfo Politique", "https://www.franceinfo.fr/politique.rss"),
        ("France 24 France", "https://www.france24.com/fr/france/rss"),
    ],
    "geopolitique": [
        ("France 24", "https://www.france24.com/fr/rss"),
        ("RFI", "https://www.rfi.fr/general/rss"),
        ("Franceinfo Monde", "https://www.franceinfo.fr/monde.rss"),
    ],
}


def clean_text(value):
    if not value:
        return ""

    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()[:350]


def get_date(value):
    if not value:
        return ""

    try:
        date = parsedate_to_datetime(value)
        return date.astimezone(timezone.utc).isoformat()
    except Exception:
        try:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return date.astimezone(timezone.utc).isoformat()
        except Exception:
            return ""


def get_child_text(element, names):
    for name in names:
        child = element.find(name)
        if child is not None and child.text:
            return child.text.strip()

    return ""


def read_feed(source, url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ImpulsionNationaleNews/1.0"}
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        content = response.read()

    root = ET.fromstring(content)

    items = root.findall(".//item")

    if not items:
        items = root.findall(
            ".//{http://www.w3.org/2005/Atom}entry"
        )

    results = []

    for item in items:
        title = get_child_text(
            item,
            ["title", "{http://www.w3.org/2005/Atom}title"]
        )

        link = get_child_text(item, ["link"])

        if not link:
            atom_link = item.find(
                "{http://www.w3.org/2005/Atom}link"
            )
            if atom_link is not None:
                link = atom_link.attrib.get("href", "")

        description = get_child_text(
            item,
            [
                "description",
                "{http://www.w3.org/2005/Atom}summary",
                "{http://www.w3.org/2005/Atom}content",
            ]
        )

        date = get_child_text(
            item,
            [
                "pubDate",
                "published",
                "{http://www.w3.org/2005/Atom}published",
                "{http://www.w3.org/2005/Atom}updated",
            ]
        )

        if not title or not link:
            continue

        results.append({
            "title": clean_text(title),
            "description": clean_text(description),
            "url": link,
            "source": source,
            "date": get_date(date),
        })

    return results


def main():
    data = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "politique": [],
        "geopolitique": [],
    }

    successful_feeds = 0

    for category, feeds in FEEDS.items():
        collected = {}

        for source, url in feeds:
            try:
                articles = read_feed(source, url)
                successful_feeds += 1

                for article in articles:
                    collected[article["url"]] = article

                print(f"OK : {source} ({len(articles)} articles)")

            except Exception as error:
                print(f"ERREUR : {source} : {error}")

        data[category] = sorted(
            collected.values(),
            key=lambda article: article["date"],
            reverse=True
        )[:15]

    if successful_feeds == 0:
        raise RuntimeError(
            "Aucun flux RSS n'a pu être récupéré."
        )

    os.makedirs("data", exist_ok=True)

    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print("Fichier actualites.json mis à jour.")


if __name__ == "__main__":
    main()
