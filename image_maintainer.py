import docker
import git
import os
import tarfile
import io
import zipfile


def start_playwright_container():
    client = docker.from_env()

    # Pull the Playwright container image if not already pulled
    try:
        client.images.get("mcr.microsoft.com/playwright:v1.46.0-focal")
    except docker.errors.ImageNotFound:
        print("Playwright container image not found. Pulling the image...")
        client.images.pull("mcr.microsoft.com/playwright:v1.46.0-focal")

    # Start the container
    container = client.containers.run(
        "mcr.microsoft.com/playwright:v1.46.0-focal",
        tty=True,
        detach=True
    )

    return container


def clone_git_repo(repo_url: str, dest_dir: str, branch: str = "feature") -> None:
    GITLAB_USERNAME = ""  # Change this
    GITLAB_PAT = ""  # Generate from GitLab settings

    # Modify repo URL to use token authentication
    repo_url = repo_url.replace(
        "https://", f"https://{GITLAB_USERNAME}:{GITLAB_PAT}@")
    if not os.path.exists(dest_dir):
        print(
            f"Cloning repository from {repo_url} (branch: {branch}) to {dest_dir}...")
        git.Repo.clone_from(repo_url, dest_dir, branch=branch)
    else:
        print(
            f"Repository already exists at {dest_dir}. Checking out branch: {branch}...")
        repo = git.Repo(dest_dir)
        repo.git.checkout(branch)  # Switch to the required branch
        origin = repo.remotes.origin
        origin.pull()


def run_npx_in_container(container, command: str) -> None:
    workspace_dir = "/workspace/myrepo"

    def stream_output(exec_result):
        for line in exec_result.output:
            print(line.decode(), end="")  # Print in real-time

    # Run the npx command in the container
    result = container.exec_run(
        "npm ci", workdir=workspace_dir, tty=True, stdin=True, stream=True)
    result = container.exec_run(
        "npx playwright install", workdir=workspace_dir, tty=True, stdin=True, stream=True)

    result = container.exec_run(
        command, workdir=workspace_dir, tty=True, stdin=True, stream=True)
    stream_output(result)


def make_tarfile(source_dir: str) -> io.BytesIO:
    tar_stream = io.BytesIO()
    with tarfile.open(fileobj=tar_stream, mode="w") as tar:
        tar.add(source_dir, arcname=os.path.basename(source_dir))
    tar_stream.seek(0)
    return tar_stream


def create_playwright_report_zip(container, report_dir: str = "/workspace/myrepo/playwright-report/") -> io.BytesIO:
    """
    Reads files from the Playwright report directory inside the Docker container,
    creates a ZIP archive, and returns it as a BytesIO stream.
    """
    zip_stream = io.BytesIO()

    # Fetch the file list from the container
    result = container.exec_run(f"ls -1 {report_dir}")
    file_list = result.output.decode().splitlines()

    if not file_list:
        print(f"No files found in {report_dir}.")
        return None

    # Create a ZIP archive in memory
    with zipfile.ZipFile(zip_stream, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for filename in file_list:
            file_path = os.path.join(report_dir, filename)
            stream, _ = container.get_archive(file_path)

            # Read and write file to ZIP
            file_bytes = io.BytesIO()
            for chunk in stream:
                file_bytes.write(chunk)

            file_bytes.seek(0)
            zip_file.writestr(filename, file_bytes.read())

    zip_stream.seek(0)
    return zip_stream  # Return BytesIO object
