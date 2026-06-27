import json
from flask import Flask, render_template, request, Response
from code_review_agent import app as review_app

flask_app = Flask(__name__)


@flask_app.route("/")
def index():
    return render_template("dashboard.html")


@flask_app.route("/review", methods=["POST"])
def review():
    pr_url = request.json.get("pr_url", "")
    if not pr_url:
        return {"error": "pr_url is required"}, 400

    def generate():
        initial_state = {
            "pr_url": pr_url,
            "pr_title": None,
            "pr_description": None,
            "pr_diff": None,
            "pr_files": None,
            "error": None,
            "bugs_review": None,
            "style_review": None,
            "security_review": None,
            "final_report": None,
        }

        try:
            for chunk in review_app.stream(initial_state, stream_mode="updates"):
                for node_name, updates in chunk.items():
                    event = {"node": node_name, "status": "done", "data": {}}

                    if "error" in updates and updates["error"]:
                        event["status"] = "error"
                        event["data"]["error"] = updates["error"]
                    elif "pr_title" in updates:
                        event["data"]["pr_title"] = updates.get("pr_title")
                        event["data"]["pr_description"] = updates.get("pr_description")
                        event["data"]["files_count"] = len(updates.get("pr_files") or [])
                    elif "bugs_review" in updates:
                        event["data"]["review"] = updates["bugs_review"]
                    elif "style_review" in updates:
                        event["data"]["review"] = updates["style_review"]
                    elif "security_review" in updates:
                        event["data"]["review"] = updates["security_review"]
                    elif "final_report" in updates:
                        event["data"]["report"] = updates["final_report"]

                    yield f"data: {json.dumps(event)}\n\n"

            yield f"data: {json.dumps({'node': '__end__', 'status': 'done', 'data': {}})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'node': '__error__', 'status': 'error', 'data': {'error': str(e)}})}\n\n"

    return Response(generate(), mimetype="text/event-stream")


if __name__ == "__main__":
    flask_app.run(debug=True, port=5001)
