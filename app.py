
import base64
import io
import uuid

from urllib.parse import quote

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, join_room, emit
import qrcode


app = Flask(__name__)

app.config["SECRET_KEY"] = "estella-chat-secret-key"

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading",
    max_http_buffer_size=10 * 1024 * 1024
)


# Store active rooms
active_rooms = set()


# Generate QR Code
def make_qr_base64(url):

    qr = qrcode.QRCode(
        version=None,
        box_size=8,
        border=3
    )

    qr.add_data(url)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="#0b141a",
        back_color="#ffffff"
    )

    buffer = io.BytesIO()

    image.save(buffer, format="PNG")

    encoded = base64.b64encode(
        buffer.getvalue()
    ).decode("utf-8")

    return "data:image/png;base64," + encoded


# Home page
@app.route("/")
def index():

    room = request.args.get("room", "").strip()

    if not room:
        room = uuid.uuid4().hex[:8]

    if len(room) > 64:
        return "Invalid room", 400

    active_rooms.add(room)

    return render_template(
        "index.html",
        room=room
    )


# QR invitation API
@app.route("/api/qr")
def api_qr():

    room = request.args.get("room", "").strip()

    if not room or len(room) > 64:
        return jsonify({
            "error": "Invalid room"
        }), 400

    base_url = request.host_url.rstrip("/")

    invite_url = (
        f"{base_url}/?room={quote(room)}"
    )

    qr_image = make_qr_base64(invite_url)

    return jsonify({
        "room": room,
        "invite_url": invite_url,
        "qr_image": qr_image
    })


# Join chat room
@socketio.on("join")
def on_join(data):

    if not isinstance(data, dict):
        return

    username = (
        data.get("username") or "Friend"
    ).strip()[:24]

    room = (
        data.get("room") or ""
    ).strip()

    sender_id = (
        data.get("sender_id") or ""
    ).strip()

    if not room or len(room) > 64:
        return

    if not username or not sender_id:
        return

    active_rooms.add(room)

    join_room(room)

    emit(
        "system_message",
        {
            "text": f"{username} joined the room"
        },
        to=room
    )


# Send chat messages
@socketio.on("chat_message")
def on_chat_message(data):

    if not isinstance(data, dict):
        return

    room = (
        data.get("room") or ""
    ).strip()

    username = (
        data.get("username") or "Friend"
    ).strip()[:24]

    sender_id = (
        data.get("sender_id") or ""
    ).strip()

    message_text = (
        data.get("text") or ""
    ).strip()

    image = data.get("image")

    time_str = (
        data.get("time") or ""
    ).strip()

    if not room or not sender_id:
        return

    if room not in active_rooms:
        return

    if not message_text and not image:
        return

    if image:

        if not isinstance(image, str):
            return

        if len(image) > 8 * 1024 * 1024:
            return

        if not image.startswith("data:image/jpeg;base64,"):
            return

    emit(
        "chat_message",
        {
            "sender_id": sender_id,
            "username": username,
            "text": message_text[:5000],
            "image": image,
            "time": time_str
        },
        to=room
    )


# Run server
if __name__ == "__main__":

    print("--------------------------------")
    print("       ESTELLA CHAT")
    print("--------------------------------")
    print("Server running on port 5000")
    print("Open: http://127.0.0.1:5000")
    print("--------------------------------")

    socketio.run(
        app,
        host="0.0.0.0",
        port=5000,
        debug=True,
        use_reloader=False
    )
