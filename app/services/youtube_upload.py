import os
import requests
from loguru import logger
from app.config import config

def refresh_access_token(client_id: str, client_secret: str, refresh_token: str) -> str:
    """
    Refresh Google OAuth2 access token using refresh token.
    """
    if not client_id or not client_secret or not refresh_token:
        raise ValueError("Client ID, Client Secret, and Refresh Token are required.")
    
    url = "https://oauth2.googleapis.com/token"
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }
    
    response = None
    try:
        response = requests.post(url, data=data, timeout=15)
        response.raise_for_status()
        res_data = response.json()
        return res_data["access_token"]
    except requests.exceptions.RequestException as e:
        error_msg = str(e)
        if response is not None:
            try:
                error_msg = f"{response.status_code} - {response.text}"
            except:
                pass
        logger.error(f"[YouTube Direct] Failed to refresh access token: {error_msg}")
        raise RuntimeError(f"Token refresh failed: {error_msg}")


def test_youtube_connection(client_id: str, client_secret: str, refresh_token: str) -> dict:
    """
    Test connection by attempting to refresh OAuth2 access token.
    """
    try:
        token = refresh_access_token(client_id, client_secret, refresh_token)
        if token:
            return {"success": True, "message": "Successfully authenticated with YouTube API!"}
    except Exception as e:
        return {"success": False, "error": str(e)}
    return {"success": False, "error": "Unknown error during token refresh"}


def upload_video_to_youtube(
    video_path: str,
    title: str,
    description: str,
    tags: list,
    privacy_status: str = "public"
) -> dict:
    """
    Upload a video directly to YouTube using Google Resumable Upload protocol.
    """
    # 1. Fetch credentials from app config
    client_id = config.app.get("youtube_client_id", "")
    client_secret = config.app.get("youtube_client_secret", "")
    refresh_token = config.app.get("youtube_refresh_token", "")
    
    if not client_id or not client_secret or not refresh_token:
        logger.error("[YouTube Direct] Direct YouTube upload is selected, but API credentials are not configured.")
        return {"success": False, "error": "YouTube API credentials not configured"}

    if not os.path.exists(video_path):
        logger.error(f"[YouTube Yükleyici] Video dosyası bulunamadı: {video_path}")
        return {"success": False, "error": "Video dosyası bulunamadı"}

    try:
        # 2. Get Access Token
        logger.info("[YouTube Yükleyici] Google API erişim izni yenileniyor...")
        access_token = refresh_access_token(client_id, client_secret, refresh_token)
        
        # 3. Initialize Resumable Upload Session
        logger.info("[YouTube Yükleyici] YouTube için video yükleme oturumu başlatılıyor...")
        init_url = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
        }
        
        metadata = {
            "snippet": {
                "title": title[:100],
                "description": description,
                "tags": [tag.replace("#", "") for tag in tags] if tags else [],
                "categoryId": "22"  # People & Blogs
            },
            "status": {
                "privacyStatus": privacy_status.lower(),
                "selfDeclaredMadeForKids": False
            }
        }
        
        init_response = requests.post(init_url, headers=headers, json=metadata, timeout=30)
        init_response.raise_for_status()
        
        upload_url = init_response.headers.get("Location")
        if not upload_url:
            raise RuntimeError("Yükleme oturumu başlatma yanıtında Location başlığı bulunamadı.")
            
        # 4. Upload Video Content
        logger.info(f"[YouTube Yükleyici] Video dosyası YouTube'a yükleniyor ({os.path.getsize(video_path)} bayt)...")
        
        with open(video_path, "rb") as video_file:
            video_bytes = video_file.read()
            
        upload_headers = {
            "Content-Length": str(len(video_bytes)),
            "Content-Type": "video/mp4"
        }
        
        # Using longer timeout for large video upload (10 minutes)
        upload_response = requests.put(upload_url, headers=upload_headers, data=video_bytes, timeout=600)
        upload_response.raise_for_status()
        
        result = upload_response.json()
        video_id = result.get("id")
        
        if video_id:
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            logger.success(f"[YouTube Yükleyici] Video başarıyla yüklendi! Video ID: {video_id}, Link: {video_url}")
            return {
                "success": True,
                "video_id": video_id,
                "url": video_url,
                "message": "Video başarıyla YouTube Shorts'a yüklendi."
            }
        else:
            raise RuntimeError(f"YouTube yanıtı video kimliği (ID) içermiyor: {result}")
            
    except Exception as e:
        logger.error(f"[YouTube Yükleyici] Yükleme başarısız oldu: {str(e)}")
        return {"success": False, "error": str(e)}
