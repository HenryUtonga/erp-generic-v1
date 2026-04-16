
import requests

DS_API = "http://registry.meramalawi.mw:8080/server/api"


def search_dspace(query, size=5):
    """
    Search MERA DSpace repository for documents.

    Returns:
        list of dictionaries:
        [
            {
                "title": "...",
                "handle": "...",
                "url": "...",
                "id": "..."
            }
        ]
    """

    url = f"{DS_API}/discover/search/objects"
    params = {
        "query": query,
        "size": size
    }

    headers = {
        "Accept": "application/json"
    }

    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    results = []

    objects = (
        data.get("_embedded", {})
            .get("searchResult", {})
            .get("_embedded", {})
            .get("objects", [])
    )

    for obj in objects:

        item = obj.get("_embedded", {}).get("indexableObject", {})
        metadata = item.get("metadata", {})

        title = ""
        if "dc.title" in metadata:
            title = metadata["dc.title"][0]["value"]

        handle = item.get("handle")

        uri = ""
        if "dc.identifier.uri" in metadata:
            uri = metadata["dc.identifier.uri"][0]["value"]

        results.append({
            "id": item.get("id"),
            "title": title,
            "handle": handle,
            "url": uri
        })

    return results
