import os
import requests


def upload_to_gofile(file_path: str, api_token: str | None = None) -> str:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    srv_res = requests.get("https://api.gofile.io/servers", timeout=15).json()
    if srv_res.get("status") != "ok":
        raise RuntimeError(f"Gofile server error: {srv_res}")

    server = srv_res["data"]["servers"][0]["name"]
    upload_url = f"https://{server}.gofile.io/contents/uploadfile"

    data = {}
    if api_token:
        data["token"] = api_token

    with open(file_path, "rb") as f:
        up_res = requests.post(
            upload_url,
            files={"file": (os.path.basename(file_path), f)},
            data=data,
            timeout=180,
        ).json()

    if up_res.get("status") != "ok":
        raise RuntimeError(f"Gofile upload failed: {up_res}")

    return up_res["data"]["downloadPage"]
