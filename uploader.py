import os
import time
import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def upload_to_youtube(video_path: str, title: str, description: str, tags: list[str]):
    client_id = os.getenv("YT_CLIENT_ID", "").strip()
    client_secret = os.getenv("YT_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("YT_REFRESH_TOKEN", "").strip()

    if not (client_id and client_secret and refresh_token):
        print("[YouTube] Skipped: YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN not set.")
        return None

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )

    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": title[:95],
            "description": description[:4800],
            "tags": tags[:15],
            "categoryId": "27",  # Education / Documentary
        },
        "status": {
            "privacyStatus": "private",  # Safe default! Change to 'public' once verified
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[YouTube] Upload progress: {int(status.progress() * 100)}%")

    vid_id = response.get("id")
    print(f"[YouTube] Uploaded successfully (privacy=private): https://youtu.be/{vid_id}")
    return vid_id


def upload_to_instagram_reels(public_video_url: str, caption: str):
    access_token = os.getenv("IG_ACCESS_TOKEN", "").strip()
    ig_account_id = os.getenv("IG_ACCOUNT_ID", "").strip()

    if not (access_token and ig_account_id and public_video_url):
        print("[Instagram] Skipped: IG_ACCESS_TOKEN / IG_ACCOUNT_ID / PUBLIC_VIDEO_BASE_URL not set.")
        return None

    # Step 1: Create Reels media container
    create_url = f"https://graph.facebook.com/v20.0/{ig_account_id}/media"
    resp = requests.post(
        create_url,
        data={
            "media_type": "REELS",
            "video_url": public_video_url,
            "caption": caption[:2100],
            "access_token": access_token,
        },
        timeout=30,
    )
    resp.raise_for_status()
    creation_id = resp.json()["id"]
    print(f"[Instagram] Container created: {creation_id}. Waiting for processing...")

    # Step 2: Poll processing status
    status_url = f"https://graph.facebook.com/v20.0/{creation_id}"
    for _ in range(24):
        time.sleep(5)
        st = requests.get(
            status_url,
            params={"fields": "status_code", "access_token": access_token},
            timeout=20,
        ).json()
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code == "ERROR":
            raise RuntimeError(f"Instagram media processing failed: {st}")

    # Step 3: Publish Reel
    pub_url = f"https://graph.facebook.com/v20.0/{ig_account_id}/media_publish"
    pub = requests.post(
        pub_url,
        data={"creation_id": creation_id, "access_token": access_token},
        timeout=30,
    )
    pub.raise_for_status()
    media_id = pub.json().get("id")
    print(f"[Instagram] Reel published! Media ID: {media_id}")
    return media_id
