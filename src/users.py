"""Export user accounts via kubectl exec + PostgreSQL query."""
import json
import subprocess
from pathlib import Path


SQL = (
    "SELECT username, COALESCE(email,''), COALESCE(display_name,''),"
    " roles, user_type, identity_provider, active::text"
    " FROM users ORDER BY username;"
)


def export_users_reference(namespace: str, output_dir: Path, pod_selector: str = "kcs-postgresql") -> list[dict]:
    """Export user accounts by running SQL query inside kcs-postgresql pod via kubectl exec.

    Args:
        namespace: Kubernetes namespace where the pod is deployed
        output_dir: Directory to write users-REFERENCE.json to
        pod_selector: StatefulSet name (default: "kcs-postgresql")

    Returns:
        List of user dicts

    Raises:
        RuntimeError: If kubectl exec command fails
    """
    cmd = [
        "kubectl", "exec", "-n", namespace,
        f"statefulset/{pod_selector}",
        "--", "psql", "-U", "pguser", "-d", "api",
        "-t", "-A", "-F", "|",
        "-c", SQL,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, check=False)

    if result.returncode != 0:
        raise RuntimeError(f"kubectl exec failed: {result.stderr}")

    users = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("|")
        if len(parts) != 7:
            continue
        users.append({
            "username": parts[0],
            "email": parts[1],
            "display_name": parts[2],
            "roles": parts[3],
            "user_type": parts[4],
            "identity_provider": parts[5],
            "active": parts[6] == "true",
        })

    # Write output file
    output_file = output_dir / "users-REFERENCE.json"
    output_file.write_text(json.dumps(users, indent=2))

    return users
