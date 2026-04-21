try:
    # try to import flask, or return error if has not been installed
    from flask import Flask
    from flask import send_from_directory
    from flask import request
    from flask import jsonify
except ImportError:
    print("You don't have Flask installed, run `$ pip3 install flask` and try again")
    exit(1)

import os, subprocess, json
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError

static_file_dir = os.path.join(os.path.dirname(os.path.realpath(__file__)), './')
app = Flask(__name__)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0 #disable cache


def load_local_env(env_path='.env'):
    if not os.path.exists(env_path):
        return

    with open(env_path, 'r', encoding='utf-8') as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


load_local_env()


def call_chat_api(user_message):
    # OpenAI as default provider. AI_* vars are kept for backward compatibility.
    api_key = os.getenv('OPENAI_API_KEY') or os.getenv('AI_API_KEY')
    api_base_url = os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
    api_url = os.getenv('AI_API_URL', f'{api_base_url}/chat/completions')
    model = os.getenv('OPENAI_MODEL') or os.getenv('AI_MODEL', 'gpt-4o-mini')

    if not api_key:
        return None, "Falta OPENAI_API_KEY en el servidor."

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Eres un asistente util y claro."},
            {"role": "user", "content": user_message}
        ],
        "temperature": 0.7
    }

    req = urlrequest.Request(
        api_url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}'
        },
        method='POST'
    )

    try:
        with urlrequest.urlopen(req, timeout=25) as response:
            raw = response.read().decode('utf-8')
            data = json.loads(raw)
            content = data.get('choices', [{}])[0].get('message', {}).get('content', '').strip()
            if not content:
                return None, "La API respondio sin contenido util."
            return content, None
    except HTTPError as http_err:
        try:
            details = http_err.read().decode('utf-8')
        except Exception:
            details = str(http_err)
        return None, f"Error HTTP de la API ({http_err.code}): {details}"
    except URLError as url_err:
        return None, f"No se pudo conectar con la API: {url_err.reason}"
    except Exception as err:
        return None, f"Error inesperado al consultar la API: {str(err)}"

# Serving the index file
@app.route('/', methods=['GET'])
def serve_dir_directory_index():
    if os.path.exists("app.py"):
        # if app.py exists we use the render function
        out = subprocess.Popen(['python3','app.py'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        stdout,stderr = out.communicate()
        return stdout if out.returncode == 0 else f"<pre style='color: red;'>{stdout.decode('utf-8')}</pre>"
    if os.path.exists("index.html"):
        return send_from_directory(static_file_dir, 'index.html')
    else:
        return "<h1 align='center'>404</h1><h2 align='center'>Missing index.html file</h2><p align='center'><img src='https://github.com/4GeeksAcademy/html-hello/blob/main/.vscode/rigo-baby.jpeg?raw=true' /></p>"


@app.route('/api/chat', methods=['POST'])
def chat_api():
    body = request.get_json(silent=True) or {}
    user_message = (body.get('message') or '').strip()

    if not user_message:
        return jsonify({"error": "El campo 'message' es obligatorio."}), 400

    ai_text, err = call_chat_api(user_message)
    if err:
        return jsonify({"error": err}), 503

    return jsonify({"reply": ai_text})

# Serving any other image
@app.route('/<path:path>', methods=['GET'])
def serve_any_other_file(path):
    if not os.path.isfile(os.path.join(static_file_dir, path)):
        path = os.path.join(path, 'index.html')
    response = send_from_directory(static_file_dir, path)
    response.cache_control.max_age = 0 # avoid cache memory
    return response

app.run(host='0.0.0.0',port=3000, debug=True, extra_files=['./',])
