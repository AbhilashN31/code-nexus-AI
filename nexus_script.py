import ast
import io
import sys
import os
import traceback
from flask import Flask, request, jsonify, render_template_string, redirect, url_for

app = Flask(__name__)

# --- IMPROVED BACKEND LOGIC ---

def get_auto_fix(error_msg, code):
    """Generates a simple suggestion based on common errors."""
    if "unexpected EOF" in error_msg:
        return "Suggestion: You might be missing a closing parenthesis ')' or quote."
    if "expected ':'" in error_msg:
        return "Suggestion: Add a colon ':' at the end of your function or class definition."
    if "indentation" in error_msg.lower():
        return "Suggestion: Check your spacing. Python requires consistent indentation (usually 4 spaces)."
    if "is not defined" in error_msg:
        try:
            var_name = error_msg.split("'")[1]
            return f"Suggestion: Define '{var_name}' before using it, or check for typos."
        except: pass
    return "Suggestion: Double-check the logic on the highlighted line."

def analyze_code(code):
    """Executes code, captures output, and handles inputs automatically."""
    # 1. Syntax Tree Analysis
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"type": "Syntax Error", "msg": e.msg, "line": e.lineno, "fix": f"Check line {e.lineno}"}, "Syntax Error: Halted.", {}, []

    # 2. Extract OOP Blueprint
    blueprint = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
            blueprint.append({"class": node.name, "methods": methods})

    # 3. Execution Setup (Capturing Stdout)
    old_stdout = sys.stdout
    buffer = io.StringIO()
    sys.stdout = buffer
    
    # --- AUTO-OUTPUT FEATURE: MOCKING INPUT ---
    # This prevents the code from hanging if the user types input()
    def mocked_input(prompt=""):
        return "42" # Default value to keep the program moving

    # Create a clean execution environment
    exec_globals = {
        '__builtins__': {**__builtins__.__dict__, 'input': mocked_input}
    }
    locals_dict = {}
    error_info = None

    try:
        # 4. Running the Code
        # We use a combined dict to ensure classes and functions are available to the exec call
        exec(code, exec_globals, locals_dict)
    except Exception as e:
        # Get the actual line number from the traceback
        exc_type, exc_obj, exc_tb = sys.exc_info()
        stack = traceback.extract_tb(exc_tb)
        line_num = stack[-1].lineno if stack else "Logic"
        error_info = {"type": "Runtime Error", "msg": str(e), "line": line_num, "fix": get_auto_fix(str(e), code)}
    finally:
        sys.stdout = old_stdout

    output = buffer.getvalue()
    
    # 5. Variable Watcher (Filtering out internals and classes for clarity)
    var_watch = {
        k: str(v) for k, v in locals_dict.items() 
        if not k.startswith('__') and not isinstance(v, type) and not callable(v)
    }
    
    return error_info, output, var_watch, blueprint

# --- HTML TEMPLATES (KEEPING YOUR STYLING) ---

LOGIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Code Nexus AI - Login</title>
    <style>
        @keyframes fadeIn { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
        body { margin: 0; font-family: 'Segoe UI', sans-serif; height: 100vh; display: flex; align-items: center; justify-content: center; background-size: cover; background-position: center; transition: background-image 1.5s; background-color: #050505; }
        .login-card { background: rgba(0, 0, 0, 0.7); backdrop-filter: blur(15px); border: 1px solid rgba(255, 255, 255, 0.1); padding: 50px; border-radius: 20px; box-shadow: 0 15px 35px rgba(0,0,0,0.5); width: 350px; text-align: center; color: white; animation: fadeIn 1s ease-out; }
        h2 { margin-bottom: 30px; font-weight: 300; letter-spacing: 4px; color: #00d4ff; }
        input { width: 100%; padding: 12px; margin: 10px 0; border-radius: 8px; border: none; background: rgba(255, 255, 255, 0.1); color: white; outline: none; box-sizing: border-box; }
        button { width: 100%; padding: 12px; margin-top: 20px; border: none; border-radius: 8px; background: #00d4ff; color: #000; font-weight: bold; cursor: pointer; transition: 0.3s; }
        button:hover { background: #0099cc; transform: scale(1.05); }
    </style>
</head>
<body>
    <div class="login-card">
        <h2>CODE NEXUS</h2>
        <form action="/login" method="POST">
            <input type="text" name="user" placeholder="Username" required>
            <input type="password" name="pass" placeholder="Password" required>
            <button type="submit">AUTHENTICATE</button>
        </form>
    </div>
</body>
</html>
"""

EDITOR_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Code Nexus AI - Editor</title>
    <style>
        :root { --bg: #0a0a0a; --panel: rgba(20,20,20,0.8); --text: #00ffc3; --ui-text: white; --accent: #00d4ff; }
        .light { --bg: #f0f2f5; --panel: rgba(255,255,255,0.9); --text: #222; --ui-text: #000; --accent: #007bff; }
        body { margin: 0; font-family: 'Consolas', monospace; background: var(--bg); color: var(--ui-text); transition: 0.3s; }
        .container { padding: 30px; max-width: 1200px; margin: auto; }
        .header { display: flex; justify-content: space-between; align-items: center; }
        textarea { width: 100%; height: 350px; padding: 20px; margin-top: 15px; background: var(--panel); color: var(--text); border: 1px solid #444; border-radius: 10px; font-size: 16px; outline: none; resize: none; }
        .display-area { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 20px; }
        .box { padding: 15px; border-radius: 10px; background: rgba(255,255,255,0.05); border-left: 5px solid var(--accent); min-height: 120px; white-space: pre-wrap; font-size: 14px; overflow-y: auto; }
        .btn { padding: 8px 15px; border-radius: 5px; border: none; cursor: pointer; background: var(--accent); color: black; font-weight: bold; }
        .toggle-btn { cursor: pointer; font-size: 24px; }
        .fix-text { color: #ffcc00; font-style: italic; margin-top: 5px; display: block; }
        .watcher-item { color: #00d4ff; font-weight: bold; border-bottom: 1px solid #333; padding: 3px 0; }
    </style>
</head>
<body>
<div class="container">
    <div class="header">
        <h1>CodeNexus AI <span style="font-size: 14px; opacity: 0.6;">v5.0 Platinum</span></h1>
        <div class="toggle-btn" onclick="toggleMode()">🌙</div>
    </div>

    <div class="toolbar">
        <button class="btn" onclick="downloadCode()">📥 Export .py</button>
        <button class="btn" style="background:#555; color:white" onclick="saveSnapshot()">📸 Snapshot</button>
    </div>

    <textarea id="code" placeholder="Enter Python code... e.g., class Student: ..."></textarea>
    
    <div class="display-area">
        <div>
            <h3>💻 Console Output</h3>
            <div id="output" class="box">System ready. Type code to begin.</div>
        </div>
        <div>
            <h3>🧠 AI Mentor & Watcher</h3>
            <div id="ai" class="box">Monitoring...</div>
        </div>
    </div>
</div>

<script>
    let timer;
    const codeArea = document.getElementById("code");

    function runCode() {
        let code = codeArea.value;
        if (!code.trim()) return;

        fetch("/check", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({code})
        })
        .then(res => res.json())
        .then(data => {
            // Update Output
            document.getElementById("output").innerText = data.output || "No output generated.";
            
            // Update AI Mentor & Variable Watcher
            let aiBox = document.getElementById("ai");
            if (data.status === "error") {
                aiBox.innerHTML = `<b style="color: #ff4444;">❌ ${data.error_type}</b> (Line ${data.line})<br>${data.message}<br><span class="fix-text">💡 ${data.fix}</span>`;
            } else {
                let varHtml = "<b>✅ Healthy Logic</b><hr>";
                for (let key in data.variables) {
                    varHtml += `<div class="watcher-item">Var: ${key} = ${data.variables[key]}</div>`;
                }
                aiBox.innerHTML = varHtml || "<b>✅ Success</b><br>Code looks great!";
            }
        });
    }

    // Auto-Run Feature: Trigger every 1 second of typing
    codeArea.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(runCode, 1000);
    });

    function toggleMode() {
        document.body.classList.toggle("light");
    }

    function saveSnapshot() { localStorage.setItem("nexus_snap", codeArea.value); alert("Snapshot saved!"); }
    function downloadCode() {
        const blob = new Blob([codeArea.value], {type: "text/plain"});
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "nexus_logic.py";
        a.click();
    }
</script>
</body>
</html>
"""

# --- ROUTES ---

@app.route('/')
def index(): return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST': return redirect(url_for('editor'))
    return render_template_string(LOGIN_HTML)

@app.route('/editor')
def editor(): return render_template_string(EDITOR_HTML)

@app.route('/check', methods=['POST'])
def check():
    code = request.json.get('code', '')
    error, result, variables, blueprint = analyze_code(code)
    
    return jsonify({
        "status": "error" if error else "success",
        "error_type": error["type"] if error else "",
        "message": error["msg"] if error else "Execution successful.",
        "line": error["line"] if error else "",
        "fix": error["fix"] if error else "",
        "output": result if result else ("No print statements found." if not error else "Execution Halted."),
        "variables": variables,
        "blueprint": blueprint
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)