from datetime import datetime
from .profile import *
from django.http import HttpResponse, JsonResponse

ACTIVE_CONNECTIONS = {}
import stat
import posixpath
# Create your views here.
import paramiko
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt


def connect_view(request):
    profiles = load_profiles()

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "delete_profile":
            profile_name = request.POST.get("profile_name")
            profiles = load_profiles()
            if profile_name in profiles:
                del profiles[profile_name]
                ensure_profiles_dir()
                with open(PROFILES_FILE, "w") as f:
                    json.dump(profiles, f, indent=2)
            return render(request, "explorer/connect.html", {"profiles": load_profiles()})

        try:
            if action == "load_profile":
                profile_name = request.POST.get("profile_name")
                profile = profiles.get(profile_name)
                if not profile:
                    raise ValueError("Profile not found.")
                host = profile["host"]
                port = int(profile["port"])
                username = profile["username"]
                password = profile["password"]
                request.session["ssh_password"] = password
            else:
                host = request.POST.get("host", "").strip()
                port = request.POST.get("port", "22").strip()
                username = request.POST.get("username", "").strip()
                password = request.POST.get("password", "")

                if not host or not username or not password:
                    raise ValueError("Host, username and password are required.")

                port = int(port)
                request.session["ssh_password"] = password

                profile_name = request.POST.get("profile_name", "").strip()
                if profile_name:
                    save_profile(profile_name, host, port, username, password)

            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(
                hostname=host,
                port=port,
                username=username,
                password=password,
                timeout=10  # don't hang forever
            )

            if not request.session.session_key:
                request.session.create()

            session_id = request.session.session_key
            ACTIVE_CONNECTIONS[session_id] = ssh
            return redirect("explorer")

        except ValueError as e:
            return render(request, "explorer/connect.html", {
                "error": str(e),
                "profiles": load_profiles()
            })
        except paramiko.AuthenticationException:
            return render(request, "explorer/connect.html", {
                "error": "Authentication failed. Check your username and password.",
                "profiles": load_profiles()
            })
        except paramiko.SSHException as e:
            return render(request, "explorer/connect.html", {
                "error": f"SSH error: {str(e)}",
                "profiles": load_profiles()
            })
        except TimeoutError:
            return render(request, "explorer/connect.html", {
                "error": "Connection timed out. Check the host and port.",
                "profiles": load_profiles()
            })
        except OSError as e:
            return render(request, "explorer/connect.html", {
                "error": f"Connection refused. Is the host reachable? ({str(e)})",
                "profiles": load_profiles()
            })
        except Exception as e:
            return render(request, "explorer/connect.html", {
                "error": f"Unexpected error: {str(e)}",
                "profiles": load_profiles()
            })

    return render(request, "explorer/connect.html", {"profiles": profiles})

def explorer_view(request):
    session_id = request.session.session_key
    print("SESSION ID:", session_id)
    print("ACTIVE CONNECTIONS:", list(ACTIVE_CONNECTIONS.keys()))

    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]
    path = request.GET.get("path", "/")

    try:
        # Get home directory
        stdin, stdout, stderr = ssh.exec_command("echo $HOME")
        home_directory = stdout.read().decode().strip()

        sftp = ssh.open_sftp()
        entries = []

        for attr in sftp.listdir_attr(path):
            full_path = posixpath.join(path, attr.filename)

            is_symlink = stat.S_ISLNK(attr.st_mode)

            # Follow the symlink to get the real type
            if is_symlink:
                try:
                    real_stat = sftp.stat(full_path)  # stat follows symlinks, lstat doesn't
                    is_dir = stat.S_ISDIR(real_stat.st_mode)
                except Exception:
                    is_dir = False  # broken symlink
            else:
                is_dir = stat.S_ISDIR(attr.st_mode)

            entries.append({
                "name": attr.filename,
                "path": full_path,
                "is_dir": is_dir,
                "is_symlink": is_symlink,  # optional, useful for showing a different icon
                "size": attr.st_size,
                "permissions": stat.filemode(attr.st_mode),
                "uid": attr.st_uid,
                "gid": attr.st_gid,
                "modified": datetime.fromtimestamp(attr.st_mtime),
            })
        print("TOTAL ENTRIES:", len(entries))
        sftp.close()

        # Parent directory
        parent_path = posixpath.dirname(path)
        if parent_path == "":
            parent_path = "/"

        # Breadcrumb logic
        breadcrumb = []
        accumulated = "/"

        breadcrumb.append({"name": "/", "path": "/"})

        parts = path.strip("/").split("/")
        for part in parts:
            if part:
                accumulated = posixpath.join(accumulated, part)
                breadcrumb.append({
                    "name": part,
                    "path": accumulated
                })

        return render(request, "explorer/explorer.html", {
            "entries": entries,
            "current_path": path,
            "parent_path": parent_path,
            "breadcrumb": breadcrumb,
            "home_directory": home_directory,
        })

    except Exception as e:
        return render(request, "explorer/explorer.html", {
            "error": str(e)
        })




