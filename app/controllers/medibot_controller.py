from flask import current_app, jsonify, request, url_for

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.utils.medibot import (
    DISCLAIMER,
    MAX_HISTORY_ITEMS,
    UNAVAILABLE_REPLY,
    MediBotUnavailableError,
    answer_message,
)


class MediBotController(BaseController):
    @limiter.limit(config.MEDIBOT_RATE_LIMIT, methods=["POST"])
    def chat(self):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Send a JSON body with a message field."}), 400

        raw_message = data.get("message", "")
        if not isinstance(raw_message, str):
            return jsonify({"error": "Message must be text."}), 400

        message = raw_message.strip()
        if not message:
            return jsonify({"error": "Type a message before sending."}), 400

        max_length = config.MEDIBOT_MAX_MESSAGE
        if len(message) > max_length:
            return jsonify(
                {"error": f"Message must be {max_length} characters or fewer."}
            ), 400

        history = data.get("history")
        if history is not None and not isinstance(history, list):
            return jsonify({"error": "History must be a list."}), 400
        if history is not None and len(history) > MAX_HISTORY_ITEMS:
            return jsonify(
                {
                    "error": f"History must contain {MAX_HISTORY_ITEMS} items or fewer."
                }
            ), 400

        try:
            result = answer_message(message, history)
        except MediBotUnavailableError:
            current_app.logger.warning("MediBot provider unavailable.")
            return jsonify(
                {
                    "reply": UNAVAILABLE_REPLY,
                    "intent": "unavailable",
                    "emergency": False,
                    "link": {
                        "label": "Open Emergency Support",
                        "url": url_for("emergency.emergency_support"),
                    },
                    "disclaimer": DISCLAIMER,
                    "source": "system",
                }
            ), 503

        link = None
        if result["link_endpoint"]:
            link = {
                "label": result["link_label"],
                "url": url_for(result["link_endpoint"]),
            }

        return jsonify(
            {
                "reply": result["reply"],
                "intent": result["intent"],
                "emergency": result["emergency"],
                "link": link,
                "disclaimer": DISCLAIMER,
                "source": result["source"],
            }
        )
