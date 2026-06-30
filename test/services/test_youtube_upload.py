import unittest
import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# add project root to python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.config import config
from app.services import youtube_upload

class TestYouTubeUploadService(unittest.TestCase):
    def setUp(self):
        self.original_app_config = dict(config.app)
        
    def tearDown(self):
        config.app.clear()
        config.app.update(self.original_app_config)

    @patch("requests.post")
    def test_refresh_access_token_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"access_token": "fake_access_token"}
        mock_post.return_value = mock_response

        token = youtube_upload.refresh_access_token("id", "secret", "refresh")
        self.assertEqual(token, "fake_access_token")
        mock_post.assert_called_once_with(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": "id",
                "client_secret": "secret",
                "refresh_token": "refresh",
                "grant_type": "refresh_token"
            },
            timeout=15
        )

    @patch("requests.post")
    def test_refresh_access_token_failure(self, mock_post):
        import requests
        mock_post.side_effect = requests.exceptions.RequestException("HTTP Connection Error")
        
        with self.assertRaises(RuntimeError):
            youtube_upload.refresh_access_token("id", "secret", "refresh")

    @patch("requests.post")
    def test_test_youtube_connection_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"access_token": "fake_access_token"}
        mock_post.return_value = mock_response

        res = youtube_upload.test_youtube_connection("id", "secret", "refresh")
        self.assertTrue(res["success"])
        self.assertIn("Successfully authenticated", res["message"])

    @patch("app.services.youtube_upload.refresh_access_token")
    @patch("requests.post")
    @patch("requests.put")
    @patch("os.path.exists")
    @patch("os.path.getsize")
    @patch("builtins.open")
    def test_upload_video_to_youtube_success(self, mock_open, mock_getsize, mock_exists, mock_put, mock_post, mock_refresh):
        # Setup configs
        mock_refresh.return_value = "fake_access_token"
        config.app["youtube_client_id"] = "id"
        config.app["youtube_client_secret"] = "secret"
        config.app["youtube_refresh_token"] = "refresh"
        
        # Setup mocks
        mock_exists.return_value = True
        mock_getsize.return_value = 1000
        
        mock_init_response = MagicMock()
        mock_init_response.headers = {"Location": "https://upload.url/session123"}
        mock_post.return_value = mock_init_response
        
        mock_upload_response = MagicMock()
        mock_upload_response.json.return_value = {"id": "youtube_video_id"}
        mock_put.return_value = mock_upload_response

        # File reading mock
        mock_file = MagicMock()
        mock_file.read.return_value = b"video_bytes"
        mock_open.return_value.__enter__.return_value = mock_file

        res = youtube_upload.upload_video_to_youtube(
            video_path="/fake/path.mp4",
            title="Short Title",
            description="Short Desc",
            tags=["#mrbeast", "#viral"],
            privacy_status="public"
        )
        
        self.assertTrue(res["success"])
        self.assertEqual(res["video_id"], "youtube_video_id")
        self.assertEqual(res["url"], "https://www.youtube.com/watch?v=youtube_video_id")
        
        mock_post.assert_any_call(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            headers={
                "Authorization": "Bearer fake_access_token",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4"
            },
            json={
                "snippet": {
                    "title": "Short Title",
                    "description": "Short Desc",
                    "tags": ["mrbeast", "viral"],
                    "categoryId": "22"
                },
                "status": {
                    "privacyStatus": "public",
                    "selfDeclaredMadeForKids": False
                }
            },
            timeout=30
        )
        
        mock_put.assert_called_once_with(
            "https://upload.url/session123",
            headers={
                "Content-Length": "11",
                "Content-Type": "video/mp4"
            },
            data=b"video_bytes",
            timeout=600
        )