MAX_FILE_SIZE = 1024 * 1024 * 2  # 2MB safety limit


def edit_view(request):
    session_id = request.session.session_key

    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]
    path = request.GET.get("path") or request.POST.get("path")

    if not path:
        return redirect("explorer")

    try:
        sftp = ssh.open_sftp()

        file_stat = sftp.stat(path)

        # Prevent editing directories
        if stat.S_ISDIR(file_stat.st_mode):
            sftp.close()
            return redirect(f"/explorer/?path={path}")

        # File too large safeguard
        if file_stat.st_size > MAX_FILE_SIZE:
            sftp.close()
            return render(request, "explorer/edit.html", {
                "error": "File too large to edit safely."
            })

        if request.method == "POST":
            new_content = request.POST.get("content", "")

            with sftp.open(path, "w") as remote_file:
                remote_file.write(new_content)

            sftp.close()

            # Redirect back to containing directory
            parent_path = posixpath.dirname(path)
            return redirect(f"/explorer/?path={parent_path}")

        else:
            with sftp.open(path, "r") as remote_file:
                content = remote_file.read().decode("utf-8", errors="ignore")

            sftp.close()

            parent_path = posixpath.dirname(path)
            return render(request, "explorer/edit.html", {
                "content": content,
                "path": path,
                "parent_path": parent_path,
            })

    except Exception as e:
        return render(request, "explorer/edit.html", {
            "error": str(e)
        })

def disconnect_view(request):
    session_id = request.session.session_key

    if session_id in ACTIVE_CONNECTIONS:
        ssh = ACTIVE_CONNECTIONS.pop(session_id)
        ssh.close()

    request.session.flush()
    return redirect("connect")


#file operations
def create_view(request):
    session_id = request.session.session_key
    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]
    current_path = request.POST.get("current_path", "/")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        kind = request.POST.get("kind")  # "file" or "dir"
        full_path = posixpath.join(current_path, name)

        try:
            sftp = ssh.open_sftp()
            if kind == "dir":
                sftp.mkdir(full_path)
            else:
                with sftp.open(full_path, "w") as f:
                    f.write("")
            sftp.close()
        except Exception as e:
            pass  # handle later

    return redirect(f"/explorer/?path={current_path}")


def delete_view(request):
    session_id = request.session.session_key
    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]

    if request.method == "POST":
        path = request.POST.get("path")
        is_dir = request.POST.get("is_dir") == "True"
        parent_path = posixpath.dirname(path)

        try:
            sftp = ssh.open_sftp()
            if is_dir:
                ssh.exec_command(f"rm -rf '{path}'")
            else:
                sftp.remove(path)
            sftp.close()
        except Exception as e:
            pass  # handle later

    return redirect(f"/explorer/?path={parent_path}")


def rename_view(request):
    session_id = request.session.session_key
    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]

    if request.method == "POST":
        path = request.POST.get("path")
        new_name = request.POST.get("new_name", "").strip()
        parent_path = posixpath.dirname(path)
        new_path = posixpath.join(parent_path, new_name)

        try:
            sftp = ssh.open_sftp()
            sftp.rename(path, new_path)
            sftp.close()
        except Exception as e:
            pass  # handle later

    return redirect(f"/explorer/?path={parent_path}")


def upload_view(request):
    session_id = request.session.session_key
    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]
    current_path = request.POST.get("current_path", "/")
    password = request.session.get("ssh_password", "")

    if request.method == "POST":
        uploaded_file = request.FILES.get("file")
        if uploaded_file:
            remote_path = posixpath.join(current_path, uploaded_file.name)
            tmp_path = f"/tmp/{uploaded_file.name}"

            try:
                sftp = ssh.open_sftp()

                # Always upload to /tmp first
                with sftp.open(tmp_path, "wb") as remote_file:
                    for chunk in uploaded_file.chunks():
                        remote_file.write(chunk)

                # Try direct move first
                try:
                    sftp.rename(tmp_path, remote_path)
                except Exception:
                    # Fall back to sudo mv
                    stdin, stdout, stderr = ssh.exec_command(
                        f"sudo -S mv '{tmp_path}' '{remote_path}'",
                        get_pty=True
                    )
                    stdin.write(password + "\n")
                    stdin.flush()
                    stdout.channel.recv_exit_status()  # wait for command to finish

                sftp.close()

            except Exception as e:
                pass  # handle later

    return redirect(f"/explorer/?path={current_path}")


