import config
config.FLASK_PORT = 5580
import app
app.app.run(host="127.0.0.1", port=5580, debug=False, use_reloader=False, threaded=True)
