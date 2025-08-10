# Importing the required libraries
from flask import Flask, render_template, jsonify, request, Response, render_template_string
import time
import os
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import image_maintainer
import image_maintainer
from flask_mail import Mail, Message
from datetime import datetime
import logging

# Setting up Flask application
app = Flask(__name__, template_folder='templates', static_folder='static')

# Configure Flask-Mail settings
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = ""  # Your email
app.config["MAIL_PASSWORD"] = ""  # Your email password
app.config["MAIL_DEFAULT_SENDER"] = ""

mail = Mail(app)

# Setup logging to a file only (No console output)
LOG_FILE_PATH = "app.log"  # Change this path if needed

logging.basicConfig(
    filename=LOG_FILE_PATH,
    level=logging.INFO,  # Use DEBUG for more detailed logs
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# Function to generate encryption key and IV


def generate_key_iv():
    key = ("playwright" * (32 // 10 + 1))[:32]
    iv = ("ISC" * (16 // 3 + 1))[:16]
    return key.encode(), iv.encode()

# Function to encrypt text


def get_cipher(text: str) -> str:
    key, iv = generate_key_iv()
    cipher = AES.new(key, AES.MODE_CBC, iv)
    ct_bytes = cipher.encrypt(pad(text.encode(), AES.block_size))
    return ct_bytes.hex()

# Function to decrypt text


def get_env_text(encrypted_text: str) -> str:
    key, iv = generate_key_iv()
    encrypted_bytes = bytes.fromhex(encrypted_text)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    decrypted_bytes = unpad(cipher.decrypt(encrypted_bytes), AES.block_size)
    return decrypted_bytes.decode()

# Replacing special characters with HTML entities


def replace_with_entities(line: str):
    replacements = {
        'â€º': '&gt;',
        'âœ“': '&#10004;',
        'âœ˜': '&#x274C;',
        '”€': '-',
        'â': ' ',
    }
    for old, new in replacements.items():
        line = line.replace(old, new)
    return line

# Endpoint to fetch test file names


@app.route('/get_test_names', methods=['GET'])
def get_test_names():
    path = "/home/ec2-user/playwright/src/tests/"

    if not os.path.exists(path):
        return jsonify({"error": "Test directory not found."}), 404

    test_files = [f for f in os.listdir(
        path) if os.path.isfile(os.path.join(path, f))]
    return jsonify(test_files)

# Endpoint to run Playwright tests and stream output


@app.route('/run_tests', methods=['POST'])
def run_tests():

    logging.info("Received test run request.")

    try:

        data = request.json
        recipient_email = data.get("email")
        logging.info(f"Test requested by: {recipient_email}")
        ordered_tests = data.get('ordered_tests', [])
        test_type = data.get('testType', 'Sanity')
        browser_type = data.get('browserType', 'chromium')
        run_type = data.get('runType', 'parallel')

        env_vars = {
            "BASE_URL": get_cipher(data.get("env", "")),
            "APP_ADMIN_USERNAME": get_cipher(data.get("admin_username", "")),
            "APP_ADMIN_PASSWORD": get_cipher(data.get("admin_password", "")),
            "APP_USER_USERNAME": get_cipher(data.get("user_username", "")),
            "APP_USER_PASSWORD": get_cipher(data.get("user_password", "")),
            "APP_AUTHOR_USERNAME": get_cipher(data.get("author_username", "")),
            "APP_AUTHOR_PASSWORD": get_cipher(data.get("author_password", "")),
            "APP_STEWARD_USERNAME": get_cipher(data.get("steward_username", "")),
            "APP_STEWARD_PASSWORD": get_cipher(data.get("steward_password", ""))
        }

        # Construct the test command
        test_command = ["npx", "playwright", "test"] + \
            ordered_tests + [f"--project={browser_type}"]

        if run_type == "serial":
            test_command.append("--workers=1")

        if test_type == "Sanity":
            test_command.extend(["--grep", f'"{test_type}"'])

        test_command = ' '.join(test_command)
        logging.info(
            f":Test Type: {test_type}, Browser: {browser_type}, Run Type: {run_type}")

        # Step 1: Create a container
        container = image_maintainer.start_playwright_container()

        while True:
            container.reload()
            if container.status == "running":
                logging.info(
                    f"{container.name}: Container started successfully.")
                break
            logging.info(
                f"{container.name}: Waiting for container to start...")
            time.sleep(10)

        # Step 2: Clone or update the GitLab repository
        logging.info(
            f"{container.name}: Cloning the Playwright test repository...")
        image_maintainer.clone_git_repo(
            '', '/tmp/myrepo')

        # Step 3: Copy the repo files into the container
        container.exec_run("mkdir -p /workspace")
        archive_stream = image_maintainer.make_tarfile('/tmp/myrepo')
        container.put_archive('/workspace', archive_stream)
        logging.info(f"{container.name}: Test files copied to container.")

        # Step 4: Run an npx command inside the container
        workspace_dir = "/workspace/myrepo"

        env_vars_list = [f"{key}={value}" for key, value in env_vars.items()]

        cmds = [
            "chmod -R 777 /workspace",
            "npm ci",
            f"npx playwright install {browser_type}",
            test_command
        ]

        log_file_path = "/workspace/test_run.log"
        container.exec_run(f"touch {log_file_path}")

        for cmd in cmds:
            print(cmd)
            logging.info(f"{container.name}: Running command: {cmd}")
            result = container.exec_run(
                ["/bin/sh", "-c", f"{cmd} 2>&1 | tee -a {log_file_path}"], workdir=workspace_dir, environment=env_vars_list, stream=True)

            # Yield output as it's received
            for line in result.output:
                decoded_line = line.decode().strip() if isinstance(line, bytes) else ''
                if decoded_line:
                    logging.info(f"{container.name}: {decoded_line}")

        with app.app_context():
            timestamp = datetime.now().strftime("%d/%m/%Y, %H:%M:%S")
            msg = Message(f'{", ".join([i.split(".")[0] for i in ordered_tests])} run completed - {timestamp}', recipients=[recipient_email])

            msg.html = render_template_string('''
                <p>Hello {{ name }},</p>
                <p>Your requested Playwright test run <strong>{{ test_command }}</strong> has been completed.</p>
                <p>Please find the attached report for detailed results.</p>
                <p>If you have any questions or need further assistance, feel free to reach out.</p>
                <p>Best regards,<br>Your Automation Team</p>
            ''', test_command=test_command, name=(recipient_email.strip().split('@')[0]).replace('.', ' ').title())
            zip_file = image_maintainer.create_playwright_report_zip(container)
            msg.attach(f"playwright_report_{timestamp}.zip",
                       "application/zip", zip_file.getvalue())

            # Retrieve log file
            log_stream, _ = container.get_archive(log_file_path)
            log_bytes = b"".join(log_stream)
            msg.attach(f"log_{timestamp}.log", "text/plain", log_bytes)

            msg.body = "Your requested Playwright test run has been completed successfully. Please enable HTML view to see the full message and download the attached report."
            mail.send(msg)
            logging.info(f"{container.name}: Test completion email sent.")

        return Response("You'll receive a mail about these test results. Thank you!.", content_type='text/html;charset=utf-8')

    except Exception as e:
        logging.error(f"{container.name}: Error occurred: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500

    finally:
        logging.info(f"{container.name}: Stopping and removing container...")
        container.stop()
        container.remove()
        logging.info("Container removed successfully.")


@app.route('/')
def index():
    return render_template('main.html')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
