from datetime import date

from flask import Flask, jsonify, render_template, request

from client.middleware import BookingClientMiddleware
from common.config import WEB_HOST, WEB_PORT

app = Flask(__name__)
middleware = BookingClientMiddleware()


@app.route("/", methods=["GET"])
def index():
    resources_resp = middleware.list_resources()
    resources = resources_resp.get("resources", []) if resources_resp.get("ok") else []
    return render_template(
        "index.html",
        resources=resources,
        today=date.today().isoformat(),
        load_error=None if resources_resp.get("ok") else resources_resp.get("error", "Erro ao carregar recursos"),
    )


@app.get("/api/schedule")
def api_schedule():
    resource_id = request.args.get("resource_id", type=int)
    booking_date = request.args.get("date", type=str)
    if not resource_id or not booking_date:
        return jsonify({"ok": False, "error": "resource_id e date são obrigatórios"}), 400
    response = middleware.get_day_schedule(resource_id, booking_date)
    return jsonify(response), (200 if response.get("ok") else 409)


@app.post("/api/book")
def api_book():
    payload = request.get_json(silent=True) or {}
    resource_id = payload.get("resource_id")
    booking_date = payload.get("date")
    slot = payload.get("slot")
    user_id = payload.get("user_id")

    if not all([resource_id, booking_date, slot, user_id]):
        return jsonify({"ok": False, "error": "Todos os campos são obrigatórios"}), 400

    response = middleware.create_reservation(int(resource_id), booking_date, slot, str(user_id))
    status_code = 200 if response.get("ok") else (409 if response.get("code") == "CONFLICT" else 503)
    return jsonify(response), status_code


def run_web() -> None:
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False)


if __name__ == "__main__":
    run_web()
