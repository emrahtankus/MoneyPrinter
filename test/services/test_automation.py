import unittest
import os
import sys
from pathlib import Path
from unittest.mock import patch

# add project root to python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.config import config
from app.services import automation

class TestAutomationService(unittest.TestCase):
    def setUp(self):
        self.original_app_config = dict(config.app)

    def tearDown(self):
        config.app.clear()
        config.app.update(self.original_app_config)

    @patch("app.services.automation._generate_response")
    @patch("app.services.task.start")
    def test_trigger_automated_task_with_llm(self, mock_task_start, mock_llm_response):
        # Setup mocks
        mock_llm_response.return_value = "Brainstormed Topic"
        mock_task_start.return_value = {"videos": ["/path/video.mp4"]}

        # Config with no manual topics
        app_config = {
            "automation_topics": "",
            "automation_prompt": "test prompt",
            "video_source": "pexels",
            "video_aspect": "9:16",
        }

        automation.trigger_automated_task(app_config)

        # Verify LLM was called
        mock_llm_response.assert_called_once_with("test prompt")
        # Verify task was started with the LLM generated topic
        mock_task_start.assert_called_once()
        called_params = mock_task_start.call_args[1]["params"]
        self.assertEqual(called_params.video_subject, "Brainstormed Topic")
        self.assertTrue(called_params.video_mirror)
        self.assertTrue(called_params.video_speed_randomization)
        self.assertTrue(called_params.video_zoom_crop)

    @patch("app.services.task.start")
    def test_trigger_automated_task_with_manual_topics(self, mock_task_start):
        mock_task_start.return_value = {"videos": ["/path/video.mp4"]}

        # Config with manual topics
        app_config = {
            "automation_topics": "Topic A\nTopic B\nTopic C",
            "video_source": "pexels",
            "video_aspect": "9:16",
        }

        # First trigger
        automation.trigger_automated_task(app_config)

        # Topic A should be picked
        called_params = mock_task_start.call_args_list[0][1]["params"]
        self.assertEqual(called_params.video_subject, "Topic A")
        # The list should have cycled Topic A to the end
        self.assertEqual(app_config["automation_topics"], "Topic B\nTopic C\nTopic A")

        # Second trigger
        automation.trigger_automated_task(app_config)
        called_params = mock_task_start.call_args_list[1][1]["params"]
        self.assertEqual(called_params.video_subject, "Topic B")
        self.assertEqual(app_config["automation_topics"], "Topic C\nTopic A\nTopic B")
