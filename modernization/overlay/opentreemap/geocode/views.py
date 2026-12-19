"""ArcGIS temporary searches. OAuth material stays inside the server process."""
import json
import math
from pathlib import Path
from threading import Lock
from time import monotonic

import requests
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

CREDENTIALS = Path("/run/secrets/esri.json")
OAUTH = "https://www.arcgis.com/sharing/rest/oauth2/token"
SERVICE = "https://geocode-api.arcgis.com/arcgis/rest/services/World/GeocodeServer/"
_lock = Lock()
_cached = None
_deadline = 0


class ProviderError(Exception):
    pass


def _call(method, url, **options):
    try:
        response = requests.request(method, url, timeout=(5, 15),
                                    allow_redirects=False, **options)
        if response.status_code == 200:
            body = response.json()
            if isinstance(body, dict) and "error" not in body:
                return body
    except (requests.RequestException, ValueError):
        pass
    raise ProviderError("ArcGIS request failed")


def _token():
    global _cached, _deadline
    with _lock:
        if _cached and monotonic() < _deadline:
            return _cached
        try:
            cfg = json.loads(CREDENTIALS.read_text())
            result = _call("POST", OAUTH, data={
                "f": "json", "grant_type": "client_credentials",
                "client_id": cfg["client_id"], "client_secret": cfg["client_secret"]})
            lifetime = int(result["expires_in"])
            value = result["access_token"]
            if isinstance(value, str) and value:
                _deadline = monotonic() + max(0, lifetime - 90)
                _cached = value
                return value
        except (OSError, ValueError, KeyError, TypeError):
            pass
        raise ProviderError("ArcGIS authentication unavailable")


def _search(operation, **params):
    return _call("GET", SERVICE + operation, params=dict(params, f="json"),
                 headers={"X-Esri-Authorization": "Bearer " + _token()})


def suggest(text, extent=None):
    params = {"text": text, "maxSuggestions": 5}
    if extent:
        params["searchExtent"] = extent
    result = _search("suggest", **params)
    return [{"text": item["text"], "magicKey": item["magicKey"],
             "isCollection": False} for item in result.get("suggestions", [])
            if isinstance(item, dict) and not item.get("isCollection")
            and isinstance(item.get("text"), str) and isinstance(item.get("magicKey"), str)]


def geocode(request):
    address = request.GET.get("address", "").strip()
    key = request.GET.get("key", "")
    if "forStorage" in request.GET:
        return JsonResponse({"error": "Temporary searches only"}, status=403)
    if not key or not address or len(address) > 512 or len(key) > 2048:
        return JsonResponse({"error": "No matching address"}, status=404)
    try:
        result = _search("findAddressCandidates", singleLine=address, magicKey=key,
                         outSR=4326, maxLocations=1, forStorage="false")
        if not result.get("candidates"):
            return JsonResponse({"error": "No matching address"}, status=404)
        point = result["candidates"][0]["location"]
        x, y = float(point["x"]), float(point["y"])
        if -180 <= x <= 180 and -90 <= y <= 90:
            return {"lat": y, "lng": x}
    except (ProviderError, ValueError, KeyError, TypeError, IndexError):
        pass
    return JsonResponse({"error": "Address lookup unavailable"}, status=503)


@never_cache
@require_GET
def geocode_view(request):
    result = geocode(request)
    return JsonResponse(result) if isinstance(result, dict) else result


@never_cache
@require_GET
def suggest_view(request):
    text = request.GET.get("text", "").strip()
    raw = request.GET.get("searchExtent")
    if not 2 <= len(text) <= 256 or len(raw or "") > 512:
        return JsonResponse({"suggestions": []})
    try:
        extent = None
        if raw:
            box = json.loads(raw)
            coords = {k: float(box[k]) for k in ("xmin", "xmax", "ymin", "ymax")}
            if not all(math.isfinite(v) for v in coords.values()):
                raise ValueError
            extent = json.dumps(dict(coords, spatialReference={"wkid": 102100}))
        return JsonResponse({"suggestions": suggest(text, extent)})
    except (KeyError, TypeError, ValueError, ProviderError):
        return JsonResponse({"suggestions": []}, status=503)
