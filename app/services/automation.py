import time
import threading
from datetime import datetime
from uuid import uuid4
from loguru import logger

from app.config import config
from app.models.schema import VideoParams
from app.services import task as tm
from app.services.llm import _generate_response
from app.utils import utils

_last_run_date = ""
_lock = threading.Lock()

def trigger_automated_task(app_config=None):
    if app_config is None:
        # Reload configuration
        config_data = config.load_config()
        app_config = config_data.get("app", {})

    topics_raw = app_config.get("automation_topics", "")
    topics = [t.strip() for t in topics_raw.split("\n") if t.strip()]

    video_subject = ""
    if topics:
        video_subject = topics[0]
        # Shift the first topic to the end to cycle
        topics.append(topics.pop(0))
        app_config["automation_topics"] = "\n".join(topics)
        config.save_config()
        logger.info(f"[Automation] Selected topic from queue: '{video_subject}'")
    else:
        prompt = app_config.get(
            "automation_prompt",
            "Bugün için ilginç ve dikkat çekici kısa bir YouTube Shorts konusu (maksimum 5 kelime) belirle. Sadece konuyu döndür, başka hiçbir şey yazma."
        )
        logger.info("[Automation] Brainstorming topic via LLM...")
        try:
            response = _generate_response(prompt)
            video_subject = response.strip().replace('"', '').replace("'", "")
            logger.info(f"[Automation] Generated topic via LLM: '{video_subject}'")
        except Exception as e:
            logger.error(f"[Automation] LLM topic generation failed: {str(e)}")
            return

    if not video_subject:
        logger.error("[Automation] Failed to determine video topic. Aborting.")
        return

    # Build task parameters
    task_id = str(uuid4())
    params = VideoParams(
        video_subject=video_subject,
        video_aspect=app_config.get("video_aspect", "9:16"),
        voice_name=config.ui.get("voice_name", "tr-TR-EmelNeural-Female"),
        voice_volume=1.0,
        voice_rate=1.0,
        bgm_type="",  # default musicless
        bgm_volume=0.0,
        video_source=app_config.get("video_source", "pexels"),
        subtitle_enabled=True,
        font_name=config.ui.get("font_name", "MicrosoftYaHeiBold.ttc"),
        text_fore_color=config.ui.get("text_fore_color", "#FFFFFF"),
        text_background_color=config.ui.get("subtitle_background_enabled", True),
        rounded_subtitle_background=config.ui.get("rounded_subtitle_background", False),
        font_size=config.ui.get("font_size", 60),
        stroke_color=config.ui.get("stroke_color", "#000000"),
        stroke_width=config.ui.get("stroke_width", 1.5),
        n_threads=app_config.get("n_threads", 2),
        video_mirror=app_config.get("auto_mirror", True),
        video_speed_randomization=app_config.get("auto_speed_randomization", True),
        video_zoom_crop=app_config.get("auto_zoom_crop", True),
    )

    logger.info(f"[Automation] Starting video generation task: {task_id}")
    try:
        result = tm.start(task_id=task_id, params=params)
        if result:
            logger.success(f"[Automation] Task {task_id} completed successfully. Result: {result}")
        else:
            logger.error(f"[Automation] Task {task_id} failed.")
    except Exception as e:
        logger.error(f"[Automation] Video generation crashed: {str(e)}")


def run_automation_loop():
    global _last_run_date
    logger.info("[Automation] Loop background thread is running.")
    while True:
        try:
            config_data = config.load_config()
            app_config = config_data.get("app", {})
            enabled = app_config.get("automation_enabled", False)
            if not enabled:
                time.sleep(30)
                continue

            schedule_time_str = app_config.get("automation_time", "18:00").strip()
            now = datetime.now()
            now_str = now.strftime("%H:%M")
            today_str = now.strftime("%Y-%m-%d")

            if now_str == schedule_time_str and _last_run_date != today_str:
                with _lock:
                    if _last_run_date != today_str:
                        logger.info(f"[Automation] Triggering scheduled execution for {today_str} at {now_str}")
                        _last_run_date = today_str
                        # Trigger task run
                        trigger_automated_task(app_config)
        except Exception as e:
            logger.error(f"[Automation] Loop error: {str(e)}")
        
        time.sleep(30)