def download_view(request):
    session_id = request.session.session_key
    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return redirect("connect")

    ssh = ACTIVE_CONNECTIONS[session_id]
    path = request.GET.get("path")
    password = request.session.get("ssh_password", "")

    if not path:
        return redirect("explorer")

    filename = posixpath.basename(path)
    tmp_path = f"/tmp/{filename}"

    try:
        sftp = ssh.open_sftp()

        # Try direct read first
        try:
            file_stat = sftp.stat(path)
            if file_stat.st_size > MAX_FILE_SIZE:
                sftp.close()
                return JsonResponse({"error": "File too large to download."}, status=400)

            with sftp.open(path, "rb") as remote_file:
                content = remote_file.read()

        except PermissionError:
            # Fall back to sudo cp to /tmp then read
            stdin, stdout, stderr = ssh.exec_command(
                f"sudo -S cp '{path}' '{tmp_path}'",
                get_pty=True
            )
            stdin.write(password + "\n")
            stdin.flush()
            stdout.channel.recv_exit_status()  # wait for command to finish

            with sftp.open(tmp_path, "rb") as remote_file:
                content = remote_file.read()

            # Clean up tmp file
            ssh.exec_command(f"sudo -S rm '{tmp_path}'")

        sftp.close()

        response = HttpResponse(content, content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    except Exception as e:
        return HttpResponse(f"Error: {e}", status=500)


def terminal_view(request):
    session_id = request.session.session_key
    if not session_id or session_id not in ACTIVE_CONNECTIONS:
        return JsonResponse({"error": "Not connected"}, status=403)

    ssh = ACTIVE_CONNECTIONS[session_id]
    command = request.POST.get("command", "").strip()
    password = request.session.get("ssh_password", "")

    if not command:
        return JsonResponse({"output": ""})

    # Track working directory in session
    cwd = request.session.get("terminal_cwd", "")

    try:
        # Handle cd separately — update cwd and confirm
        if command.startswith("cd"):
            parts = command.split(None, 1)
            target = parts[1] if len(parts) > 1 else "~"

            # Build the cd + pwd command to get the resolved path
            if cwd:
                test_cmd = f"cd {cwd} && cd {target} && pwd"
            else:
                test_cmd = f"cd {target} && pwd"

            stdin, stdout, stderr = ssh.exec_command(test_cmd, timeout=10)
            new_cwd = stdout.read().decode("utf-8", errors="ignore").strip()
            err = stderr.read().decode("utf-8", errors="ignore").strip()

            if new_cwd:
                request.session["terminal_cwd"] = new_cwd
                request.session.modified = True
                return JsonResponse({"output": f"→ {new_cwd}"})
            else:
                return JsonResponse({"output": err or f"cd: {target}: No such file or directory"})

        # Prepend cwd navigation to all other commands
        if cwd:
            nav_prefix = f"cd {cwd} && "
        else:
            nav_prefix = ""

        # Auto sudo detection
        needs_sudo = (
            command.startswith("sudo ") or
            any(cmd in command for cmd in [
                'systemctl', 'journalctl', 'service', 'apt', 'apt-get',
                'chmod', 'chown', 'useradd', 'usermod', 'passwd', 'ufw',
                'iptables', 'mount', 'umount', 'fdisk'
            ])
        )

        if needs_sudo:
            # Strip leading "sudo " if present to avoid double sudo
            core = command.lstrip()
            if core.startswith("sudo "):
                core = core[5:]
            full_command = f"{nav_prefix}echo '{password}' | sudo -S bash -c \"{core} 2>&1\""
        else:
            full_command = f"{nav_prefix}({command}) 2>&1"

        stdin, stdout, stderr = ssh.exec_command(full_command, get_pty=False, timeout=15)
        out = stdout.read().decode("utf-8", errors="ignore")
        err = stderr.read().decode("utf-8", errors="ignore")

        lines = (out + err).splitlines()
        cleaned = [l for l in lines if not l.strip().startswith('[sudo]')]
        output = "\n".join(cleaned)

    except Exception as e:
        output = f"Error: {e}"

    return JsonResponse({"output": output or "(no output)"})