from urllib.parse import urlencode, urljoin

import requests


class BaseEvolutionAPI:
    def __init__(self, base_url, api_key):
        self._base_url = f"{base_url.rstrip('/')}/"
        self._api_key = api_key

    def _send_request(self, path, method="GET", body=None, headers=None, params_url=None):
        method = method.upper()
        url = self._mount_url(path, params_url or {})
        request_headers = {"Content-Type": "application/json", **(headers or {})}
        request_headers["apikey"] = self._api_key

        request = {
            "GET": requests.get,
            "POST": requests.post,
            "PUT": requests.put,
            "DELETE": requests.delete,
        }.get(method)

        if request is None:
            raise ValueError(f"Método HTTP não suportado: {method}")

        return request(
            url,
            headers=request_headers,
            json=body,
            timeout=20,
        )

    def _mount_url(self, path, params_url):
        url = urljoin(self._base_url, path.lstrip("/"))

        if params_url:
            url = f"{url}?{urlencode(params_url)}"
        return url


class SendMessage(BaseEvolutionAPI):
    def send_message(self, instance, body):
        path = f"/message/sendText/{instance}/"
        return self._send_request(path, method="POST", body=body)
